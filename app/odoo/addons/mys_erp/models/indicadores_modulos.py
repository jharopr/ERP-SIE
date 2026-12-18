"""Indicadores de cada módulo: la franja de indicadores sobre las listas, el resumen por módulo de la Vista general
y la paginación de 20 en 20.

Cada lista con muchos registros muestra 3 o 4 indicadores fundamentales. Al hacer clic en uno se filtra la lista con
su dominio. La franja aparece solo si la acción trae `mys_kpi` en el contexto y el modelo coincide (así no se cuela en
listas abiertas desde un registro).
"""
from datetime import datetime, time, timedelta

from odoo import api, fields, models, _

PAGINA = 20
# clave de la franja → modelo de la lista y dominio base de la acción (para que las cifras coincidan con la lista)
KPI_LISTAS = {
    'inventario': ('product.template', [('is_storable', '=', True)]),
    'almacen': ('product.product', [('is_storable', '=', True)]),
    'leads': ('crm.lead', [('type', '=', 'lead')]),
    'cotizaciones': ('sale.order', ['|', ('client_order_ref', '=like', 'COT-%'), ('client_order_ref', '=', False),
                                    ('state', '!=', 'sale'), ('mys_confirmed_at', '=', False)]),
    'compras': ('purchase.order', []),
    'facturas': ('account.move', [('move_type', 'in', ('out_invoice', 'out_refund'))]),
    'reposicion': ('mys.reposicion.linea', []),
    'excepciones': ('mys.excepcion.operativa', []),
}


def _soles(v):
    return 'S/ {:,.2f}'.format(v or 0.0)


def _n(v):
    return '{:,}'.format(int(v or 0))


class IndicadoresModulos(models.AbstractModel):
    _inherit = 'mys.indicadores'

    # ------------------------------------------------------------------ paginación
    @api.model
    def _mys_paginar(self):
        """Todas las listas del módulo cargan de 20 en 20 (Odoo usa el límite de la acción)."""
        ids = self.env['ir.model.data'].sudo().search([('module', '=', 'mys_erp'),
                                                        ('model', '=', 'ir.actions.act_window')]).mapped('res_id')
        self.env['ir.actions.act_window'].sudo().browse(ids).exists().write({'limit': PAGINA})

    # ------------------------------------------------------------------ franja de indicadores de las listas
    @api.model
    def kpis_lista(self, clave, modelo):
        definicion = KPI_LISTAS.get(clave)
        if not definicion or definicion[0] != modelo:
            return []
        hoy = fields.Date.context_today(self)
        return getattr(self, '_kpi_' + clave)(hoy, definicion[1])

    def _item(self, clave, titulo, valor, detalle, estado='neutro', dominio=None):
        return {'clave': clave, 'titulo': titulo, 'valor': valor, 'detalle': detalle, 'estado': estado,
                'dominio': str(dominio) if dominio else False}

    @staticmethod
    def _desde(fecha):
        return fields.Datetime.to_string(datetime.combine(fecha, time.min))

    def _kpi_inventario(self, hoy, base):
        T = self.env['product.template'].sudo()
        total = T.search_count(base)
        con_stock = [('qty_available', '>', 0)]
        con = T.search_count(base + con_stock)
        productos = self.env['product.product'].sudo().search([('is_storable', '=', True), ('qty_available', '>', 0)])
        valor = sum(p.qty_available * p.standard_price for p in productos)
        unidades = sum(productos.mapped('qty_available'))
        lineas = self.env['mys.reposicion.linea'].sudo().search([('pedir', '>', 0)])
        plantillas = lineas.mapped('product_id.product_tmpl_id').ids
        riesgo = len(lineas.filtered('riesgo_quiebre'))
        return [
            self._item('con', _('Productos con stock'), _n(con), _('de %(t)s productos · %(u)s unidades', t=_n(total), u=_n(unidades)),
                       dominio=con_stock),
            self._item('valor', _('Valor del inventario'), _soles(valor), _('stock × costo unitario')),
            self._item('sin', _('Sin stock'), _n(total - con), _('no se pueden vender hoy'),
                       'atencion' if total - con else 'bien', [('qty_available', '<=', 0)]),
            self._item('reponer', _('Por reponer'), _n(len(plantillas)), _('%s con riesgo de quiebre', riesgo),
                       'critico' if riesgo else ('atencion' if plantillas else 'bien'), [('id', 'in', plantillas)]),
        ]

    def _kpi_almacen(self, hoy, base):
        P = self.env['product.product'].sudo()
        con_stock = [('qty_available', '>', 0)]
        productos = P.search(base + con_stock)
        todos = P.search(base)
        vendido = sum(todos.mapped('mys_valor_vendido_90'))
        clase_a = todos.filtered(lambda p: p.mys_clase_abc == 'A')
        part = 100.0 * sum(clase_a.mapped('mys_valor_vendido_90')) / vendido if vendido else 0.0
        sin_ubicacion = productos.filtered(lambda p: not p.mys_ubicacion_id)
        antiguos = productos.filtered(lambda p: p.mys_antiguedad_dias > 180)
        return [
            self._item('con', _('Productos en almacén'), _n(len(productos)), _('%s unidades en stock', _n(sum(productos.mapped('qty_available')))),
                       dominio=con_stock),
            self._item('a', _('Clase A'), _n(len(clase_a)), _('%.1f %% de las ventas de 90 días', part), dominio=[('mys_clase_abc', '=', 'A')]),
            self._item('sin_ubicacion', _('Sin ubicación asignada'), _n(len(sin_ubicacion)), _('con stock y sin código de ubicación'),
                       'atencion' if sin_ubicacion else 'bien', con_stock + [('mys_ubicacion_id', '=', False)]),
            self._item('antiguo', _('Más de 180 días en almacén'), _n(len(antiguos)), _('candidatos a liquidar'),
                       'atencion' if antiguos else 'bien', con_stock + [('mys_antiguedad_dias', '>', 180)]),
        ]

    def _kpi_leads(self, hoy, base):
        L = self.env['crm.lead'].sudo()
        semana = [('create_date', '>=', self._desde(hoy - timedelta(days=7)))]
        sin_vendedor = [('user_id', '=', False)]
        reciente = [('create_date', '>=', self._desde(hoy - timedelta(days=90)))]
        creados = L.with_context(active_test=False).search_count(reciente + [('type', 'in', ('lead', 'opportunity'))])
        convertidos = L.search_count(reciente + [('type', '=', 'opportunity')])
        conversion = 100.0 * convertidos / creados if creados else None
        abiertos = L.search_count(base)
        nuevos = L.search_count(base + semana)
        sin = L.search_count(base + sin_vendedor)
        return [
            self._item('abiertos', _('Leads por calificar'), _n(abiertos), _('aún no pasan a oportunidad')),
            self._item('nuevos', _('Nuevos en 7 días'), _n(nuevos), _('entraron esta semana'), dominio=semana),
            self._item('sin_vendedor', _('Sin vendedor asignado'), _n(sin), _('nadie los está atendiendo'),
                       'atencion' if sin else 'bien', sin_vendedor),
            self._item('conversion', _('Conversión a oportunidad'), '{:.1f} %'.format(conversion) if conversion is not None else '—',
                       _('%(c)s de %(t)s en 90 días', c=convertidos, t=creados)),
        ]

    def _kpi_cotizaciones(self, hoy, base):
        S = self.env['sale.order'].sudo()
        abiertas_d = [('state', 'in', ('draft', 'sent'))]
        abiertas = S.search(base + abiertas_d)
        por_vencer_d = abiertas_d + [('validity_date', '>=', fields.Date.to_string(hoy)),
                                     ('validity_date', '<=', fields.Date.to_string(hoy + timedelta(days=7)))]
        vencidas_d = abiertas_d + [('validity_date', '<', fields.Date.to_string(hoy))]
        por_vencer, vencidas = S.search(base + por_vencer_d), S.search(base + vencidas_d)
        return [
            self._item('abiertas', _('Cotizaciones abiertas'), _n(len(abiertas)), _soles(sum(abiertas.mapped('amount_total'))), dominio=abiertas_d),
            self._item('por_vencer', _('Vencen en 7 días'), _n(len(por_vencer)), _soles(sum(por_vencer.mapped('amount_total'))),
                       'atencion' if por_vencer else 'bien', por_vencer_d),
            self._item('vencidas', _('Vencidas sin cerrar'), _n(len(vencidas)), _soles(sum(vencidas.mapped('amount_total'))),
                       'critico' if vencidas else 'bien', vencidas_d),
        ]

    def _kpi_compras(self, hoy, base):
        O = self.env['purchase.order'].sudo()
        por_recibir_d = [('state', 'in', ('purchase', 'done')), ('receipt_status', 'in', ('pending', 'partial'))]
        atrasadas_d = por_recibir_d + [('date_planned', '<', fields.Datetime.to_string(datetime.combine(hoy, time.min)))]
        facturar_d = [('state', 'in', ('purchase', 'done')), ('invoice_status', '=', 'to invoice')]
        mes_d = [('state', 'in', ('purchase', 'done')), ('date_approve', '>=', self._desde(hoy.replace(day=1)))]
        por_recibir, atrasadas = O.search(base + por_recibir_d), O.search(base + atrasadas_d)
        facturar, mes = O.search(base + facturar_d), O.search(base + mes_d)
        return [
            self._item('por_recibir', _('Por recibir'), _n(len(por_recibir)), _soles(sum(por_recibir.mapped('amount_total'))), dominio=por_recibir_d),
            self._item('atrasadas', _('Atrasadas'), _n(len(atrasadas)), _('pasó la fecha prevista de llegada'),
                       'critico' if atrasadas else 'bien', atrasadas_d),
            self._item('facturar', _('Sin comprobante del proveedor'), _n(len(facturar)), _soles(sum(facturar.mapped('amount_total'))),
                       'atencion' if facturar else 'bien', facturar_d),
            self._item('mes', _('Comprado en el mes'), _soles(sum(mes.mapped('amount_untaxed'))), _('%s órdenes, sin IGV', len(mes)), dominio=mes_d),
        ]

    def _kpi_facturas(self, hoy, base):
        M = self.env['account.move'].sudo()
        cobrar_d = [('state', '=', 'posted'), ('move_type', '=', 'out_invoice'), ('payment_state', 'in', ('not_paid', 'partial'))]
        vencidas_d = cobrar_d + [('invoice_date_due', '<', fields.Date.to_string(hoy))]
        mes_d = [('state', '=', 'posted'), ('invoice_date', '>=', fields.Date.to_string(hoy.replace(day=1)))]
        borrador_d = [('state', '=', 'draft')]
        cobrar, vencidas = M.search(base + cobrar_d), M.search(base + vencidas_d)
        mes, borradores = M.search(base + mes_d), M.search_count(base + borrador_d)
        return [
            self._item('cobrar', _('Por cobrar'), _soles(sum(cobrar.mapped('amount_residual'))), _('%s comprobantes con saldo', len(cobrar)),
                       dominio=cobrar_d),
            self._item('vencidas', _('Cobros vencidos'), _soles(sum(vencidas.mapped('amount_residual'))), _('%s comprobantes', len(vencidas)),
                       'critico' if vencidas else 'bien', vencidas_d),
            self._item('mes', _('Emitido en el mes'), _soles(sum(mes.mapped('amount_total'))), _('%s comprobantes, con IGV', len(mes)), dominio=mes_d),
            self._item('borradores', _('Borradores'), _n(borradores), _('falta emitirlos'), 'atencion' if borradores else 'bien', borrador_d),
        ]

    def _kpi_reposicion(self, hoy, base):
        R = self.env['mys.reposicion.linea'].sudo()
        pedir_d = [('pedir', '>', 0)]
        riesgo_d = [('riesgo_quiebre', '=', True)]
        a_d = pedir_d + [('clase', '=', 'A')]
        pedir = R.search(base + pedir_d)
        return [
            self._item('pedir', _('Productos por pedir'), _n(len(pedir)), _('bajo el punto de pedido'),
                       'atencion' if pedir else 'bien', pedir_d),
            self._item('riesgo', _('Riesgo de quiebre'), _n(R.search_count(base + riesgo_d)), _('se agotan antes de que llegue la compra'),
                       'critico' if R.search_count(base + riesgo_d) else 'bien', riesgo_d),
            self._item('inversion', _('Inversión sugerida'), _soles(sum(pedir.mapped('inversion'))), _('para cubrir lo que falta')),
            self._item('clase_a', _('Clase A por pedir'), _n(R.search_count(base + a_d)), _('los que más venden'), dominio=a_d),
        ]

    def _kpi_excepciones(self, hoy, base):
        E = self.env['mys.excepcion.operativa'].sudo()
        pendientes_d = [('estado', 'in', ('abierta', 'escalada'))]
        alta_d = pendientes_d + [('prioridad', '=', 'alta')]
        pendientes = E.search(base + pendientes_d)
        return [
            self._item('pendientes', _('Esperan decisión'), _n(len(pendientes)), _('abiertas o escaladas'),
                       'atencion' if pendientes else 'bien', pendientes_d),
            self._item('alta', _('Prioridad alta'), _n(E.search_count(base + alta_d)), _('resolver primero'),
                       'critico' if E.search_count(base + alta_d) else 'bien', alta_d),
            self._item('monto', _('Monto en juego'), _soles(sum(pendientes.mapped('impacto'))), _('de las pendientes')),
            self._item('escaladas', _('Escaladas al gerente'), _n(len(pendientes.filtered(lambda e: e.estado == 'escalada'))),
                       _('esperan al gerente'), dominio=[('estado', '=', 'escalada')]),
        ]

    # ------------------------------------------------------------------ resumen por módulo (Vista general)
    @api.model
    def resumen_modulos(self):
        """Una cifra y una línea por módulo del menú, para las tarjetas de acceso de la Vista general."""
        env = self.env
        hoy = fields.Date.context_today(self)
        S, M, C = env['sale.order'].sudo(), env['account.move'].sudo(), env['crm.lead'].sudo()
        r = {}

        def poner(clave, valor, detalle):
            r[clave] = {'valor': valor, 'detalle': detalle}

        poner('contacts', _n(env['res.partner'].sudo().search_count([('mys_demo', '=', True), ('supplier_rank', '=', 0)])), _('clientes'))
        poner('leads', _n(C.search_count([('type', '=', 'lead')])), _('por calificar'))
        opp = C.search([('type', '=', 'opportunity')])
        poner('crm', _n(len(opp)), _('%s en el embudo', _soles(sum(opp.mapped('expected_revenue')))))
        storable = env['product.template'].sudo().search_count([('is_storable', '=', True)])
        sin = env['product.template'].sudo().search_count([('is_storable', '=', True), ('qty_available', '<=', 0)])
        poner('inventory', _n(storable), _('%s sin stock', _n(sin)))
        cot = S.search(KPI_LISTAS['cotizaciones'][1] + [('state', 'in', ('draft', 'sent'))])
        vencidas = cot.filtered(lambda o: o.validity_date and o.validity_date < hoy)
        poner('quotes', _n(len(cot)), _('%(s)s · %(v)s vencidas', s=_soles(sum(cot.mapped('amount_total'))), v=len(vencidas)))
        poner('sales', _n(S.search_count([('client_order_ref', '=like', 'COT-%'), '|', ('state', '=', 'sale'), ('mys_confirmed_at', '!=', False)])),
              _('pedidos de cotizaciones SIE'))
        poner('catalog', _n(env['product.template'].sudo().search_count([('mys_catalogo', '=', True)])), _('productos en catálogo'))
        poner('evaluations', _n(env['mys.evaluation'].sudo().search_count([])), _('evaluaciones registradas'))
        poner('decisions', _n(env['mys.decision'].sudo().search_count([('state', '=', 'ESPERANDO_DECISION')])), _('esperan al dueño'))
        poner('trace', '—', _('bitácora por cotización'))
        exc = env['mys.excepcion.operativa'].sudo().search([('estado', 'in', ('abierta', 'escalada'))])
        poner('exceptions', _n(len(exc)), _('%s en juego', _soles(sum(exc.mapped('impacto')))))
        poner('ops', '—', _('compras, almacén y caja'))
        oc = env['purchase.order'].sudo().search([('state', 'in', ('purchase', 'done')), ('receipt_status', 'in', ('pending', 'partial'))])
        atrasadas = oc.filtered(lambda o: o.date_planned and o.date_planned.date() < hoy)
        poner('purchases', _n(len(oc)), _('por recibir · %s atrasadas', len(atrasadas)))
        R = env['mys.reposicion.linea'].sudo()
        poner('replenish', _n(R.search_count([('pedir', '>', 0)])), _('%s con riesgo de quiebre', R.search_count([('riesgo_quiebre', '=', True)])))
        abc = env['product.product'].sudo().search_count([('mys_clase_abc', '=', 'A')])
        poner('warehouse', _n(abc), _('productos clase A'))
        rutas = env['mys.hoja.ruta'].sudo().search_count([('fecha', '=', hoy)])
        poner('routes', _n(rutas), _('hojas de ruta hoy'))
        equipos = env['maintenance.equipment'].sudo().search([])
        vencidos = equipos.filtered(lambda e: e.mys_estado == 'vencido')
        poner('maintenance', _n(len(equipos)), _('%s con preventivo vencido', len(vencidos)))
        cobrar = M.search([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))])
        poner('finance', _soles(sum(cobrar.mapped('amount_residual'))), _('por cobrar'))
        pendientes = env['mys.extracto.linea'].sudo().search_count([('estado', '!=', 'conciliado')])
        poner('bank', _n(pendientes), _('movimientos por conciliar'))
        asientos = M.search_count([('state', '=', 'posted'), ('date', '>=', hoy.replace(day=1))])
        poner('books', _n(asientos), _('asientos del mes'))
        presupuesto = env['mys.presupuesto'].sudo().comparar()
        meta = next((f for f in presupuesto.get('estado_de_resultados_presupuestado', []) if f.get('presupuesto') is not None
                     and f['concepto'].startswith('Ventas')), None)
        poner('budget', '{:.1f} %'.format(meta['avance_pct']) if meta else '—', _('de la meta de ventas del mes') if meta else _('sin meta cargada'))
        return r
