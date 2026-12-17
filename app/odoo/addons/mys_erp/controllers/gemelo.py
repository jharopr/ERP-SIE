from odoo import http
from odoo.http import request


class GemeloControlador(http.Controller):
    """Datos vivos del gemelo digital. Solo lectura y cálculo: ninguna ruta mueve mercadería."""

    @http.route('/mys/gemelo', type='json', auth='user')
    def estado(self):
        return request.env['mys.gemelo'].estado()

    @http.route('/mys/gemelo/recorrido', type='json', auth='user')
    def recorrido(self, picking_ids):
        return request.env['mys.gemelo'].recorrido(picking_ids)

    @http.route('/mys/gemelo/simular', type='json', auth='user')
    def simular(self, product_id, ubicacion):
        return request.env['mys.gemelo'].simular(product_id, ubicacion)

    @http.route('/mys/gemelo/propuesta', type='json', auth='user')
    def propuesta(self):
        return request.env['mys.gemelo'].propuesta()
