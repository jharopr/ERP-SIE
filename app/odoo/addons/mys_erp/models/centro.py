"""Consultas del centro con los permisos de la sesión de Odoo."""
from datetime import timedelta
import json
import re

from odoo import fields, models
from odoo.exceptions import AccessError, UserError
from .orquestador import RUTA

ROLES = {'ceo': 'GERENCIA', 'comercial': 'VENTAS', 'operaciones': 'COMPRAS',
         'logistica': 'ALMACEN', 'finanzas': 'FINANZAS'}
MODELOS = {
    'comercial': ('sale.order', 'crm.lead', 'res.partner', 'mys.evaluation', 'mys.decision'),
    'operaciones': ('purchase.order', 'mys.comprobante.proveedor', 'maintenance.equipment', 'mys.reposicion.linea'),
    'logistica': ('stock.picking', 'mys.hoja.ruta', 'stock.lot', 'maintenance.equipment'),
    'finanzas': ('account.move', 'account.payment', 'mys.extracto.bancario', 'mys.extracto.linea',
                 'mys.comprobante.proveedor', 'purchase.order', 'sale.order'),
    'ceo': ('mys.caso',),
}
ETAPAS = {'comercial': ('comercial', 'a_comercial'), 'operaciones': ('abastecimiento', 'mantenimiento', 'a_compra', 'a_mantenimiento'),
          'logistica': ('abastecimiento', 'logistica', 'a_logistica'), 'finanzas': ('factura', 'cobro', 'a_finanzas')}
PREGUNTAS = {
    'ceo': '¿Qué hizo cada área en %s, qué falta y quién debe intervenir?',
    'comercial': '¿En qué estado está %s y cuál es el siguiente paso comercial?',
    'operaciones': '¿Qué está pendiente en %s y qué debo revisar antes de continuar?',
    'logistica': '¿Qué falta para completar %s y qué cantidades están disponibles?',
    'finanzas': '¿Qué importes y movimientos están pendientes de verificar en %s?',
}


class Turno(models.Model):
    _name = 'mys.ia.turno'
    _description = 'Consulta, recomendación de IA y fuentes de Odoo'
    _order = 'id'

    hilo_id = fields.Many2one('mys.ia.hilo', required=True, index=True, ondelete='cascade')
    pregunta = fields.Text(required=True)
    respuesta = fields.Text(required=True)
    evidencia = fields.Json()
    contexto = fields.Json()


class Conversacion(models.Model):
    _name = 'mys.ia.hilo'
    _description = 'Conversación privada del Centro de Agentes'
    _order = 'write_date desc, id desc'

    clave = fields.Char(required=True, index=True)
    usuario_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', required=True)
    agente = fields.Selection([(k, k.title()) for k in ROLES], required=True)
    titulo = fields.Char(required=True)
    contexto = fields.Json()
    mensajes = fields.One2many('mys.ia.turno', 'hilo_id')
    _sql_constraints = [('clave_unica', 'unique(clave)', 'Conversación duplicada.')]

    def _privados(self, agente, clave=None):
        # Sin ACL de acceso RPC directo. Solo este dominio permite leer el historial.
        rol = self.env['mys.gateway']._role()
        if not isinstance(agente, str) or agente not in ROLES or rol not in (ROLES[agente], 'GERENCIA'):
            raise AccessError('Agente no autorizado para tu rol.')
        dominio = [('usuario_id', '=', self.env.uid), ('company_id', '=', self.env.company.id),
                   ('agente', '=', agente)]
        if clave is not None:
            if not isinstance(clave, str) or not re.fullmatch('[a-f0-9]{32}', clave):
                raise AccessError('Conversación no disponible.')
            dominio.append(('clave', '=', clave))
        hilos = self.sudo().search(dominio)
        if clave is not None and not hilos:
            raise AccessError('Conversación no disponible.')
        return hilos

    def _guardar(self, agente, clave, pregunta, respuesta, datos, sesion):
        vals = {'contexto': datos['contexto']}
        if clave:
            hilo = self._privados(agente, clave)
            hilo.write(vals)
        else:
            hilo = self.sudo().create(dict(vals, clave=sesion, usuario_id=self.env.uid,
                                            company_id=self.env.company.id, agente=agente, titulo=pregunta[:90]))
        self.env['mys.ia.turno'].sudo().create({
            'hilo_id': hilo.id, 'pregunta': pregunta, 'respuesta': respuesta,
            'evidencia': json.loads(json.dumps(datos['evidencia'], default=str)), 'contexto': datos['contexto']})
        return hilo.clave

    def _registro(self, agente, contexto):
        if not contexto:
            return None
        if not isinstance(contexto, dict) or not isinstance(contexto.get('model'), str):
            raise AccessError('Documento inválido.')
        modelo, rid = contexto.get('model'), contexto.get('id')
        permitidos = set(MODELOS[agente])
        if self.env['mys.gateway']._role() == 'GERENCIA':
            permitidos.add('mys.caso')
        if agente == 'ceo':
            permitidos.update(m for grupo in MODELOS.values() for m in grupo)
        if agente != 'comercial':
            permitidos.add('mys.excepcion.operativa')
        if agente != 'finanzas':
            permitidos.update(('product.template', 'product.product'))
        if modelo not in permitidos or type(rid) is not int:
            raise AccessError('Documento no autorizado para este agente.')
        registro = self.env[modelo].search([('id', '=', rid)], limit=1)
        if not registro or ('company_id' in registro and registro.company_id and registro.company_id != self.env.company):
            raise AccessError('El documento ya no está disponible.')
        return registro

    def _indicadores(self, agente, dias):
        if dias not in (7, 30, 90):
            raise UserError('Periodo inválido.')
        hoy = fields.Date.context_today(self.with_context(tz='America/Lima'))
        inicio = hoy - timedelta(days=dias - 1)
        empresa = self.env.company
        tarjetas, registros = [], []

        def medir(nombre, modelo, filtros, fecha, monto=None):
            obj = self.env[modelo]
            if not obj.has_access('read'):
                return
            dominio = list(filtros)
            if 'company_id' in obj:
                dominio.append(('company_id', '=', empresa.id))
            desde, hasta = inicio, hoy + timedelta(days=1)
            if obj._fields[fecha].type == 'datetime':
                desde, hasta = [fields.Datetime.to_datetime(d) + timedelta(hours=5) for d in (desde, hasta)]
            dominio += [(fecha, '>=', str(desde)), (fecha, '<', str(hasta))]
            if monto == 'amount_total':
                dominio.append(('currency_id', '=', empresa.currency_id.id))
            filas = obj.search(dominio, order='id desc', limit=5)
            valor = obj.search_count(dominio)
            if monto and filas:
                valor = obj._read_group(dominio, [], [monto + ':sum'])[0][0]
            tarjetas.append(dict(label=nombre, value=round(valor, 2) if filas else None,
                                 currency=empresa.currency_id.name if monto else '', model=modelo,
                                 domain=dominio, date=obj._fields[fecha].string))
            registros.append(filas)
        abiertas = [('state', 'in', ('purchase', 'done')), ('mys_estado_recepcion', '!=', 'completa')]
        pendientes = [('state', 'not in', ('done', 'cancel'))]
        facturas = [('state', '=', 'posted'), ('move_type', '=', 'out_invoice')]
        if agente in ('ceo', 'comercial'):
            medir('Ventas', 'sale.order', [('state', '=', 'sale')], 'date_order', 'amount_total')
        if agente == 'comercial':
            medir('Cotizaciones abiertas', 'sale.order', [('state', 'in', ('draft', 'sent'))], 'date_order')
            medir('Oportunidades', 'crm.lead', [('type', '=', 'opportunity')], 'create_date')
            medir('Leads', 'crm.lead', [('type', '=', 'lead')], 'create_date')
        if agente in ('ceo', 'operaciones'):
            medir('Compras por recibir', 'purchase.order', abiertas, 'date_order')
        if agente == 'operaciones':
            medir('Recepción parcial', 'purchase.order', [('mys_estado_recepcion', '=', 'parcial')], 'date_order')
            medir('Órdenes en borrador', 'purchase.order', [('state', 'in', ('draft', 'sent'))], 'date_order')
            medir('Comprobantes', 'mys.comprobante.proveedor', [], 'create_date')
        if agente in ('ceo', 'logistica'):
            medir('Entregas pendientes', 'stock.picking', pendientes + [('picking_type_code', '=', 'outgoing')], 'create_date')
        if agente == 'logistica':
            medir('Listas para salir', 'stock.picking', [('state', '=', 'assigned'), ('picking_type_code', '=', 'outgoing')], 'create_date')
            medir('Recepciones pendientes', 'stock.picking', pendientes + [('picking_type_code', '=', 'incoming')], 'create_date')
            medir('Rutas programadas', 'mys.hoja.ruta', [('estado', '=', 'planificada')], 'fecha')
        if agente in ('ceo', 'finanzas'):
            medir('Por cobrar', 'account.move', facturas + [('amount_residual', '>', 0)], 'invoice_date', 'amount_residual_signed')
            medir('Facturado', 'account.move', facturas, 'invoice_date', 'amount_total_signed')
        if agente == 'finanzas':
            medir('Cuentas por pagar', 'account.move', [('state', '=', 'posted'), ('move_type', '=', 'in_invoice'),
                                                        ('amount_residual', '>', 0)], 'invoice_date')
            medir('Sin conciliar', 'mys.extracto.linea', [('estado', '!=', 'conciliado')], 'fecha')
        if agente in ('ceo', 'finanzas'):
            for sentido, nombre in [('inbound', 'Cobros registrados'), ('outbound', 'Pagos registrados')]:
                medir(nombre, 'account.payment', [('payment_type', '=', sentido), ('state', 'in', ('in_process', 'paid')),
                                                ('currency_id', '=', empresa.currency_id.id)], 'date', 'amount')
        return tarjetas, registros, f'{inicio:%d/%m/%Y} – {hoy:%d/%m/%Y}'

    def _detalle(self, r, agente):
        """Solo campos expresamente seleccionados, nunca el registro completo."""
        datos = {'referencia': r.display_name}
        campos = {
            'sale.order': 'state date_order amount_total currency_id validity_date mys_commercial_note',
            'purchase.order': 'state date_planned amount_total currency_id mys_estado_recepcion mys_dias_atraso',
            'stock.picking': 'origin state scheduled_date date_done',
            'account.move': 'state move_type invoice_origin invoice_date_due amount_untaxed amount_tax amount_total amount_residual currency_id payment_state',
            'account.payment': 'state date amount currency_id payment_type',
            'mys.hoja.ruta': 'fecha viaje estado recorrido km_total minutos_total carga_kg uso_capacidad',
            'mys.extracto.bancario': 'fecha conciliados pendientes',
            'mys.extracto.linea': 'fecha referencia monto estado',
            'mys.excepcion.operativa': 'tipo estado referencia resumen decision motivo',
            'mys.comprobante.proveedor': 'estado purchase_id numero',
            'crm.lead': 'stage_id probability expected_revenue',
            'maintenance.equipment': 'mys_codigo mys_estado mys_motivo',
            'mys.evaluation': 'order_id status code message', 'mys.decision': 'state evaluation_id',
            'stock.lot': 'product_id product_qty',
            'mys.reposicion.linea': 'sku clase proveedor_id lead_time demanda_diaria disponible en_camino pedir motivo calculado_en',
        }.get(r._name, '')
        if campos:
            datos.update(r.read(campos.split())[0])
        if r._name == 'sale.order':
            datos['líneas'] = [dict(sku=l.product_id.default_code, cantidad=l.product_uom_qty,
                                    precio=l.price_unit, descuento=l.discount, entregado=l.qty_delivered,
                                    facturado=l.qty_invoiced) for l in r.order_line[:25] if not l.display_type]
            if agente == 'ceo':
                datos['disponibilidad'] = [dict(sku=p.default_code, fisico=p.qty_available,
                                               reservado=p.qty_available-p.free_qty, libre=p.free_qty)
                                           for p in r.order_line.product_id[:25]]
            if agente in ('ceo', 'finanzas'):
                datos['facturas'] = [self._detalle(f, agente) for f in r.invoice_ids[:6] if f.has_access('read')]
            if agente == 'ceo':
                datos['entregas'] = [self._detalle(p, agente) for p in r.picking_ids[:6] if p.has_access('read')]
        elif r._name == 'purchase.order':
            datos['líneas'] = [dict(sku=l.product_id.default_code, pedido=l.product_qty, precio=l.price_unit,
                                    recibido=l.qty_received, facturado=l.qty_invoiced) for l in r.order_line[:25]]
        elif r._name == 'stock.picking':
            datos['movimientos'] = [dict(sku=l.product_id.default_code, pedido=l.product_uom_qty,
                                          cantidad_en_movimiento=l.quantity, confirmado=l.state == 'done',
                                          lotes=l.move_line_ids.lot_id.mapped('name'),
                                          fisico=l.product_id.qty_available, libre=l.product_id.free_qty)
                                     for l in r.move_ids[:25]]
        elif r._name in ('product.template', 'product.product'):
            datos.update(sku=r.default_code, fisico=r.qty_available, libre=r.free_qty,
                         reservado=r.qty_available - r.free_qty)
            if agente in ('ceo', 'operaciones'):
                datos['proveedores'] = [dict(proveedor=v.partner_id.name, plazo_dias=v.delay,
                                            precio=v.price, moneda=v.currency_id.name) for v in r.seller_ids[:10]]
        elif r._name == 'stock.lot':
            lineas = self.env['stock.move.line'].search([('lot_id', '=', r.id), ('state', '=', 'done')], limit=30)
            datos['movimientos'] = [(l.picking_id.name, l.date, l.quantity, l.location_id.display_name,
                                     l.location_dest_id.display_name) for l in lineas]
        elif r._name == 'account.move':
            datos['asiento'] = [dict(cuenta=l.account_id.code, debe=l.debit, haber=l.credit) for l in r.line_ids[:25]]
            datos['cobros_pagos'] = r._get_reconciled_payments().mapped('name') if r.is_invoice() else []
        elif r._name == 'mys.extracto.bancario':
            datos['movimientos'] = [self._detalle(l, agente) for l in r.linea_ids[:25]]
        elif r._name == 'mys.hoja.ruta':
            datos['paradas'] = [(l.secuencia, l.picking_id.name, l.estado) for l in r.parada_ids]
        elif r._name == 'res.partner':
            ventas = self.env['sale.order'].search([('partner_id', '=', r.id), ('state', '=', 'sale')], limit=10)
            datos['últimas_ventas'] = [self._detalle(v, agente) for v in ventas]
            datos['frecuencia'] = dict(total_mostradas=len(ventas), fechas=ventas.mapped('date_order'))
            datos['productos_por_venta'] = [v.order_line.product_id.mapped('default_code') for v in ventas]
        return datos

    def _panel(self, agente, dias=30, contexto=None, conversation=None, texto=''):
        hilos = self._privados(agente)
        hilo = self._privados(agente, conversation) if conversation else None
        ctx = contexto if contexto is not None else (hilo.contexto if hilo else None)
        registro = self._registro(agente, ctx)
        tarjetas, grupos, periodo = self._indicadores(agente, dias)
        casos = self.env['mys.caso'].search([('company_id', '=', self.env.company.id)], order='codigo')
        if agente == 'comercial':
            casos = casos.filtered(lambda c: not c.sale_id or c.sale_id.has_access('read'))
        caso = casos.filtered(lambda c: c.estado != 'cerrado')[:1] or casos[:1]
        if agente == 'ceo':
            ref = re.search(r'\b(CASO-\d{4}-\d+|S\d{4,})\b', texto.upper())
            if ref:
                caso = casos.filtered(lambda c: ref[1] in (c.codigo, c.sale_id.name))[:1]
                registro = caso or self.env['sale.order'].search([('name', '=', ref[1])], limit=1)
            elif registro and registro._name == 'mys.caso':
                caso = registro
            elif registro and registro._name == 'sale.order':
                caso = casos.filtered(lambda c: c.sale_id == registro)[:1]
            elif not registro:
                registro = caso
        else:
            if agente == 'comercial' and len(grupos) > 1:
                grupos = [grupos[1], grupos[0], *grupos[2:]]
            for modelo, patron in [('sale.order', r'\bS\d{4,}\b'), ('purchase.order', r'\bP\d{4,}\b'),
                                   ('stock.picking', r'\b[\w-]+/(?:IN|OUT|INT)/\d+\b'),
                                   ('account.move', r'\b[\w-]+/\d{4}/\d+\b')]:
                ref = re.search(patron, texto.upper())
                if ref and modelo in MODELOS[agente]:
                    registro = self.env[modelo].search([('name', '=', ref[0])], limit=1)
                    break
            else:
                if not registro:
                    registro = next((g[0] for g in grupos if g), None)
        documentos = []
        def doc(r):
            if not r or not r.has_access('read'):
                return
            item = dict(model=r._name, id=r.id, name=r.display_name)
            if item not in documentos:
                documentos.append(item)
            return item
        seleccionado = doc(registro)
        if agente != 'ceo':
            # Solo mostrar actividad de un caso si hay un vínculo con el documento.
            if registro and registro._name == 'mys.caso':
                caso = registro
            elif registro and registro._name == 'sale.order':
                caso = casos.filtered(lambda c: c.sale_id == registro)[:1]
            elif registro and registro._name == 'stock.picking':
                caso = casos.filtered(lambda c: c.sale_id == registro.sale_id)[:1]
            elif registro and registro._name == 'account.move':
                ventas = registro.invoice_line_ids.sale_line_ids.order_id
                caso = casos.filtered(lambda c: c.sale_id in ventas)[:1]
            else:
                caso = None
        pasos = []
        if caso:
            for p in caso.paso_ids.sorted(lambda p: (p.fecha, p.id)):
                if agente != 'ceo' and p.etapa not in ETAPAS[agente]:
                    continue
                pasos.append(dict(id=p.id, fecha=fields.Datetime.context_timestamp(self, p.fecha).strftime('%d/%m/%Y %H:%M'),
                                  agente=p.agente, actor=p.actor, resultado=p.resultado, evidencia=p.evidencia,
                                  regla=p.regla, entrada=p.entrada, siguiente=p.siguiente, estado=p.estado))
        excepciones = []
        if agente != 'comercial':
            dominio = [('estado', 'in', ('abierta', 'escalada'))]
            if agente == 'ceo' and caso:
                dominio = ['|', ('resumen', 'ilike', caso.codigo), ('referencia', '=', caso.sale_id.name or caso.codigo)]
            excs = self.env['mys.excepcion.operativa'].search(dominio, limit=10)
            excepciones = [dict(doc(e), estado=e.estado, resumen=e.resumen, decision=e.decision,
                                motivo=e.motivo, fecha=str(e.decidido_en or '')) for e in excs]
        if agente == 'ceo' and caso:
            venta = caso.sale_id
            doc(venta)
            for r in [*venta.picking_ids, *venta.invoice_ids]:
                doc(r)
                if r._name == 'account.move' and r.has_access('read'):
                    for pago in r._get_reconciled_payments():
                        doc(pago)
        if agente != 'ceo' or not caso:
            for grupo in grupos:
                for r in grupo[:2]:
                    doc(r)
        referencia = seleccionado['name'] if seleccionado else None
        if agente == 'ceo' and registro and registro._name == 'mys.caso':
            referencia = f'{registro.codigo} ({registro.sale_id.name or registro.nombre})'
        sugerencia = PREGUNTAS[agente] % referencia if referencia else ''
        if registro and registro._name == 'mys.caso' and agente == 'ceo':
            if registro.estado == 'cerrado':
                sugerencia = f'¿Qué hizo cada área para cerrar {referencia} y qué documentos lo acreditan?'
            elif registro.pendiente:
                sugerencia = f'¿Qué bloquea {referencia}, quién debe actuar y qué evidencia falta?'
        if not sugerencia and any(g for g in grupos):
            sugerencia = f'¿Qué muestran los indicadores de {periodo} y qué documentos los sustentan?'
        evidencia = dict(periodo=periodo, indicadores=[{k: t[k] for k in ('label', 'value', 'currency')} for t in tarjetas],
                         documentos=documentos, excepciones=excepciones)
        if texto:
            if registro and registro._name != 'mys.caso':
                evidencia['documento'] = self._detalle(registro, agente)
            if caso and agente != 'ceo':
                evidencia['actividad_del_área'] = pasos
                if registro._name == 'mys.caso':
                    evidencia['caso'] = dict(codigo=caso.codigo, etapa=caso.etapa, venta=caso.sale_id.name,
                                             pendiente=caso.pendiente)
                    if caso.sale_id and agente in ('comercial', 'finanzas'):
                        evidencia['documento'] = self._detalle(caso.sale_id, agente)
                        doc(caso.sale_id)
                    elif caso.sale_id and agente == 'logistica':
                        evidencia['entregas'] = [self._detalle(p, agente) for p in caso.sale_id.picking_ids if doc(p)]
            if agente == 'ceo' and caso:
                evidencia['caso'] = dict(codigo=caso.codigo, estado=caso.estado, etapa=caso.etapa,
                                         pendiente=caso.pendiente, pasos=pasos,
                                         venta=self._detalle(caso.sale_id, agente) if caso.sale_id else None)
            if agente == 'comercial' and re.search(r'inactiv|sin compr|fideliz|contactar', texto, re.I):
                limite = fields.Datetime.now() - timedelta(days=dias)
                compras = self.env['sale.order']._read_group([('state', '=', 'sale'),
                    ('company_id', '=', self.env.company.id)], ['partner_id'], ['date_order:max', 'id:count'])
                evidencia['clientes_sin_compras_en_periodo'] = [
                    dict(cliente=c.display_name, ultima_venta=f, compras=n)
                    for c, f, n in compras if c and f and f < limite and c.has_access('read')][:25]
            if agente in ('ceo', 'operaciones') and registro and registro._name in ('mys.caso', 'sale.order', 'purchase.order'):
                orden = registro.sale_id if registro._name == 'mys.caso' else registro
                productos = orden.order_line.product_id
                sugeridas = self.env['mys.reposicion.linea'].search([('product_id', 'in', productos.ids)], limit=12)
                evidencia['reposición_calculada_por_producto'] = [self._detalle(l, agente) for l in sugeridas]
                evidencia['compras_abiertas_de_esos_productos'] = [
                    dict(oc=l.order_id.name, sku=l.product_id.default_code, pedido=l.product_qty,
                         recibido=l.qty_received, prevista=l.date_planned)
                    for l in self.env['purchase.order.line'].search([('product_id', 'in', productos.ids),
                        ('state', '=', 'purchase'), ('order_id.mys_estado_recepcion', '!=', 'completa')], limit=15)]
            if agente == 'finanzas':
                evidencia['muestra_del_periodo'] = [self._detalle(r, agente) for g in grupos for r in g[:3]]
        mensajes = []
        if hilo and not texto:
            for turno in hilo.mensajes:
                self._registro(agente, turno.contexto)
                mensajes.extend([dict(id=turno.id*2, role='user', text=turno.pregunta),
                                 dict(id=turno.id*2+1, role='agent', text=turno.respuesta,
                                      fuentes=turno.evidencia.get('documentos', []), fecha=fields.Datetime.context_timestamp(self, turno.create_date).strftime('%d/%m/%Y %H:%M'))])
        responsable = next((k for k, etapas in ETAPAS.items() if caso and caso.etapa in etapas), None)
        Alerta = self.env['mys.alerta']
        Alerta.generar_si_hace_falta()
        alertas = Alerta.para_usuario(None if agente == 'ceo' else agente)
        if alertas:    # el agente conoce sus alertas activas y puede explicarlas si se lo preguntan
            evidencia['alertas_activas'] = [dict(alerta=a['titulo'], detalle=a['mensaje'], que_hacer=a['accion'],
                                                 severidad=a['severidad']) for a in alertas]
        return dict(responsable=responsable, alertas=alertas, contexto=seleccionado, sugerencia=sugerencia, tarjetas=tarjetas, periodo=periodo,
                    historial=[dict(id=h.clave, titulo=h.titulo) for h in hilos], mensajes=mensajes,
                    documentos=documentos, evidencia=evidencia, excepciones=excepciones, pasos=pasos,
                    caso=dict(id=caso.id, codigo=caso.codigo, etapa=dict(RUTA)[caso.etapa], pendiente=caso.pendiente if agente == 'ceo' else '') if caso else None,
                    casos=[dict(id=c.id, codigo=c.codigo) for c in casos] if agente == 'ceo' else [])
