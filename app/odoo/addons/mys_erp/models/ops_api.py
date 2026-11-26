"""Lectura para el Agente de Operaciones (abastecimiento, almacén y finanzas).

La llama la compuerta con el usuario técnico de solo lectura `sie-lectura`. Cada método calcula con sudo y
devuelve únicamente cifras y códigos de documentos: nunca DNI, RUC de personas, teléfonos ni direcciones
(en rutas solo aparece el distrito). El agente no tiene ningún método que escriba.
"""
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .excepciones import TIPOS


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
                           'ubicacion_asignada': p.mys_codigo_ubicacion, 'zona': p.mys_ubicacion_id.mys_zona,
                           'stock_por_ubicacion': [{'ubicacion': q.location_id.mys_codigo or q.location_id.complete_name,
                                                    'fisico': q.quantity, 'reservado': q.reserved_quantity} for q in quants],
                           'ultimo_ingreso': fields.Date.to_string(p.mys_ultimo_ingreso) if p.mys_ultimo_ingreso else None,
                           'antiguedad_dias': p.mys_antiguedad_dias, 'dias_estimados_para_venderse': p.mys_dias_salida or None,
                           'peso_kg': p.weight, 'volumen_m3': p.volume})
        return {'productos': salida}

    @api.model
    @_salida
    def agente_rutas(self, fecha=False):
        self._permitir()
        dia = fields.Date.to_date(fecha) if fecha else fields.Date.context_today(self)
        hojas = self.env['mys.hoja.ruta'].sudo().search([('fecha', '=', dia)])
        pendientes = self.env['mys.hoja.ruta'].sudo()._pendientes()
        return {'fecha': fields.Date.to_string(dia), 'entregas_listas_sin_ruta': len(pendientes),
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
