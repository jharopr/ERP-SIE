"""Tesorería: extracto bancario, conciliación bancaria, flujo de caja e indicadores operativo-financieros.

Conciliación bancaria: cada movimiento del extracto se empareja con un cobro o pago registrado (mismo monto y
sentido, referencia que coincide, fecha ±5 días). Al emparejar se registra el asiento banco ↔ cuenta transitoria
y se concilia: el saldo de la cuenta 104 queda igual al del banco. Lo que no se identifica se escala.
"""
import base64
import csv
import io
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class Extracto(models.Model):
    _name = 'mys.extracto.bancario'
    _description = 'Extracto bancario importado'
    _inherit = ['mail.thread']
    _order = 'fecha desc'

    name = fields.Char(required=True)
    journal_id = fields.Many2one('account.journal', 'Banco', domain=[('type', '=', 'bank')], required=True)
    fecha = fields.Date(required=True, default=fields.Date.context_today)
    archivo = fields.Binary('CSV del banco (fecha;descripcion;referencia;monto)')
    linea_ids = fields.One2many('mys.extracto.linea', 'extracto_id', 'Movimientos')
    conciliados = fields.Integer(compute='_compute_resumen')
    pendientes = fields.Integer(compute='_compute_resumen')
    saldo_extracto = fields.Float('Suma del extracto', compute='_compute_resumen')

    def _compute_resumen(self):
        for e in self:
            e.conciliados = len(e.linea_ids.filtered(lambda l: l.estado == 'conciliado'))
            e.pendientes = len(e.linea_ids) - e.conciliados
            e.saldo_extracto = sum(e.linea_ids.mapped('monto'))

    def _check_finanzas(self):
        if not (self.env.user.has_group('mys_erp.group_mys_finanzas') or self.env.su):
            raise AccessError(_('Solo Contabilidad y finanzas concilia bancos.'))

    def action_importar(self):
        self._check_finanzas()
        for e in self:
            if not e.archivo:
                raise UserError(_('Adjunte el CSV del banco.'))
            texto = base64.b64decode(e.archivo).decode('utf-8-sig')
            filas = list(csv.DictReader(io.StringIO(texto), delimiter=';'))
            e.linea_ids.filtered(lambda l: l.estado != 'conciliado').unlink()
            e.write({'linea_ids': [(0, 0, {'fecha': f['fecha'], 'descripcion': f['descripcion'], 'referencia': f.get('referencia', ''),
                                           'monto': float(f['monto'])}) for f in filas]})
        return True

    def action_conciliar(self):
        """Empareja automáticamente y registra el asiento de conciliación. Devuelve cuántos quedaron pendientes."""
        self._check_finanzas()
        Payment = self.env['account.payment'].sudo()
        for e in self:
            usados = set(self.env['mys.extracto.linea'].sudo().search([('payment_id', '!=', False)]).mapped('payment_id').ids)
            for l in e.linea_ids.filtered(lambda l: l.estado != 'conciliado'):
                tipo = 'inbound' if l.monto > 0 else 'outbound'
                candidatos = Payment.search([('state', 'in', ('in_process', 'paid')), ('journal_id', '=', e.journal_id.id),
                                             ('payment_type', '=', tipo), ('amount', '=', abs(l.monto)),
                                             ('date', '>=', l.fecha - timedelta(days=5)), ('date', '<=', l.fecha + timedelta(days=5))])
                candidatos = candidatos.filtered(lambda p: p.id not in usados)
                ref = (l.referencia or '').upper()
                preferido = candidatos.filtered(lambda p: ref and any(
                    t and t.upper().replace(' ', '') in ref.replace(' ', '') for t in [p.memo, p.name] + [
                        (inv.name or '').split(' ', 1)[-1] for inv in (p.invoice_ids | p.reconciled_invoice_ids | p.reconciled_bill_ids)]))
                pago = (preferido or candidatos)[:1] if len(preferido) == 1 or len(candidatos) == 1 else Payment
                if not pago:
                    l.estado = 'sin_identificar'
                    self.env['mys.excepcion.operativa']._registrar(
                        'BANCO_SIN_IDENTIFICAR', '%s · %s' % (e.name, l.descripcion),
                        _('El banco registra %(m).2f el %(f)s («%(d)s», ref. %(r)s) y no hay cobro ni pago registrado que '
                          'coincida. Identificar al cliente/proveedor antes de cerrar el mes.', m=l.monto,
                          f=fields.Date.to_string(l.fecha), d=l.descripcion, r=l.referencia or '—'),
                        impacto=abs(l.monto), registro=e, opciones='registrar_cobro,devolver')
                    continue
                l._mys_registrar(pago)
                usados.add(pago.id)
            e.message_post(body=_('Conciliación: %s conciliados, %s pendientes.', e.conciliados, e.pendientes))
        return True


class ExtractoLinea(models.Model):
    _name = 'mys.extracto.linea'
    _description = 'Movimiento del extracto bancario'
    _order = 'fecha, id'

    extracto_id = fields.Many2one('mys.extracto.bancario', required=True, ondelete='cascade')
    fecha = fields.Date(required=True)
    descripcion = fields.Char()
    referencia = fields.Char()
    monto = fields.Float('Monto (+ingreso / −egreso)', required=True)
    estado = fields.Selection([('pendiente', 'Pendiente'), ('conciliado', 'Conciliado'), ('sin_identificar', 'Sin identificar')],
                              default='pendiente')
    payment_id = fields.Many2one('account.payment', 'Cobro / pago', readonly=True)
    move_id = fields.Many2one('account.move', 'Asiento de conciliación', readonly=True)

    @api.depends('fecha', 'descripcion', 'monto')
    def _compute_display_name(self):
        for l in self:
            l.display_name = '%s · %s · S/ %s' % (l.fecha.strftime('%d/%m/%Y') if l.fecha else '', l.descripcion or _('Movimiento'),
                                                  '{:,.2f}'.format(l.monto or 0.0))

    def _mys_registrar(self, pago):
        """Banco 104 contra la cuenta transitoria del cobro/pago, y conciliación de esa transitoria."""
        self.ensure_one()
        transitoria = pago.outstanding_account_id
        banco = self.extracto_id.journal_id.default_account_id
        monto = abs(self.monto)
        entra = self.monto > 0
        move = self.env['account.move'].sudo().with_context(mys_asiento_sistema=True).create({
            'move_type': 'entry', 'journal_id': self.extracto_id.journal_id.id, 'date': self.fecha,
            'ref': _('Conciliación bancaria · %s', self.descripcion),
            'line_ids': [(0, 0, {'account_id': banco.id, 'name': self.descripcion, 'debit': monto if entra else 0.0,
                                 'credit': 0.0 if entra else monto, 'partner_id': pago.partner_id.id}),
                         (0, 0, {'account_id': transitoria.id, 'name': self.descripcion, 'debit': 0.0 if entra else monto,
                                 'credit': monto if entra else 0.0, 'partner_id': pago.partner_id.id})]})
        move.action_post()
        (move.line_ids | pago.move_id.line_ids).filtered(
            lambda ml: ml.account_id == transitoria and not ml.reconciled).reconcile()
        self.write({'estado': 'conciliado', 'payment_id': pago.id, 'move_id': move.id})


class Indicadores(models.AbstractModel):
    _name = 'mys.indicadores'
    _description = 'Flujo de caja e indicadores operativo-financieros'

    def _saldo(self, prefijos):
        dominio = [('parent_state', '=', 'posted'), ('company_id', '=', self.env.company.id)]
        lineas = self.env['account.move.line'].sudo()._read_group(dominio, ['account_id'], ['balance:sum'])
        return sum(b for cuenta, b in lineas if any(cuenta.code.startswith(p) for p in prefijos))

    @api.model
    def flujo_caja(self, semanas=6):
        """Saldo en caja y bancos + cobros esperados − pagos esperados, por semana (proyección)."""
        hoy = fields.Date.context_today(self)
        diarios = self.env['account.journal'].sudo().search([('type', 'in', ('bank', 'cash')), ('company_id', '=', self.env.company.id)])
        cuentas = diarios.mapped('default_account_id')
        saldo = sum(b for _c, b in self.env['account.move.line'].sudo()._read_group(
            [('account_id', 'in', cuentas.ids), ('parent_state', '=', 'posted')], ['account_id'], ['balance:sum']))
        cajas = [{'desde': hoy + timedelta(days=7 * i), 'cobros': 0.0, 'pagos': 0.0} for i in range(semanas)]
        vencido = {'cobros': 0.0, 'pagos': 0.0}
        abiertas = self.env['account.move.line'].sudo().search([
            ('parent_state', '=', 'posted'), ('reconciled', '=', False), ('amount_residual', '!=', 0),
            ('account_id.account_type', 'in', ('asset_receivable', 'liability_payable')), ('company_id', '=', self.env.company.id)])
        for l in abiertas:
            clave = 'cobros' if l.account_id.account_type == 'asset_receivable' else 'pagos'
            fecha = l.date_maturity or l.date
            monto = abs(l.amount_residual)
            if fecha < hoy:
                vencido[clave] += monto
                continue
            i = (fecha - hoy).days // 7
            if i < semanas:
                cajas[i][clave] += monto
        comprometido = 0.0
        for po in self.env['purchase.order'].sudo().search([('state', 'in', ('purchase', 'done')), ('invoice_status', '!=', 'invoiced')]):
            pendiente = sum((l.product_qty - l.qty_invoiced) * l.price_unit * 1.18 for l in po.order_line if not l.display_type)
            if pendiente <= 0.01:
                continue
            dias = max(po.payment_term_id.line_ids.mapped('nb_days') or [0])
            fecha = (po.date_planned or fields.Datetime.now()).date() + timedelta(days=dias)
            i = max(0, (fecha - hoy).days // 7)
            comprometido += pendiente
            if i < semanas:
                cajas[i]['pagos'] += pendiente
        acumulado = saldo
        for c in cajas:
            acumulado += c['cobros'] - c['pagos']
            c.update(saldo_final=round(acumulado, 2), cobros=round(c['cobros'], 2), pagos=round(c['pagos'], 2),
                     desde=fields.Date.to_string(c['desde']))
        negativas = [c['desde'] for c in cajas if c['saldo_final'] < 0]
        return {'saldo_caja_bancos': round(saldo, 2), 'semanas': cajas,
                'vencido': {k: round(v, 2) for k, v in vencido.items()}, 'compras_comprometidas': round(comprometido, 2),
                'alerta': _('La caja quedaría negativa la semana del %s.', negativas[0]) if negativas else False}

    @api.model
    def kpis(self):
        hoy = fields.Date.context_today(self)
        hace90 = hoy - timedelta(days=90)
        POs = self.env['purchase.order'].sudo()
        cerradas = POs.search([('state', 'in', ('purchase', 'done')), ('mys_estado_recepcion', '=', 'completa')])
        abiertas = POs.search([('state', 'in', ('purchase', 'done')), ('mys_estado_recepcion', '!=', 'completa')])
        ahora = fields.Datetime.now()
        edades = [(ahora - (po.date_approve or po.date_order)).total_seconds() / 86400 for po in abiertas]
        lt_cerradas = [po.mys_lead_time_real for po in cerradas if po.mys_lead_time_real]
        todas = lt_cerradas + edades
        salidas = self.env['stock.picking'].sudo().search([('picking_type_code', '=', 'outgoing'), ('state', '=', 'done'),
                                                           ('date_done', '>=', hace90)])
        inventario = self._saldo(['20'])
        costo_ventas = self._saldo(['69'])
        ventas = -self._saldo(['70'])
        compras = sum(self.env['account.move'].sudo().search([('move_type', '=', 'in_invoice'), ('state', '=', 'posted'),
                                                                ('invoice_date', '>=', hace90)]).mapped('amount_untaxed'))
        cxc, cxp = self._saldo(['12']), -self._saldo(['42'])
        dio = inventario / (costo_ventas / 90) if costo_ventas > 0 else None
        dso = cxc / (ventas * 1.18 / 90) if ventas > 0 else None
        dpo = cxp / (compras * 1.18 / 90) if compras > 0 else None
        svl = sum(self.env['stock.valuation.layer'].sudo().search([('company_id', '=', self.env.company.id)]).mapped('value'))
        r = lambda v, d=1: round(v, d) if v is not None else None
        return {
            'tiempo_reposicion': {
                'promedio_solo_recibidas_dias': r(sum(lt_cerradas) / len(lt_cerradas)) if lt_cerradas else None,
                'ordenes_recibidas': len(lt_cerradas), 'ordenes_pendientes': len(abiertas),
                'pendiente_mas_antigua_dias': r(max(edades)) if edades else None,
                'promedio_incluyendo_pendientes_dias': r(sum(todas) / len(todas)) if todas else None,
                'atrasadas': len(abiertas.filtered(lambda p: p.mys_dias_atraso > 0)),
                'nota': _('El promedio de solo las recibidas baja aunque haya órdenes aprobadas sin llegar; por eso se '
                          'muestra también incluyendo las pendientes con los días que ya llevan.')},
            'entregas_90d': {'total': len(salidas), 'a_tiempo': len(salidas.filtered('mys_a_tiempo')),
                             'porcentaje_a_tiempo': r(100.0 * len(salidas.filtered('mys_a_tiempo')) / len(salidas)) if salidas else None},
            'inventario_contable': r(inventario, 2), 'inventario_kardex': r(svl, 2),
            'diferencia_inventario_vs_contabilidad': r(inventario - svl, 2),
            'cuentas_por_cobrar': r(cxc, 2), 'cuentas_por_pagar': r(cxp, 2),
            'dias_inventario': r(dio), 'dias_cobro': r(dso), 'dias_pago': r(dpo),
            'ciclo_caja_dias': r(dio + dso - dpo) if None not in (dio, dso, dpo) else None,
        }

    # ------------------------------------------------------------------ Vista general: indicadores estratégicos
    @api.model
    def estrategicos(self, rol):
        """Tablero del dueño: pocos indicadores por área (comercial, finanzas, abastecimiento, logística y decisiones),
        cada uno con su comparación, su estado y el módulo donde se gestiona. Cada rol ve las áreas que le sirven."""
        hoy = fields.Date.context_today(self)
        soles = lambda v: 'S/ {:,.2f}'.format(v or 0.0)
        dt = fields.Datetime.to_datetime
        SO, M = self.env['sale.order'].sudo(), self.env['account.move'].sudo()
        meses = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
        largos = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre',
                  'noviembre', 'diciembre']

        def inicio_mes(d, atras=0):
            y, m = d.year, d.month - atras
            while m <= 0:
                m, y = m + 12, y - 1
            return d.replace(year=y, month=m, day=1)

        def ventas(desde, hasta):
            return sum(SO.search([('state', '=', 'sale'), ('date_order', '>=', dt(desde)), ('date_order', '<', dt(hasta))])
                       .filtered(lambda o: not (o.partner_id.ref or '').startswith('CARGA-')).mapped('amount_untaxed'))

        def estado_por(valor, bien, atencion, mayor_es_mejor=True):
            if valor is None:
                return 'neutro'
            if not mayor_es_mejor:
                valor, bien, atencion = -valor, -bien, -atencion
            return 'bien' if valor >= bien else 'atencion' if valor >= atencion else 'critico'

        filas = []

        def agregar(area, roles, titulo, valor, detalle, estado, nav, serie=None):
            if rol in roles:
                filas.append({'area': area, 'titulo': titulo, 'valor': valor, 'detalle': detalle, 'estado': estado, 'nav': nav,
                              'serie': serie or []})

        COM, FIN, ABA, LOG = 'Comercial', 'Finanzas', 'Abastecimiento', 'Logística'
        # --- Comercial
        mes, mes_ant = inicio_mes(hoy), inicio_mes(hoy, 1)
        actual = ventas(mes, hoy + timedelta(days=1))
        tramo = ventas(mes_ant, mes_ant + timedelta(days=hoy.day))
        var = 100 * (actual - tramo) / tramo if tramo else None
        serie = []
        for i in range(6, 0, -1):
            a, b = inicio_mes(hoy, i), inicio_mes(hoy, i - 1)
            serie.append({'etiqueta': '%s %s' % (meses[a.month - 1], a.year), 'valor': round(ventas(a, b), 2), 'texto': soles(ventas(a, b))})
        agregar(COM, ('GERENCIA', 'VENTAS', 'FINANZAS'), _('Ventas del mes (sin IGV)'), soles(actual),
                (_('%(s)s%(p).1f %% frente al mismo tramo de %(m)s (%(v)s)', s='+' if var >= 0 else '', p=var,
                   m=largos[mes_ant.month - 1], v=soles(tramo)) if var is not None else _('Sin ventas el mes anterior')),
                'neutro' if var is None else 'bien' if var >= 0 else 'atencion' if var >= -10 else 'critico', 'sales', serie)
        reales = SO.search([('name', 'not like', 'SIM-ABAST-%'), ('create_date', '>=', dt(hoy - timedelta(days=90)))])
        reales = reales.filtered(lambda o: not (o.partner_id.ref or '').startswith('CARGA-'))
        ganadas = len(reales.filtered(lambda o: o.state == 'sale'))
        conversion = 100.0 * ganadas / len(reales) if reales else None
        agregar(COM, ('GERENCIA', 'VENTAS', 'FINANZAS'), _('Conversión de cotizaciones (90 días)'),
                '{:.1f} %'.format(conversion) if conversion is not None else '—',
                _('%(g)s ventas de %(t)s cotizaciones', g=ganadas, t=len(reales)), estado_por(conversion, 50, 30), 'quotes')
        abiertas = SO.search([('state', 'in', ('draft', 'sent')), ('name', 'not like', 'SIM-ABAST-%')])
        vigentes = abiertas.filtered(lambda o: not o.validity_date or o.validity_date >= hoy)
        agregar(COM, ('GERENCIA', 'VENTAS'), _('Cotizaciones abiertas'), soles(sum(vigentes.mapped('amount_total'))),
                _('%(v)s vigentes de %(t)s por cerrar', v=len(vigentes), t=len(abiertas)), 'neutro', 'quotes')
        # --- Finanzas
        ops = self.env['mys.ops.api'].sudo()
        ini, ini_ant = inicio_mes(hoy, 1), inicio_mes(hoy, 2)
        r_act, r_ant = ops._ventas_periodo(ini, mes)[0], ops._ventas_periodo(ini_ant, ini)[0]
        m_act, m_ant = r_act['margen_bruto_pct'], r_ant['margen_bruto_pct']
        por_cien = 100 * r_act['utilidad_bruta'] / r_act['ventas'] if r_act['ventas'] else 0
        agregar(FIN, ('GERENCIA', 'FINANZAS'), _('Margen bruto de %s', largos[ini.month - 1]),
                '{:.1f} %'.format(m_act) if m_act is not None else '—',
                _('%(a).1f %% en %(m)s · S/ %(c).2f de utilidad bruta por cada S/ 100', a=m_ant or 0, m=largos[ini_ant.month - 1],
                  c=por_cien), 'neutro' if None in (m_act, m_ant) else 'bien' if m_act >= m_ant else 'atencion' if m_act >= m_ant - 3
                else 'critico', 'books')
        presupuesto = self.env['mys.presupuesto'].sudo().comparar()
        meta = next((f for f in presupuesto.get('estado_de_resultados_presupuestado', [])
                     if f.get('presupuesto') is not None and f['concepto'].startswith('Ventas')), None)
        if meta:
            agregar(FIN, ('GERENCIA', 'FINANZAS'), _('Ventas frente al presupuesto'), '{:.1f} %'.format(meta['avance_pct'] or 0),
                    _('%(r)s de %(m)s · lo esperado a la fecha es %(e)s', r=soles(meta['real']), m=soles(meta['presupuesto']),
                      e=soles(meta['referencia'])),
                    'bien' if meta['desviacion'] >= 0 else 'atencion' if meta['desviacion_pct'] >= -10 else 'critico', 'budget')
        caja = self.flujo_caja(6)
        minimo = min([caja['saldo_caja_bancos']] + [w['saldo_final'] for w in caja['semanas']])
        agregar(FIN, ('GERENCIA', 'FINANZAS'), _('Caja y bancos hoy'), soles(caja['saldo_caja_bancos']),
                _('Saldo mínimo proyectado en 6 semanas: %s', soles(minimo)),
                'critico' if minimo < 0 else 'atencion' if minimo < 0.2 * caja['saldo_caja_bancos'] else 'bien', 'bank')
        por_facturar = SO.search([('state', '=', 'sale'), ('invoice_status', '=', 'to invoice'), ('name', 'not like', 'SIM-ABAST-%')])
        por_facturar = por_facturar.filtered(lambda o: not (o.partner_id.ref or '').startswith('CARGA-'))
        listas = por_facturar.filtered(lambda o: o.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state == 'done')
                                       and not o.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing'
                                                                      and p.state not in ('done', 'cancel')))
        agregar(FIN, ('GERENCIA', 'FINANZAS'), _('Ventas por facturar'), soles(sum(por_facturar.mapped('amount_total'))),
                _('%(n)s ventas; %(l)s ya entregadas y sin factura', n=len(por_facturar), l=len(listas)),
                'critico' if listas else 'atencion' if por_facturar else 'bien', 'finance')
        pagar = M.search([('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('amount_residual', '>', 0),
                          ('invoice_date_due', '<=', hoy + timedelta(days=7))])
        cobrar_vencido = M.search([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('amount_residual', '>', 0),
                                   ('invoice_date_due', '<', hoy)])
        agregar(FIN, ('GERENCIA', 'FINANZAS'), _('Por pagar en 7 días'), soles(sum(pagar.mapped('amount_residual'))),
                _('%(n)s comprobante(s) · cobros vencidos %(c)s', n=len(pagar), c=soles(sum(cobrar_vencido.mapped('amount_residual')))),
                'atencion' if pagar.filtered(lambda m: m.invoice_date_due < hoy) or cobrar_vencido else 'neutro', 'finance')
        # --- Abastecimiento
        Repo = self.env['mys.reposicion.linea'].sudo()
        riesgo, pedir = Repo.search_count([('riesgo_quiebre', '=', True)]), Repo.search_count([('pedir', '>', 0)])
        agregar(ABA, ('GERENCIA', 'COMPRAS', 'ALMACEN'), _('Productos en riesgo de quiebre'), str(riesgo),
                _('%s productos por pedir según la reposición', pedir), 'critico' if riesgo > 5 else 'atencion' if riesgo else 'bien', 'replenish')
        k = self.kpis()
        t = k['tiempo_reposicion']
        agregar(ABA, ('GERENCIA', 'COMPRAS'), _('Compras atrasadas'), str(t['atrasadas']),
                _('de %(p)s por recibir · reposición promedio %(d)s días', p=t['ordenes_pendientes'],
                  d=t['promedio_incluyendo_pendientes_dias'] if t['promedio_incluyendo_pendientes_dias'] is not None else '—'),
                'atencion' if t['atrasadas'] else 'bien', 'purchases')
        # --- Logística
        e = k['entregas_90d']
        agregar(LOG, ('GERENCIA', 'ALMACEN', 'VENTAS'), _('Entregas a tiempo (90 días)'),
                '{:.1f} %'.format(e['porcentaje_a_tiempo']) if e['porcentaje_a_tiempo'] is not None else '—',
                _('%(a)s de %(t)s despachos', a=e['a_tiempo'], t=e['total']), estado_por(e['porcentaje_a_tiempo'], 95, 85), 'routes')
        P = self.env['stock.picking'].sudo()
        pendientes = P.search_count([('picking_type_code', '=', 'outgoing'), ('state', 'in', ('confirmed', 'waiting', 'assigned'))])
        esperando = P.search_count([('picking_type_code', '=', 'outgoing'), ('state', 'in', ('confirmed', 'waiting'))])
        agregar(LOG, ('GERENCIA', 'ALMACEN', 'VENTAS'), _('Despachos por entregar'), str(pendientes),
                _('%s esperando stock', esperando), 'atencion' if esperando else 'neutro', 'warehouse')
        conteos = self.env['stock.quant'].sudo().search([('inventory_quantity_set', '=', True), ('location_id.usage', '=', 'internal')])
        difieren = len(conteos.filtered(lambda q: q.inventory_quantity != q.quantity))
        agregar(LOG, ('GERENCIA', 'ALMACEN'), _('Conteos con diferencia'), str(difieren),
                _('de %s conteos por validar', len(conteos)), 'atencion' if difieren else 'bien', 'inventory')
        # --- Decisiones del dueño
        excs = self.env['mys.excepcion.operativa'].sudo().search([('estado', 'in', ('abierta', 'escalada'))])
        escaladas = excs.filtered(lambda x: x.estado == 'escalada')
        agregar(_('Decisiones'), ('GERENCIA',), _('Excepciones por decidir'), str(len(excs)),
                _('%(m)s en juego · %(e)s escaladas a ti', m=soles(sum(excs.mapped('impacto'))), e=len(escaladas)),
                'critico' if escaladas else 'atencion' if excs else 'bien', 'exceptions')
        orden = [COM, FIN, ABA, LOG, _('Decisiones')]
        return {'fecha': hoy.strftime('%d/%m/%Y'),
                'areas': [{'area': a, 'indicadores': [f for f in filas if f['area'] == a]} for a in orden
                          if any(f['area'] == a for f in filas)]}
