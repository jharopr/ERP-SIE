"""Gemelo digital del local: une el plano 3D (static/gemelo/plano.json) con el stock vivo de Odoo.

- estado(): qué hay en cada bloque ahora, cuánto ocupa y qué requiere atención.
- recorrido(): camino más corto del recolector para una o varias entregas (Dijkstra + orden de visita).
- simular(): qué pasaría al mover un producto a otra ubicación (cabe o no, metros que ahorra). No mueve nada.
- propuesta(): reacomodo que respeta la rotación (ABC) y la capacidad física de cada bloque. No mueve nada.

Mover mercadería sigue siendo una transferencia que Almacén valida; este modelo solo lee y calcula.
"""
import functools
import json
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools import file_open

from .algoritmos import dijkstra, camino, ordenar_paradas

VOLUMEN_SIN_DATO = 0.002      # m³ por unidad cuando el producto no tiene volumen registrado (supuesto declarado)
METROS_POR_MINUTO = 50        # caminando con carga, escalera incluida (supuesto)
MINUTOS_POR_LINEA = 1.0       # ubicar, contar y separar cada producto (supuesto)
LLENO, EXCEDIDO = 85, 100     # % de ocupación


@functools.lru_cache(maxsize=1)
def plano():
    with file_open('mys_erp/static/gemelo/plano.json', 'r') as f:
        datos = json.load(f)
    grafo = defaultdict(list)
    for a, b, metros in datos['tramos']:
        grafo[a].append((b, metros))
        grafo[b].append((a, metros))
    racks = {r: dijkstra(grafo, r) for r in [*datos['bloques'], 'DESPACHO']}
    return {'grafo': grafo, 'rutas': racks, 'ubicaciones': datos['ubicaciones'], 'bloques': datos['bloques'], 'nodos': datos['nodos']}


def metros(a, b):
    return plano()['rutas'][a][0].get(b, 0.0)


def rack_de(codigo):
    """Bloque del plano al que pertenece una ubicación de Odoo; sin código, la zona de recepción."""
    u = plano()['ubicaciones'].get(codigo or '')
    return u['rack'] if u else 'RECEPCION'


class Gemelo(models.AbstractModel):
    _name = 'mys.gemelo'
    _description = 'Gemelo digital del local'

    def _permitir(self):
        u = self.env.user
        if not (self.env.su or any(u.has_group('mys_erp.' + g) for g in ('group_mys_almacen', 'group_mys_compras', 'group_mys_manager'))):
            raise AccessError(_('El gemelo digital es para Almacén, Compras y Gerencia.'))

    def _stock(self):
        """{código de ubicación: [(producto, cantidad, reservado)]} en una sola consulta agrupada."""
        almacen = self.env['stock.warehouse'].sudo().search([('company_id', '=', self.env.company.id)], limit=1)
        grupos = self.env['stock.quant'].sudo()._read_group(
            [('location_id', 'child_of', almacen.lot_stock_id.id), ('quantity', '>', 0)],
            ['location_id', 'product_id'], ['quantity:sum', 'reserved_quantity:sum'])
        self.env['product.product'].sudo().browse({p.id for _l, p, _q, _r in grupos}).fetch(
            ['default_code', 'name', 'volume', 'weight', 'mys_clase_abc', 'mys_antiguedad_dias', 'mys_dias_salida', 'mys_ubicacion_id'])
        salida = defaultdict(list)
        conocidas = plano()['ubicaciones']
        for loc, prod, cant, reservado in grupos:
            salida[loc.mys_codigo if loc.mys_codigo in conocidas else 'RECEPCION'].append((prod, cant, reservado))
        return salida

    @staticmethod
    def _volumen(prod):
        return prod.volume or VOLUMEN_SIN_DATO

    @api.model
    def estado(self):
        self._permitir()
        ubicaciones, alertas, sin_volumen = {}, [], set()
        stock, total, unidades = self._stock(), 0.0, 0.0
        for codigo, u in plano()['ubicaciones'].items():
            productos, m3 = [], 0.0
            for prod, cant, reservado in stock.get(codigo, []):
                v = cant * self._volumen(prod)
                m3 += v
                unidades += cant
                if not prod.volume:
                    sin_volumen.add(prod.id)
                productos.append({'id': prod.id, 'sku': prod.default_code, 'nombre': prod.name, 'cantidad': cant, 'reservado': reservado,
                                  'm3': round(v, 3), 'clase': prod.mys_clase_abc or 'C', 'antiguedad': prod.mys_antiguedad_dias,
                                  'dias_salida': prod.mys_dias_salida, 'fuera_de_zona': bool(prod.mys_ubicacion_id) and prod.mys_ubicacion_id.mys_codigo != codigo})
            total += m3
            pct = round(100 * m3 / u['capacidad_m3'], 1) if u['capacidad_m3'] else 0
            ubicaciones[codigo] = {'m3': round(m3, 2), 'ocupacion': pct, 'productos': sorted(productos, key=lambda p: -p['m3']),
                                   'antiguedad': max([p['antiguedad'] for p in productos], default=0)}
        capacidad = {c: u['capacidad_m3'] for c, u in plano()['ubicaciones'].items() if c != 'RECEPCION'}
        excedidas = sorted((c for c in capacidad if ubicaciones[c]['ocupacion'] > EXCEDIDO), key=lambda c: -ubicaciones[c]['ocupacion'])
        if excedidas:
            alertas.append({'nivel': 'alta', 'codigo': excedidas[0], 'texto': _(
                '%(n)s ubicaciones tienen más volumen del que cabe: %(l)s.', n=len(excedidas), l=', '.join(excedidas[:6]))})
        if ubicaciones['RECEPCION']['productos']:
            alertas.append({'nivel': 'media', 'codigo': 'RECEPCION', 'texto': _(
                '%s productos tienen stock sin ubicación codificada: hay que ubicarlos.', len(ubicaciones['RECEPCION']['productos']))})
        if sin_volumen:
            alertas.append({'nivel': 'baja', 'codigo': False, 'texto': _(
                '%(n)s productos no tienen volumen registrado; se asume %(v)s m³ por unidad.', n=len(sin_volumen), v=VOLUMEN_SIN_DATO)})
        equipo = self.env['maintenance.equipment'].sudo().search([('mys_codigo', '=', 'ACT-TRI-01')], limit=1)
        trimoto = equipo._mys_evaluar() if equipo else {}
        if trimoto and not trimoto['disponible']:
            alertas.insert(0, {'nivel': 'alta', 'codigo': 'TRIMOTO', 'texto': _('La trimoto no puede salir: %s', trimoto['motivo'])})
        pickings = self.env['stock.picking'].sudo().search(
            [('picking_type_code', '=', 'outgoing'), ('state', 'in', ('assigned', 'confirmed', 'waiting'))], order='scheduled_date', limit=30)
        por_piso = {p: round(100 * sum(ubicaciones[c]['m3'] for c in capacidad if plano()['ubicaciones'][c]['piso'] == p)
                             / sum(v for c, v in capacidad.items() if plano()['ubicaciones'][c]['piso'] == p), 1) for p in (1, 2)}
        return {'leido': fields.Datetime.to_string(fields.Datetime.context_timestamp(self, fields.Datetime.now())), 'ubicaciones': ubicaciones,
                'resumen': {'m3': round(total, 1), 'capacidad_m3': round(sum(capacidad.values()), 1), 'unidades': unidades,
                            'ocupacion': round(100 * total / sum(capacidad.values()), 1), 'por_piso': por_piso, 'excedidas': len(excedidas)},
                'alertas': alertas, 'trimoto': {k: trimoto.get(k) for k in ('codigo', 'activo', 'disponible', 'motivo')},
                'entregas': [{'id': p.id, 'nombre': p.name, 'venta': p.sale_id.name or p.origin, 'cliente': p.partner_id.name,
                              'lista': p.state == 'assigned', 'lineas': len(p.move_ids),
                              'domicilio': p.sale_id.mys_modalidad_entrega == 'domicilio'} for p in pickings]}

    @api.model
    def recorrido(self, picking_ids):
        """Orden de recojo y camino por los pasillos, saliendo y volviendo a la mesa de despacho."""
        self._permitir()
        pickings = self.env['stock.picking'].sudo().browse([int(i) for i in picking_ids]).exists().filtered(
            lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel'))
        if not pickings:
            raise UserError(_('Esa entrega ya no está pendiente.'))
        recojo, faltantes = defaultdict(list), []
        for move in pickings.move_ids:
            reservado = 0.0
            for ml in move.move_line_ids.filtered(lambda m: m.quantity):
                codigo = ml.location_id.mys_codigo if ml.location_id.mys_codigo in plano()['ubicaciones'] else 'RECEPCION'
                recojo[rack_de(codigo)].append({'ubicacion': codigo, 'sku': move.product_id.default_code, 'nombre': move.product_id.name,
                                                'cantidad': ml.quantity, 'entrega': move.picking_id.name})
                reservado += ml.quantity
            if reservado < move.product_uom_qty:
                faltantes.append({'sku': move.product_id.default_code, 'nombre': move.product_id.name, 'falta': move.product_uom_qty - reservado})
        if not recojo:
            return {'paradas': [], 'camino': [], 'metros': 0, 'minutos': 0, 'faltantes': faltantes}
        puntos = ['DESPACHO', *recojo]
        dist = {(a, b): metros(a, b) for a in puntos for b in puntos}
        orden = ordenar_paradas('DESPACHO', list(recojo), dist)
        nodos = [orden[0]]
        for a, b in zip(orden, orden[1:]):
            nodos += camino(plano()['rutas'][a][1], a, b)[1:]
        largo = sum(dist[a, b] for a, b in zip(orden, orden[1:]))
        lineas = sum(len(v) for v in recojo.values())
        return {'paradas': [{'n': i + 1, 'rack': r, 'piso': plano()['bloques'][r]['piso'], 'sala': plano()['bloques'][r]['sala'],
                             'items': sorted(recojo[r], key=lambda x: x['ubicacion'])} for i, r in enumerate(orden[1:-1])],
                'camino': nodos, 'metros': round(largo, 1), 'minutos': round(largo / METROS_POR_MINUTO + lineas * MINUTOS_POR_LINEA, 1),
                'faltantes': faltantes, 'entregas': pickings.mapped('name')}

    def _visitas(self, dias=90):
        """Cuántas veces se fue a buscar cada producto (líneas de venta entregadas o confirmadas) en el periodo."""
        desde = fields.Datetime.now() - timedelta(days=dias)
        return {p.id: n for p, n in self.env['sale.order.line'].sudo()._read_group(
            [('order_id.state', '=', 'sale'), ('order_id.date_order', '>=', desde), ('product_id', '!=', False)], ['product_id'], ['__count'])}

    @api.model
    def simular(self, product_id, ubicacion):
        self._permitir()
        destino = plano()['ubicaciones'].get(ubicacion)
        if not destino:
            raise UserError(_('Esa ubicación no está en el plano.'))
        prod = self.env['product.product'].sudo().browse(int(product_id)).exists()
        if not prod:
            raise UserError(_('El producto ya no existe.'))
        stock = self._stock()
        actual = [(c, cant) for c, filas in stock.items() for p, cant, _r in filas if p == prod]
        v = self._volumen(prod)
        mover = sum(cant for c, cant in actual if c != ubicacion) * v
        ocupado = sum(cant * self._volumen(p) for p, cant, _r in stock.get(ubicacion, []))
        final = round(100 * (ocupado + mover) / destino['capacidad_m3'], 1)
        visitas = self._visitas().get(prod.id, 0)
        antes = max([metros('DESPACHO', rack_de(c)) for c, _n in actual], default=0)
        despues = metros('DESPACHO', destino['rack'])
        return {'sku': prod.default_code, 'nombre': prod.name, 'desde': [c for c, _n in actual], 'hacia': ubicacion, 'm3': round(mover, 2),
                'ocupacion_final': final, 'cabe': final <= EXCEDIDO, 'visitas_90d': visitas, 'metros_antes': round(antes * 2, 1),
                'metros_despues': round(despues * 2, 1), 'ahorro_90d': round((antes - despues) * 2 * visitas, 1)}

    @api.model
    def asignar(self, filas):
        """Ubicación para cada producto. filas = [(id, clase, m³)] ya ordenadas por importancia.

        Va a la ubicación más cercana de su zona donde todavía cabe. Si su zona está llena, a la más cercana libre de
        otra zona; si nada alcanza, a la de mayor espacio libre. Antes se repartía por turno, sin mirar el volumen.
        """
        zonas = {z: sorted((c for c in plano()['ubicaciones'] if c.startswith(z + '-')),
                           key=lambda c: (metros('DESPACHO', rack_de(c)), c)) for z in 'ABC'}
        libre = {c: plano()['ubicaciones'][c]['capacidad_m3'] for cs in zonas.values() for c in cs}
        preferencia = {'A': 'ABC', 'B': 'BCA', 'C': 'CBA'}
        salida = {}
        for pid, clase, m3 in filas:
            candidatas = [c for z in preferencia[clase] for c in zonas[z]]
            destino = next((c for c in candidatas if libre[c] >= m3), None) or max(libre, key=libre.get)
            libre[destino] -= m3
            salida[pid] = destino
        return salida

    @api.model
    def propuesta(self):
        """Compara el reparto actual con uno que respeta rotación y capacidad."""
        self._permitir()
        stock, visitas = self._stock(), self._visitas()
        por_prod, donde, clase = defaultdict(float), defaultdict(set), {}
        for codigo, filas in stock.items():
            for p, cant, _r in filas:
                por_prod[p.id] += cant * self._volumen(p)
                donde[p.id].add(codigo)
                clase[p.id] = p.mys_clase_abc or 'C'
        # A igual rotación, primero lo más voluminoso: así lo chico rellena los huecos y nada se queda sin sitio.
        orden = sorted(por_prod, key=lambda i: (clase[i], -visitas.get(i, 0), -por_prod[i]))
        nuevo = self.asignar([(i, clase[i], por_prod[i]) for i in orden])
        caps = plano()['ubicaciones']

        uso_hoy, uso_nuevo = defaultdict(float), defaultdict(float)
        for codigo, filas in stock.items():
            for p, cant, _r in filas:
                uso_hoy[codigo] += cant * self._volumen(p)
        for i, c in nuevo.items():
            uso_nuevo[c] += por_prod[i]

        def medir(asignacion, uso):
            return {'excedidas': sum(1 for c, m in uso.items() if c != 'RECEPCION' and m > caps[c]['capacidad_m3'] + 1e-6),
                    'metros_90d': round(sum(2 * max(metros('DESPACHO', rack_de(c)) for c in codigos) * visitas.get(i, 0) for i, codigos in asignacion.items()), 0)}
        return {'actual': medir(donde, uso_hoy), 'propuesto': medir({i: {c} for i, c in nuevo.items()}, uso_nuevo),
                'movimientos': sum(1 for i, c in nuevo.items() if donde[i] != {c}), 'productos': len(nuevo),
                'visitas_90d': sum(visitas.get(i, 0) for i in nuevo)}


class StockLocationGemelo(models.Model):
    _inherit = 'stock.location'

    @api.model
    def mys_aplicar_plano(self):
        """Copia a Odoo los metros reales del plano (antes eran valores fijos por zona)."""
        n = 0
        for loc in self.sudo().search([('mys_codigo', 'in', list(plano()['ubicaciones']))]):
            m = round(metros('DESPACHO', rack_de(loc.mys_codigo)), 1)
            if abs(loc.mys_distancia_m - m) > .01:
                loc.mys_distancia_m = m
                n += 1
        return n
