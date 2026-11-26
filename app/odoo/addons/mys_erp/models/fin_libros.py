"""Libros contables (vistas SQL de solo lectura sobre los asientos contabilizados).

Equivalen a los libros del régimen general peruano (formatos PLE de SUNAT como referencia):
5.1 Libro Diario · 6.1 Libro Mayor · 1.1/1.2 Caja y Bancos · 14.1 Registro de Ventas · 8.1 Registro de Compras ·
13.1 Inventario permanente valorizado (kardex). Nadie los edita: cambian solo cuando se contabiliza un documento.
"""
from odoo import fields, models, tools

ELEMENTOS = [('1', '1 · Activo disponible y exigible'), ('2', '2 · Activo realizable (existencias)'),
             ('3', '3 · Activo inmovilizado'), ('4', '4 · Pasivo'), ('5', '5 · Patrimonio'),
             ('6', '6 · Gastos por naturaleza'), ('7', '7 · Ingresos'), ('8', '8 · Saldos intermediarios'),
             ('9', '9 · Contabilidad analítica')]


class LibroContable(models.Model):
    _name = 'mys.libro.contable'
    _description = 'Libro Diario / Mayor / Caja y Bancos'
    _auto = False
    _order = 'fecha, asiento, id'

    fecha = fields.Date(readonly=True)
    asiento = fields.Char('Asiento', readonly=True)
    move_id = fields.Many2one('account.move', readonly=True)
    diario_id = fields.Many2one('account.journal', 'Diario', readonly=True)
    glosa = fields.Char(readonly=True)
    elemento = fields.Selection(ELEMENTOS, readonly=True)
    cuenta = fields.Char('Cuenta', readonly=True)
    cuenta_nombre = fields.Char('Denominación', readonly=True)
    account_id = fields.Many2one('account.account', readonly=True)
    partner_id = fields.Many2one('res.partner', 'Tercero', readonly=True)
    debe = fields.Float(readonly=True, digits=(16, 2))
    haber = fields.Float(readonly=True, digits=(16, 2))
    saldo = fields.Float('Saldo acumulado de la cuenta', readonly=True, digits=(16, 2))
    company_id = fields.Many2one('res.company', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW %s AS
            SELECT aml.id, aml.date AS fecha, am.name AS asiento, am.id AS move_id, aml.journal_id AS diario_id,
                   COALESCE(NULLIF(am.ref, ''), aml.name, am.name) AS glosa,
                   LEFT(aa.code_store->>(aml.company_id::text), 1) AS elemento,
                   aa.code_store->>(aml.company_id::text) AS cuenta,
                   COALESCE(aa.name->>'es_PE', aa.name->>'es_419', aa.name->>'en_US') AS cuenta_nombre,
                   aml.account_id, aml.partner_id, aml.debit AS debe, aml.credit AS haber,
                   SUM(aml.balance) OVER (PARTITION BY aml.account_id ORDER BY aml.date, aml.id) AS saldo,
                   aml.company_id
              FROM account_move_line aml
              JOIN account_move am ON am.id = aml.move_id
              JOIN account_account aa ON aa.id = aml.account_id
             WHERE am.state = 'posted' AND aml.display_type NOT IN ('line_section', 'line_note')
        """ % self._table)


class RegistroComprobantes(models.Model):
    _name = 'mys.registro.comprobantes'
    _description = 'Registro de Ventas y Registro de Compras'
    _auto = False
    _order = 'fecha, comprobante'

    tipo_registro = fields.Selection([('ventas', 'Registro de Ventas'), ('compras', 'Registro de Compras')], readonly=True)
    fecha = fields.Date('Emisión', readonly=True)
    vencimiento = fields.Date(readonly=True)
    tipo_documento = fields.Char('Tipo', readonly=True)
    comprobante = fields.Char('Serie-número', readonly=True)
    move_id = fields.Many2one('account.move', readonly=True)
    partner_id = fields.Many2one('res.partner', 'Cliente / proveedor', readonly=True)
    documento_tercero = fields.Char('RUC / DNI', readonly=True)
    base = fields.Float('Base imponible', readonly=True, digits=(16, 2))
    igv = fields.Float('IGV', readonly=True, digits=(16, 2))
    total = fields.Float(readonly=True, digits=(16, 2))
    pendiente = fields.Float('Saldo pendiente', readonly=True, digits=(16, 2))
    estado_pago = fields.Char('Estado de pago', readonly=True)
    company_id = fields.Many2one('res.company', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW %s AS
            SELECT am.id, CASE WHEN am.move_type IN ('out_invoice', 'out_refund') THEN 'ventas' ELSE 'compras' END AS tipo_registro,
                   am.invoice_date AS fecha, am.invoice_date_due AS vencimiento,
                   COALESCE(dt.code, '') AS tipo_documento,
                   CASE WHEN am.move_type IN ('out_invoice', 'out_refund') THEN regexp_replace(am.name, '^[A-Z]+ ', '')
                        ELSE COALESCE(NULLIF(am.ref, ''), am.name) END AS comprobante,
                   am.id AS move_id, am.partner_id, rp.vat AS documento_tercero,
                   ABS(am.amount_untaxed_signed) * CASE WHEN am.move_type LIKE '%%refund' THEN -1 ELSE 1 END AS base,
                   ABS(am.amount_tax_signed) * CASE WHEN am.move_type LIKE '%%refund' THEN -1 ELSE 1 END AS igv,
                   ABS(am.amount_total_signed) * CASE WHEN am.move_type LIKE '%%refund' THEN -1 ELSE 1 END AS total,
                   ABS(am.amount_residual_signed) AS pendiente, am.payment_state AS estado_pago, am.company_id
              FROM account_move am
              LEFT JOIN res_partner rp ON rp.id = am.commercial_partner_id
              LEFT JOIN l10n_latam_document_type dt ON dt.id = am.l10n_latam_document_type_id
             WHERE am.state = 'posted' AND am.move_type IN ('out_invoice', 'out_refund', 'in_invoice', 'in_refund')
        """ % self._table)


class Kardex(models.Model):
    _name = 'mys.kardex'
    _description = 'Inventario permanente valorizado (kardex)'
    _auto = False
    _order = 'product_id, fecha, id'

    fecha = fields.Datetime(readonly=True)
    product_id = fields.Many2one('product.product', 'Producto', readonly=True)
    operacion = fields.Char('Operación', readonly=True)
    tipo = fields.Selection([('entrada', 'Entrada'), ('salida', 'Salida')], readonly=True)
    cantidad = fields.Float(readonly=True)
    costo_unitario = fields.Float(readonly=True, digits=(16, 4))
    valor = fields.Float(readonly=True, digits=(16, 2))
    saldo_cantidad = fields.Float('Saldo (unidades)', readonly=True)
    saldo_valor = fields.Float('Saldo valorizado', readonly=True, digits=(16, 2))
    move_id = fields.Many2one('account.move', 'Asiento', readonly=True)
    company_id = fields.Many2one('res.company', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW %s AS
            SELECT svl.id, svl.create_date AS fecha, svl.product_id, svl.description AS operacion,
                   CASE WHEN svl.quantity >= 0 THEN 'entrada' ELSE 'salida' END AS tipo,
                   svl.quantity AS cantidad, svl.unit_cost AS costo_unitario, svl.value AS valor,
                   SUM(svl.quantity) OVER (PARTITION BY svl.product_id ORDER BY svl.create_date, svl.id) AS saldo_cantidad,
                   SUM(svl.value) OVER (PARTITION BY svl.product_id ORDER BY svl.create_date, svl.id) AS saldo_valor,
                   svl.account_move_id AS move_id, svl.company_id
              FROM stock_valuation_layer svl
        """ % self._table)
