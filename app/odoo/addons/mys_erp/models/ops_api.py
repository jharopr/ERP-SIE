"""Lectura para el Agente de Operaciones (abastecimiento, almacén y finanzas).

La llama la compuerta con el usuario técnico de solo lectura `sie-lectura`. Cada método calcula con sudo y
devuelve únicamente cifras y códigos de documentos: nunca DNI, RUC de personas, teléfonos ni direcciones
(en rutas solo aparece el distrito). El agente no tiene ningún método que escriba.
"""
from textwrap import shorten
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .excepciones import TIPOS
from .gemelo import metros, plano, rack_de


def _xmlrpc(valor):
    """XML-RPC no transporta None: se envía False (la compuerta lo interpreta como «sin dato»)."""
    if valor is None:
        return False
    if isinstance(valor, dict):
        return {k: _xmlrpc(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_xmlrpc(v) for v in valor]
    return valor


def _salida(metodo):
    def envoltura(self, *args, **kwargs):
        return _xmlrpc(metodo(self, *args, **kwargs))
    envoltura.__name__, envoltura.__doc__ = metodo.__name__, metodo.__doc__
    return envoltura


class OpsApi(models.AbstractModel):
    _name = 'mys.ops.api'
    _description = 'Lectura agregada para el agente de operaciones'

    def _permitir(self):
        u = self.env.user
        if not (u.has_group('mys_erp.group_agente_lectura') or u.has_group('mys_erp.group_mys_manager')
                or u.has_group('base.group_system')):
            raise AccessError(_('Lectura de operaciones no permitida.'))

    @api.model
    @_salida
    def agente_reposicion(self, producto='', solo_pedir=False, limite=10):
        self._permitir()
        Linea = self.env['mys.reposicion.linea'].sudo()
        # Solo lee el último cálculo (cron diario o botón «Recalcular» de Compras): la lectura nunca escribe.
        if not Linea.search_count([]):
            return {'error': _('Todavía no hay un cálculo de reposición. Compras debe pulsar «Recalcular».'), 'productos': []}
        dominio = [('pedir', '>', 0)] if solo_pedir else []
        texto = (producto or '').strip()
        if texto:
            dominio += ['|', '|', ('sku', 'ilike', texto), ('product_id.name', 'ilike', texto),
                        ('product_id.categ_id.complete_name', 'ilike', texto)]
        lineas = Linea.search(dominio, order='riesgo_quiebre desc, pedir desc, inversion desc', limit=max(1, min(int(limite), 30)))
        modelo = self.env['mys.modelo.conversion'].sudo().search([], limit=1)
        todas = Linea.search([])
        return {
            'calculado_en': fields.Datetime.to_string(lineas[:1].calculado_en or fields.Datetime.now()),
            'resumen': {'productos_evaluados': len(todas), 'por_pedir': len(todas.filtered(lambda l: l.pedir > 0)),
                        'inversion_sugerida': round(sum(todas.mapped('inversion')), 2),
                        'con_riesgo_de_quiebre': len(todas.filtered('riesgo_quiebre'))},
            'modelo_probabilidad': {'muestras': modelo.muestras, 'reales': modelo.muestras_reales,
                                    'exactitud': modelo.exactitud, 'tasa_concrecion': modelo.tasa_real,
                                    'que_influye': (modelo.importancia or '').split('\n')[:5]},
            'productos': [{'sku': l.sku, 'nombre': l.product_id.name, 'clase_abc': l.clase,
                           'ventas_por_dia': round(l.demanda_diaria, 3), 'en_cotizaciones_abiertas': l.pipeline_unidades,
                           'se_espera_vender_de_cotizaciones': round(l.pipeline_esperado, 2),
                           'probabilidad_media_de_venta': round(l.probabilidad_media, 2),
                           'lead_time_dias': l.lead_time, 'nivel_servicio': l.nivel_servicio,
                           'stock_seguridad': round(l.stock_seguridad, 1), 'minimo_punto_pedido': round(l.punto_pedido, 1),
                           'maximo': round(l.maximo, 1), 'lote_economico': round(l.lote_economico, 1),
                           'disponible': l.disponible, 'en_camino': l.en_camino, 'pedir_ahora': l.pedir,
                           'inversion': round(l.inversion, 2), 'costo_mantener_anual': round(l.costo_mantener, 2),
                           'proveedor': l.proveedor_id.name or None, 'riesgo_quiebre': l.riesgo_quiebre, 'motivo': l.motivo}
                          for l in lineas]}

    @api.model
    @_salida
    def agente_compras(self, estado='abiertas', limite=15):
        self._permitir()
        dominio = [('state', 'in', ('purchase', 'done'))]
        if estado == 'abiertas':
            dominio.append(('mys_estado_recepcion', '!=', 'completa'))
        elif estado == 'borrador':
            dominio = [('state', 'in', ('draft', 'sent'))]
        ordenes = self.env['purchase.order'].sudo().search(dominio, order='date_planned', limit=max(1, min(int(limite), 40)))
        if estado == 'atrasadas':
            ordenes = ordenes.filtered(lambda p: p.mys_dias_atraso > 0)
        return {'ordenes': [{
            'oc': po.name, 'proveedor': po.partner_id.name, 'estado': dict(po._fields['state'].selection)[po.state],
            'recepcion': dict(po._fields['mys_estado_recepcion'].selection).get(po.mys_estado_recepcion),
            'fecha_confirmada': fields.Date.to_string((po.date_approve or po.date_order).date()),
            'fecha_prometida': fields.Date.to_string(po.date_planned.date()) if po.date_planned else None,
            'dias_atraso': po.mys_dias_atraso, 'lead_time_real_dias': round(po.mys_lead_time_real, 1) or None,
            'monto_sin_igv': po.amount_untaxed, 'monto_total': po.amount_total,
            'lineas': [{'sku': l.product_id.default_code, 'pedido': l.product_qty, 'recibido': l.qty_received,
                        'facturado': l.qty_invoiced, 'precio': l.price_unit} for l in po.order_line if not l.display_type],
            'comprobantes': [{'comprobante': '%s-%s' % (c.serie, c.numero), 'estado': dict(c._fields['estado'].selection)[c.estado],
                              'total': c.total, 'facturado_de_mas': c.diferencia} for c in po.mys_comprobante_ids],
            'recibido_por': ', '.join(set(po.picking_ids.filtered(lambda p: p.state == 'done').mapped('mys_responsable_id.name'))) or None,
        } for po in ordenes]}

    @api.model
    @_salida
    def agente_comprobantes(self, texto='', limite=10):
        self._permitir()
        dominio = []
        if (texto or '').strip():
            t = texto.strip()
            dominio = ['|', '|', '|', ('nombre', 'ilike', t), ('purchase_id.name', 'ilike', t), ('partner_id.name', 'ilike', t),
                       ('numero', 'ilike', t)]
        comps = self.env['mys.comprobante.proveedor'].sudo().search(dominio, limit=max(1, min(int(limite), 20)))
        return {'comprobantes': [{
            'comprobante': '%s-%s' % (c.serie, c.numero), 'oc': c.purchase_id.name, 'proveedor': c.partner_id.name,
            'origen': dict(c._fields['origen'].selection)[c.origen], 'estado': dict(c._fields['estado'].selection)[c.estado],
            'base': c.base, 'igv': c.igv, 'total': c.total, 'facturado_de_mas': c.diferencia,
            'conciliacion_3_vias': c._mys_lineas_conciliacion(), 'resultado': c.resultado,
            'excepcion': c.excepcion_id.codigo or None, 'factura_registrada': c.move_id.name or None,
            'tiene_imagen_o_pdf': bool(c.adjunto)} for c in comps]}

    @api.model
    @_salida
    def agente_ubicacion(self, producto=''):
        self._permitir()
        t = (producto or '').strip()
        if not t:
            return {'productos': []}
        prods = self.env['product.product'].sudo().search(['|', ('default_code', 'ilike', t), ('name', 'ilike', t)], limit=5)
        salida = []
        for p in prods:
            quants = self.env['stock.quant'].sudo().search([('product_id', '=', p.id), ('location_id.usage', '=', 'internal'),
                                                            ('quantity', '!=', 0)])
            salida.append({'sku': p.default_code, 'nombre': p.name, 'clase_abc': p.mys_clase_abc,
                           'ubicacion_asignada': p.mys_codigo_ubicacion, 'zona': p.mys_ubicacion_id.mys_zona, **self._lugar(p.mys_codigo_ubicacion),
                           'stock_por_ubicacion': [{'ubicacion': q.location_id.mys_codigo or q.location_id.complete_name,
                                                    'fisico': q.quantity, 'reservado': q.reserved_quantity} for q in quants],
                           'ultimo_ingreso': fields.Date.to_string(p.mys_ultimo_ingreso) if p.mys_ultimo_ingreso else None,
                           'antiguedad_dias': p.mys_antiguedad_dias, 'dias_estimados_para_venderse': p.mys_dias_salida or None,
                           'peso_kg': p.weight, 'volumen_m3': p.volume})
        return {'productos': salida}

    @staticmethod
    def _lugar(codigo):
        rack = rack_de(codigo)
        bloque = plano()['bloques'][rack]
        return {'piso': bloque['piso'], 'sala': bloque['sala'], 'metros_desde_despacho': round(metros('DESPACHO', rack), 1)}

    @api.model
    @_salida
    def agente_indice(self):
        """Nombres y códigos para reconocer lo que la persona dice. Sin documentos, teléfonos ni direcciones."""
        self._permitir()
        hoy = fields.Date.context_today(self)
        salida = []

        def agregar(tipo, clave, nombre, detalle='', pistas='', **marcas):
            if clave and nombre:
                salida.append({'tipo': tipo, 'clave': clave, 'nombre': nombre, 'detalle': detalle or '', 'pistas': pistas or '', **marcas})
        for p in self.env['product.product'].sudo().search_read([('default_code', '!=', False), ('sale_ok', '=', True)],
                                                                ['default_code', 'name', 'categ_id'], load=None):
            agregar('producto', p['default_code'], p['name'])
        for p in self.env['res.partner'].sudo().search_read(
                [('customer_rank', '>', 0), ('ref', '!=', False), ('ref', 'not like', 'CARGA-%')], ['ref', 'name']):
            agregar('cliente', p['ref'], p['name'])
        for p in self.env['product.supplierinfo'].sudo().search([]).partner_id:
            agregar('proveedor', str(p.id), p.name)
        for e in self.env['maintenance.equipment'].sudo().search([('mys_codigo', '!=', False)]):
            agregar('equipo', e.mys_codigo, e.name)
        ventas = self.env['sale.order'].sudo().search([('state', '=', 'sale'), ('date_order', '>=', hoy - timedelta(days=180)),
                                                       ('partner_id.ref', 'not like', 'CARGA-%')], order='date_order desc', limit=400)
        for so in ventas:
            lineas = so.order_line.filtered(lambda l: not l.display_type)
            agregar('venta', so.name, so.partner_id.name, '%s · S/ %.2f' % (
                ', '.join('%g × %s' % (l.product_uom_qty, shorten(l.product_id.name, 42, placeholder='…')) for l in lineas[:3]), so.amount_total),
                ' '.join(l.product_id.name for l in lineas[:3]),
                por_entregar=any(p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel') for p in so.picking_ids),
                por_cobrar=so.invoice_status == 'to invoice' or any(f.state == 'posted' and f.amount_residual > 0.005 for f in so.invoice_ids))
        for po in self.env['purchase.order'].sudo().search([], order='id desc', limit=200):
            agregar('compra', po.name, po.partner_id.name, 'S/ %.2f' % po.amount_total,
                    ' '.join(po.order_line.mapped('product_id.default_code')[:4]))
        for c in self.env['mys.caso'].sudo().search([]):
            agregar('caso', c.codigo, c.nombre, '%s · %s' % (c.sale_id.name, c.sale_id.partner_id.name), '%s %s' % (c.sale_id.name, c.sale_id.partner_id.name))
        return {'entidades': salida}

    @api.model
    @_salida
    def agente_entrega(self, venta=''):
        """Todo lo que hace falta para despachar una venta: stock reservado, recojo en el almacén, reparto y factura."""
        self._permitir()
        so = self.env['sale.order'].sudo().search([('name', '=', (venta or '').strip().upper()), ('state', '=', 'sale')], limit=1)
        if not so:
            return {'error': _('No hay una venta confirmada con ese número.')}
        salidas = so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel')
        pendientes = salidas.filtered(lambda p: p.state != 'done')
        datos = {'venta': so.name, 'cliente': so.partner_id.name, 'total': so.amount_total,
                 'modalidad': so.mys_modalidad_entrega or 'recojo', 'distrito': so.mys_zona_id.name or None,
                 'entregada': bool(salidas) and not pendientes, 'entregas': [], 'recorrido': None}
        for p in pendientes:
            parada = self.env['mys.hoja.ruta.parada'].sudo().search([('picking_id', '=', p.id), ('estado', '=', 'pendiente')], limit=1)
            datos['entregas'].append({
                'id': p.id, 'entrega': p.name, 'reservada': p.state == 'assigned', 'en_ruta': parada.hoja_id.name or None, 'ruta_id': parada.hoja_id.id or None,
                'ruta_fecha': fields.Date.to_string(parada.hoja_id.fecha) if parada else None,
                'ruta_atrasada': bool(parada) and parada.hoja_id.fecha < fields.Date.context_today(self),
                'peso_kg': round(sum(m.product_id.weight * m.product_uom_qty for m in p.move_ids), 1),
                'volumen_m3': round(sum(m.product_id.volume * m.product_uom_qty for m in p.move_ids), 3),
                'lineas': [{'sku': m.product_id.default_code, 'nombre': m.product_id.name, 'pedido': m.product_uom_qty, 'reservado': m.quantity,
                            'disponible_libre': m.product_id.free_qty} for m in p.move_ids]})
        if pendientes:
            datos['recorrido'] = self.env['mys.gemelo'].sudo().recorrido(pendientes.ids)
            v = self.env['mys.vehiculo'].sudo().search([], limit=1)
            datos['vehiculo'] = {'nombre': v.name, 'capacidad_kg': v.capacidad_kg, 'capacidad_m3': v.capacidad_m3}
        return datos

    @api.model
    @_salida
    def agente_cobro(self, venta=''):
        """Factura y saldo de una venta (Finanzas y Gerencia)."""
        self._permitir()
        so = self.env['sale.order'].sudo().search([('name', '=', (venta or '').strip().upper()), ('state', '=', 'sale')], limit=1)
        if not so:
            return {'error': _('No hay una venta confirmada con ese número.')}
        hoy = fields.Date.context_today(self)
        return {'venta': so.name, 'id': so.id, 'cliente': so.partner_id.name, 'total': so.amount_total, 'facturas': [{
            'id': f.id, 'numero': f.mys_serie_numero or f.name, 'total': f.amount_total, 'saldo': f.amount_residual,
            'vence': fields.Date.to_string(f.invoice_date_due), 'dias_vencida': max(0, (hoy - f.invoice_date_due).days) if f.invoice_date_due and f.amount_residual else 0,
            'pagada': f.payment_state in ('paid', 'in_payment')}
            for f in so.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')]}

    @api.model
    @_salida
    def agente_rutas(self, fecha=False):
        self._permitir()
        dia = fields.Date.to_date(fecha) if fecha else fields.Date.context_today(self)
        hojas = self.env['mys.hoja.ruta'].sudo().search([('fecha', '=', dia)])
        pendientes = self.env['mys.hoja.ruta'].sudo()._pendientes()
        atrasadas = self.env['mys.hoja.ruta.parada'].sudo().search([('estado', '=', 'pendiente'), ('hoja_id.fecha', '<', dia)]).hoja_id
        return {'fecha': fields.Date.to_string(dia), 'entregas_listas_sin_ruta': len(pendientes), 'hojas_atrasadas': atrasadas.mapped('name'),
                'hojas': [{'hoja': h.name, 'viaje': h.viaje, 'vehiculo': h.vehiculo_id.name, 'estado': h.estado,
                           'km': round(h.km_total, 1), 'minutos': h.minutos_total, 'carga_kg': round(h.carga_kg, 1),
                           'uso_capacidad_pct': h.uso_capacidad, 'costo_estimado': h.costo_estimado,
                           'recorrido': (h.recorrido or '').split('\n'), 'nota': h.nota,
                           'paradas': [{'orden': p.secuencia, 'entrega': p.picking_id.name, 'distrito': p.zona_id.name,
                                        'camino': p.camino, 'km_tramo': round(p.km_tramo, 1),
                                        'llegada_estimada': fields.Datetime.to_string(p.llegada_estimada),
                                        'estado': p.estado} for p in h.parada_ids]} for h in hojas]}

    @api.model
    @_salida
    def agente_caja(self, semanas=6):
        self._permitir()
        return self.env['mys.indicadores'].sudo().flujo_caja(max(1, min(int(semanas), 12)))

    @api.model
    @_salida
    def agente_kpis(self):
        self._permitir()
        return self.env['mys.indicadores'].sudo().kpis()

    @api.model
    @_salida
    def agente_excepciones(self, estado='abiertas', limite=15):
        self._permitir()
        dominio = [('estado', 'in', ('abierta', 'escalada'))] if estado == 'abiertas' else []
        excs = self.env['mys.excepcion.operativa'].sudo().search(dominio, limit=max(1, min(int(limite), 40)))
        return {'excepciones': [{'codigo': e.codigo, 'tipo': dict(TIPOS)[e.tipo], 'tipo_codigo': e.tipo, 'prioridad': e.prioridad,
                                 'documento': e.referencia, 'que_paso': e.resumen, 'monto_en_juego': e.impacto,
                                 'estado': dict(e._fields['estado'].selection)[e.estado], 'decision': e.decision,
                                 'opciones': (e.opciones or '').split(','),
                                 'creada': fields.Datetime.to_string(e.create_date)} for e in excs]}

    @api.model
    @_salida
    def agente_caso(self, codigo=''):
        """Recorrido del caso integrado: etapas, pasos (recibió, regla, resultado), excepciones y resumen CEO."""
        self._permitir()
        Caso = self.env['mys.caso'].sudo()
        caso = Caso.search([('codigo', '=', codigo)], limit=1) if codigo else Caso.search([], limit=1)
        if not caso:
            return {'error': _('No hay un caso con ese código.'), 'casos': Caso.search([]).mapped('codigo')}
        excs = self.env['mys.excepcion.operativa'].sudo().search([('resumen', 'ilike', caso.codigo)])
        return {'codigo': caso.codigo, 'caso': caso.nombre, 'venta': caso.sale_id.name, 'total': caso.total,
                'etapa_actual': dict(caso._fields['etapa'].selection)[caso.etapa], 'estado': caso.estado,
                'espera_a': caso.pendiente, 'transporte': caso.transporte,
                'pasos': [{'n': p.secuencia, 'actor': p.actor, 'agente': p.agente, 'recibio': p.entrada, 'regla': p.regla,
                           'resultado': p.resultado, 'siguiente': p.siguiente, 'estado': p.estado, 'evidencia': p.evidencia}
                          for p in caso.paso_ids],
                'excepciones': [{'codigo': e.codigo, 'tipo': e.tipo, 'estado': e.estado, 'decision': e.decision, 'motivo': e.motivo}
                                for e in excs],
                'resumen_ceo': caso.resumen_ceo, 'decision_humana': caso.decision_humana}

    @api.model
    @_salida
    def agente_mantenimiento(self, activo=''):
        """Estado de mantenimiento de los equipos (regla de disponibilidad) y órdenes abiertas."""
        self._permitir()
        dominio = [('mys_codigo', '!=', False)]
        if (activo or '').strip():
            dominio += ['|', ('mys_codigo', 'ilike', activo.strip()), ('name', 'ilike', activo.strip())]
        return {'equipos': [dict(e._mys_evaluar(), ubicacion=e.mys_ubicacion_funcional, funcion=e.mys_funcion)
                            for e in self.env['maintenance.equipment'].sudo().search(dominio, order='mys_criticidad, mys_codigo')]}

    @api.model
    @_salida
    def agente_factura(self, venta=''):
        """Regla del agente de finanzas para una venta: factura lista, bloqueada (sin entrega aceptada) o ya emitida."""
        self._permitir()
        so = self.env['sale.order'].sudo().search([('name', '=', (venta or '').strip().upper()), ('state', '=', 'sale')], limit=1)
        if not so:
            return {'error': _('No hay una venta confirmada con ese número.')}
        caso = self.env['mys.caso'].sudo().new({'sale_id': so.id, 'nombre': so.name})
        r = self.env['mys.orquestador'].sudo()._agente_factura(caso)
        return {'venta': so.name, 'regla': r['regla'], 'recibio': r['entrada'], 'resultado': r['resultado'],
                'estado': {'ok': 'EMITIDA', 'espera': 'LISTA PARA EMITIR', 'bloqueado': 'BLOQUEADA'}[r['estado']],
                'quien_actua': r.get('persona')}
