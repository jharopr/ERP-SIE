"""Abastecimiento: órdenes de compra, recepción con responsable y comprobante del proveedor (3 vías).

Flujo: OC confirmada → el proveedor sube su comprobante (imagen/PDF + datos) por un enlace privado, o
Compras lo digita → Odoo concilia OC vs recepción vs comprobante → si coincide se genera la factura de
proveedor (cuenta por pagar 4212) → Finanzas paga (banco 104) → la conciliación bancaria cierra el ciclo.
Si no coincide nace una excepción DIFERENCIA_FACTURA_PROVEEDOR que decide el gerente.
"""
import secrets
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from .formato import monto as _monto

TOL_PRECIO = 0.01      # 1 % de tolerancia en el precio unitario frente a la OC
TOL_MONTO = 0.10       # S/ 0,10 de redondeo en totales
IGV = 0.18
MAX_ADJUNTO = 5 * 1024 * 1024
TIPOS_ADJUNTO = ('image/png', 'image/jpeg', 'image/webp', 'application/pdf')


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    mys_token_proveedor = fields.Char(copy=False, groups='purchase.group_purchase_user')
    mys_token_vence = fields.Datetime(copy=False, groups='purchase.group_purchase_user')
    mys_enlace_proveedor = fields.Char('Enlace para el proveedor', compute='_compute_enlace',
                                       groups='purchase.group_purchase_user')
    mys_comprobante_ids = fields.One2many('mys.comprobante.proveedor', 'purchase_id', 'Comprobantes del proveedor')
    mys_lead_time_real = fields.Float('Tiempo real de entrega (días)', compute='_compute_tiempos', store=True)
    mys_dias_atraso = fields.Integer('Días de atraso', compute='_compute_atraso')
    mys_estado_recepcion = fields.Selection([('pendiente', 'Por recibir'), ('parcial', 'Recibida parcial'),
                                             ('completa', 'Recibida completa')], compute='_compute_tiempos', store=True)

    def _compute_enlace(self):
        base = self.env['ir.config_parameter'].sudo().get_param('web.base.url', 'http://localhost:8088')
        for po in self:
            po.mys_enlace_proveedor = ('%s/mys/proveedor/%s' % (base, po.mys_token_proveedor)) if po.mys_token_proveedor else False

    @api.depends('effective_date', 'date_approve', 'order_line.qty_received', 'order_line.product_qty', 'state')
    def _compute_tiempos(self):
        for po in self:
            inicio = po.date_approve or po.date_order
            po.mys_lead_time_real = ((po.effective_date - inicio).total_seconds() / 86400.0
                                     if po.effective_date and inicio else 0.0)
            lineas = po.order_line.filtered(lambda l: l.product_id.type == 'consu' and not l.display_type)
            recibido = sum(lineas.mapped('qty_received'))
            pedido = sum(lineas.mapped('product_qty'))
            po.mys_estado_recepcion = ('completa' if pedido and recibido >= pedido else
                                       'parcial' if recibido > 0 else 'pendiente')

    def _compute_atraso(self):
        ahora = fields.Datetime.now()
        for po in self:
            pendiente = po.state in ('purchase', 'done') and po.mys_estado_recepcion != 'completa'
            po.mys_dias_atraso = max(0, (ahora - po.date_planned).days) if pendiente and po.date_planned else 0

    def action_mys_enlace_proveedor(self):
        """Genera un enlace privado (14 días) para que el proveedor suba su comprobante."""
        self._mys_check_compras()
        for po in self:
            if po.state not in ('purchase', 'done'):
                raise UserError(_('Confirme la orden de compra antes de enviar el enlace al proveedor.'))
            po.sudo().write({'mys_token_proveedor': secrets.token_urlsafe(24),
                             'mys_token_vence': fields.Datetime.now() + timedelta(days=14)})
            po.message_post(body=_('Enlace privado para el comprobante generado (vence en 14 días).'))
        return True

    def action_mys_registrar_comprobante(self):
        """Compras digita el comprobante físico que entregó el proveedor."""
        self.ensure_one()
        self._mys_check_compras()
        comp = self.env['mys.comprobante.proveedor'].create(self._mys_valores_comprobante('digitado'))
        return {'type': 'ir.actions.act_window', 'res_model': 'mys.comprobante.proveedor', 'res_id': comp.id,
                'views': [[False, 'form']]}

    def _mys_valores_comprobante(self, origen):
        self.ensure_one()
        lineas = [(0, 0, {'purchase_line_id': l.id, 'cantidad': l.qty_received or l.product_qty, 'precio_unitario': l.price_unit})
                  for l in self.order_line if not l.display_type]
        return {'purchase_id': self.id, 'origen': origen, 'linea_ids': lineas}

    def _mys_check_compras(self):
        if not (self.env.user.has_group('mys_erp.group_mys_compras') or self.env.user.has_group('mys_erp.group_mys_manager')
                or self.env.su):
            raise AccessError(_('Solo Compras o el gerente gestionan comprobantes de proveedor.'))

    @api.model
    def _cron_mys_atrasos(self):
        """Órdenes con fecha prometida vencida y sin recibir completas → excepción ATRASO_PROVEEDOR."""
        for po in self.search([('state', 'in', ('purchase', 'done')), ('mys_estado_recepcion', '!=', 'completa'),
                               ('date_planned', '<', fields.Datetime.now() - timedelta(days=1))]):
            self.env['mys.excepcion.operativa']._registrar(
                'ATRASO_PROVEEDOR', po.name,
                _('%(prov)s debía entregar %(oc)s el %(f)s; lleva %(d)s día(s) de atraso y la recepción está %(e)s.',
                  prov=po.partner_id.name, oc=po.name, f=fields.Date.to_string(po.date_planned.date()),
                  d=po.mys_dias_atraso, e=dict(po._fields['mys_estado_recepcion'].selection)[po.mys_estado_recepcion].lower()),
                impacto=po.amount_untaxed, registro=po, opciones='esperar,buscar_otro_proveedor', escalar=False)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    mys_responsable_id = fields.Many2one('res.users', 'Recibido / entregado por', readonly=True, copy=False,
                                         help='Usuario que validó físicamente la operación en el almacén.')
    mys_validado_en = fields.Datetime('Validado el', readonly=True, copy=False)
    mys_entrega_prometida = fields.Datetime('Entrega prometida al cliente', related='sale_id.commitment_date', store=True)
    mys_a_tiempo = fields.Boolean('Entregado a tiempo', compute='_compute_a_tiempo', store=True)

    @api.depends('date_done', 'mys_entrega_prometida', 'scheduled_date', 'state')
    def _compute_a_tiempo(self):
        for p in self:
            limite = p.mys_entrega_prometida or p.scheduled_date
            p.mys_a_tiempo = bool(p.state == 'done' and p.date_done and limite and p.date_done.date() <= limite.date())

    def _action_done(self):
        resultado = super()._action_done()
        ahora = fields.Datetime.now()
        for p in self.filtered(lambda p: p.state == 'done' and not p.mys_responsable_id):
            p.sudo().write({'mys_responsable_id': self.env.uid, 'mys_validado_en': ahora})
            if p.picking_type_code == 'incoming':
                p.message_post(body=_('Mercadería recibida por %s.', self.env.user.name))
        return resultado


class ComprobanteProveedor(models.Model):
    _name = 'mys.comprobante.proveedor'
    _description = 'Comprobante de proveedor y conciliación de 3 vías'
    _inherit = ['mail.thread']
    _order = 'create_date desc'
    _rec_name = 'nombre'

    nombre = fields.Char(compute='_compute_nombre', store=True)
    purchase_id = fields.Many2one('purchase.order', 'Orden de compra', required=True, ondelete='restrict', index=True)
    partner_id = fields.Many2one(related='purchase_id.partner_id', store=True, string='Proveedor')
    currency_id = fields.Many2one(related='purchase_id.currency_id')
    tipo = fields.Selection([('01', 'Factura'), ('03', 'Boleta')], default='01', required=True, tracking=True)
    serie = fields.Char('Serie', size=4, tracking=True)
    numero = fields.Char('Número', size=8, tracking=True)
    fecha_emision = fields.Date('Fecha de emisión', default=fields.Date.context_today, tracking=True)
    fecha_vencimiento = fields.Date('Vence el', tracking=True)
    base = fields.Monetary('Base imponible declarada', tracking=True)
    igv = fields.Monetary('IGV declarado', tracking=True)
    total = fields.Monetary('Total declarado', tracking=True)
    linea_ids = fields.One2many('mys.comprobante.proveedor.linea', 'comprobante_id', 'Detalle facturado')
    adjunto = fields.Binary('Comprobante (imagen o PDF)', attachment=True)
    adjunto_nombre = fields.Char()
    origen = fields.Selection([('proveedor', 'Subido por el proveedor'), ('digitado', 'Digitado por Compras')],
                              required=True, readonly=True)
    registrado_por = fields.Many2one('res.users', default=lambda s: s.env.uid, readonly=True)
    estado = fields.Selection([('borrador', 'Por conciliar'), ('conforme', 'Conforme (3 vías OK)'),
                               ('observado', 'Observado: no coincide'), ('aprobado', 'Aprobado por el gerente'),
                               ('rechazado', 'Rechazado'), ('facturado', 'Factura registrada')],
                              default='borrador', readonly=True, tracking=True, index=True)
    resultado = fields.Text('Resultado de la conciliación', readonly=True)
    diferencia = fields.Monetary('Facturado de más', readonly=True)
    move_id = fields.Many2one('account.move', 'Factura de proveedor', readonly=True)
    excepcion_id = fields.Many2one('mys.excepcion.operativa', readonly=True)
    company_id = fields.Many2one(related='purchase_id.company_id', store=True)

    _sql_constraints = [('numero_unico', 'unique(partner_id, tipo, serie, numero)',
                         'Ese comprobante ya fue registrado para el proveedor.')]

    @api.depends('serie', 'numero', 'purchase_id')
    def _compute_nombre(self):
        for c in self:
            c.nombre = '%s-%s · %s' % (c.serie or '????', c.numero or '????????', c.purchase_id.name or '')

    @api.constrains('serie', 'numero')
    def _check_formato(self):
        for c in self:
            if c.serie and not (len(c.serie) == 4 and c.serie[0] in 'FBE' and c.serie[1:].isalnum()):
                raise ValidationError(_('La serie tiene 4 caracteres y empieza con F, B o E (p. ej. F001).'))
            if c.numero and not c.numero.isdigit():
                raise ValidationError(_('El número del comprobante solo tiene dígitos.'))

    @api.onchange('linea_ids')
    def _onchange_lineas(self):
        base = round(sum(l.cantidad * l.precio_unitario for l in self.linea_ids), 2)
        self.base, self.igv = base, round(base * IGV, 2)
        self.total = self.base + self.igv

    def _mys_lineas_conciliacion(self):
        """Compara cada línea: pedido (OC) · recibido (almacén) · facturado (comprobante)."""
        self.ensure_one()
        filas = []
        for l in self.linea_ids:
            pl = l.purchase_line_id
            filas.append({'sku': pl.product_id.default_code or pl.product_id.name, 'producto': pl.product_id.name,
                          'pedido': pl.product_qty, 'recibido': pl.qty_received, 'facturado': l.cantidad,
                          'precio_oc': pl.price_unit, 'precio_facturado': l.precio_unitario,
                          'cantidad_ok': l.cantidad <= pl.qty_received + 1e-6,
                          'precio_ok': l.precio_unitario <= pl.price_unit * (1 + TOL_PRECIO) + 1e-6})
        return filas

    def action_conciliar(self):
        """Conciliación de 3 vías. Si no coincide, crea y escala la excepción al gerente."""
        for c in self:
            if c.estado not in ('borrador', 'observado'):
                raise UserError(_('El comprobante %s ya fue conciliado.', c.nombre))
            if not (c.serie and c.numero and c.total and c.linea_ids):
                raise UserError(_('Complete serie, número, total y el detalle facturado.'))
            filas = c._mys_lineas_conciliacion()
            problemas = []
            for f in filas:
                if not f['cantidad_ok']:
                    problemas.append(_('%(sku)s: facturaron %(f)g pero el almacén recibió %(r)g (pedido %(p)g).',
                                       sku=f['sku'], f=f['facturado'], r=f['recibido'], p=f['pedido']))
                if not f['precio_ok']:
                    problemas.append(_('%(sku)s: precio facturado S/ %(pf)s mayor al de la OC S/ %(po)s.',
                                       sku=f['sku'], pf=_monto(f['precio_facturado']), po=_monto(f['precio_oc'])))
            base_calc = round(sum(f['facturado'] * f['precio_facturado'] for f in filas), 2)
            if abs(base_calc - c.base) > TOL_MONTO:
                problemas.append(_('La base declarada S/ %(b)s no coincide con el detalle S/ %(d)s.', b=_monto(c.base), d=_monto(base_calc)))
            if abs(round(c.base * IGV, 2) - c.igv) > TOL_MONTO:
                problemas.append(_('El IGV declarado S/ %(i)s no es el 18 %% de la base (S/ %(e)s).',
                                   i=_monto(c.igv), e=_monto(round(c.base * IGV, 2))))
            if abs(c.base + c.igv - c.total) > TOL_MONTO:
                problemas.append(_('El total S/ %(t)s no es base + IGV.', t=_monto(c.total)))
            justo = round(sum(min(f['facturado'], f['recibido']) * min(f['precio_facturado'], f['precio_oc']) for f in filas), 2)
            diferencia = round(max(0.0, c.base - justo) * (1 + IGV), 2)
            detalle = '\n'.join('%s · pedido %g · recibido %g · facturado %g · S/ %s (OC S/ %s)' % (
                f['sku'], f['pedido'], f['recibido'], f['facturado'], _monto(f['precio_facturado']), _monto(f['precio_oc'])) for f in filas)
            if problemas:
                texto = '\n'.join(problemas)
                c.write({'estado': 'observado', 'diferencia': diferencia,
                         'resultado': _('NO COINCIDE\n%s\n\nDetalle:\n%s', texto, detalle)})
                c.excepcion_id = self.env['mys.excepcion.operativa']._registrar(
                    'DIFERENCIA_FACTURA_PROVEEDOR', c.nombre,
                    _('%(prov)s emitió %(doc)s por S/ %(t)s para %(oc)s, pero no coincide con lo recibido:\n%(p)s\n'
                      'Si se pagara tal cual, se pagarían S/ %(d)s de más.', prov=c.partner_id.name,
                      doc='%s-%s' % (c.serie, c.numero), t=_monto(c.total), oc=c.purchase_id.name, p=texto, d=_monto(diferencia)),
                    impacto=diferencia, registro=c, opciones='registrar_solo_lo_recibido,rechazar_comprobante')
            else:
                c.write({'estado': 'conforme', 'diferencia': 0.0, 'resultado': _('COINCIDE: OC = recepción = comprobante.\n%s', detalle)})
            c.message_post(body=c.resultado.replace('\n', '<br/>'))
        return True

    def _mys_excepcion_resuelta(self, excepcion, aprobar):
        self.write({'estado': 'aprobado' if aprobar else 'rechazado'})
        self.message_post(body=_('Gerente: %s. %s', excepcion.decision, excepcion.motivo or ''))

    def action_generar_factura(self):
        """Factura de proveedor (cuenta por pagar). Si fue observada, solo por lo recibido y al precio de la OC."""
        if not (self.env.user.has_group('mys_erp.group_mys_finanzas') or self.env.user.has_group('mys_erp.group_mys_compras')
                or self.env.user.has_group('mys_erp.group_mys_manager') or self.env.su):
            raise AccessError(_('No puede registrar facturas de proveedor.'))
        for c in self:
            if c.estado not in ('conforme', 'aprobado'):
                raise UserError(_('Primero concilie el comprobante; si no coincide, debe decidir el gerente.'))
            po = c.purchase_id.sudo()
            accion = po.with_context(mys_comprobante=c.id).action_create_invoice()
            move = self.env['account.move'].sudo().browse(accion.get('res_id')) if accion.get('res_id') else \
                po.invoice_ids.filtered(lambda m: m.state == 'draft')[:1]
            if not move:
                raise UserError(_('No hay cantidades recibidas pendientes de facturar en %s.', po.name))
            doc = self.env['l10n_latam.document.type'].sudo().search([('code', '=', c.tipo), ('country_id.code', '=', 'PE')], limit=1)
            valores = {'invoice_date': c.fecha_emision, 'ref': '%s-%s' % (c.serie, c.numero),
                       'mys_comprobante_id': c.id}
            if c.fecha_vencimiento:
                valores['invoice_date_due'] = c.fecha_vencimiento
            if 'l10n_latam_document_type_id' in move._fields and doc:
                valores.update(l10n_latam_document_type_id=doc.id, l10n_latam_document_number='%s-%s' % (c.serie, c.numero))
            move.write(valores)
            if c.adjunto:
                self.env['ir.attachment'].sudo().create({'name': c.adjunto_nombre or 'comprobante', 'datas': c.adjunto,
                                                         'res_model': 'account.move', 'res_id': move.id})
            move.action_post()
            c.write({'estado': 'facturado', 'move_id': move.id})
            c.message_post(body=_('Factura de proveedor %s registrada por S/ %s.', move.name, _monto(move.amount_total)))
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self[:1].move_id.id,
                'views': [[False, 'form']]}


class ComprobanteLinea(models.Model):
    _name = 'mys.comprobante.proveedor.linea'
    _description = 'Línea facturada por el proveedor'

    comprobante_id = fields.Many2one('mys.comprobante.proveedor', required=True, ondelete='cascade')
    purchase_line_id = fields.Many2one('purchase.order.line', 'Línea de la OC', required=True, ondelete='restrict')
    producto = fields.Char(related='purchase_line_id.product_id.display_name')
    cantidad_pedida = fields.Float(related='purchase_line_id.product_qty', string='Pedido')
    cantidad_recibida = fields.Float(related='purchase_line_id.qty_received', string='Recibido')
    precio_oc = fields.Float(related='purchase_line_id.price_unit', string='Precio OC')
    cantidad = fields.Float('Facturado', required=True)
    precio_unitario = fields.Float('Precio facturado (sin IGV)', required=True)

    @api.constrains('cantidad', 'precio_unitario')
    def _check_valores(self):
        for l in self:
            if l.cantidad < 0 or l.precio_unitario < 0:
                raise ValidationError(_('Cantidades y precios no pueden ser negativos.'))


class AccountMoveComprobante(models.Model):
    _inherit = 'account.move'

    mys_comprobante_id = fields.Many2one('mys.comprobante.proveedor', 'Comprobante conciliado', readonly=True, copy=False)
