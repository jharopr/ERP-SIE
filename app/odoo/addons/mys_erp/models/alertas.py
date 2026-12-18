"""Alertas internas de los agentes: cada agente vigila su parte del flujo y avisa al rol que debe actuar.

    Operaciones (W6) → Compras ... fecha límite para pedir, proveedor atrasado, comprobante que no coincide
    Logística (W8)   → Almacén ... conteo por validar, recepción atrasada, despacho sin stock, equipo bloqueado,
                                   modelo que se agota en 7 días o menos
    Finanzas (W9)    → Finanzas .. factura de proveedor vencida o por vencer, cobro vencido, depósito sin identificar,
                                   venta entregada y sin factura más de 24 h (control entrega → factura)
    Comercial (W4)   → Ventas .... cotización por vencer, cotización sin stock libre suficiente
    CEO (W7)         → Gerencia .. excepciones que esperan decisión, productos que ya no llegan a tiempo
    Orquestador      → el rol de la etapa ... «el caso espera tu acción»

Las alertas se recalculan (cron cada hora, botón «Actualizar» y al abrir el Centro de Agentes si pasaron 10 min).
Cada una tiene una clave estable: si la situación sigue, se actualiza la misma; si desaparece, se marca resuelta.
Las alertas solo informan y proponen una pregunta para el agente: nunca crean ni cambian documentos.
«Resolver» lleva a la pantalla donde se ejecuta la acción (destino) o, si no hay, al documento.
"""
import math
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .formato import monto, nombre_producto, sin_marcas

AGENTES = [('operaciones', 'Agente de Operaciones'), ('logistica', 'Agente de Logística'), ('finanzas', 'Agente de Finanzas'),
           ('comercial', 'Agente Comercial'), ('ceo', 'Agente CEO'), ('orquestador', 'Orquestador del caso')]
ROLES = [('COMPRAS', 'Compras'), ('ALMACEN', 'Almacén'), ('FINANZAS', 'Finanzas'), ('VENTAS', 'Ventas'), ('GERENCIA', 'Gerencia')]
GRUPO_ROL = {'mys_erp.group_mys_seller': 'VENTAS', 'mys_erp.group_mys_compras': 'COMPRAS',
             'mys_erp.group_mys_almacen': 'ALMACEN', 'mys_erp.group_mys_finanzas': 'FINANZAS',
             'mys_erp.group_mys_manager': 'GERENCIA'}
AGENTE_ROL = {'COMPRAS': 'operaciones', 'ALMACEN': 'logistica', 'FINANZAS': 'finanzas', 'VENTAS': 'comercial', 'GERENCIA': 'ceo'}
MARGEN_AVISO = 3       # días antes de la fecha límite de pedido en que Compras recibe la alerta
DIAS_CRITICO = 7       # cobertura con la que Almacén recibe la alerta de agotamiento


def _d(fecha):
    return fecha.strftime('%d/%m/%Y') if fecha else ''


def _prod(p):
    """Producto legible: nombre corto y, entre paréntesis, su código («Consola Kia Rio 2017 9" (MSK0545)»)."""
    nombre = (p.name or '').strip()
    nombre = nombre if len(nombre) <= 40 else nombre[:39].rstrip() + '…'
    return '%s (%s)' % (nombre, p.default_code) if p.default_code else nombre


def _cot(o):
    """Cotización o venta legible: qué es, su código y el cliente."""
    tipo = _('Cotización') if o.state in ('draft', 'sent') else _('Venta')
    return '%s %s · %s' % (tipo, o.name, o.partner_id.name or '') if o.partner_id else '%s %s' % (tipo, o.name)


def _cot_frase(o):
    """Para una pregunta: «la cotización S00009 de Taller López»."""
    tipo = _('cotización') if o.state in ('draft', 'sent') else _('venta')
    return '%s %s%s' % (tipo, o.name, (' de ' + o.partner_id.name) if o.partner_id else '')


class Alerta(models.Model):
    _name = 'mys.alerta'
    _description = 'Alerta interna de un agente para un rol'
    _order = 'estado, severidad_orden, fecha_limite, id desc'

    name = fields.Char('Alerta', required=True, readonly=True)
    mensaje = fields.Text('Qué dice el agente', readonly=True)
    accion = fields.Char('Qué hacer', readonly=True)
    pregunta = fields.Char('Pregunta sugerida al agente', readonly=True)
    agente = fields.Selection(AGENTES, required=True, readonly=True)
    rol = fields.Selection(ROLES, 'Para', required=True, readonly=True, index=True)
    severidad = fields.Selection([('urgente', 'Urgente'), ('aviso', 'Aviso'), ('info', 'Informativa')], required=True, readonly=True)
    severidad_orden = fields.Integer(compute='_compute_orden', store=True)
    fecha_limite = fields.Date('Fecha límite', readonly=True)
    referencia = fields.Char('Documento o producto', readonly=True)
    res_model = fields.Char(readonly=True)
    res_id = fields.Integer(readonly=True)
    destino = fields.Char('Pantalla donde se resuelve', readonly=True, help='XML id de la acción donde se ejecuta lo que pide la alerta.')
    clave = fields.Char(required=True, readonly=True, index=True)
    estado = fields.Selection([('activa', 'Activa'), ('resuelta', 'Resuelta')], default='activa', required=True, readonly=True, index=True)
    detectada_en = fields.Datetime('Detectada', default=fields.Datetime.now, readonly=True)
    resuelta_en = fields.Datetime('Resuelta', readonly=True)
    leido_ids = fields.Many2many('res.users', 'mys_alerta_leida_rel', 'alerta_id', 'user_id', readonly=True)
    leida = fields.Boolean('Leída', compute='_compute_leida', search='_search_leida')

    _sql_constraints = [('clave_unica', 'unique(clave)', 'Ya existe una alerta con esa clave.')]

    @api.depends('severidad')
    def _compute_orden(self):
        for a in self:
            a.severidad_orden = {'urgente': 0, 'aviso': 1, 'info': 2}.get(a.severidad, 3)

    def _compute_leida(self):
        for a in self:
            a.leida = self.env.user in a.leido_ids

    def _search_leida(self, operator, value):
        leidas = operator == '=' and value or operator == '!=' and not value
        return [('leido_ids', 'in' if leidas else 'not in', [self.env.uid])]

    # ------------------------------------------------------------------ acciones de la persona
    def action_marcar_leida(self):
        self.check_access('read')
        self.sudo().write({'leido_ids': [(4, self.env.uid)]})
        return True

    def action_resolver(self):
        """Lleva a donde se ejecuta lo que pide la alerta: la pantalla de trabajo, el caso o el documento."""
        self.ensure_one()
        self.action_marcar_leida()
        if self.res_model == 'mys.caso' and self.res_id:
            return {'type': 'ir.actions.client', 'tag': 'mys.workspace', 'name': _('Caso integrado'), 'params': {'page': 'case'},
                    'context': {'mys_caso_id': self.res_id}}
        if self.destino:
            return self.env['ir.actions.actions']._for_xml_id(self.destino)
        if self.res_model and self.res_id:
            return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id, 'views': [[False, 'form']]}
        return self.env['ir.actions.actions']._for_xml_id('mys_erp.action_alertas')

    def action_abrir_documento(self):
        return self.action_resolver()

    def _donde(self):
        if self.res_model == 'mys.caso':
            return _('el caso')
        if self.destino:
            return self.env.ref(self.destino).sudo().name
        if self.res_model:
            return self.referencia or self.env['ir.model']._get(self.res_model).sudo().name
        return _('la lista de alertas')

    def action_preguntar_agente(self):
        """Abre el Centro de Agentes en el agente que emitió la alerta, con la pregunta ya escrita."""
        self.ensure_one()
        self.action_marcar_leida()
        agente = AGENTE_ROL.get(self.rol, 'ceo') if self.agente == 'orquestador' else self.agente
        return {'type': 'ir.actions.client', 'tag': 'mys.centro', 'name': _('Centro de Agentes IA'),
                'context': {'mys_alerta_agente': agente, 'mys_alerta_pregunta': self.pregunta}}

    @api.model
    def action_actualizar(self):
        if not self.env['mys.gateway']._role():
            raise AccessError(_('Su usuario no tiene un rol MYS.'))
        resumen = self.sudo().generar()
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': _('Alertas actualizadas'), 'type': 'info', 'next': {'type': 'ir.actions.act_window_close'},
                           'message': _('%(n)s activas · %(u)s urgentes.', n=resumen['activas'], u=resumen['urgentes'])}}

    # ------------------------------------------------------------------ lectura para la interfaz y los agentes
    @api.model
    def para_usuario(self, agente=None, limite=8):
        """Alertas activas visibles para el usuario (las reglas de registro filtran por su rol)."""
        dominio = [('estado', '=', 'activa')]
        if agente:
            dominio.append(('agente', 'in', (agente, 'orquestador')))
        alertas = self.search(dominio, limit=limite)
        return [{'id': a.id, 'titulo': a.name, 'mensaje': a.mensaje, 'accion': a.accion, 'pregunta': a.pregunta,
                 'agente': a.agente, 'agente_nombre': dict(AGENTES)[a.agente], 'rol': a.rol, 'rol_nombre': dict(ROLES)[a.rol],
                 'severidad': a.severidad, 'fecha_limite': _d(a.fecha_limite), 'leida': a.leida, 'referencia': a.referencia,
                 'documento': bool(a.res_model and a.res_id), 'donde': a._donde(),
                 'detectada': fields.Datetime.context_timestamp(self, a.detectada_en).strftime('%d/%m/%Y %H:%M')
                 if a.detectada_en else ''} for a in alertas]

    @api.model
    def panel(self):
        """Panel de alertas del Centro de Agentes: todas las activas del usuario y su resumen."""
        self.generar_si_hace_falta()
        hace7 = fields.Datetime.now() - timedelta(days=7)
        return {'alertas': self.para_usuario(limite=80), 'resumen': self.resumen_usuario(),
                'resueltas_7d': self.search_count([('estado', '=', 'resuelta'), ('resuelta_en', '>=', hace7)]),
                'hoy': _d(fields.Date.context_today(self))}

    @api.model
    def marcar_todas_leidas(self):
        self.search([('estado', '=', 'activa'), ('leida', '=', False)]).action_marcar_leida()
        return self.resumen_usuario()

    @api.model
    def resumen_usuario(self):
        activas = self.search([('estado', '=', 'activa')])
        nuevas = activas.filtered(lambda a: not a.leida)
        return {'activas': len(activas), 'nuevas': len(nuevas), 'urgentes_nuevas': len(nuevas.filtered(lambda a: a.severidad == 'urgente')),
                'primera': nuevas[:1].name or ''}

    # ------------------------------------------------------------------ generación
    @api.model
    def _cron_generar(self):
        self.sudo().generar()

    @api.model
    def generar_si_hace_falta(self, minutos=10):
        ICP = self.env['ir.config_parameter'].sudo()
        ultima = fields.Datetime.to_datetime(ICP.get_param('mys_erp.alertas.ultima') or False)
        if not ultima or fields.Datetime.now() - ultima > timedelta(minutes=minutos):
            self.sudo().generar()

    @api.model
    def generar(self):
        hoy = fields.Date.context_today(self)
        candidatas, plazos = [], self._plazos(hoy)
        for metodo in (self._de_operaciones, self._de_logistica, self._de_finanzas, self._de_comercial, self._de_ceo,
                       self._del_orquestador):
            candidatas += metodo(hoy, plazos)
        A = self.sudo()
        vistas = set()
        for c in candidatas:
            if c['clave'] in vistas:
                continue
            vistas.add(c['clave'])
            existente = A.search([('clave', '=', c['clave'])], limit=1)
            if existente:
                cambio = existente.estado == 'resuelta' or existente.severidad != c['severidad']
                existente.write(dict(c, estado='activa', resuelta_en=False,
                                     **({'leido_ids': [(5, 0, 0)], 'detectada_en': fields.Datetime.now()} if cambio else {})))
            else:
                A.create(c)
        A.search([('estado', '=', 'activa'), ('clave', 'not in', list(vistas))]).write(
            {'estado': 'resuelta', 'resuelta_en': fields.Datetime.now()})
        self.env['ir.config_parameter'].sudo().set_param('mys_erp.alertas.ultima', fields.Datetime.to_string(fields.Datetime.now()))
        activas = A.search([('estado', '=', 'activa')])
        return {'activas': len(activas), 'urgentes': len(activas.filtered(lambda a: a.severidad == 'urgente'))}

    # --- datos compartidos -----------------------------------------------------------------------------------
    def _plazos(self, hoy):
        """Por producto con ventas: stock libre, agotamiento y, por proveedor, plazo realista y fecha límite de pedido.
        Misma regla que la herramienta plazo_reposicion; las consolas del caso usan su cobertura oficial."""
        vendidas = {}
        for l in self.env['sale.order.line'].sudo().search([
                ('order_id.state', '=', 'sale'), ('product_id.is_storable', '=', True),
                ('order_id.date_order', '>=', fields.Datetime.to_datetime(hoy - timedelta(days=90)))]):
            if not (l.order_id.partner_id.ref or '').startswith('CARGA-'):
                vendidas[l.product_id] = vendidas.get(l.product_id, 0.0) + l.product_uom_qty
        reales = {}
        for po in self.env['purchase.order'].sudo().search([('state', 'in', ('purchase', 'done')), ('effective_date', '!=', False)]):
            if po.mys_lead_time_real > 0:
                reales.setdefault(po.partner_id.id, []).append(po.mys_lead_time_real)
        try:
            oficial = {m['codigo']: m for m in self.env['mys.ops.api'].sudo()._abast_calcular()['logistica']['modelos']}
        except Exception:
            oficial = {}
        filas = []
        for prod, unidades in vendidas.items():
            diaria = unidades / 91.0
            libre = prod.free_qty
            caso = oficial.get(prod.default_code)
            if caso:
                cobertura = caso['cobertura_dias']
                agota = fields.Date.to_date(caso['se_agota']) if caso['se_agota'] else None
            else:
                cobertura = libre / diaria if diaria else None
                agota = hoy + timedelta(days=math.floor(cobertura)) if cobertura is not None and cobertura <= 180 else None
            proveedores = []
            for s in prod.seller_ids:
                historial = reales.get(s.partner_id.id)
                real = sum(historial) / len(historial) if historial else 0.0
                lt = max(s.delay, math.ceil(real)) if real else s.delay
                pais = s.partner_id.country_id
                proveedores.append({'nombre': s.partner_id.name, 'lt': lt, 'llega': hoy + timedelta(days=lt),
                                    'origen': ('nacional' if pais.code == 'PE' else 'extranjero') if pais else 'sin país',
                                    'limite': agota - timedelta(days=lt) if agota else None})
            filas.append({'producto': prod, 'libre': libre, 'cobertura': cobertura, 'agota': agota,
                          'proveedores': sorted(proveedores, key=lambda p: p['lt'])})
        return filas

    def _alerta(self, clave, agente, rol, severidad, titulo, mensaje, accion, pregunta, registro=None, referencia='', limite=None,
                destino=False):
        return {'clave': clave, 'agente': agente, 'rol': rol, 'severidad': severidad, 'name': sin_marcas(titulo),
                'mensaje': sin_marcas(mensaje or ''),
                'accion': accion, 'pregunta': pregunta, 'fecha_limite': limite,
                'referencia': referencia or (registro.display_name if registro else ''),
                'res_model': registro._name if registro else False, 'res_id': registro.id if registro else 0, 'destino': destino}

    # --- Operaciones → Compras ---------------------------------------------------------------------------------
    def _de_operaciones(self, hoy, plazos):
        salida = []
        for f in plazos:
            p, provs = f['producto'], f['proveedores']
            if not f['agota'] or not provs or p.incoming_qty > 0:
                continue
            rapido = provs[0]
            margen = (rapido['limite'] - hoy).days
            if margen > MARGEN_AVISO:
                continue
            otros = '; '.join('%s (%s): llegaría el %s, %s' % (
                o['nombre'], o['origen'], _d(o['llega']),
                'a tiempo' if o['llega'] <= f['agota'] else 'tarde, %s días sin stock' % (o['llega'] - f['agota']).days)
                for o in provs[1:])
            if f['libre'] <= 0:
                sev = 'urgente'
                titulo = _('%(sku)s está sin stock libre', sku=nombre_producto(p))
                texto = _('No quedan unidades libres de %(n)s. Lo más rápido es %(prov)s (%(o)s): llegaría el %(l)s si se pide hoy.',
                          n=nombre_producto(p), prov=rapido['nombre'], o=rapido['origen'], l=_d(rapido['llega']))
            elif margen >= 0:
                sev = 'urgente' if margen <= 1 else 'aviso'
                titulo = _('Pedir %(sku)s a más tardar el %(f)s', sku=nombre_producto(p), f=_d(rapido['limite']))
                texto = _('%(n)s se agota el %(a)s. Para que llegue a tiempo hay que pedirlo a %(prov)s (%(o)s, %(lt)s días '
                          'realistas) a más tardar el %(f)s: quedan %(m)s días de margen.',
                          n=nombre_producto(p), a=_d(f['agota']), prov=rapido['nombre'], o=rapido['origen'], lt=rapido['lt'],
                          f=_d(rapido['limite']), m=margen)
            else:
                sev = 'urgente'
                titulo = _('%(sku)s: ya no llega a tiempo', sku=nombre_producto(p))
                texto = _('%(n)s se agota el %(a)s. Aun pidiéndolo hoy a %(prov)s (el más rápido, %(lt)s días), llegaría el '
                          '%(l)s: %(d)s días sin stock.', n=nombre_producto(p), a=_d(f['agota']), prov=rapido['nombre'],
                          lt=rapido['lt'], l=_d(rapido['llega']), d=(rapido['llega'] - f['agota']).days)
            if otros:
                texto += ' ' + _('Otras vías: %s.', otros)
            salida.append(self._alerta('pedido:%s' % p.id, 'operaciones', 'COMPRAS', sev, titulo, texto,
                                       _('Crear la orden de compra en «Compras y comprobantes».'),
                                       _('¿Cuánto demora reponer %s y hasta cuándo debo pedirlo?', nombre_producto(p)),
                                       registro=p.product_tmpl_id, referencia=p.default_code, destino='mys_erp.action_compras_mys',
                                       limite=rapido['limite'] if f['libre'] > 0 and margen >= 0 else hoy))
        for po in self.env['purchase.order'].sudo().search([('state', 'in', ('purchase', 'done')),
                                                              ('mys_estado_recepcion', '!=', 'completa')]):
            if po.mys_dias_atraso > 0:
                salida.append(self._alerta(
                    'atraso:%s' % po.id, 'operaciones', 'COMPRAS', 'aviso',
                    _('Orden de compra %(oc)s · %(p)s: %(d)s días de atraso', oc=po.name, p=po.partner_id.name or '', d=po.mys_dias_atraso),
                    _('%(p)s prometió entregar la %(oc)s el %(f)s y la recepción sigue %(e)s.', p=po.partner_id.name, oc=po.name,
                      f=_d(po.date_planned.date()) if po.date_planned else '—',
                      e=dict(po._fields['mys_estado_recepcion'].selection)[po.mys_estado_recepcion].lower()),
                    _('Llamar al proveedor o evaluar otro proveedor.'), _('¿Qué falta recibir de la %s y desde cuándo está atrasada?', po.name),
                    registro=po))
        for e in self.env['mys.excepcion.operativa'].sudo().search([('tipo', '=', 'DIFERENCIA_FACTURA_PROVEEDOR'),
                                                                     ('estado', 'in', ('abierta', 'escalada'))]):
            salida.append(self._alerta(
                'exc-compras:%s' % e.id, 'operaciones', 'COMPRAS', 'aviso', _('%s: el comprobante no coincide', e.referencia),
                e.resumen, _('Reclamar al proveedor; la diferencia la decide el gerente en «Excepciones».'),
                _('Revisa el comprobante de %s contra su orden y la recepción. ¿Qué diferencias tiene?', e.referencia), registro=e))
        return salida

    # --- Logística → Almacén ------------------------------------------------------------------------------------
    def _de_logistica(self, hoy, plazos):
        salida = []
        for q in self.env['stock.quant'].sudo().search([('inventory_quantity_set', '=', True), ('location_id.usage', '=', 'internal')]):
            if q.inventory_quantity == q.quantity:
                continue
            salida.append(self._alerta(
                'conteo:%s' % q.id, 'logistica', 'ALMACEN', 'aviso',
                _('Conteo por validar: %(sku)s en %(u)s', sku=nombre_producto(q.product_id), u=q.location_id.mys_codigo or q.location_id.name),
                _('El sistema dice %(e)g y se contaron %(c)g (diferencia %(d)+g). El stock no cambia hasta que se aplique el ajuste '
                  'con su causa.', e=q.quantity, c=q.inventory_quantity, d=q.inventory_quantity - q.quantity),
                _('Revisar la causa y aplicar el ajuste en Inventario.'),
                _('¿Qué conteos físicos no coinciden con el ERP y en qué ubicación?'),
                registro=q.product_id.product_tmpl_id, referencia=q.product_id.default_code, destino='mys_erp.action_inventory'))
        P = self.env['stock.picking'].sudo()
        abiertos = [('state', 'not in', ('done', 'cancel', 'draft'))]
        for p in P.search(abiertos + [('picking_type_code', '=', 'incoming'), ('scheduled_date', '<', fields.Datetime.to_datetime(hoy))]):
            salida.append(self._alerta(
                'recepcion:%s' % p.id, 'logistica', 'ALMACEN', 'aviso',
                _('Recepción %(r)s atrasada %(d)s días', r=p.name, d=(hoy - p.scheduled_date.date()).days),
                _('Se esperaba el %(f)s la mercadería de %(oc)s (%(prov)s). Tenla en cuenta al planificar despachos.',
                  f=_d(p.scheduled_date.date()), oc=p.origin or p.name, prov=p.partner_id.name or '—'),
                _('Confirmar con Compras la nueva fecha.'), _('¿Qué recepciones están pendientes o atrasadas y qué falta recibir?'),
                registro=p))
        for p in P.search(abiertos + [('picking_type_code', '=', 'outgoing'), ('state', 'in', ('confirmed', 'waiting'))]):
            salida.append(self._alerta(
                'despacho:%s' % p.id, 'logistica', 'ALMACEN', 'aviso', _('Entrega %(e)s · %(c)s espera stock', e=p.name, c=p.partner_id.name or p.origin or ''),
                _('El despacho de %s no se puede preparar: falta mercadería por reservar.', p.sale_id.name or p.origin),
                _('Avisar a Ventas la nueva fecha o pedir reposición a Compras.'), _('¿Qué despachos están esperando stock y qué falta?'),
                registro=p))
        sin_ruta = self.env['mys.hoja.ruta'].sudo()._pendientes()
        if sin_ruta:
            salida.append(self._alerta(
                'sin-ruta', 'logistica', 'ALMACEN', 'info', _('%s entrega(s) a domicilio sin hoja de ruta', len(sin_ruta)),
                _('Están listas para salir pero no tienen ruta: %s.', ', '.join(sin_ruta.mapped('name')[:5])),
                _('Planificar en «Rutas de reparto» con «Planificar hoy».'), _('¿Qué entregas a domicilio están listas y sin ruta?'),
                destino='mys_erp.action_hojas_ruta'))
        equipos = self.env['maintenance.equipment'].sudo().search([('mys_codigo', '!=', False)])
        for eq in equipos.filtered(lambda e: e.mys_estado in ('vencido', 'en_reparacion')):
            for rol, agente in (('ALMACEN', 'logistica'), ('COMPRAS', 'operaciones')):
                salida.append(self._alerta(
                    'equipo:%s:%s' % (eq.id, rol), agente, rol, 'urgente' if eq.mys_criticidad == 'alta' else 'aviso',
                    _('%s no está disponible', eq.name), eq.mys_motivo or '',
                    _('Programar el mantenimiento en «Equipos y mantenimiento»; la alternativa la decide el gerente.'),
                    _('¿%s puede usarse hoy? Si no, explica por qué y qué alternativa hay.', eq.name), registro=eq))
        for f in plazos:
            if f['cobertura'] is not None and f['cobertura'] <= DIAS_CRITICO and f['agota']:
                p = f['producto']
                agotado = f['libre'] <= 0
                salida.append(self._alerta(
                    'agota:%s' % p.id, 'logistica', 'ALMACEN', 'urgente' if f['cobertura'] <= 3 else 'aviso',
                    _('%s está sin stock libre', nombre_producto(p)) if agotado else
                    _('%(sku)s se agota el %(f)s', sku=nombre_producto(p), f=_d(f['agota'])),
                    _('No quedan unidades libres de %s: no prometas entregas hasta que llegue reposición.', nombre_producto(p)) if agotado else
                    _('Quedan %(l)g libres de %(n)s, con %(c).1f días de cobertura. Reserva con cuidado y avisa a Ventas antes de '
                      'prometer fechas.', l=f['libre'], n=nombre_producto(p), c=f['cobertura']),
                    _('Verificar el conteo físico de este modelo.'), _('¿Cuánto stock real queda de %s y cuándo se agota?', nombre_producto(p)),
                    registro=p.product_tmpl_id, referencia=p.default_code, limite=max(f['agota'], hoy), destino='mys_erp.action_inventory'))
        return salida

    # --- Finanzas → Finanzas ------------------------------------------------------------------------------------
    def _de_finanzas(self, hoy, plazos):
        salida = []
        M = self.env['account.move'].sudo()
        for m in M.search([('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('amount_residual', '>', 0),
                           ('invoice_date_due', '<=', hoy + timedelta(days=MARGEN_AVISO))], limit=20):
            vencida = m.invoice_date_due < hoy
            salida.append(self._alerta(
                'pagar:%s' % m.id, 'finanzas', 'FINANZAS', 'aviso' if vencida else 'info',
                _('%(f)s de %(p)s %(e)s', f=m.name, p=m.partner_id.name, e=_('vencida') if vencida else _('vence pronto')),
                _('Saldo por pagar S/ %(s)s, vencimiento %(v)s.', s='{:,.2f}'.format(m.amount_residual), v=_d(m.invoice_date_due)),
                _('Programar el pago o acordar una nueva fecha con el proveedor.'),
                _('¿Qué pagos a proveedores vencen esta semana y por cuánto?'), registro=m, limite=m.invoice_date_due))
        for m in M.search([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('amount_residual', '>', 0),
                           ('invoice_date_due', '<', hoy)], limit=20):
            salida.append(self._alerta(
                'cobrar:%s' % m.id, 'finanzas', 'FINANZAS', 'aviso', _('Cobro vencido: %s', m.name),
                _('%(c)s debe S/ %(s)s desde el %(v)s.', c=m.partner_id.name, s='{:,.2f}'.format(m.amount_residual), v=_d(m.invoice_date_due)),
                _('Contactar al cliente y registrar el cobro.'), _('¿Qué cobros están vencidos y por cuánto?'), registro=m))
        ahora = fields.Datetime.now()
        for o in self.env['sale.order'].sudo().search([('state', '=', 'sale'), ('invoice_status', '=', 'to invoice'),
                                                        ('name', 'not like', 'SIM-ABAST-%')]):
            salidas = o.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel')
            if not salidas or any(p.state != 'done' for p in salidas) or (o.partner_id.ref or '').startswith('CARGA-'):
                continue
            entregada = max(salidas.mapped('date_done'))
            horas = (ahora - entregada).total_seconds() / 3600
            if horas > 24:
                salida.append(self._alerta(
                    'facturar:%s' % o.id, 'finanzas', 'FINANZAS', 'urgente' if horas > 72 else 'aviso',
                    _('%s: entregada y sin factura', o.name),
                    _('La entrega se aceptó el %(f)s (hace %(h)s h) y la factura no se emitió: el plazo de cobro de S/ %(t)s aún no empieza.',
                      f=_d(entregada.date()), h=int(horas), t='{:,.2f}'.format(o.amount_total)),
                    _('Emitir la factura o boleta desde la venta.'),
                    _('¿Qué ventas están entregadas y sin factura, y cuánto se retrasa el cobro?'), registro=o,
                    limite=entregada.date() + timedelta(days=1)))
        for e in self.env['mys.excepcion.operativa'].sudo().search([('tipo', '=', 'BANCO_SIN_IDENTIFICAR'),
                                                                     ('estado', 'in', ('abierta', 'escalada'))]):
            salida.append(self._alerta(
                'exc-banco:%s' % e.id, 'finanzas', 'FINANZAS', 'aviso', _('Movimiento del banco sin identificar por S/ %s', monto(e.impacto)), e.resumen,
                _('Identificar al cliente o proveedor y conciliar en «Conciliación bancaria».'),
                _('¿Qué movimientos del banco están sin identificar?'), registro=e, destino='mys_erp.action_extractos'))
        # Presupuesto frente a lo real: mes en curso y último mes cerrado (desviación desfavorable mayor a la tolerancia)
        Pre = self.env['mys.presupuesto'].sudo()
        cerrado = (hoy.replace(day=1) - timedelta(days=1)).strftime('%Y-%m')
        for mes in (hoy.strftime('%Y-%m'), cerrado):
            c = Pre.comparar(mes)
            filas = [f for g in ('estado_de_resultados_presupuestado', 'presupuesto_de_compras', 'presupuesto_de_caja')
                     for f in c.get(g, []) if f.get('alerta')]
            for f in filas:
                salida.append(self._alerta(
                    'presupuesto:%s:%s' % (c['mes_codigo'], f['concepto']), 'finanzas', 'FINANZAS',
                    'aviso' if abs(f['desviacion_pct']) <= 25 else 'urgente',
                    _('%(c)s de %(m)s fuera del presupuesto', c=f['concepto'], m=c['mes']),
                    _('Real S/ %(r)s frente a S/ %(p)s (%(e)s, %(d)s %%). Afecta %(s)s, cuenta %(k)s.',
                      r='{:,.2f}'.format(f['real']), p='{:,.2f}'.format(f['referencia']), e=f['comparado_con'],
                      d='{:+.1f}'.format(f['desviacion_pct']), s=f['estado_financiero'].lower(), k=f['cuenta_pcge']),
                    _('Revisar la causa con %s y decidir si se corrige la operación o se ajusta la meta.', f['proceso']),
                    _('¿Por qué %(c)s de %(m)s se desvía del presupuesto?', c=f['concepto'].lower(), m=c['mes']),
                    referencia=_('Presupuesto %s', c['mes']), destino='mys_erp.action_presupuesto'))
        return salida

    # --- Comercial → Ventas -------------------------------------------------------------------------------------
    def _de_comercial(self, hoy, plazos):
        salida = []
        for o in self.env['sale.order'].sudo().search([('state', 'in', ('draft', 'sent')), ('validity_date', '>=', hoy),
                                                        ('validity_date', '<=', hoy + timedelta(days=MARGEN_AVISO))], limit=20):
            salida.append(self._alerta(
                'cotizacion:%s' % o.id, 'comercial', 'VENTAS', 'aviso',
                _('%(c)s vence el %(f)s', c=_cot(o), f=_d(o.validity_date)),
                _('La cotización a %(cl)s por S/ %(t)s vence %(d)s.', cl=o.partner_id.name, t='{:,.2f}'.format(o.amount_total),
                  d=_('hoy') if o.validity_date == hoy else _('mañana') if (o.validity_date - hoy).days == 1
                  else _('en %s días', (o.validity_date - hoy).days)),
                _('Hacer seguimiento al cliente antes del vencimiento.'),
                _('¿En qué estado está la %s y cuál es el siguiente paso comercial?', _cot_frase(o)), registro=o, limite=o.validity_date))
        for o in self.env['sale.order'].sudo().search([('state', 'in', ('draft', 'sent'))], limit=40):
            faltan = [nombre_producto(l.product_id) for l in o.order_line
                      if l.product_id.is_storable and l.product_uom_qty > l.product_id.free_qty]
            if faltan:
                salida.append(self._alerta(
                    'sin-stock:%s' % o.id, 'comercial', 'VENTAS', 'aviso', _('%(c)s: falta stock libre de %(p)s', c=_cot(o), p=faltan[0] + (_(' y %s más', len(faltan) - 1) if len(faltan) > 1 else '')),
                    _('No hay stock libre suficiente de %s. Confirma la fecha de entrega con Almacén antes de cerrar.', ', '.join(faltan[:5])),
                    _('Consultar disponibilidad y plazo antes de prometer fecha.'),
                    _('¿Hay stock para la %s y cuándo podría entregarse?', _cot_frase(o)), registro=o))
        return salida

    # --- CEO → Gerencia -----------------------------------------------------------------------------------------
    def _de_ceo(self, hoy, plazos):
        salida = []
        for e in self.env['mys.excepcion.operativa'].sudo().search([('estado', '=', 'escalada')]):
            salida.append(self._alerta(
                'decidir:%s' % e.id, 'ceo', 'GERENCIA', 'urgente' if e.prioridad == 'alta' else 'aviso',
                _('Por decidir: %(t)s', t=dict(e._fields['tipo'].selection).get(e.tipo, e.tipo).lower()), e.resumen,
                _('Aprobar o rechazar con motivo en «Excepciones».'), _('¿Qué excepciones esperan mi decisión y qué me recomiendas?'),
                registro=e))
        tarde = [f for f in plazos if f['agota'] and f['proveedores'] and f['producto'].incoming_qty <= 0
                 and f['proveedores'][0]['limite'] < hoy]
        if tarde:
            nombres = ', '.join(nombre_producto(f['producto']) for f in tarde[:6])
            salida.append(self._alerta(
                'tarde', 'ceo', 'GERENCIA', 'urgente', _('%s producto(s) ya no llegan a tiempo', len(tarde)),
                _('Aunque se pidan hoy por la vía más rápida, llegarían después de agotarse: %s. Hay que decidir si se compra '
                  'con urgencia o se acepta la venta perdida.', nombres),
                _('Revisar con Compras la vía más rápida o aceptar el riesgo.'), _('¿Qué productos ya no llegan a tiempo y qué me recomiendas?'),
                destino='mys_erp.action_reposicion'))
        return salida

    # --- Orquestador → quien debe actuar ------------------------------------------------------------------------
    def _del_orquestador(self, hoy, plazos):
        from .orquestador import RESPONSABLE, RUTA
        salida = []
        for caso in self.env['mys.caso'].sudo().search([('estado', '=', 'espera')]):
            rol = GRUPO_ROL.get(RESPONSABLE.get(caso.etapa), 'GERENCIA')
            salida.append(self._alerta(
                'caso:%s:%s' % (caso.id, caso.etapa), 'orquestador', rol, 'urgente',
                _('%(n)s espera tu acción (%(c)s)', n=(caso.nombre or '').split(' · ')[0] if caso.tipo == 'abastecimiento' else _('Caso de la venta %s', caso.sale_id.name or ''), c=caso.codigo),
                _('El caso está en la etapa «%(e)s». %(p)s', e=dict(RUTA).get(caso.etapa, caso.etapa), p=caso.pendiente or ''),
                _('Abrir el caso y completar tu paso.'), _('¿Qué bloquea %s, quién debe actuar y qué evidencia falta?', caso.codigo),
                registro=caso))
        return salida
