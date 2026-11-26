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
