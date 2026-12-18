"""Almacén: ubicaciones codificadas, clasificación ABC y ubicación según rotación (slotting).

Código de ubicación ZONA-RACK-NIVEL (p. ej. A-01-2), con código de barras igual al código. La zona A está
en el primer piso, junto a la puerta de despacho, y guarda lo que más se vende; la B y la C están en el segundo piso
y la C, al fondo, guarda lo que casi no rota. El plano y la capacidad de cada bloque salen de static/gemelo/plano.json.
"""
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .algoritmos import clasificar_abc
from .gemelo import VOLUMEN_SIN_DATO

ZONAS = [('A', 'A · alta rotación (1.er piso, junto a despacho)'), ('B', 'B · rotación media (2.º piso)'), ('C', 'C · baja rotación (2.º piso, fondo)')]


class StockLocation(models.Model):
    _inherit = 'stock.location'

    mys_zona = fields.Selection(ZONAS, 'Zona MYS', index=True)
    mys_codigo = fields.Char('Código de ubicación', index=True, help='ZONA-RACK-NIVEL, también impreso como código de barras.')
    mys_distancia_m = fields.Float('Metros desde despacho', help='Recorrido a pie desde la zona de despacho.')


class ProductProduct(models.Model):
    _inherit = 'product.product'

    mys_clase_abc = fields.Selection([('A', 'A'), ('B', 'B'), ('C', 'C')], 'Clase ABC', readonly=True, index=True)
    mys_valor_vendido_90 = fields.Float('Ventas 90 días (S/)', readonly=True)
    mys_ubicacion_id = fields.Many2one('stock.location', 'Ubicación asignada', readonly=True)
    mys_codigo_ubicacion = fields.Char(related='mys_ubicacion_id.mys_codigo', string='Dónde está')
    mys_ultimo_ingreso = fields.Date('Último ingreso al almacén', readonly=True)
    mys_antiguedad_dias = fields.Integer('Antigüedad del stock (días)', readonly=True)
    mys_dias_salida = fields.Float('Tiempo estimado de salida (días)', readonly=True,
                                   help='Días que tardaría en venderse el stock disponible al ritmo de los últimos 90 días.')
    mys_slotting_fecha = fields.Datetime('Clasificado el', readonly=True)

    @api.model
    def mys_recalcular_slotting(self, dias=90):
        """ABC por valor vendido, ubicación por zona, antigüedad y tiempo de salida. Devuelve reubicaciones sugeridas."""
        if not (self.env.user.has_group('mys_erp.group_mys_almacen') or self.env.user.has_group('mys_erp.group_mys_manager')
                or self.env.su):
            raise AccessError(_('Solo Almacén o el gerente reorganizan ubicaciones.'))
        datos = self.mys_rotacion(dias)
        productos = self.sudo().search([('default_code', 'in', [p['sku'] for p in datos['productos']])])
        por_sku = {p.default_code: p for p in productos}
        clases = clasificar_abc({p['sku']: p['vendidas'] * p['precio'] for p in datos['productos']})
        almacen = self.env['stock.warehouse'].sudo().search([('company_id', '=', self.env.company.id)], limit=1)
        ubicaciones = {l.mys_codigo: l for l in self.env['stock.location'].sudo().search([
            ('mys_zona', '!=', False), ('location_id', 'child_of', almacen.lot_stock_id.id)])}
        ingresos = {}
        for move in self.env['stock.move'].sudo().search([('state', '=', 'done'), ('picking_code', '=', 'incoming'),
                                                          ('product_id', 'in', productos.ids)], order='date desc'):
            ingresos.setdefault(move.product_id.id, fields.Datetime.context_timestamp(self, move.date).date())
        hoy = fields.Date.context_today(self)
        reubicar = []
        Putaway = self.env['stock.putaway.rule'].sudo()
        filas = sorted(datos['productos'], key=lambda p: (-p['vendidas'] * p['precio'],
                                                          -por_sku[p['sku']].qty_available * por_sku[p['sku']].volume if p['sku'] in por_sku else 0))
        # Cada producto va a la ubicación más cercana de su zona donde cabe (capacidad medida en el plano del local).
        destinos = self.env['mys.gemelo'].asignar([
            (f['sku'], clases[f['sku']], por_sku[f['sku']].qty_available * (por_sku[f['sku']].volume or VOLUMEN_SIN_DATO))
            for f in filas if f['sku'] in por_sku])
        for fila in filas:
            prod = por_sku.get(fila['sku'])
            if not prod:
                continue
            clase = clases[fila['sku']]
            destino = ubicaciones.get(destinos[fila['sku']]) or almacen.lot_stock_id
            ingreso = ingresos.get(prod.id)
            ritmo = fila['vendidas'] / float(datos['dias'])
            prod.write({'mys_clase_abc': clase, 'mys_valor_vendido_90': fila['vendidas'] * fila['precio'],
                        'mys_ubicacion_id': destino.id, 'mys_ultimo_ingreso': ingreso,
                        'mys_antiguedad_dias': max((hoy - ingreso).days, 0) if ingreso else 0,
                        'mys_dias_salida': round(fila['disponible'] / ritmo, 1) if ritmo > 0 else 0.0,
                        'mys_slotting_fecha': fields.Datetime.now()})
            regla = Putaway.search([('product_id', '=', prod.id), ('location_in_id', '=', almacen.lot_stock_id.id)], limit=1)
            if regla:
                regla.location_out_id = destino.id
            else:
                Putaway.create({'product_id': prod.id, 'location_in_id': almacen.lot_stock_id.id, 'location_out_id': destino.id})
            mal_ubicado = self.env['stock.quant'].sudo().search([('product_id', '=', prod.id), ('quantity', '>', 0),
                                                                 ('location_id', 'child_of', almacen.lot_stock_id.id),
                                                                 ('location_id', '!=', destino.id)])
            for q in mal_ubicado:
                reubicar.append({'sku': fila['sku'], 'clase': clase, 'desde': q.location_id.mys_codigo or q.location_id.name,
                                 'hacia': destino.mys_codigo, 'cantidad': q.quantity - q.reserved_quantity})
        return {'clases': {c: sum(1 for v in clases.values() if v == c) for c in 'ABC'},
                'reubicaciones': [r for r in reubicar if r['cantidad'] > 0]}

    def action_mys_slotting(self):
        resultado = self.mys_recalcular_slotting()
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': _('Ubicaciones recalculadas'), 'type': 'success', 'sticky': False,
            'message': _('A: %(a)s · B: %(b)s · C: %(c)s productos. Reubicaciones sugeridas: %(r)s.',
                         a=resultado['clases']['A'], b=resultado['clases']['B'], c=resultado['clases']['C'],
                         r=len(resultado['reubicaciones']))}}

    @api.model
    def mys_crear_reubicacion(self):
        """Transferencia interna en borrador con las reubicaciones sugeridas. Almacén la valida al moverlas."""
        resultado = self.mys_recalcular_slotting()
        if not resultado['reubicaciones']:
            raise UserError(_('Todo el stock ya está en su zona.'))
        almacen = self.env['stock.warehouse'].sudo().search([('company_id', '=', self.env.company.id)], limit=1)
        Loc = self.env['stock.location'].sudo()
        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': almacen.int_type_id.id, 'location_id': almacen.lot_stock_id.id,
            'location_dest_id': almacen.lot_stock_id.id, 'origin': _('Reubicación por rotación')})
        for r in resultado['reubicaciones']:
            prod = self.sudo().search([('default_code', '=', r['sku'])], limit=1)
            origen = Loc.search([('mys_codigo', '=', r['desde'])], limit=1) or almacen.lot_stock_id
            destino = Loc.search([('mys_codigo', '=', r['hacia'])], limit=1)
            self.env['stock.move'].sudo().create({
                'name': _('Reubicar %s a %s', r['sku'], r['hacia']), 'picking_id': picking.id, 'product_id': prod.id,
                'product_uom_qty': r['cantidad'], 'product_uom': prod.uom_id.id,
                'location_id': origen.id, 'location_dest_id': destino.id})
        picking.action_confirm()
        return {'type': 'ir.actions.act_window', 'res_model': 'stock.picking', 'res_id': picking.id, 'views': [[False, 'form']]}
