"""Facturación peruana y controles contables.

Comprobantes: serie F001 (factura, cliente con RUC) o B001 (boleta), número de 8 dígitos. Los precios de MYS
incluyen IGV: la factura separa base (op. gravada) e IGV 18 % sin cambiar el total cotizado.

Controles al contabilizar (además de los nativos: partida doble, períodos bloqueados, cuentas activas):
1. Solo Finanzas registra asientos manuales; requieren glosa y documento sustentatorio adjunto.
2. Un asiento manual que mueve más de S/ 10 000 necesita la aprobación del gerente (excepción ASIENTO_MANUAL_ALTO).
3. Una factura de proveedor ligada a una OC solo se contabiliza si su comprobante pasó la conciliación de 3 vías
   o el gerente aprobó la diferencia.
4. No se factura a un cliente lo que no salió del almacén (política de facturación «lo entregado»).
"""
from urllib.parse import quote

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .algoritmos import numero_a_letras
from .formato import monto as _monto

LIMITE_ASIENTO_MANUAL = 10000.0


class AccountMove(models.Model):
    _inherit = 'account.move'

    mys_aprobado_por = fields.Many2one('res.users', 'Asiento aprobado por', readonly=True, copy=False)
    mys_monto_letras = fields.Char('Importe en letras', compute='_compute_letras')
    mys_serie_numero = fields.Char('Serie y número', compute='_compute_letras')

    mys_qr_url = fields.Char(compute='_compute_letras')

    def _compute_letras(self):
        for m in self:
            m.mys_monto_letras = numero_a_letras(m.amount_total) if m.amount_total else ''
            m.mys_serie_numero = (m.name or '').split(' ', 1)[-1] if m.name and m.name != '/' else ''
            # Contenido del QR con el orden de la representación impresa SUNAT: RUC|tipo|serie|número|IGV|total|fecha|tipo doc|doc.
            serie, _guion, numero = m.mys_serie_numero.partition('-')
            doc = (m.commercial_partner_id.vat or '').strip()
            texto = '|'.join([m.company_id.vat or '', (m.l10n_latam_document_type_id.code if 'l10n_latam_document_type_id' in m._fields else '') or '',
                              serie, numero, '%.2f' % m.amount_tax, '%.2f' % m.amount_total,
                              fields.Date.to_string(m.invoice_date) if m.invoice_date else '', '6' if len(doc) == 11 else '1', doc])
            m.mys_qr_url = '/report/barcode/?barcode_type=QR&value=%s&width=150&height=150' % quote(texto)

    def _get_starting_sequence(self):
        """F001-00000000 / B001-00000000 en vez de «F 00000000»."""
        self.ensure_one()
        if (self.journal_id.l10n_latam_use_documents if 'l10n_latam_use_documents' in self.journal_id._fields else False) \
                and self.l10n_latam_document_type_id and self.move_type in ('out_invoice', 'out_refund') \
                and self.company_id.country_id.code == 'PE':
            prefijo = self.l10n_latam_document_type_id.doc_code_prefix or 'F'
            return '%s %s001-00000000' % (prefijo, prefijo)
        return super()._get_starting_sequence()

    def _get_last_sequence_domain(self, relaxed=False):
        """Numeración independiente por tipo de documento: F001 de facturas y B001 de boletas no se mezclan."""
        where, param = super()._get_last_sequence_domain(relaxed)
        if self.company_id.country_id.code == 'PE' and self.move_type in ('out_invoice', 'out_refund') \
                and 'l10n_latam_document_type_id' in self._fields and self.l10n_latam_document_type_id:
            where += ' AND l10n_latam_document_type_id = %(mys_tipo_doc)s'
            param['mys_tipo_doc'] = self.l10n_latam_document_type_id.id
        return where, param

    def _get_name_invoice_report(self):
        self.ensure_one()
        if self.move_type in ('out_invoice', 'out_refund') and self.company_id.country_id.code == 'PE':
            return 'mys_erp.report_factura_mys_document'
        return super()._get_name_invoice_report()

    def _mys_es_manual(self):
        automaticos = self.company_id.currency_exchange_journal_id | self.company_id.tax_cash_basis_journal_id
        return self.move_type == 'entry' and not self.stock_move_id and not self.stock_valuation_layer_ids \
            and not self.origin_payment_id and not self.statement_line_id and self.journal_id not in automaticos \
            and not self.reversed_entry_id and not self.env.context.get('mys_asiento_sistema')

    def _mys_documento_esperado(self):
        """Factura (01) si el cliente tiene RUC de 11 dígitos; si no, boleta (03). Notas de crédito con su serie."""
        ruc = (self.commercial_partner_id.vat or '').strip()
        prefijo = 'F' if len(ruc) == 11 and ruc.isdigit() else 'B'
        Doc = self.env['l10n_latam.document.type'].sudo()
        if self.move_type == 'out_refund':
            return Doc.search([('country_id.code', '=', 'PE'), ('code', '=', '07'), ('doc_code_prefix', '=', prefijo)], limit=1)
        return Doc.search([('country_id.code', '=', 'PE'), ('code', '=', '01' if prefijo == 'F' else '03')], limit=1)

    def _post(self, soft=True):
        for move in self.filtered(lambda m: m.move_type in ('out_invoice', 'out_refund') and m.company_id.country_id.code == 'PE'
                                  and 'l10n_latam_use_documents' in m.journal_id._fields and m.journal_id.l10n_latam_use_documents):
            esperado = move._mys_documento_esperado()
            if esperado and move.l10n_latam_document_type_id != esperado:
                move.write({'l10n_latam_document_type_id': esperado.id, 'name': '/'})
        for move in self:
            if move._mys_es_manual():
                if not (self.env.user.has_group('mys_erp.group_mys_finanzas') or self.env.su):
                    raise AccessError(_('Solo Contabilidad y finanzas registra asientos manuales.'))
                if not (move.ref or '').strip():
                    raise UserError(_('El asiento manual necesita una glosa (campo Referencia) que explique la operación.'))
                if not self.env['ir.attachment'].sudo().search_count([('res_model', '=', 'account.move'), ('res_id', '=', move.id)]):
                    raise UserError(_('Adjunte el documento sustentatorio antes de contabilizar el asiento manual.'))
                monto = sum(move.line_ids.mapped('debit'))
                if monto > LIMITE_ASIENTO_MANUAL and not move.mys_aprobado_por:
                    # Cursor propio: la solicitud al gerente queda registrada aunque este intento se revierta.
                    with self.env.registry.cursor() as cr:
                        env = self.env(cr=cr)
                        env['mys.excepcion.operativa']._registrar(
                            'ASIENTO_MANUAL_ALTO', move.ref,
                            _('Asiento manual «%s» por S/ %s supera el límite de S/ %s y requiere aprobación.',
                              move.ref, _monto(monto), _monto(LIMITE_ASIENTO_MANUAL)), impacto=monto, registro=env['account.move'].browse(move.id))
                    raise UserError(_('El asiento supera S/ %s: se pidió la aprobación del gerente.', _monto(LIMITE_ASIENTO_MANUAL)))
            if move.move_type == 'in_invoice' and move.invoice_line_ids.purchase_line_id:
                comp = move.mys_comprobante_id
                if not comp or comp.estado not in ('conforme', 'aprobado', 'facturado'):
                    raise UserError(_('Factura de proveedor sin conciliación de 3 vías: registre el comprobante desde la '
                                      'orden de compra y concílielo (o espere la decisión del gerente).'))
        return super()._post(soft=soft)

    def _mys_excepcion_resuelta(self, excepcion, aprobar):
        if aprobar:
            self.sudo().write({'mys_aprobado_por': excepcion.decidido_por.id})
            self.sudo()._post()


class SaleOrderLineIgv(models.Model):
    _inherit = 'sale.order.line'

    def _prepare_invoice_line(self, **optional_values):
        """Los precios MYS incluyen IGV: la línea facturada usa IGV 18 % incluido (mismo total que la cotización)."""
        valores = super()._prepare_invoice_line(**optional_values)
        if not self.tax_id and self.product_id and self.company_id.country_id.code == 'PE':
            igv = self.env['account.tax'].sudo().search([('company_id', '=', self.company_id.id), ('type_tax_use', '=', 'sale'),
                                                         ('price_include_override', '=', 'tax_included'), ('amount', '=', 18)], limit=1)
            if igv:
                valores['tax_ids'] = [(6, 0, igv.ids)]
        return valores


class SaleOrderFactura(models.Model):
    _inherit = 'sale.order'

    def _prepare_invoice(self):
        """Factura si el cliente tiene RUC (11 dígitos); si no, boleta."""
        valores = super()._prepare_invoice()
        if self.company_id.country_id.code == 'PE' and 'l10n_latam_document_type_id' in self.env['account.move']._fields:
            ruc = (self.partner_invoice_id.commercial_partner_id.vat or '').strip()
            codigo = '01' if len(ruc) == 11 and ruc.isdigit() else '03'
            doc = self.env['l10n_latam.document.type'].sudo().search([('code', '=', codigo), ('country_id.code', '=', 'PE')], limit=1)
            if doc:
                valores['l10n_latam_document_type_id'] = doc.id
        return valores
