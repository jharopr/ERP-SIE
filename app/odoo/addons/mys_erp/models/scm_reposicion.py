"""Reposición con demanda probabilística.

Demanda que se espera durante el lead time + revisión =
    ventas confirmadas (ritmo diario de 90 días)  +  Σ cantidad × P(la cotización abierta se concreta)
P(concreción) = regresión logística entrenada con cotizaciones cerradas (ganadas/perdidas) usando cantidad,
descuento, precio frente a lista, nivel del cliente, compras previas, si tuvo que esperar stock y campaña.
Con esa demanda y su variabilidad se calcula stock de seguridad (nivel de servicio por clase ABC), punto de
pedido, lote económico (EOQ con costo de mantener: financiero, almacén, seguros e impuestos) y máximo.
Compras aplica el resultado como reglas mín./máx. o crea solicitudes de compra; nada se ejecuta solo.
"""
import json
import math
import random
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .algoritmos import RegresionLogistica, politica_reposicion
from .formato import monto as _monto

VARIABLES = ['log_cantidad', 'descuento', 'precio_relativo', 'ocasional', 'frecuente', 'mayorista',
             'log_compras_previas', 'tuvo_espera', 'campana']
NOMBRES_VARIABLES = {'log_cantidad': 'Cantidad pedida (más unidades, menos probable)', 'descuento': 'Descuento otorgado',
                     'precio_relativo': 'Precio frente a la lista', 'ocasional': 'Cliente ocasional',
                     'frecuente': 'Cliente frecuente', 'mayorista': 'Cliente mayorista',
                     'log_compras_previas': 'Compras previas del cliente', 'tuvo_espera': 'Tuvo que esperar stock antes',
                     'campana': 'Llegó por una campaña'}
# Efectos con los que se generó el historial SINTÉTICO (documentados para verificar que el modelo los recupera).
EFECTOS_SINTETICOS = {'sesgo': -0.4, 'log_cantidad': -0.45, 'descuento': 0.09, 'precio_relativo': -1.6, 'ocasional': 0.3,
                      'frecuente': 0.9, 'mayorista': 1.2, 'log_compras_previas': 0.35, 'tuvo_espera': -0.8, 'campana': 0.6}


class Company(models.Model):
    _inherit = 'res.company'

    mys_costo_pedido = fields.Float('Costo de emitir un pedido (S/)', default=60.0)
    mys_tasa_mantener = fields.Float('Costo anual de mantener stock (% del costo)', default=0.25,
                                     help='Financiero 12 % + almacén 8 % + seguros, mermas e impuestos 5 %.')
    mys_dias_revision = fields.Integer('Revisión de inventario cada (días)', default=7)
    mys_cobertura_max = fields.Integer('Cobertura máxima para clase C (días)', default=60)
    mys_lead_time_defecto = fields.Integer('Lead time por defecto (días)', default=14)


class HistorialCotizacion(models.Model):
    _name = 'mys.historial.cotizacion'
    _description = 'Cotización cerrada usada para aprender la probabilidad de venta'
    _order = 'fecha desc'

    fecha = fields.Date()
    origen = fields.Selection([('sintetico', 'Sintético (documentado)'), ('odoo', 'Cotización real de Odoo')], required=True)
    referencia = fields.Char()
    cantidad = fields.Float()
    descuento = fields.Float()
    precio_relativo = fields.Float(help='Precio cotizado ÷ precio de lista.')
    nivel = fields.Selection([('nuevo', 'Nuevo'), ('ocasional', 'Ocasional'), ('frecuente', 'Frecuente'), ('mayorista', 'Mayorista')])
    compras_previas = fields.Integer()
    tuvo_espera = fields.Boolean()
    campana = fields.Boolean()
    concretada = fields.Boolean()

    def _vector(self):
        return [math.log1p(self.cantidad), self.descuento, self.precio_relativo, float(self.nivel == 'ocasional'),
                float(self.nivel == 'frecuente'), float(self.nivel == 'mayorista'), math.log1p(self.compras_previas),
                float(self.tuvo_espera), float(self.campana)]

    @api.model
    def _generar_sintetico(self, n=360, semilla=2026):
        """Historial sintético reproducible (misma semilla = mismos datos). Se marca origen='sintetico'."""
        if self.search_count([('origen', '=', 'sintetico')]):
            return 0
        azar = random.Random(semilla)
        hoy = fields.Date.context_today(self)
        filas = []
        for i in range(n):
            nivel = azar.choices(['nuevo', 'ocasional', 'frecuente', 'mayorista'], [45, 25, 20, 10])[0]
            cantidad = max(1, int(azar.lognormvariate(0.8 if nivel != 'mayorista' else 2.2, 0.7)))
            descuento = round(min(15.0, max(0.0, azar.gauss(3 if nivel in ('nuevo', 'ocasional') else 6, 3))), 1)
            precio_relativo = round((1 - descuento / 100) * azar.uniform(0.97, 1.05), 3)
            previas = {'nuevo': 0, 'ocasional': azar.randint(1, 2), 'frecuente': azar.randint(3, 8),
                       'mayorista': azar.randint(4, 15)}[nivel]
            espera, campana = azar.random() < 0.18, azar.random() < 0.25
            x = dict(zip(VARIABLES, [math.log1p(cantidad), descuento, precio_relativo, float(nivel == 'ocasional'),
                                     float(nivel == 'frecuente'), float(nivel == 'mayorista'), math.log1p(previas),
                                     float(espera), float(campana)]))
            z = EFECTOS_SINTETICOS['sesgo'] + sum(EFECTOS_SINTETICOS[k] * v for k, v in x.items())
            # precio_relativo≈1 desplaza el sesgo; se centra para una tasa realista (~40 %).
            z += 1.6
            filas.append({'fecha': hoy - timedelta(days=azar.randint(1, 365)), 'origen': 'sintetico',
                          'referencia': 'SIN-%04d' % (i + 1), 'cantidad': cantidad, 'descuento': descuento,
                          'precio_relativo': precio_relativo, 'nivel': nivel, 'compras_previas': previas,
                          'tuvo_espera': espera, 'campana': campana, 'concretada': azar.random() < 1 / (1 + math.exp(-z))})
        self.create(filas)
        return n


class ModeloConversion(models.Model):
    _name = 'mys.modelo.conversion'
    _description = 'Modelo de probabilidad de que una cotización se convierta en venta'
    _order = 'entrenado_en desc'

    name = fields.Char(default='Probabilidad de venta')
    entrenado_en = fields.Datetime(readonly=True)
    muestras = fields.Integer(readonly=True)
    muestras_reales = fields.Integer('De ellas, cotizaciones reales', readonly=True)
    exactitud = fields.Float(readonly=True, digits=(4, 3))
    brier = fields.Float('Error de Brier', readonly=True, digits=(5, 4))
    tasa_real = fields.Float('Tasa de concreción observada', readonly=True, digits=(4, 3))
    parametros = fields.Text(readonly=True)
    importancia = fields.Text('Qué influye y cuánto', readonly=True)

    @api.model
    def _cotizaciones_cerradas(self):
        """Familias de cotización reales con resultado: ganada (confirmada) o perdida (cancelada / vencida)."""
        hoy = fields.Date.context_today(self)
        familias = defaultdict(lambda: self.env['sale.order'])
        for o in self.env['sale.order'].sudo().search([('mys_quotation_id', '!=', False)]):
            if (o.partner_id.ref or '').startswith('CARGA-'):
                continue
            familias[o.mys_quotation_id] |= o
        filas = []
        for ref, ordenes in familias.items():
            ganada = ordenes.filtered(lambda o: o.state == 'sale' or o.mys_confirmed_at)
            ultima = ganada[:1] or ordenes.sorted('mys_version')[-1:]
            perdida = not ganada and (ultima.state == 'cancel' or (ultima.validity_date and ultima.validity_date < hoy))
            if ganada or perdida:
                filas.append(self._caracteristicas(ultima) + [bool(ganada)])
        return filas

    @api.model
    def _caracteristicas(self, orden):
        lineas = orden.order_line.filtered(lambda l: not l.display_type and l.product_id)
        cantidad = sum(lineas.mapped('product_uom_qty'))
        lista = sum(l.product_id.lst_price * l.product_uom_qty for l in lineas) or 1.0
        nivel = orden.partner_id.mys_nivel or 'nuevo'
        espera = bool(self.env['mys.evaluation'].sudo().search_count([
            ('order_id.opportunity_id', '=', orden.opportunity_id.id), ('code', '=', 'DISPONIBILIDAD_PARCIAL')])) \
            if orden.opportunity_id else False
        return [math.log1p(cantidad), max(lineas.mapped('discount') or [0.0]), orden.amount_untaxed / lista,
                float(nivel == 'ocasional'), float(nivel == 'frecuente'), float(nivel == 'mayorista'),
                math.log1p(orden.partner_id.mys_compras_6m or 0), float(espera), float(bool(orden.campaign_id))]

    @api.model
    def mys_entrenar(self):
        Hist = self.env['mys.historial.cotizacion'].sudo()
        Hist._generar_sintetico()
        reales = self._cotizaciones_cerradas()
        X = [h._vector() for h in Hist.search([])] + [r[:-1] for r in reales]
        y = [int(h.concretada) for h in Hist.search([])] + [int(r[-1]) for r in reales]
        if len(set(y)) < 2:
            raise UserError(_('Se necesitan cotizaciones ganadas y perdidas para aprender.'))
        modelo = RegresionLogistica(VARIABLES).entrenar(X, y)
        m = modelo.metricas(X, y)
        texto = '\n'.join('%s %s (%+.2f)' % ('↑' if w > 0 else '↓', NOMBRES_VARIABLES[n], w) for n, w in modelo.importancia())
        return self.sudo().create({'entrenado_en': fields.Datetime.now(), 'muestras': m['muestras'],
                                   'muestras_reales': len(reales), 'exactitud': m['exactitud'], 'brier': m['brier'],
                                   'tasa_real': m['tasa_real'], 'parametros': json.dumps(modelo.a_dict()),
                                   'importancia': texto})

    @api.model
    def _vigente(self):
        return self.sudo().search([], limit=1) or self.mys_entrenar()

    def probabilidad(self, orden):
        modelo = RegresionLogistica.desde_dict(json.loads(self.parametros))
        return modelo.probabilidad(self._caracteristicas(orden))


class ReposicionLinea(models.Model):
    _name = 'mys.reposicion.linea'
    _description = 'Sugerencia de reposición por producto'
    _order = 'pedir desc, clase, sku'

    product_id = fields.Many2one('product.product', required=True, ondelete='cascade')
    sku = fields.Char(related='product_id.default_code', store=True)
    clase = fields.Selection([('A', 'A'), ('B', 'B'), ('C', 'C')])
    proveedor_id = fields.Many2one('res.partner', 'Proveedor')
    lead_time = fields.Float('Lead time (días)')
    demanda_diaria = fields.Float('Ventas por día', digits=(8, 3))
    desvio_diario = fields.Float(digits=(8, 3))
    pipeline_unidades = fields.Float('Unidades en cotizaciones abiertas')
    pipeline_esperado = fields.Float('De ellas, se espera vender', digits=(8, 2))
    probabilidad_media = fields.Float('Probabilidad media de venta', digits=(4, 2))
    nivel_servicio = fields.Float(digits=(4, 3))
    stock_seguridad = fields.Float(digits=(8, 1))
    punto_pedido = fields.Float('Mínimo (punto de pedido)', digits=(8, 1))
    lote_economico = fields.Float('Lote económico', digits=(8, 1))
    maximo = fields.Float(digits=(8, 1))
    disponible = fields.Float()
    en_camino = fields.Float('En camino (OC)')
    pedir = fields.Integer('Pedir ahora')
    costo_unitario = fields.Float()
    inversion = fields.Float('Inversión (S/)')
    costo_mantener = fields.Float('Costo de mantener al año (S/)')
    riesgo_quiebre = fields.Boolean('Riesgo de quiebre')
    motivo = fields.Char()
    calculado_en = fields.Datetime()

    def _check_compras(self):
        if not (self.env.user.has_group('mys_erp.group_mys_compras') or self.env.user.has_group('mys_erp.group_mys_manager')
                or self.env.su):
            raise AccessError(_('Solo Compras o el gerente aplican la reposición.'))

    @api.model
    def mys_calcular(self, escalar=True):
        """Recalcula todas las sugerencias (lectura). Devuelve el resumen."""
        company = self.env.company
        modelo = self.env['mys.modelo.conversion']._vigente()
        hoy = fields.Date.context_today(self)
        desde = hoy - timedelta(days=90)
        productos = self.env['product.product'].sudo().search([('sale_ok', '=', True), ('type', '=', 'consu'),
                                                               ('is_storable', '=', True)])
        ventas = defaultdict(lambda: [0.0] * 13)
        for l in self.env['sale.order.line'].sudo().search([('order_id.state', '=', 'sale'), ('product_id', 'in', productos.ids),
                                                            ('order_id.date_order', '>=', desde)]):
            if (l.order_id.partner_id.ref or '').startswith('CARGA-'):
                continue
            semana = min(12, (hoy - l.order_id.date_order.date()).days // 7)
            ventas[l.product_id.id][semana] += l.product_uom_qty
        pipeline = defaultdict(list)
        abiertas = self.env['sale.order'].sudo().search([('state', 'in', ('draft', 'sent')), ('client_order_ref', '=like', 'COT-%'),
                                                         '|', ('validity_date', '=', False), ('validity_date', '>=', hoy)])
        ultimas = {}
        for o in abiertas:
            if (o.partner_id.ref or '').startswith('CARGA-'):
                continue
            if o.mys_quotation_id not in ultimas or o.mys_version > ultimas[o.mys_quotation_id].mys_version:
                ultimas[o.mys_quotation_id] = o
        for o in ultimas.values():
            p = modelo.probabilidad(o)
            for l in o.order_line.filtered(lambda l: l.product_id):
                pipeline[l.product_id.id].append((l.product_uom_qty, p))
        almacen = self.env['stock.warehouse'].sudo().search([('company_id', '=', company.id)], limit=1)
        stock = {p.id: (f, r) for p, f, r in self.env['stock.quant'].sudo()._read_group(
            [('location_id', 'child_of', almacen.lot_stock_id.id)], ['product_id'], ['quantity:sum', 'reserved_quantity:sum'])}
        camino = defaultdict(float)
        for pl in self.env['purchase.order.line'].sudo().search([('order_id.state', 'in', ('purchase', 'done')),
                                                                 ('product_id', 'in', productos.ids)]):
            camino[pl.product_id.id] += max(0.0, pl.product_qty - pl.qty_received)
        # Plazo realista: lo que cada proveedor tardó de verdad en sus órdenes recibidas. Si tarda más de lo que
        # promete, la reposición usa el plazo real (pedir con el plazo prometido deja al producto sin stock).
        reales = defaultdict(list)
        for po in self.env['purchase.order'].sudo().search([('state', 'in', ('purchase', 'done')), ('effective_date', '!=', False)]):
            if po.mys_lead_time_real > 0:
                reales[po.partner_id.id].append(po.mys_lead_time_real)
        self.sudo().search([]).unlink()
        filas, alertas = [], []
        for prod in productos:
            semanas = ventas.get(prod.id, [0.0] * 13)
            diaria = sum(semanas) / 91.0
            media_sem = sum(semanas) / 13.0
            desvio = math.sqrt(sum((s - media_sem) ** 2 for s in semanas) / 12.0) / math.sqrt(7) if sum(semanas) else 0.0
            vendedor = prod.seller_ids[:1]
            prometido = vendedor.delay or company.mys_lead_time_defecto
            historial = reales.get(vendedor.partner_id.id)
            real = sum(historial) / len(historial) if historial else 0.0
            lt = max(prometido, math.ceil(real)) if real else prometido
            fisico, reservado = stock.get(prod.id, (0.0, 0.0))
            disponible = fisico - reservado
            posicion = disponible + camino[prod.id]
            clase = prod.mys_clase_abc or 'C'
            costo = prod.standard_price or vendedor.price or prod.lst_price * 0.6
            r = politica_reposicion(demanda_diaria=diaria, desvio_diario=desvio, pipeline=pipeline.get(prod.id, []),
                                    lead_time=lt, revision=company.mys_dias_revision, clase=clase, costo_unitario=costo,
                                    costo_pedido=company.mys_costo_pedido, tasa_mantener_anual=company.mys_tasa_mantener,
                                    posicion=posicion, cobertura_max_dias=company.mys_cobertura_max)
            if r['sin_demanda'] and disponible <= 0:
                continue
            esperado_lt = diaria * lt + r['pipeline_esperado']
            riesgo = not r['sin_demanda'] and posicion < esperado_lt
            unidades_pipe = sum(q for q, _p in pipeline.get(prod.id, []))
            if r['sin_demanda']:
                motivo = _('Sin ventas ni cotizaciones: no reponer; evaluar liquidación (%g en stock).', disponible)
            elif r['pedir']:
                motivo = _('Posición %(pos)g ≤ mínimo %(min).0f: pedir %(q)s (cubre %(lt)g días de entrega + %(rev)s de revisión).',
                           pos=posicion, min=r['punto_pedido'], q=r['pedir'], lt=lt, rev=company.mys_dias_revision)
            else:
                motivo = _('Posición %(pos)g sobre el mínimo %(min).0f: no pedir todavía.', pos=posicion, min=r['punto_pedido'])
            if lt > prometido:
                motivo += ' ' + _('Plazo realista %(lt)s días: el proveedor promete %(p)s, pero tarda %(r).1f en promedio.',
                                  lt=lt, p=prometido, r=real)
            if r['tope_cobertura'] is not None and r['maximo'] >= r['tope_cobertura'] - 1e-6:
                motivo += ' ' + _('Máximo limitado a %s días de venta para no sobre-stockear.', company.mys_cobertura_max)
            filas.append({'product_id': prod.id, 'clase': clase, 'proveedor_id': vendedor.partner_id.id, 'lead_time': lt,
                          'demanda_diaria': diaria, 'desvio_diario': desvio, 'pipeline_unidades': unidades_pipe,
                          'pipeline_esperado': r['pipeline_esperado'],
                          'probabilidad_media': (r['pipeline_esperado'] / unidades_pipe) if unidades_pipe else 0.0,
                          'nivel_servicio': r['nivel_servicio'], 'stock_seguridad': r['stock_seguridad'],
                          'punto_pedido': r['punto_pedido'], 'lote_economico': r['lote_economico'], 'maximo': r['maximo'],
                          'disponible': disponible, 'en_camino': camino[prod.id], 'pedir': r['pedir'],
                          'costo_unitario': costo, 'inversion': r['pedir'] * costo,
                          'costo_mantener': r['maximo'] / 2.0 * r['costo_mantener_unidad_anual'],
                          'riesgo_quiebre': riesgo, 'motivo': motivo, 'calculado_en': fields.Datetime.now()})
            if riesgo and clase in ('A', 'B'):
                alertas.append((prod, posicion, esperado_lt, lt, costo))
        self.sudo().create(filas)
        if escalar:
            for prod, posicion, esperado, lt, costo in sorted(alertas, key=lambda a: a[1] - a[2])[:5]:
                self.env['mys.excepcion.operativa']._registrar(
                    'QUIEBRE_STOCK', prod.default_code,
                    _('%(sku)s (%(n)s): se espera vender %(e).1f unidades en los %(lt)g días que tarda el proveedor y solo hay '
                      '%(p)g entre disponible y en camino. Hay que reponer ya o aceptar ventas perdidas.',
                      sku=prod.default_code, n=prod.name, e=esperado, lt=lt, p=posicion),
                    impacto=max(0.0, esperado - posicion) * prod.lst_price, registro=prod, opciones='comprar_urgente,aceptar_riesgo', escalar=False)
        return {'productos': len(filas), 'pedir': sum(1 for f in filas if f['pedir']),
                'inversion': round(sum(f['inversion'] for f in filas), 2), 'riesgo_quiebre': len(alertas)}

    def action_recalcular(self):
        resumen = self.mys_calcular()
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': _('Reposición recalculada'), 'type': 'success', 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            'message': _('%(n)s productos · %(p)s por pedir · inversión S/ %(i)s · %(r)s con riesgo de quiebre.',
                         n=resumen['productos'], p=resumen['pedir'], i=_monto(resumen['inversion']), r=resumen['riesgo_quiebre'])}}

    def action_aplicar_reglas(self):
        """Guarda mín./máx. como reglas de reposición de Odoo (la persona decide cuáles)."""
        self._check_compras()
        almacen = self.env['stock.warehouse'].sudo().search([('company_id', '=', self.env.company.id)], limit=1)
        Regla = self.env['stock.warehouse.orderpoint'].sudo()
        for l in self.filtered(lambda l: l.maximo > 0):
            regla = Regla.search([('product_id', '=', l.product_id.id), ('warehouse_id', '=', almacen.id)], limit=1)
            valores = {'product_min_qty': round(l.punto_pedido), 'product_max_qty': max(round(l.maximo), round(l.punto_pedido)),
                       'trigger': 'manual'}
            if regla:
                regla.write(valores)
            else:
                Regla.create(dict(valores, product_id=l.product_id.id, warehouse_id=almacen.id,
                                  location_id=almacen.lot_stock_id.id))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': _('Reglas aplicadas'), 'type': 'success', 'message': _('%s reglas mín./máx. actualizadas.', len(self))}}

    def action_crear_compras(self):
        """Solicitudes de presupuesto en borrador, una por proveedor. Compras las revisa y confirma."""
        self._check_compras()
        por_proveedor = defaultdict(list)
        for l in self.filtered(lambda l: l.pedir > 0 and l.proveedor_id):
            por_proveedor[l.proveedor_id].append(l)
        if not por_proveedor:
            raise UserError(_('No hay productos por pedir con proveedor asignado.'))
        ordenes = self.env['purchase.order']
        for proveedor, lineas in por_proveedor.items():
            ordenes |= self.env['purchase.order'].sudo().create({
                'partner_id': proveedor.id, 'origin': _('Reposición probabilística'),
                'order_line': [(0, 0, {'product_id': l.product_id.id, 'product_qty': l.pedir}) for l in lineas]})
        return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'domain': [('id', 'in', ordenes.ids)],
                'views': [[False, 'list'], [False, 'form']], 'name': _('Solicitudes de compra sugeridas')}
