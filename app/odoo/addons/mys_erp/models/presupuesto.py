"""Presupuesto maestro mensual y su comparación con lo real (Finanzas gerenciales, Semana 14).

Cada concepto se mapea al estado financiero que afecta, a su cuenta del PCGE y al proceso que entrega el dato real:

    Estado de resultados presupuestado
        ventas ............ 70 Ventas ................ Comercial (pedidos confirmados, sin IGV)
        utilidad_bruta .... 70 − 69 Costo de ventas .. Inventario (costo del producto vendido)
        gastos ............ 62 a 68 Gastos ........... Administración (gastos contabilizados)
        utilidad operativa = utilidad bruta − gastos (derivada)
    Presupuesto de compras
        compras ........... 60 Compras → 20 y 42 ..... Compras (órdenes confirmadas, sin IGV)
    Presupuesto de caja (estado de flujos de efectivo, NIC 7)
        cobros ............ 10 contra 12 ............. Tesorería (abonos confirmados por el banco)
        pagos ............. 42 / 6x contra 10 ........ Tesorería (cargos confirmados por el banco)
        flujo neto = cobros − pagos (derivado)

La persona fija las metas (Gerencia o Finanzas); el agente solo compara y explica. En el mes en curso, ventas, utilidad
bruta y cobros se comparan con lo esperado a la fecha (meta × días transcurridos / días del mes); compras, gastos y
pagos no ocurren de forma pareja y se comparan con el total del mes.
"""
import calendar
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

CONCEPTOS = [('ventas', 'Ventas (sin IGV)'), ('utilidad_bruta', 'Utilidad bruta'), ('gastos', 'Gastos operativos'),
             ('compras', 'Compras (sin IGV)'), ('cobros', 'Cobros de clientes'), ('pagos', 'Pagos (proveedores y gastos)')]
# concepto: (estado o presupuesto, cuenta PCGE, proceso que da el dato real, ¿más es mejor?, ¿se prorratea en el mes?)
MAPA = {
    'ventas': ('Estado de resultados', '70 Ventas', 'Comercial', True, True),
    'utilidad_bruta': ('Estado de resultados', '70 Ventas − 69 Costo de ventas', 'Inventario', True, True),
    'gastos': ('Estado de resultados', '62 a 68 Gastos operativos', 'Administración', False, False),
    'compras': ('Presupuesto de compras', '60 Compras (luego 20 Mercaderías y 42 Cuentas por pagar)', 'Compras', False, False),
    'cobros': ('Presupuesto de caja', '10 Efectivo contra 12 Cuentas por cobrar', 'Tesorería', True, True),
    'pagos': ('Presupuesto de caja', '42 Cuentas por pagar y gastos contra 10 Efectivo', 'Tesorería', False, False),
}
TOLERANCIA = 10.0   # % de desviación desfavorable a partir del cual el agente de Finanzas emite una alerta
_MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre',
          'diciembre']


class Presupuesto(models.Model):
    _name = 'mys.presupuesto'
    _description = 'Presupuesto mensual por concepto'
    _order = 'mes desc, concepto'

    mes = fields.Date('Mes', required=True, help='Se guarda como el primer día del mes.')
    concepto = fields.Selection(CONCEPTOS, required=True)
    monto = fields.Monetary('Presupuesto', required=True, currency_field='currency_id')
    nota = fields.Char('Supuesto')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    estado_financiero = fields.Char('Estado que afecta', compute='_compute_mapa')
    cuenta = fields.Char('Cuenta PCGE', compute='_compute_mapa')
    proceso = fields.Char('Proceso que da el dato real', compute='_compute_mapa')
    real = fields.Monetary('Real', compute='_compute_real', currency_field='currency_id')
    desviacion = fields.Monetary('Desviación', compute='_compute_real', currency_field='currency_id',
                                 help='Real menos presupuesto. En el mes en curso, ventas, utilidad bruta y cobros se comparan '
                                      'con lo esperado a la fecha.')
    desviacion_pct = fields.Float('Desviación %', compute='_compute_real', digits=(16, 1))

    _sql_constraints = [('mes_concepto_unico', 'unique(company_id, mes, concepto)', 'Ya hay un presupuesto para ese concepto y mes.')]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('mes'):
                vals['mes'] = fields.Date.to_date(vals['mes']).replace(day=1)
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('mes'):
            vals['mes'] = fields.Date.to_date(vals['mes']).replace(day=1)
        return super().write(vals)

    @api.constrains('monto')
    def _check_monto(self):
        if any(p.monto < 0 for p in self):
            raise ValidationError(_('El presupuesto no puede ser negativo.'))

    @api.depends('mes', 'concepto')
    def _compute_display_name(self):
        nombres = dict(CONCEPTOS)
        for p in self:
            p.display_name = '%s · %s %s' % (nombres.get(p.concepto, ''), _MESES[p.mes.month - 1], p.mes.year) if p.mes else ''

    @api.depends('concepto')
    def _compute_mapa(self):
        for p in self:
            estado, cuenta, proceso = MAPA.get(p.concepto, ('', '', ''))[:3]
            p.estado_financiero, p.cuenta, p.proceso = estado, cuenta, proceso

    def _compute_real(self):
        hoy = fields.Date.context_today(self)
        for p in self:
            p.real = p.desviacion = p.desviacion_pct = 0.0
            if not (p.mes and p.concepto):
                continue
            desde, hasta = self._rango(p.mes, hoy)
            p.real = self._real(p.concepto, desde, hasta)
            dias = calendar.monthrange(p.mes.year, p.mes.month)[1]
            referencia = p.monto
            if MAPA[p.concepto][4] and p.mes <= hoy < p.mes + timedelta(days=dias):   # mes en curso: lo esperado a la fecha
                referencia = p.monto * ((hoy - p.mes).days + 1) / dias
            p.desviacion = p.real - referencia
            p.desviacion_pct = 100.0 * p.desviacion / referencia if referencia else 0.0

    # ------------------------------------------------------------------ cálculo de lo real
    @api.model
    def _rango(self, mes, hoy):
        fin = mes.replace(day=calendar.monthrange(mes.year, mes.month)[1]) + timedelta(days=1)
        return mes, min(fin, hoy + timedelta(days=1))

    @api.model
    def _real(self, concepto, desde, hasta):
        """Lo real del concepto entre desde (incluido) y hasta (excluido), con la misma regla del agente de Finanzas."""
        if desde >= hasta:
            return 0.0
        if concepto in ('ventas', 'utilidad_bruta'):
            r = self.env['mys.ops.api'].sudo()._ventas_periodo(desde, hasta)[0]
            return r['ventas'] if concepto == 'ventas' else r['utilidad_bruta']
        if concepto == 'compras':
            ordenes = self.env['purchase.order'].sudo().search([('state', 'in', ('purchase', 'done'))])
            return round(sum(o.amount_untaxed for o in ordenes
                             if desde <= (o.date_approve or o.date_order).date() < hasta), 2)
        if concepto == 'gastos':
            lineas = self.env['account.move.line'].sudo().search([('parent_state', '=', 'posted'), ('account_id.code', '=like', '6%'),
                                                                   ('date', '>=', desde), ('date', '<', hasta)])
            return round(sum(l.balance for l in lineas if (l.account_id.code or '')[:2] not in ('60', '61', '69')), 2)
        caja = self.env['mys.ops.api'].sudo()._caja_periodo(desde, hasta)
        if concepto == 'cobros':
            return caja['cobros_clientes']
        return round(-(caja['pagos_proveedores'] + caja['otros_pagos_operativos'] + caja['impuestos_pagados']), 2) or 0.0

    # ------------------------------------------------------------------ comparación para el agente, alertas y tablero
    @api.model
    def comparar(self, mes=None):
        """Presupuesto frente a lo real de un mes ('AAAA-MM'; vacío = mes en curso), agrupado como en los estados
        financieros, con desviación, estado y lectura."""
        hoy = fields.Date.context_today(self)
        if mes:
            try:
                inicio = fields.Date.to_date('%s-01' % mes[:7])
            except ValueError:
                return {'error': _('Indica el mes como AAAA-MM.')}
        else:
            inicio = hoy.replace(day=1)
        dias_mes = calendar.monthrange(inicio.year, inicio.month)[1]
        en_curso = inicio <= hoy < inicio + timedelta(days=dias_mes)
        if inicio > hoy:
            return {'error': _('Ese mes aún no empieza.')}
        transcurridos = (hoy - inicio).days + 1 if en_curso else dias_mes
        desde, hasta = self._rango(inicio, hoy)
        metas = {p.concepto: p for p in self.sudo().search([('mes', '=', inicio), ('company_id', '=', self.env.company.id)])}
        nombres = dict(CONCEPTOS)
        filas = {}
        for clave, _n in CONCEPTOS:
            estado_fin, cuenta, proceso, mas_es_mejor, prorratea = MAPA[clave]
            real = round(self._real(clave, desde, hasta), 2) or 0.0
            p = metas.get(clave)
            fila = {'concepto': nombres[clave], 'estado_financiero': estado_fin, 'cuenta_pcge': cuenta, 'proceso': proceso,
                    'real': real, 'presupuesto': None, 'estado': _('sin presupuesto'), 'alerta': False}
            if p:
                meta = p.monto
                referencia = meta * transcurridos / dias_mes if (en_curso and prorratea) else meta
                desv = real - referencia
                pct = 100.0 * desv / referencia if referencia else 0.0
                favorable = desv >= 0 if mas_es_mejor else desv <= 0
                if en_curso and not prorratea:
                    estado = _('excedido') if real > meta else _('dentro del presupuesto')
                    alerta = real > meta
                else:
                    estado = _('favorable') if favorable else (_('desfavorable') if abs(pct) > TOLERANCIA else _('dentro de la tolerancia'))
                    alerta = not favorable and abs(pct) > TOLERANCIA
                fila.update(presupuesto=round(meta, 2), avance_pct=round(100.0 * real / meta, 1) if meta else None,
                            comparado_con=_('lo esperado a la fecha') if (en_curso and prorratea) else _('el total del mes'),
                            referencia=round(referencia, 2), desviacion=round(desv, 2), desviacion_pct=round(pct, 1),
                            estado=estado, alerta=alerta, supuesto=p.nota or None)
                if en_curso and prorratea and transcurridos:
                    fila['proyeccion_al_cierre'] = round(real * dias_mes / transcurridos, 2)
            filas[clave] = fila

        def derivada(nombre, a, b, signo=-1):
            fa, fb = filas[a], filas[b]
            d = {'concepto': nombre, 'real': round(fa['real'] + signo * fb['real'], 2)}
            if fa['presupuesto'] is not None and fb['presupuesto'] is not None:
                d['presupuesto'] = round(fa['presupuesto'] + signo * fb['presupuesto'], 2)
            return d

        lectura = []
        for f in filas.values():
            if f.get('alerta'):
                lectura.append(_('%(c)s: S/ %(r)s frente a S/ %(m)s (%(e)s, %(p)s%%).', c=f['concepto'], r='{:,.2f}'.format(f['real']),
                                 m='{:,.2f}'.format(f['referencia']), e=f['estado'], p='{:+.1f}'.format(f['desviacion_pct'])))
        if not lectura and metas:
            lectura.append(_('Ningún concepto se desvía de forma desfavorable más del %s%%.', int(TOLERANCIA)))
        return {
            'mes': '%s %s' % (_MESES[inicio.month - 1], inicio.year), 'mes_codigo': inicio.strftime('%Y-%m'),
            'en_curso': en_curso, 'dias_transcurridos': transcurridos, 'dias_del_mes': dias_mes,
            'estado_de_resultados_presupuestado': [filas['ventas'], filas['utilidad_bruta'], filas['gastos'],
                                                   derivada(_('Utilidad operativa'), 'utilidad_bruta', 'gastos')],
            'presupuesto_de_compras': [filas['compras']],
            'presupuesto_de_caja': [filas['cobros'], filas['pagos'], derivada(_('Flujo neto de caja'), 'cobros', 'pagos')],
            'alertas': [f['concepto'] for f in filas.values() if f.get('alerta')],
            'lectura': lectura or [_('No hay presupuesto cargado para este mes.')],
            'meses_con_presupuesto': sorted({p.mes.strftime('%Y-%m') for p in self.sudo().search([])}, reverse=True)[:12],
            'regla': _('Las metas las fija Gerencia o Finanzas en «Presupuesto»; el agente solo compara. Una desviación '
                       'desfavorable mayor al %s %% genera una alerta para Finanzas. En el mes en curso, ventas, utilidad bruta y '
                       'cobros se comparan con lo esperado a la fecha; compras, gastos y pagos, con el total del mes.', int(TOLERANCIA)),
        }
