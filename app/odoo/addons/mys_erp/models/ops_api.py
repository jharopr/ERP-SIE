"""Lectura para el Agente de Operaciones (abastecimiento, almacén y finanzas).

La llama la compuerta con el usuario técnico de solo lectura `sie-lectura`. Cada método calcula con sudo y
devuelve únicamente cifras y códigos de documentos: nunca DNI, RUC de personas, teléfonos ni direcciones
(en rutas solo aparece el distrito). El agente no tiene ningún método que escriba.
"""
import math
import re
import difflib
import unicodedata
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .excepciones import TIPOS
from .formato import sin_marcas


def _xmlrpc(valor):
    """XML-RPC no transporta None: se envía False (la compuerta lo interpreta como «sin dato»)."""
    if valor is None:
        return False
    if isinstance(valor, dict):
        return {k: _xmlrpc(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_xmlrpc(v) for v in valor]
    if isinstance(valor, str):
        return sin_marcas(valor)
    return valor


# Semántica del rubro: cómo llama el cliente o el vendedor a cada producto frente a cómo figura en el catálogo.
_SINONIMOS = {
    'ampli': 'amplificador', 'amp': 'amplificador', 'potencia': 'amplificador', 'planta': 'amplificador',
    'bocina': 'parlante', 'bocinas': 'parlante', 'altavoz': 'parlante', 'speaker': 'parlante', 'corneta': 'parlante',
    'medio': 'medio', 'woofer': 'subwoofer', 'bajo': 'subwoofer', 'twiter': 'tweeter', 'tuiter': 'tweeter',
    'marco': 'consola', 'bisel': 'consola', 'mascara': 'consola', 'adaptador': 'consola',
    'autoradio': 'radio', 'estereo': 'radio', 'reproductor': 'radio', 'android': 'pantalla', 'monitor': 'pantalla',
    'fusible': 'portafusible', 'cableado': 'cable', 'alambre': 'cable',
}
_VACIAS = {'el', 'la', 'los', 'las', 'un', 'una', 'de', 'del', 'para', 'por', 'con', 'en', 'y', 'o', 'que', 'mi', 'me',
           'producto', 'productos', 'modelo', 'modelos', 'articulo', 'item', 'stock', 'reponer', 'comprar', 'cuanto',
           'demora', 'tiempo', 'nacional', 'extranjero', 'importar', 'local'}


def _normalizar(texto):
    """Minúsculas y sin tildes: «Instalación» y «instalacion» son la misma palabra."""
    return ''.join(c for c in unicodedata.normalize('NFD', (texto or '').lower()) if unicodedata.category(c) != 'Mn')


def _raiz(palabra):
    """Singular aproximado: «amplificadores» → «amplificador», «consolas» → «consola»."""
    baja = palabra.lower()
    if baja.endswith('es') and len(palabra) > 5:
        return palabra[:-2]
    if baja.endswith('s') and len(palabra) > 4:
        return palabra[:-1]
    return palabra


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
    def _buscar_productos(self, texto, limite):
        """Búsqueda semántica de productos para los agentes.

        Cada palabra útil debe aparecer en el SKU, el nombre o la categoría (Y entre palabras). Si una palabra no
        encuentra nada se interpreta, en este orden: (1) sinónimo del rubro («bocina» → parlante, «ampli» →
        amplificador, «marco» → consola); (2) palabra más parecida del catálogo, que corrige faltas de ortografía y
        tildes («amplificdor blak» → amplificador black, «instalacion» → instalación). Las palabras vacías («el»,
        «producto», «modelo»…) se ignoran. Devuelve (productos, total, interpretación) para que el agente diga
        cómo entendió la consulta en lugar de responder «no encontré nada»."""
        P = self.env['product.product'].sudo()
        base = [('type', '=', 'consu')]

        def cuantos(raiz):
            return P.search_count(base + ['|', '|', ('default_code', 'ilike', raiz), ('name', 'ilike', raiz),
                                          ('categ_id.complete_name', 'ilike', raiz)])

        vocabulario = None
        usadas, interpretacion = [], []
        for palabra in re.findall(r'[\w\-/".]+', texto or ''):
            clave = _normalizar(palabra)
            if len(clave) < 2 or clave in _VACIAS:
                continue
            raiz = _raiz(palabra)
            if cuantos(raiz):
                usadas.append(raiz)
                continue
            alternativa = _SINONIMOS.get(clave) or _SINONIMOS.get(_normalizar(_raiz(palabra)))
            if not alternativa:
                if vocabulario is None:
                    vocabulario = {}
                    for nombre in P.search_read(base, ['name', 'default_code']):
                        for w in re.findall(r'[\w\-]+', '%s %s' % (nombre['name'] or '', nombre['default_code'] or '')):
                            if len(w) >= 3:
                                vocabulario.setdefault(_normalizar(w), w)
                parecida = difflib.get_close_matches(clave, list(vocabulario), n=1, cutoff=0.75)
                alternativa = vocabulario[parecida[0]] if parecida else None
            if alternativa and cuantos(_raiz(alternativa)):
                usadas.append(_raiz(alternativa))
                interpretacion.append('«%s» → «%s»' % (palabra, alternativa.lower()))
            else:
                interpretacion.append('«%s» no aparece en el catálogo y se omitió' % palabra)
        if not usadas:
            return P, 0, interpretacion
        dominio = list(base)
        for raiz in usadas:
            dominio += ['|', '|', ('default_code', 'ilike', raiz), ('name', 'ilike', raiz), ('categ_id.complete_name', 'ilike', raiz)]
        return P.search(dominio, order='default_code', limit=limite), P.search_count(dominio), interpretacion

    @api.model
    @_salida
    def agente_plazo_reposicion(self, producto='', limite=8):
        """¿Cuánto demora reponer un producto? Por cada proveedor registrado: origen (nacional o extranjero), plazo
        prometido, fecha de llegada si se pide hoy, tiempo real de sus órdenes recibidas y atrasos abiertos; frente a
        la cobertura del stock libre y su fecha de agotamiento."""
        self._permitir()
        hoy = fields.Date.context_today(self)
        dia = lambda d: d.strftime('%d/%m/%Y') if d else None
        prods, total, interpretacion = self._buscar_productos(producto, max(1, min(int(limite), 15)))
        if not prods:
            return {'fecha_consulta': dia(hoy), 'productos': [], 'como_se_interpreto': interpretacion,
                    'error': _('No hay productos que coincidan con «%s». Prueba con el SKU o con una palabra del nombre.', producto)}
        Linea = self.env['mys.reposicion.linea'].sudo()
        PO = self.env['purchase.order'].sudo()
        historial = {}

        def cumplimiento(partner):
            if partner.id not in historial:
                ordenes = PO.search([('partner_id', '=', partner.id), ('state', 'in', ('purchase', 'done'))])
                recibidas = ordenes.filtered(lambda o: o.effective_date and o.mys_lead_time_real > 0)
                reales = recibidas.mapped('mys_lead_time_real')
                a_tiempo = recibidas.filtered(lambda o: o.date_planned and o.effective_date.date() <= o.date_planned.date())
                historial[partner.id] = {
                    'ordenes_confirmadas': len(ordenes), 'ordenes_recibidas': len(recibidas),
                    'tiempo_real_promedio_dias': round(sum(reales) / len(reales), 1) if reales else None,
                    'tiempo_real_maximo_dias': round(max(reales), 1) if reales else None,
                    'recibidas_a_tiempo': '%s de %s' % (len(a_tiempo), len(recibidas)) if recibidas else None,
                    'ordenes_atrasadas_hoy': [{'oc': o.name, 'dias_de_atraso': o.mys_dias_atraso}
                                              for o in ordenes if o.mys_dias_atraso > 0]}
            return historial[partner.id]

        # Misma regla que la reposición (ventas confirmadas de los últimos 90 días ÷ 91), leída al momento: no depende
        # de que Compras haya pulsado «Recalcular» después de cargar productos o ventas.
        vendidas = {}
        for l in self.env['sale.order.line'].sudo().search([
                ('product_id', 'in', prods.ids), ('order_id.state', '=', 'sale'),
                ('order_id.date_order', '>=', fields.Datetime.to_datetime(hoy - timedelta(days=90)))]):
            if not (l.order_id.partner_id.ref or '').startswith('CARGA-'):
                vendidas[l.product_id.id] = vendidas.get(l.product_id.id, 0.0) + l.product_uom_qty
        # Las consolas del caso del examen tienen cobertura y agotamiento oficiales (conteo físico, promedio de 6 meses,
        # decisión del 16/12/2026): se usan esas para no dar dos fechas distintas del mismo modelo.
        oficial = {}
        if prods.filtered(lambda p: 'Consolas' in (p.categ_id.complete_name or '')):
            try:
                oficial = {m['codigo']: m for m in self._abast_calcular()['logistica']['modelos']}
            except Exception:
                oficial = {}
        salida = []
        for p in prods:
            linea = Linea.search([('product_id', '=', p.id)], limit=1)
            diaria = vendidas.get(p.id, 0.0) / 91.0
            libre = p.free_qty
            cobertura = round(libre / diaria, 1) if diaria > 0 else None
            agotamiento = hoy + timedelta(days=math.floor(libre / diaria)) if diaria > 0 else None
            caso = oficial.get(p.default_code)
            if caso:
                cobertura = caso['cobertura_dias']
                agotamiento = fields.Date.to_date(caso['se_agota']) if caso['se_agota'] else None
            sin_fecha = (_('no se agota en los próximos 180 días (sobrestock)') if cobertura else
                         _('no se agota por ventas (sin ventas en 90 días)'))
            proveedores, vistos = [], set()
            for s in p.seller_ids.sorted(lambda s: (s.sequence, s.id)):
                if s.partner_id in vistos:
                    continue
                vistos.add(s.partner_id)
                pais = s.partner_id.country_id
                h = cumplimiento(s.partner_id)
                realista = max(s.delay, math.ceil(h['tiempo_real_promedio_dias'] or 0))
                llegada = hoy + timedelta(days=s.delay)
                llegada_real = hoy + timedelta(days=realista)
                # Fecha límite: el último día en que se puede pedir para que llegue (con el plazo realista) antes de
                # agotarse. Si ya pasó, cuántos días estaría el producto sin stock.
                limite_pedido = agotamiento - timedelta(days=realista) if agotamiento else None
                if limite_pedido is None:
                    cuando = _('sin urgencia: %s', sin_fecha)
                elif limite_pedido >= hoy:
                    cuando = _('pedir a más tardar el %(f)s (quedan %(d)s días de margen)', f=dia(limite_pedido),
                               d=(limite_pedido - hoy).days)
                else:
                    cuando = _('ya es tarde: aunque se pida hoy, estaría %s días sin stock', (llegada_real - agotamiento).days)
                proveedores.append({
                    'proveedor': s.partner_id.name,
                    'origen': ('Nacional' if pais.code == 'PE' else 'Extranjero (%s)' % pais.name) if pais else 'País no registrado',
                    'plazo_prometido_dias': s.delay, 'llegada_si_se_pide_hoy': dia(llegada),
                    'llegada_realista_segun_historial': dia(llegada_real) if realista != s.delay else dia(llegada),
                    'precio_unitario': s.price, 'moneda': s.currency_id.name, 'compra_minima': s.min_qty,
                    'llega_antes_de_agotarse': ('sí' if llegada_real <= agotamiento else 'no') if agotamiento else
                    _('no aplica: %s', sin_fecha),
                    'pedir_a_mas_tardar': dia(limite_pedido), 'cuando_pedir': cuando,
                    'cumplimiento': h})
            sin_extranjero = not any(x['origen'].startswith('Extranjero') for x in proveedores)
            salida.append({
                'sku': p.default_code, 'producto': p.name, 'clase_abc': p.mys_clase_abc,
                'stock': {'fisico': p.qty_available, 'libre': libre, 'en_camino': p.incoming_qty},
                'vendidas_ultimos_90_dias': vendidas.get(p.id, 0.0), 'ventas_por_dia': round(diaria, 3),
                'cobertura_dias': cobertura if cobertura is not None else 'sin ventas en 90 días',
                'se_agota_el': dia(agotamiento) or sin_fecha,
                'reposicion_del_sistema': {'calculada_el': fields.Datetime.to_string(linea.calculado_en),
                                           'minimo_punto_pedido': round(linea.punto_pedido, 1), 'pedir_ahora': linea.pedir,
                                           'motivo': linea.motivo} if linea else
                _('Este producto aún no tiene cálculo de reposición: Compras debe pulsar «Recalcular» en Reposición inteligente.'),
                'proveedores': proveedores,
                'nota_caso': _('Consola del caso del examen: la cobertura y la fecha de agotamiento son las oficiales del caso '
                               '(conteo físico de %s unidades y promedio de 6 meses, al 16/12/2026). Las fechas de llegada se '
                               'cuentan desde hoy.', caso['conteo']) if caso else None,
                'aviso': (_('Sin proveedor registrado: no se puede estimar el plazo.') if not proveedores else
                          _('No hay proveedor extranjero registrado para este producto: el plazo de importación no se '
                            'puede estimar. Compras debe registrarlo en la pestaña Compra del producto.') if sin_extranjero
                          else None)})
        return {'fecha_consulta': dia(hoy), 'coincidencias': total, 'mostrados': len(salida),
                'como_se_interpreto': interpretacion or None,
                'regla': _('Llegada si se pide hoy = fecha de hoy + plazo prometido del proveedor. Llegada realista = hoy + el '
                           'mayor entre el plazo prometido y el tiempo real promedio de sus órdenes recibidas. Ventas por día = '
                           'unidades vendidas en los últimos 90 días ÷ 91. Se agota el = hoy + stock libre ÷ ventas por día. '
                           'Pedir a más tardar = fecha de agotamiento − plazo realista del proveedor.'),
                'productos': salida}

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
            'dias_atraso': int(round(po.mys_dias_atraso or 0)), 'lead_time_real_dias': round(po.mys_lead_time_real, 1) or None,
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
        prods, _total, interpretacion = self._buscar_productos(t, 5)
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
        return {'productos': salida, 'como_se_interpreto': interpretacion or None}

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
    def agente_movimientos(self, tipo='todos', limite=10):
        """Almacén al día: recepciones por recibir, despachos por preparar o entregar y conteos por validar.
        Distingue pedido, reservado y hecho; los atrasos se miden contra la fecha prevista o prometida."""
        self._permitir()
        limite = max(1, min(int(limite), 25))
        P = self.env['stock.picking'].sudo()
        ahora = fields.Datetime.now()
        abiertos = [('state', 'not in', ('done', 'cancel', 'draft'))]
        estado = {'waiting': 'esperando otra operación', 'confirmed': 'esperando stock', 'assigned': 'listo'}

        def atraso(fecha):
            return max(0, (ahora.date() - fecha.date()).days) if fecha else 0

        def lineas(p):
            return [{'sku': m.product_id.default_code, 'producto': m.product_id.name, 'pedido': m.product_uom_qty,
                     'reservado_o_recibido': m.quantity, 'falta': max(0.0, m.product_uom_qty - m.quantity)}
                    for m in p.move_ids if m.state != 'cancel'][:15]

        salida = {'fecha_consulta': fields.Datetime.to_string(ahora)}
        if tipo in ('todos', 'recepciones'):
            rec = P.search(abiertos + [('picking_type_code', '=', 'incoming')], order='scheduled_date', limit=limite)
            salida['recepciones_pendientes'] = {
                'total': P.search_count(abiertos + [('picking_type_code', '=', 'incoming')]),
                'detalle': [{'recepcion': p.name, 'orden_compra': p.origin, 'proveedor': p.partner_id.name,
                             'fecha_prevista': fields.Date.to_string(p.scheduled_date.date()) if p.scheduled_date else None,
                             'dias_de_atraso': atraso(p.scheduled_date), 'estado': estado.get(p.state),
                             'lineas': lineas(p)} for p in rec]}
        if tipo in ('todos', 'despachos'):
            dominio = abiertos + [('picking_type_code', '=', 'outgoing')]
            des = P.search(dominio, order='scheduled_date', limit=limite)
            salida['despachos_pendientes'] = {
                'total': P.search_count(dominio),
                'listos_para_salir': P.search_count(dominio + [('state', '=', 'assigned')]),
                'esperando_stock': P.search_count(dominio + [('state', 'in', ('confirmed', 'waiting'))]),
                'a_domicilio_sin_ruta': len(self.env['mys.hoja.ruta'].sudo()._pendientes()),
                'detalle': [{'despacho': p.name, 'venta': p.sale_id.name or p.origin,
                             'modalidad': dict(p.sale_id._fields['mys_modalidad_entrega'].selection).get(
                                 p.sale_id.mys_modalidad_entrega) if p.sale_id else None,
                             'distrito': p.sale_id.mys_zona_id.name or None if p.sale_id else None,
                             'entrega_prometida': fields.Date.to_string((p.mys_entrega_prometida or p.scheduled_date).date())
                             if (p.mys_entrega_prometida or p.scheduled_date) else None,
                             'dias_de_atraso': atraso(p.mys_entrega_prometida or p.scheduled_date),
                             'estado': 'listo para salir' if p.state == 'assigned' else 'esperando stock'
                             if p.state in ('confirmed', 'waiting') else estado.get(p.state),
                             'lineas': lineas(p)} for p in des]}
        if tipo in ('todos', 'conteos'):
            quants = self.env['stock.quant'].sudo().search([('inventory_quantity_set', '=', True),
                                                             ('location_id.usage', '=', 'internal')], limit=50)
            difs = quants.filtered(lambda q: q.inventory_quantity != q.quantity)
            salida['conteos_por_validar'] = {
                'total': len(difs),
                'regla': 'El conteo físico no cambia el stock hasta que Almacén aplica el ajuste con su causa.',
                'detalle': [{'sku': q.product_id.default_code, 'producto': q.product_id.name,
                             'ubicacion': q.location_id.mys_codigo or q.location_id.complete_name,
                             'stock_erp': q.quantity, 'conteo': q.inventory_quantity,
                             'diferencia': q.inventory_quantity - q.quantity,
                             'contado_por': q.user_id.name or None} for q in difs[:limite]]}
        return salida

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
        return {'codigo': caso.codigo, 'caso': caso.nombre, 'tipo': caso.tipo, 'venta': caso.sale_id.name, 'total': caso.total,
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
