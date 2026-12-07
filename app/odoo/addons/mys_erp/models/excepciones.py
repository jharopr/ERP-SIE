"""Excepciones de abastecimiento, almacén y finanzas que necesitan una decisión humana.

Las crea Odoo al detectar un control fallido (conciliación de 3 vías, banco sin identificar, quiebre de stock,
proveedor atrasado). El agente de operaciones solo puede pedir que se escale una excepción existente; la
decisión la toma el gerente con motivo, y queda en el chatter como evidencia.
"""
import html
import os

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

TIPOS = [('DIFERENCIA_FACTURA_PROVEEDOR', 'Factura de proveedor no coincide (3 vías)'),
         ('BANCO_SIN_IDENTIFICAR', 'Movimiento bancario sin identificar'),
         ('QUIEBRE_STOCK', 'Riesgo de quiebre de stock'),
         ('ATRASO_PROVEEDOR', 'Proveedor atrasado'),
         ('ASIENTO_MANUAL_ALTO', 'Asiento manual de monto alto'),
         ('ENTREGA_NO_REALIZADA', 'Entrega no realizada'),
         ('MANTENIMIENTO_VENCIDO', 'Equipo con mantenimiento vencido')]
PRIORIDAD_POR_TIPO = {'DIFERENCIA_FACTURA_PROVEEDOR': 'alta', 'BANCO_SIN_IDENTIFICAR': 'alta', 'QUIEBRE_STOCK': 'alta',
                      'ASIENTO_MANUAL_ALTO': 'alta', 'ATRASO_PROVEEDOR': 'media', 'ENTREGA_NO_REALIZADA': 'media',
                      'MANTENIMIENTO_VENCIDO': 'alta'}


class ExcepcionOperativa(models.Model):
    _name = 'mys.excepcion.operativa'
    _description = 'Excepción operativa con escalamiento humano'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'prioridad_orden, create_date desc'
    _rec_name = 'codigo'

    codigo = fields.Char('Código', readonly=True, copy=False, default='/', index=True)
    tipo = fields.Selection(TIPOS, required=True, readonly=True, tracking=True)
    prioridad = fields.Selection([('alta', 'Alta'), ('media', 'Media')], required=True, readonly=True, tracking=True)
    prioridad_orden = fields.Integer(compute='_compute_orden', store=True)
    referencia = fields.Char('Documento relacionado', readonly=True, index=True)
    resumen = fields.Text('Qué pasó', readonly=True)
    impacto = fields.Monetary('Monto en juego', readonly=True, currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id, readonly=True)
    estado = fields.Selection([('abierta', 'Abierta'), ('escalada', 'Escalada al gerente'),
                               ('aprobada', 'Resuelta: aprobada'), ('rechazada', 'Resuelta: rechazada')],
                              default='abierta', required=True, readonly=True, tracking=True, index=True)
    origen = fields.Selection([('sistema', 'Control del sistema'), ('agente', 'Pedida por el agente'),
                               ('persona', 'Registrada por una persona')], default='sistema', readonly=True)
    opciones = fields.Char('Opciones de decisión', readonly=True)
    decision = fields.Char('Decisión', readonly=True, tracking=True)
    motivo = fields.Text('Motivo de la decisión')
    decidido_por = fields.Many2one('res.users', readonly=True)
    decidido_en = fields.Datetime(readonly=True)
    escalada_en = fields.Datetime(readonly=True)
    res_model = fields.Char(readonly=True)
    res_id = fields.Integer(readonly=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, readonly=True)

    @api.depends('prioridad', 'estado')
    def _compute_orden(self):
        for r in self:
            r.prioridad_orden = (0 if r.estado in ('abierta', 'escalada') else 10) + (0 if r.prioridad == 'alta' else 1)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('codigo', '/') == '/':
                vals['codigo'] = self.env['ir.sequence'].sudo().next_by_code('mys.excepcion.operativa') or '/'
            vals.setdefault('prioridad', PRIORIDAD_POR_TIPO.get(vals.get('tipo'), 'media'))
        return super().create(vals_list)

    @api.model
    def _registrar(self, tipo, referencia, resumen, impacto=0.0, registro=None, opciones=None, escalar=True):
        """Crea (o reutiliza si sigue abierta) la excepción de un documento y la escala al gerente."""
        existente = self.sudo().search([('tipo', '=', tipo), ('referencia', '=', referencia),
                                         ('estado', 'in', ('abierta', 'escalada'))], limit=1)
        if existente:
            existente.write({'resumen': resumen, 'impacto': impacto})
            return existente
        exc = self.sudo().create({'tipo': tipo, 'referencia': referencia, 'resumen': resumen, 'impacto': impacto,
                                  'res_model': registro._name if registro else False,
                                  'res_id': registro.id if registro else 0, 'opciones': opciones or 'aprobar,rechazar'})
        if escalar:
            exc._escalar('sistema')
        return exc

    def _gerentes(self):
        grupo = self.env.ref('mys_erp.group_mys_manager')
        return grupo.sudo().users.filtered(lambda u: u.active and not u.share)

    def _escalar(self, origen):
        """Tarea para cada gerente y correo con el resumen. No decide ni cambia documentos."""
        for exc in self.sudo():
            if exc.estado not in ('abierta', 'escalada'):
                continue
            exc.write({'estado': 'escalada', 'escalada_en': fields.Datetime.now(),
                       'origen': origen if exc.origen == 'sistema' and origen != 'sistema' else exc.origen})
            enlace = '%s/odoo/action-mys_erp.action_excepciones/%s' % (
                os.environ.get('PUBLIC_APP_URL', 'http://localhost:8088'), exc.id)
            for gerente in exc._gerentes():
                exc.activity_schedule('mail.mail_activity_data_todo', user_id=gerente.id,
                                      summary=_('Decidir excepción %s', exc.codigo),
                                      note=html.escape(exc.resumen or ''))
            correos = [u.partner_id.email for u in exc._gerentes() if u.partner_id.email]
            if correos:
                self.env['mail.mail'].sudo().create({
                    'subject': '[MYS] Excepción %s · %s' % (exc.codigo, dict(TIPOS)[exc.tipo]),
                    'email_to': ','.join(correos),
                    'body_html': ('<div style="font-family:Arial,sans-serif;max-width:560px">'
                                  '<h2 style="color:#282b32">Excepción %s · prioridad %s</h2>'
                                  '<p><b>Documento:</b> %s</p><p>%s</p><p><b>Monto en juego:</b> S/ %s</p>'
                                  '<p><a href="%s" style="background:#b92331;color:#fff;padding:10px 16px;border-radius:6px;'
                                  'text-decoration:none">Abrir la decisión en Odoo</a></p>'
                                  '<p style="color:#666;font-size:12px">Aviso automático. El agente no aprueba: '
                                  'la decisión requiere su motivo.</p></div>') % (
                        html.escape(exc.codigo), html.escape(exc.prioridad), html.escape(exc.referencia or ''),
                        html.escape(exc.resumen or '').replace('\n', '<br/>'), '{:,.2f}'.format(exc.impacto or 0), enlace),
                }).send()
            exc.message_post(body=_('Escalada al gerente (origen: %s).', origen))

    def _decidir(self, aprobar):
        if not self.env.user.has_group('mys_erp.group_mys_manager'):
            raise AccessError(_('Solo el gerente decide excepciones operativas.'))
        for exc in self:
            if exc.estado not in ('abierta', 'escalada'):
                raise UserError(_('La excepción %s ya fue resuelta.', exc.codigo))
            if not (exc.motivo or '').strip():
                raise UserError(_('Escriba el motivo de la decisión.'))
            exc.sudo().write({'estado': 'aprobada' if aprobar else 'rechazada', 'decidido_por': self.env.uid,
                              'decidido_en': fields.Datetime.now(),
                              'decision': _('Aprobada') if aprobar else _('Rechazada')})
            exc.activity_ids.sudo().action_done()
            if exc.res_model and exc.res_id:
                registro = self.env[exc.res_model].sudo().browse(exc.res_id).exists()
                if registro and hasattr(registro, '_mys_excepcion_resuelta'):
                    registro._mys_excepcion_resuelta(exc, aprobar)
            exc.message_post(body=_('Decisión: %s. Motivo: %s', exc.decision, exc.motivo))
        return True

    def action_aprobar(self):
        return self._decidir(True)

    def action_rechazar(self):
        return self._decidir(False)

    def action_escalar(self):
        self._escalar('persona')
        return True

    def action_abrir_documento(self):
        self.ensure_one()
        if not self.res_model or not self.res_id:
            return False
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id,
                'views': [[False, 'form']]}
