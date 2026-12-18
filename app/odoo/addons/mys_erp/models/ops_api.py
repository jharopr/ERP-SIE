"""Lectura para el Agente de Operaciones (abastecimiento, almacén y finanzas).

La llama la compuerta con el usuario técnico de solo lectura `sie-lectura`. Cada método calcula con sudo y
devuelve únicamente cifras y códigos de documentos: nunca DNI, RUC de personas, teléfonos ni direcciones
(en rutas solo aparece el distrito). El agente no tiene ningún método que escriba.
"""
from textwrap import shorten
import math
import re
import difflib
import unicodedata
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .excepciones import TIPOS
from .gemelo import metros, plano, rack_de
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


# Plan Contable General Empresarial (PCGE): el elemento de cada cuenta según sus dos primeros dígitos.
_PCGE = {'10': 'Efectivo y equivalentes de efectivo', '12': 'Cuentas por cobrar comerciales', '20': 'Mercaderías',
         '40': 'Tributos por pagar (IGV)', '41': 'Remuneraciones por pagar', '42': 'Cuentas por pagar comerciales',
         '50': 'Capital', '60': 'Compras', '61': 'Variación de existencias', '62': 'Gastos de personal',
         '63': 'Servicios prestados por terceros', '69': 'Costo de ventas', '70': 'Ventas'}
_MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre',
          'diciembre']


def _soles(valor):
    return '{:,.2f}'.format(valor or 0.0)


def _fecha_texto(texto):
    """Acepta 2026-12-31 o 31/12/2026."""
    texto = (texto or '').strip()
    for patron in (r'^(\d{4})-(\d{1,2})-(\d{1,2})$', r'^(\d{1,2})/(\d{1,2})/(\d{4})$'):
        m = re.match(patron, texto)
        if m:
            a, b, c = (int(x) for x in m.groups())
            try:
                return fields.Date.to_date('%04d-%02d-%02d' % ((a, b, c) if a > 31 else (c, b, a)))
            except ValueError:
                return None
    return None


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
                           'ubicacion_asignada': p.mys_codigo_ubicacion, 'zona': p.mys_ubicacion_id.mys_zona, **self._lugar(p.mys_codigo_ubicacion),
                           'stock_por_ubicacion': [{'ubicacion': q.location_id.mys_codigo or q.location_id.complete_name,
                                                    'fisico': q.quantity, 'reservado': q.reserved_quantity} for q in quants],
                           'ultimo_ingreso': fields.Date.to_string(p.mys_ultimo_ingreso) if p.mys_ultimo_ingreso else None,
                           'antiguedad_dias': p.mys_antiguedad_dias, 'dias_estimados_para_venderse': p.mys_dias_salida or None,
                           'peso_kg': p.weight, 'volumen_m3': p.volume})
        return {'productos': salida, 'como_se_interpreto': interpretacion or None}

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
    def _filtrar_socios(self, registros, texto, campo='partner_id'):
        """Filtro semántico por cliente o proveedor: palabras del nombre o del documento; si una palabra no aparece,
        se usa la más parecida entre los nombres presentes (corrige faltas: «audio pasifico» → Audio Pacífico)."""
        palabras = [w for w in re.findall(r'[\w\-/]+', texto or '') if len(w) >= 3 and _normalizar(w) not in _VACIAS]
        if not palabras:
            return registros, []
        nombres = {}
        for r in registros:
            for w in re.findall(r'[\w\-]+', '%s %s' % (r[campo].name or '', r.display_name or '')):
                nombres.setdefault(_normalizar(w), w)
        interpretacion, claves = [], []
        for w in palabras:
            n = _normalizar(w)
            if any(n in k for k in nombres):
                claves.append(n)
                continue
            parecida = difflib.get_close_matches(n, list(nombres), n=1, cutoff=0.75)
            if parecida:
                claves.append(parecida[0])
                interpretacion.append('«%s» → «%s»' % (w, nombres[parecida[0]].lower()))
            else:
                interpretacion.append('«%s» no aparece y se omitió' % w)
        texto_de = lambda r: _normalizar('%s %s' % (r[campo].name or '', r.display_name or ''))
        return registros.filtered(lambda r: all(c in texto_de(r) for c in claves)), interpretacion

    @api.model
    @_salida
    def agente_finanzas(self, tipo='todo', texto=''):
        """Situación financiera calculada por Odoo: cuentas por cobrar y por pagar con antigüedad de saldos, ventas por
        facturar (lista para emitir o bloqueada por falta de entrega), bancos (movimientos conciliados, pendientes y sin
        identificar) y saldo contable de caja y bancos. Filtro opcional por cliente, proveedor o documento."""
        self._permitir()
        hoy = fields.Date.context_today(self)
        dia = lambda d: d.strftime('%d/%m/%Y') if d else None
        M = self.env['account.move'].sudo()
        tramos = [('por_vencer', None, -1), ('vencido_1_30', 0, 30), ('vencido_31_60', 31, 60), ('vencido_mas_60', 61, 10 ** 6)]

        def antiguedad(movs):
            r = {k: 0.0 for k, _a, _b in tramos}
            for m in movs:
                atraso = (hoy - (m.invoice_date_due or m.invoice_date or hoy)).days
                for k, a, b in tramos:
                    if (a is None and atraso <= 0) or (a is not None and a <= atraso <= b and atraso > 0):
                        r[k] += m.amount_residual
                        break
            return {k: round(v, 2) for k, v in r.items()}

        def doc(m):
            atraso = (hoy - m.invoice_date_due).days if m.invoice_date_due else 0
            return {'documento': m.name, 'socio': m.partner_id.name, 'emitido': dia(m.invoice_date), 'vence': dia(m.invoice_date_due),
                    'total': m.amount_total, 'saldo': m.amount_residual,
                    'situacion': (_('vencido hace %s días', atraso) if atraso > 0 else _('vence hoy') if atraso == 0
                                  else _('vence en %s días', -atraso)),
                    'estado_pago': dict(m._fields['payment_state'].selection).get(m.payment_state)}

        salida = {'fecha_consulta': dia(hoy), 'moneda': self.env.company.currency_id.name}
        interpretacion = []
        if tipo in ('todo', 'cobrar'):
            facturas = M.search([('move_type', 'in', ('out_invoice', 'out_refund')), ('state', '=', 'posted'), ('amount_residual', '>', 0)],
                                order='invoice_date_due')
            facturas, i1 = self._filtrar_socios(facturas, texto)
            ventas = self.env['sale.order'].sudo().search([('state', '=', 'sale'), ('invoice_status', '=', 'to invoice'),
                                                           ('name', 'not like', 'SIM-ABAST-%')])
            ventas = ventas.filtered(lambda o: not (o.partner_id.ref or '').startswith('CARGA-'))
            ventas, i2 = self._filtrar_socios(ventas, texto)
            interpretacion += i1 + i2

            def lista(o):
                salidas = o.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel')
                return bool(salidas) and all(p.state == 'done' for p in salidas)
            salida['por_cobrar'] = {'total': round(sum(facturas.mapped('amount_residual')), 2), 'documentos': len(facturas),
                                    'antiguedad': antiguedad(facturas), 'detalle': [doc(m) for m in facturas[:10]]}
            salida['ventas_por_facturar'] = {
                'total': len(ventas), 'importe': round(sum(ventas.mapped('amount_total')), 2),
                'regla': _('Solo se factura lo entregado y aceptado (constancia de entrega). Sin RUC: boleta.'),
                'detalle': [{'venta': o.name, 'cliente': o.partner_id.name, 'importe': o.amount_total,
                             'estado': _('lista para emitir: entrega aceptada') if lista(o) else
                             _('bloqueada: falta la constancia de entrega')} for o in ventas[:10]]}
        if tipo in ('todo', 'pagar'):
            facturas = M.search([('move_type', 'in', ('in_invoice', 'in_refund')), ('state', '=', 'posted'), ('amount_residual', '>', 0)],
                                order='invoice_date_due')
            facturas, i3 = self._filtrar_socios(facturas, texto)
            interpretacion += i3
            observados = self.env['mys.excepcion.operativa'].sudo().search([('tipo', '=', 'DIFERENCIA_FACTURA_PROVEEDOR'),
                                                                             ('estado', 'in', ('abierta', 'escalada'))])
            salida['por_pagar'] = {'total': round(sum(facturas.mapped('amount_residual')), 2), 'documentos': len(facturas),
                                   'antiguedad': antiguedad(facturas), 'detalle': [doc(m) for m in facturas[:10]],
                                   'comprobantes_observados': [{'excepcion': e.codigo, 'documento': e.referencia,
                                                                'en_juego': e.impacto} for e in observados],
                                   'regla': _('No se paga un comprobante que no coincide en 3 vías (orden = recepción = '
                                              'comprobante) hasta que el gerente decida la diferencia.')}
        if tipo in ('todo', 'bancos'):
            lineas = self.env['mys.extracto.linea'].sudo().search([], order='fecha desc')
            nombres = dict(lineas._fields['estado'].selection)
            diarios = self.env['account.journal'].sudo().search([('type', 'in', ('bank', 'cash')), ('company_id', '=', self.env.company.id)])
            saldos = {d: sum(b for _c, b in self.env['account.move.line'].sudo()._read_group(
                [('account_id', '=', d.default_account_id.id), ('parent_state', '=', 'posted')], ['account_id'], ['balance:sum']))
                for d in diarios}
            salida['bancos'] = {
                'saldo_contable': [{'cuenta': d.name, 'saldo': round(v, 2)} for d, v in saldos.items()],
                'ultimo_extracto': dia(lineas[:1].extracto_id.fecha) if lineas else None,
                'movimientos': {nombres[k]: len(lineas.filtered(lambda l: l.estado == k)) for k in nombres},
                'sin_identificar': [{'fecha': dia(l.fecha), 'descripcion': l.descripcion, 'monto': l.monto}
                                    for l in lineas.filtered(lambda l: l.estado == 'sin_identificar')],
                'pendientes': [{'fecha': dia(l.fecha), 'descripcion': l.descripcion, 'monto': l.monto}
                               for l in lineas.filtered(lambda l: l.estado == 'pendiente')[:10]],
                'regla': _('Un abono sin referencia no se aplica a ninguna factura: se identifica o se escala.')}
        salida['como_se_interpreto'] = interpretacion or None
        salida['nota'] = _('Estas son cifras contables de Odoo. El cierre de cajas del caso (15/12/2026) y su disponible se '
                           'consultan en caso_abastecimiento.')
        return salida

    # ------------------------------------------------------------------ finanzas gerenciales (Semana 14)
    def _cuentas_caja(self):
        diarios = self.env['account.journal'].sudo().search([('type', 'in', ('bank', 'cash')), ('company_id', '=', self.env.company.id)])
        return diarios.mapped('default_account_id')

    def _ventas_periodo(self, desde, hasta):
        """Pedidos confirmados del periodo (Comercial) con su costo (Inventario): ventas sin IGV, costo y utilidad bruta,
        en total y por línea de producto."""
        lineas = self.env['sale.order.line'].sudo().search([
            ('order_id.state', '=', 'sale'), ('display_type', '=', False),
            ('order_id.date_order', '>=', fields.Datetime.to_datetime(desde)),
            ('order_id.date_order', '<', fields.Datetime.to_datetime(hasta))])
        lineas = lineas.filtered(lambda l: not (l.order_id.partner_id.ref or '').startswith('CARGA-'))
        total = {'ventas': 0.0, 'costo': 0.0}
        por_linea = {}
        for l in lineas:
            costo = l.product_uom_qty * l.product_id.standard_price
            grupo = (l.product_id.categ_id.complete_name or _('Sin línea')).split(' / ')[0]
            fila = por_linea.setdefault(grupo, {'ventas': 0.0, 'costo': 0.0})
            for destino in (total, fila):
                destino['ventas'] += l.price_subtotal
                destino['costo'] += costo

        def cerrar(d):
            utilidad = d['ventas'] - d['costo']
            return {'ventas': round(d['ventas'], 2), 'costo_de_ventas': round(d['costo'], 2), 'utilidad_bruta': round(utilidad, 2),
                    'margen_bruto_pct': round(100 * utilidad / d['ventas'], 1) if d['ventas'] else None}
        return dict(cerrar(total), pedidos=len(lineas.order_id)), {k: cerrar(v) for k, v in por_linea.items()}, lineas.order_id

    def _caja_periodo(self, desde, hasta):
        """Estado de flujos de efectivo (método directo, NIC 7) desde los movimientos del banco y la caja del periodo."""
        cuentas = self._cuentas_caja()
        Linea = self.env['mys.extracto.linea'].sudo()
        r = {'cobros_clientes': 0.0, 'pagos_proveedores': 0.0, 'impuestos_pagados': 0.0, 'otros_pagos_operativos': 0.0,
             'inversion': 0.0, 'financiacion': 0.0}
        for l in self.env['account.move.line'].sudo().search([('account_id', 'in', cuentas.ids), ('parent_state', '=', 'posted'),
                                                              ('date', '>=', desde), ('date', '<', hasta)]):
            otras = l.move_id.line_ids.filtered(lambda x: x.account_id not in cuentas)
            if not otras:
                continue  # transferencia entre caja y bancos
            pago = Linea.search([('move_id', '=', l.move_id.id)], limit=1).payment_id
            codigo = otras[0].account_id.code or ''
            if pago:
                clave = 'cobros_clientes' if pago.payment_type == 'inbound' else 'pagos_proveedores'
            elif codigo[:2] == '12':
                clave = 'cobros_clientes'
            elif codigo[:2] == '42':
                clave = 'pagos_proveedores'
            elif codigo[:2] == '40':
                clave = 'impuestos_pagados'
            elif codigo[:1] == '5' or codigo[:2] in ('45', '46'):
                clave = 'financiacion'
            elif codigo[:1] == '3':
                clave = 'inversion'
            elif codigo[:2] == '10':
                clave = 'cobros_clientes' if l.balance > 0 else 'pagos_proveedores'
            else:
                clave = 'otros_pagos_operativos'
            r[clave] += l.balance
        r = {k: round(v, 2) for k, v in r.items()}
        r['flujo_operativo'] = round(r['cobros_clientes'] + r['pagos_proveedores'] + r['impuestos_pagados'] + r['otros_pagos_operativos'], 2)
        return r

    @api.model
    @_salida
    def agente_resultados(self, meses=1):
        """Ventas, margen y flujo de efectivo del último periodo cerrado frente al anterior: de qué proceso sale cada dato,
        puente de la utilidad bruta (volumen frente a margen), puente de la caja operativa (cobros frente a pagos), margen
        por línea de producto y el recorrido de la venta a la caja (pedido, entrega, factura, cobro)."""
        self._permitir()
        meses = max(1, min(int(meses or 1), 6))
        hoy = fields.Date.context_today(self)

        def restar(d, n):
            y, m = d.year, d.month - n
            while m <= 0:
                m, y = m + 12, y - 1
            return d.replace(year=y, month=m, day=1)

        fin = hoy.replace(day=1)
        ini_act, ini_ant = restar(fin, meses), restar(fin, 2 * meses)

        def nombre(a, b):
            ultimo = restar(b, 1)
            if a == ultimo:
                return '%s %s' % (_MESES[a.month - 1], a.year)
            return '%s %s a %s %s' % (_MESES[a.month - 1], a.year, _MESES[ultimo.month - 1], ultimo.year)

        act, lin_act, pedidos_act = self._ventas_periodo(ini_act, fin)
        ant, lin_ant, _p = self._ventas_periodo(ini_ant, ini_act)
        caja_act, caja_ant = self._caja_periodo(ini_act, fin), self._caja_periodo(ini_ant, ini_act)
        V1, V2 = ant['ventas'], act['ventas']
        m1 = (ant['utilidad_bruta'] / V1) if V1 else 0.0
        m2 = (act['utilidad_bruta'] / V2) if V2 else 0.0
        efecto_volumen, efecto_margen = (V2 - V1) * m1, (m2 - m1) * V2

        def contable(desde, hasta):
            return round(-sum(self.env['account.move.line'].sudo().search([
                ('account_id.code', '=like', '70%'), ('parent_state', '=', 'posted'), ('date', '>=', desde), ('date', '<', hasta)]).mapped('balance')), 2)

        # Recorrido de la venta a la caja de los pedidos del periodo (todo con IGV, como se cobra).
        entregados = pedidos_act.filtered(lambda o: o.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel')
                                          and all(p.state == 'done' for p in o.picking_ids.filtered(
                                              lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel')))
        facturas = pedidos_act.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')
        recorrido = {'pedidos': {'documentos': len(pedidos_act), 'importe': round(sum(pedidos_act.mapped('amount_total')), 2)},
                     'entregados_y_aceptados': {'documentos': len(entregados), 'importe': round(sum(entregados.mapped('amount_total')), 2)},
                     'facturados': {'documentos': len(facturas), 'importe': round(sum(facturas.mapped('amount_total')), 2)},
                     'cobrados': {'importe': round(sum(f.amount_total - f.amount_residual for f in facturas), 2)}}

        lineas = []
        for k in sorted(set(lin_act) | set(lin_ant), key=lambda k: -(lin_act.get(k) or {}).get('ventas', 0)):
            a, b = lin_ant.get(k, {}), lin_act.get(k, {})
            lineas.append({'linea': k, 'ventas_antes': a.get('ventas', 0.0), 'ventas_ahora': b.get('ventas', 0.0),
                           'margen_antes_pct': a.get('margen_bruto_pct'), 'margen_ahora_pct': b.get('margen_bruto_pct'),
                           'participacion_ahora_pct': round(100 * b.get('ventas', 0.0) / V2, 1) if V2 else None,
                           'utilidad_bruta_ahora': b.get('utilidad_bruta', 0.0)})

        lectura = []
        if V1:
            lectura.append(_('Las ventas %(s)s %(p)s%%: de S/ %(a)s a S/ %(b)s.', s=_('subieron') if V2 >= V1 else _('bajaron'),
                             p='{:.1f}'.format(abs(100 * (V2 - V1) / V1)), a=_soles(V1), b=_soles(V2)))
        if V2:
            lectura.append(_('Margen bruto: %(a)s%% antes y %(b)s%% ahora; por cada S/ 100 vendidos quedaron S/ %(c)s de utilidad bruta.',
                             a='{:.1f}'.format(100 * m1), b='{:.1f}'.format(100 * m2), c='{:.2f}'.format(100 * m2)))
        if V1 and V2:
            lectura.append(_('Puente de la utilidad bruta: el volumen %(v)s S/ %(vv)s y el cambio de margen %(m)s S/ %(mm)s '
                             '(variación total S/ %(t)s).', v=_('sumó') if efecto_volumen >= 0 else _('restó'), vv=_soles(abs(efecto_volumen)),
                             m=_('sumó') if efecto_margen >= 0 else _('restó'), mm=_soles(abs(efecto_margen)),
                             t=_soles(efecto_volumen + efecto_margen)))
        lectura.append(_('Flujo operativo: S/ %(a)s ahora frente a S/ %(b)s antes.', a=_soles(caja_act['flujo_operativo']),
                         b=_soles(caja_ant['flujo_operativo'])))
        if V2 > V1 and caja_act['flujo_operativo'] < caja_ant['flujo_operativo']:
            lectura.append(_('Vendió más y generó menos caja: el ingreso nace con el pedido y la factura, pero la caja solo entra con el '
                             'cobro. De S/ %(p)s en pedidos se cobraron S/ %(c)s.', p=_soles(recorrido['pedidos']['importe']),
                             c=_soles(recorrido['cobrados']['importe'])))
        return {
            'periodo_actual': nombre(ini_act, fin), 'periodo_anterior': nombre(ini_ant, ini_act),
            'nota_periodo': _('Se comparan periodos cerrados: el mes en curso aún no termina.'),
            'resultados': {'actual': act, 'anterior': ant,
                           'ventas_reconocidas_en_contabilidad': {'actual': contable(ini_act, fin), 'anterior': contable(ini_ant, ini_act)}},
            'puente_utilidad_bruta': {'efecto_volumen': round(efecto_volumen, 2), 'efecto_margen': round(efecto_margen, 2),
                                      'variacion_total': round(act['utilidad_bruta'] - ant['utilidad_bruta'], 2),
                                      'formula': _('volumen = (ventas ahora − ventas antes) × margen antes; '
                                                   'margen = (margen ahora − margen antes) × ventas ahora')},
            'margen_por_linea': lineas[:8],
            'flujo_de_efectivo': {'actual': caja_act, 'anterior': caja_ant,
                                  'puente_flujo_operativo': {k: round(caja_act[k] - caja_ant[k], 2) for k in
                                                             ('cobros_clientes', 'pagos_proveedores', 'impuestos_pagados',
                                                              'otros_pagos_operativos', 'flujo_operativo')}},
            'de_la_venta_a_la_caja': recorrido,
            'de_donde_sale_cada_dato': {
                'ventas': _('Comercial: pedidos confirmados (sin IGV).'),
                'costo_y_margen': _('Inventario: costo del producto vendido; utilidad bruta = ventas − costo de ventas.'),
                'ventas_reconocidas': _('Contabilidad: cuenta 70; el ingreso se reconoce cuando el cliente recibe y acepta (NIIF 15).'),
                'flujo_de_efectivo': _('Tesorería: movimientos confirmados por el banco (cuenta 10), separados en operación, '
                                       'inversión y financiación (NIC 7).')},
            'lectura': lectura,
            'nota': _('Las ventas incluyen el historial de pedidos que usa el pronóstico de demanda. El costo es el costo actual '
                      'de cada producto.')}

    def _asiento(self, moves, que):
        """Asiento con cuentas del PCGE; varios asientos del mismo hecho (una salida con varios productos) se suman."""
        cuentas = {}
        for l in moves.line_ids:
            if not (l.debit or l.credit):
                continue
            k = l.account_id
            fila = cuentas.setdefault(k, [0.0, 0.0])
            fila[0] += l.debit
            fila[1] += l.credit
        lineas = [{'cuenta': c.code, 'elemento': '%s %s' % ((c.code or '')[:2], _PCGE.get((c.code or '')[:2], c.name)), 'detalle': c.name,
                   'debe': round(d, 2), 'haber': round(h, 2)} for c, (d, h) in sorted(cuentas.items(), key=lambda x: (x[1][0] == 0, x[0].code))]
        debe, haber = sum(x['debe'] for x in lineas), sum(x['haber'] for x in lineas)
        return {'asientos': moves.mapped('name'), 'fecha': moves[:1].date.strftime('%d/%m/%Y') if moves else None,
                'que_registra': que, 'lineas': lineas, 'cuadra': abs(debe - haber) < 0.01, 'total': round(debe, 2)}

    def _cobros_y_conciliacion(self, factura, que_pago):
        """Pagos aplicados a una factura y la confirmación del banco (extracto conciliado)."""
        pasos = []
        Linea = self.env['mys.extracto.linea'].sudo()
        for pago in factura._get_reconciled_payments():
            pasos.append(dict(paso=_('Cobro') if pago.payment_type == 'inbound' else _('Pago'), proceso=_('Tesorería'),
                              documento=pago.name, estado=_('registrado'), importe=pago.amount,
                              asiento=self._asiento(pago.move_id, que_pago)))
            extracto = Linea.search([('payment_id', '=', pago.id)], limit=1)
            if extracto:
                pasos.append(dict(paso=_('Conciliación bancaria'), proceso=_('Tesorería'), documento=extracto.extracto_id.name,
                                  estado=_('conciliado') if extracto.estado == 'conciliado' else extracto.estado,
                                  importe=abs(extracto.monto), fecha=extracto.fecha.strftime('%d/%m/%Y'),
                                  asiento=self._asiento(extracto.move_id, _('El banco confirma el movimiento: el dinero pasa de la '
                                                                            'cuenta puente al saldo real del banco (104).'))
                                  if extracto.move_id else None))
        return pasos

    @api.model
    @_salida
    def agente_trazabilidad(self, documento=''):
        """Rastro financiero de un documento por su ID: venta → entrega → factura → cobro → banco, o compra → recepción →
        comprobante (3 vías) → pago → banco. Cada paso muestra su asiento contable (PCGE) y el eslabón que falta."""
        self._permitir()
        texto = (documento or '').strip().upper()
        if not texto:
            return {'error': _('Indica una venta (S00026), compra (P00005), comprobante (B001-00000001) o despacho (WH/OUT/00017).')}
        dia = lambda d: d.strftime('%d/%m/%Y') if d else None
        SO, PO, M = self.env['sale.order'].sudo(), self.env['purchase.order'].sudo(), self.env['account.move'].sudo()
        so = SO.search([('name', '=', texto)], limit=1)
        po = PO.search([('name', '=', texto)], limit=1) if not so else PO
        if not so and not po:
            mov = M.search([('name', 'ilike', texto), ('state', '=', 'posted'),
                            ('move_type', 'in', ('out_invoice', 'out_refund', 'in_invoice', 'in_refund'))], limit=1)
            so = mov.invoice_line_ids.sale_line_ids.order_id[:1]
            po = mov.invoice_line_ids.purchase_line_id.order_id[:1]
            if not mov:
                pk = self.env['stock.picking'].sudo().search([('name', '=', texto)], limit=1)
                so, po = pk.sale_id, pk.purchase_id
        if not so and not po:
            return {'error': _('No encontré una venta, compra, comprobante o despacho con «%s».', documento)}
        pasos, falta = [], None
        if so:
            pasos.append(dict(paso=_('Pedido'), proceso=_('Comercial'), documento=so.name, estado=_('confirmado'),
                              fecha=dia(so.date_order.date()), importe=so.amount_total))
            salidas = so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel')
            for p in salidas:
                costo = M.search([('stock_move_id.picking_id', '=', p.id), ('state', '=', 'posted')])
                pasos.append(dict(paso=_('Entrega'), proceso=_('Logística'), documento=p.name,
                                  estado=_('aceptada (constancia de entrega)') if p.state == 'done' else
                                  dict(p._fields['state'].selection).get(p.state), fecha=dia(p.date_done.date()) if p.date_done else None,
                                  asiento=self._asiento(costo, _('Sale la mercadería: costo de ventas (69) contra mercaderías (20).'))
                                  if costo else None))
            facturas = so.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')
            for f in facturas:
                pasos.append(dict(paso=_('Factura'), proceso=_('Contabilidad'), documento=f.name, estado=_('emitida'),
                                  fecha=dia(f.invoice_date), vence=dia(f.invoice_date_due), importe=f.amount_total, saldo=f.amount_residual,
                                  asiento=self._asiento(f, _('Nace la cuenta por cobrar (12) contra ventas (70) e IGV por pagar (40).'))))
                pasos += self._cobros_y_conciliacion(f, _('Se cobra: entra a la cuenta puente del banco (104) y se cancela la cuenta '
                                                          'por cobrar (12).'))
            if not salidas:
                falta = (_('Despacho'), _('El pedido está confirmado pero no tiene orden de despacho.'), _('Logística y Ventas'))
            elif not all(p.state == 'done' for p in salidas):
                falta = (_('Constancia de entrega'), _('Sin entrega aceptada no se factura (solo se factura lo entregado y aceptado).'),
                         _('Logística'))
            elif not facturas:
                falta = (_('Factura'), _('La entrega está aceptada y la factura no se emitió: el plazo de cobro aún no empieza.'),
                         _('Contabilidad'))
            elif any(f.amount_residual > 0 for f in facturas):
                falta = (_('Cobro'), _('La factura está emitida y el cliente aún debe S/ %s.', _soles(sum(facturas.mapped('amount_residual')))),
                         _('Tesorería'))
            entrega = min((p.date_done.date() for p in salidas if p.date_done), default=None)
            tiempos = {'entrega_a_factura_dias': (min(facturas.mapped('invoice_date')) - entrega).days if entrega and facturas else None}
        else:
            pasos.append(dict(paso=_('Orden de compra'), proceso=_('Compras'), documento=po.name, estado=_('confirmada'),
                              fecha=dia((po.date_approve or po.date_order).date()), importe=po.amount_total))
            entradas = po.picking_ids.filtered(lambda p: p.picking_type_code == 'incoming' and p.state != 'cancel')
            for p in entradas:
                valor = M.search([('stock_move_id.picking_id', '=', p.id), ('state', '=', 'posted')])
                pasos.append(dict(paso=_('Recepción'), proceso=_('Logística'), documento=p.name,
                                  estado=_('recibida') if p.state == 'done' else dict(p._fields['state'].selection).get(p.state),
                                  fecha=dia(p.date_done.date()) if p.date_done else None,
                                  asiento=self._asiento(valor, _('Entra la mercadería: mercaderías (20) contra variación de existencias (61).'))
                                  if valor else None))
            lineas = po.order_line.filtered(lambda l: not l.display_type)
            tres_vias = [{'producto': l.product_id.default_code or l.product_id.name, 'pedido': l.product_qty, 'recibido': l.qty_received,
                          'facturado': l.qty_invoiced, 'coincide': l.product_qty == l.qty_received == l.qty_invoiced} for l in lineas]
            facturas = po.invoice_ids.filtered(lambda m: m.move_type == 'in_invoice' and m.state == 'posted')
            for f in facturas:
                pasos.append(dict(paso=_('Comprobante del proveedor'), proceso=_('Contabilidad'), documento=f.name, estado=_('registrado'),
                                  fecha=dia(f.invoice_date), vence=dia(f.invoice_date_due), importe=f.amount_total, saldo=f.amount_residual,
                                  tres_vias=tres_vias,
                                  asiento=self._asiento(f, _('Nace la cuenta por pagar (42) contra compras (60) e IGV de la compra (40).'))))
                pasos += self._cobros_y_conciliacion(f, _('Se paga: se cancela la cuenta por pagar (42) contra la cuenta puente del '
                                                          'banco (104).'))
            if not entradas or not all(p.state == 'done' for p in entradas):
                falta = (_('Recepción'), _('Sin recepción completa no se aprueba el pago (3 vías).'), _('Logística'))
            elif not facturas:
                falta = (_('Comprobante'), _('Mercadería recibida sin comprobante del proveedor registrado.'), _('Contabilidad'))
            elif not all(t['coincide'] for t in tres_vias):
                falta = (_('3 vías'), _('Orden, recepción y comprobante no coinciden: no se paga hasta que el gerente decida.'), _('Gerencia'))
            elif any(f.amount_residual > 0 for f in facturas):
                f = facturas.filtered(lambda m: m.amount_residual > 0)[:1]
                falta = (_('Pago'), _('Saldo por pagar S/ %(s)s, vence el %(v)s.', s=_soles(f.amount_residual), v=dia(f.invoice_date_due)),
                         _('Tesorería'))
            tiempos = None
        return {'documento_consultado': documento, 'ciclo': _('orden a cobro') if so else _('compra a pago'),
                'id_que_los_une': so.name if so else po.name, 'pasos': pasos, 'tiempos': tiempos,
                'eslabon_pendiente': {'paso': falta[0], 'por_que': falta[1], 'quien_actua': falta[2]} if falta else
                {'paso': None, 'por_que': _('Ciclo completo: el banco confirmó el dinero.'), 'quien_actua': None},
                'regla': _('Un solo ID de pedido une la entrega, la factura y el cobro. Cada hecho físico o de dinero deja su asiento; '
                           'una proyección de caja no deja asiento.')}

    @api.model
    @_salida
    def agente_entrega_factura(self, dias=90):
        """Control entrega → factura por ID de pedido: entregas aceptadas frente a facturas emitidas, mediana de días hasta
        facturar, pendientes de más de 24 h por cada 100 entregas y el detalle que separa una falla de una excepción válida."""
        self._permitir()
        dias = max(7, min(int(dias or 90), 365))
        ahora = fields.Datetime.now()
        hoy = fields.Date.context_today(self)
        P = self.env['stock.picking'].sudo()
        salidas = P.search([('picking_type_code', '=', 'outgoing'), ('state', '=', 'done'), ('sale_id', '!=', False),
                            ('date_done', '>=', ahora - timedelta(days=dias))])
        salidas = salidas.filtered(lambda p: not (p.sale_id.partner_id.ref or '').startswith('CARGA-'))
        tiempos, pendientes24 = [], 0
        for p in salidas:
            facturas = p.sale_id.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')
            if facturas:
                tiempos.append(max(0, (min(facturas.mapped('invoice_date')) - p.date_done.date()).days))
            elif (ahora - p.date_done).total_seconds() > 86400:
                pendientes24 += 1
        tiempos.sort()
        mediana = None
        if tiempos:
            n = len(tiempos)
            mediana = tiempos[n // 2] if n % 2 else (tiempos[n // 2 - 1] + tiempos[n // 2]) / 2
        ventas = self.env['sale.order'].sudo().search([('state', '=', 'sale'), ('invoice_status', '=', 'to invoice'),
                                                       ('name', 'not like', 'SIM-ABAST-%')], order='date_order')
        ventas = ventas.filtered(lambda o: not (o.partner_id.ref or '').startswith('CARGA-'))
        detalle, resumen = [], {}
        for o in ventas:
            sal = o.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel')
            if sal and all(p.state == 'done' for p in sal):
                horas = (ahora - max(sal.mapped('date_done'))).total_seconds() / 3600
                if horas > 24:
                    clase, quien, que = 'falla', _('Contabilidad'), _('Entrega aceptada hace %s h y la factura no se emitió.', int(horas))
                else:
                    clase, quien, que = 'en_plazo', _('Contabilidad'), _('Entrega aceptada hace %s h: aún dentro de las 24 h.', int(horas))
            elif sal:
                p = sal.filtered(lambda x: x.state != 'done')[:1]
                clase, quien = 'excepcion_valida', _('Logística')
                que = _('Despacho %(p)s %(e)s: falta la constancia de entrega; bien bloqueada.', p=p.name,
                        e=dict(p._fields['state'].selection).get(p.state, p.state).lower())
            else:
                clase, quien = 'revisar', _('Logística y Ventas')
                que = _('Pedido confirmado el %s sin orden de despacho en el ERP.', o.date_order.strftime('%d/%m/%Y'))
            resumen[clase] = resumen.get(clase, 0) + 1
            detalle.append({'venta': o.name, 'cliente': o.partner_id.name, 'importe': o.amount_total,
                            'dias_desde_el_pedido': (hoy - o.date_order.date()).days, 'clasificacion': clase,
                            'que_pasa': que, 'quien_actua': quien})
        orden = {'falla': 0, 'en_plazo': 1, 'revisar': 2, 'excepcion_valida': 3}
        detalle.sort(key=lambda d: (orden[d['clasificacion']], -d['dias_desde_el_pedido']))
        nombres = {'falla': _('falla: entregado y sin factura más de 24 h'), 'en_plazo': _('en plazo'),
                   'excepcion_valida': _('excepción válida: aún sin constancia de entrega'),
                   'revisar': _('revisar: pedido sin despacho registrado')}
        return {'periodo_dias': dias,
                'indicadores': {'entregas_aceptadas': len(salidas), 'facturadas': len(tiempos),
                                'mediana_dias_entrega_a_factura': mediana,
                                'pendientes_mas_24h': pendientes24,
                                'pendientes_por_cada_100_entregas': round(100 * pendientes24 / len(salidas), 1) if salidas else 0},
                'ventas_sin_factura': {'total': len(ventas), 'importe': round(sum(ventas.mapped('amount_total')), 2),
                                       'por_clasificacion': {nombres[k]: v for k, v in resumen.items()}},
                'detalle': detalle[:15],
                'impacto_en_caja': _('El plazo de crédito empieza al facturar: cada día sin factura retrasa el cobro un día '
                                     '(S/ %s esperan factura).', _soles(sum(ventas.mapped('amount_total')))),
                'control': _('Comparar entregas aceptadas con facturas emitidas por ID de pedido. Abrir el detalle separa una falla '
                             '(entregado y sin factura) de una excepción válida (aún sin constancia).'),
                'nota': _('Odoo guarda la fecha de la factura, no la hora: el tiempo se mide en días (0 = el mismo día).')}

    @api.model
    @_salida
    def agente_simular_caja(self, documento='', dias=0, fecha='', semanas=8):
        """¿Qué pasa con la caja si un cobro o un pago se mueve de fecha? Compara la proyección semanal actual con el
        escenario. Es una simulación: no registra nada ni crea asientos."""
        self._permitir()
        semanas = max(4, min(int(semanas or 8), 12))
        hoy = fields.Date.context_today(self)
        base = self.env['mys.indicadores'].sudo().flujo_caja(semanas)
        M = self.env['account.move'].sudo()
        texto = (documento or '').strip().upper()
        if not texto:
            abiertos = M.search([('state', '=', 'posted'), ('amount_residual', '>', 0),
                                 ('move_type', 'in', ('out_invoice', 'in_invoice'))], order='invoice_date_due')
            ventas = self.env['sale.order'].sudo().search([('state', '=', 'sale'), ('invoice_status', '=', 'to invoice'),
                                                           ('name', 'not like', 'SIM-ABAST-%')], limit=8)
            return {'proyeccion': base, 'se_puede_simular': [m.name for m in abiertos] + ventas.mapped('name'),
                    'como': _('Indica el documento y cuántos días se mueve (dias) o la nueva fecha (fecha).')}
        mov = M.search([('name', 'ilike', texto), ('state', '=', 'posted'), ('amount_residual', '>', 0),
                        ('move_type', 'in', ('out_invoice', 'in_invoice'))], limit=1)
        en_base = True
        if mov:
            tipo = 'cobros' if mov.move_type == 'out_invoice' else 'pagos'
            monto, original, nombre = mov.amount_residual, mov.invoice_date_due or hoy, mov.name
            explicacion = _('%(d)s %(t)s el %(f)s.', d=mov.name, t=_('se cobra') if tipo == 'cobros' else _('se paga'),
                            f=original.strftime('%d/%m/%Y'))
        else:
            so = self.env['sale.order'].sudo().search([('name', '=', texto), ('state', '=', 'sale')], limit=1)
            if not so or so.invoice_status == 'invoiced':
                return {'error': _('No hay una factura con saldo ni una venta por facturar con «%s».', documento)}
            plazo = max(so.payment_term_id.line_ids.mapped('nb_days') or [0])
            entrega = max(hoy, so.commitment_date.date() if so.commitment_date else hoy)
            tipo, monto, original, nombre, en_base = 'cobros', so.amount_total, entrega + timedelta(days=plazo), so.name, False
            explicacion = _('%(v)s aún no se factura: si se entrega y factura el %(e)s, con %(p)s días de crédito se cobraría el %(f)s.',
                            v=so.name, e=entrega.strftime('%d/%m/%Y'), p=plazo, f=original.strftime('%d/%m/%Y'))
        nueva = _fecha_texto(fecha) or original + timedelta(days=int(dias or 0))
        if nueva == original:
            return {'error': _('Indica cuántos días se mueve (dias) o la nueva fecha (fecha).')}

        def semana(d):
            return None if d < hoy else (d - hoy).days // 7

        def proyectar(con_fecha):
            filas = [dict(cobros=w['cobros'], pagos=w['pagos']) for w in base['semanas']]
            if en_base and semana(original) is not None and semana(original) < semanas:
                filas[semana(original)][tipo] -= monto
            i = semana(con_fecha) if con_fecha else None
            if i is not None and i < semanas:
                filas[i][tipo] += monto
            saldo, salida = base['saldo_caja_bancos'], []
            for f in filas:
                saldo += f['cobros'] - f['pagos']
                salida.append(round(saldo, 2))
            return salida

        sin_cambio = proyectar(original) if not en_base else [w['saldo_final'] for w in base['semanas']]
        escenario = proyectar(nueva)
        filas = [{'semana_desde': fields.Date.to_date(w['desde']).strftime('%d/%m/%Y'), 'saldo_actual': a, 'saldo_escenario': b,
                  'diferencia': round(b - a, 2)} for w, a, b in zip(base['semanas'], sin_cambio, escenario)]
        fuera = semana(nueva) is None or semana(nueva) >= semanas
        return {'documento': nombre, 'tipo': _('cobro') if tipo == 'cobros' else _('pago'), 'monto': round(monto, 2),
                'fecha_original': original.strftime('%d/%m/%Y'), 'fecha_escenario': nueva.strftime('%d/%m/%Y'),
                'dias_movidos': (nueva - original).days, 'explicacion': explicacion,
                'saldo_caja_bancos_hoy': base['saldo_caja_bancos'], 'semanas': filas,
                'saldo_minimo': {'actual': min(sin_cambio), 'escenario': min(escenario)},
                'fuera_del_horizonte': _('La nueva fecha queda fuera de las %s semanas proyectadas.', semanas) if fuera else None,
                'alerta': _('Con el escenario la caja quedaría negativa.') if min(escenario) < 0 else None,
                'que_reporte_cambia': _('Solo el flujo de caja proyectado. No cambian el estado de resultados ni el balance.'),
                'regla': _('Una promesa o un cambio de fecha no genera asiento: se actualiza la proyección. El asiento llega con el '
                           'cobro (10 contra 12) o el pago (42 contra 10) real.'),
                'aviso': _('Simulación: no se registró nada en Odoo.')}

    @api.model
    @_salida
    def agente_presupuesto(self, mes=''):
        """Presupuesto maestro frente a lo real de un mes ('AAAA-MM'; vacío = mes en curso): estado de resultados
        presupuestado, presupuesto de compras y presupuesto de caja, con desviación, estado y lectura."""
        self._permitir()
        return self.env['mys.presupuesto'].sudo().comparar((mes or '').strip()[:7] or None)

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
