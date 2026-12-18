"""Orquestador del caso integrado y agentes de proceso (examen final).

El orquestador NO decide por las personas. Hace tres cosas:
  1. Se activa por eventos del negocio (inicio del caso, entrega, factura, conciliación, decisión del gerente,
     mantenimiento cerrado) o por el botón «Avanzar».
  2. Según la etapa del caso (tabla RUTA), llama al agente que corresponde, conserva lo que recibió, la regla
     aplicada y el resultado (mys.caso.paso), y enlaza ese resultado con el siguiente agente.
  3. Si la regla exige una acción humana (planificar, entregar, emitir la factura, decidir una excepción), se
     detiene, deja la tarea al responsable y espera el evento que la confirma.

Agentes: Comercial → Abastecimiento y almacén → Mantenimiento → Logística → Finanzas (factura) →
Finanzas (cobro y conciliación) → CEO. Cada agente aplica reglas fijas sobre datos de Odoo; los agentes de IA de
n8n (W4 comercial, W6 operaciones, W7 CEO) los consultan y explican, pero no escriben en Odoo.

Dos tipos de caso:
  · venta (CASO-2026-001): la ruta de arriba, que arranca con una venta confirmada.
  · abastecimiento («La consola que bloquea la venta»): lo abre el evento «solicitud de abastecimiento» del gerente y
    sigue la ruta fija Comercial W4 → Logística W8 → Operaciones W6 (compra y trimoto) → Finanzas W9 → CEO W7. Se detiene
    en cuatro paradas humanas: Almacén valida el conteo, el gerente decide sobre la trimoto, Finanzas aprueba la
    corrección de caja y el gerente elige A, B o C. Las cifras las calcula mys.ops.api._abast_calcular, las mismas que
    leen los chats de IA, con datos hasta el corte del 15/12/2026.
"""
from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .algoritmos import dijkstra

RUTA_VENTA = [('comercial', 'Agente Comercial'), ('abastecimiento', 'Agente de Abastecimiento y Almacén'),
              ('mantenimiento', 'Agente de Mantenimiento'), ('logistica', 'Agente de Logística'),
              ('factura', 'Agente de Finanzas · facturación'), ('cobro', 'Agente de Finanzas · cobro y conciliación'),
              ('ceo', 'Agente CEO'), ('cerrado', 'Caso cerrado')]
RUTA_ABAST = [('a_comercial', 'Agente Comercial · W4'), ('a_logistica', 'Agente de Logística · W8'),
              ('a_compra', 'Agente de Operaciones · W6 (compra)'), ('a_mantenimiento', 'Agente de Operaciones · W6 (trimoto)'),
              ('a_finanzas', 'Agente de Finanzas · W9'), ('a_ceo', 'Agente CEO · W7'), ('cerrado', 'Caso cerrado')]
RUTAS = {'venta': RUTA_VENTA, 'abastecimiento': RUTA_ABAST}
RUTA = RUTA_VENTA[:-1] + RUTA_ABAST          # todas las etapas, para listas y nombres
SIGUIENTE = {}
for _ruta in RUTAS.values():
    SIGUIENTE.update({a: _ruta[i + 1][0] for i, (a, _n) in enumerate(_ruta[:-1])})
RESPONSABLE = {'comercial': 'mys_erp.group_mys_seller', 'abastecimiento': 'mys_erp.group_mys_compras',
               'mantenimiento': 'mys_erp.group_mys_manager', 'logistica': 'mys_erp.group_mys_almacen',
               'factura': 'mys_erp.group_mys_finanzas', 'cobro': 'mys_erp.group_mys_finanzas', 'ceo': 'mys_erp.group_mys_manager',
               'a_comercial': 'mys_erp.group_mys_seller', 'a_logistica': 'mys_erp.group_mys_almacen',
               'a_compra': 'mys_erp.group_mys_compras', 'a_mantenimiento': 'mys_erp.group_mys_manager',
               'a_finanzas': 'mys_erp.group_mys_finanzas', 'a_ceo': 'mys_erp.group_mys_manager'}


def soles(valor, decimales=2):
    """Importe con punto decimal y coma de millar: S/ 1,674.76."""
    texto = ('{:,.%df}' % decimales).format(abs(valor))
    return ('−' if valor < 0 else '') + 'S/ ' + texto


class Caso(models.Model):
    _name = 'mys.caso'
    _description = 'Caso integrado coordinado por el orquestador'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    _rec_name = 'codigo'

    codigo = fields.Char(readonly=True, default='/', copy=False, index=True)
    nombre = fields.Char('Caso', required=True)
    tipo = fields.Selection([('venta', 'Venta'), ('abastecimiento', 'Abastecimiento')], default='venta', required=True,
                            readonly=True, index=True)
    sale_id = fields.Many2one('sale.order', 'Venta', readonly=True)
    cliente = fields.Char(related='sale_id.partner_id.name')
    total = fields.Monetary(related='sale_id.amount_total', currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', compute='_compute_currency')
    etapa = fields.Selection(RUTA, default='comercial', required=True, readonly=True, tracking=True)
    estado = fields.Selection([('en_curso', 'En curso'), ('espera', 'Espera una persona'), ('cerrado', 'Cerrado')],
                              default='en_curso', readonly=True, tracking=True)
    pendiente = fields.Text('Qué falta y quién lo hace', readonly=True)
    transporte = fields.Selection([('propio', 'Vehículo propio'), ('tercero', 'Tercero (inDrive)'), ('no_aplica', 'Recojo en tienda')],
                                  readonly=True)
    costo_transporte = fields.Float('Costo del transporte tercero (S/)', default=25.0)
    paso_ids = fields.One2many('mys.caso.paso', 'caso_id', 'Recorrido')
    resumen_ceo = fields.Text('Resumen del agente CEO', readonly=True)
    decision_humana = fields.Text('Decisión que debe tomar una persona', readonly=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    solicitud = fields.Text('Solicitud del gerente', readonly=True,
                            help='Problema que planteó el gerente al Agente CEO y con el que confirmó abrir el caso.')
    # Paradas humanas del caso de abastecimiento: quién las resolvió y cuándo (la decisión es de la persona, no del agente).
    conteo_validado_por = fields.Many2one('res.users', 'Conteo validado por', readonly=True)
    conteo_validado_en = fields.Datetime(readonly=True)
    caja_aprobada_por = fields.Many2one('res.users', 'Corrección de caja aprobada por', readonly=True)
    caja_aprobada_en = fields.Datetime(readonly=True)
    decision_compra = fields.Selection([('A', 'A · Esperar la importación'), ('B', 'B · Comprar por urgencia'),
                                        ('C', 'C · Comprar todo hoy')], string='Alternativa elegida', readonly=True, tracking=True)
    motivo_decision = fields.Text('Motivo de la decisión del gerente')
    decidida_por = fields.Many2one('res.users', 'Decidido por', readonly=True)
    decidida_en = fields.Datetime(readonly=True)

    @api.depends('sale_id')
    def _compute_currency(self):
        for caso in self:
            caso.currency_id = caso.sale_id.currency_id or caso.company_id.currency_id or self.env.company.currency_id

    @api.constrains('tipo', 'sale_id')
    def _check_venta(self):
        for caso in self:
            if caso.tipo == 'venta' and not caso.sale_id:
                raise UserError(_('Un caso de venta necesita la venta.'))

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if v.get('codigo', '/') == '/':
                v['codigo'] = self.env['ir.sequence'].sudo().next_by_code('mys.caso') or '/'
        return super().create(vals_list)

    def action_avanzar(self):
        self.env['mys.orquestador'].sudo()._avanzar(self)
        return True

    # ------------------------------------------------------------------ caso de abastecimiento
    @api.model
    def action_solicitar_abastecimiento(self, solicitud=None):
        """Evento «solicitud de abastecimiento»: el gerente plantea el problema (en el chat del Agente CEO o desde el menú),
        confirma la apertura y el orquestador abre el caso y llama a W4. La IA solo propone abrirlo; no lo crea."""
        if not self.env.user.has_group('mys_erp.group_mys_manager'):
            raise AccessError(_('La solicitud de abastecimiento la registra el gerente.'))
        if solicitud is not None and (not isinstance(solicitud, str) or len(solicitud.strip()) > 4000):
            raise UserError(_('La solicitud debe ser un texto de hasta 4000 caracteres.'))
        solicitud = (solicitud or '').strip()
        caso = self.sudo().search([('tipo', '=', 'abastecimiento'), ('estado', '!=', 'cerrado')], limit=1)
        if not caso:
            datos = self.env['mys.ops.api'].sudo()._caso_abast()
            fecha = datetime.fromisoformat(datos['fechas']['decision']).strftime('%d/%m/%Y')
            caso = self.sudo().create({'tipo': 'abastecimiento', 'etapa': 'a_comercial', 'solicitud': solicitud or False,
                                       'nombre': _('Reposición de consolas · %s', datos['nombre'])})
            orq = self.env['mys.orquestador'].sudo()
            orq._paso(caso, 'Orquestador', 'a_comercial', 'orquestador',
                      entrada=(_('Solicitud del gerente %(u)s en el chat del Agente CEO, confirmada para abrir el caso: «%(s)s»',
                                 u=self.env.user.name, s=solicitud) if solicitud else
                               _('Evento «solicitud de abastecimiento» registrado por %(u)s para la decisión del %(f)s.',
                                 u=self.env.user.name, f=fecha)),
                      regla=_('Toda solicitud de abastecimiento abre un caso y sigue la ruta fija W4 → W8 → W6 → W9 → W7; '
                              'se detiene cuando una regla exige a una persona.'),
                      resultado=_('Caso %s abierto. Envía el caso a Comercial (W4).', caso.codigo),
                      siguiente=dict(RUTA)['a_comercial'], evidencia=caso.codigo)
            orq.with_context(mys_evento='solicitud de abastecimiento')._avanzar(caso)
        return {'type': 'ir.actions.act_window', 'res_model': 'mys.caso', 'res_id': caso.id, 'views': [[False, 'form']]}

    def _parada(self, etapa, grupos, aviso):
        """Comprueba que el caso espera esa parada humana y que el usuario tiene el rol."""
        if not any(self.env.user.has_group(g) for g in grupos):
            raise AccessError(aviso)
        for caso in self:
            if caso.tipo != 'abastecimiento' or caso.etapa != etapa:
                raise UserError(_('El caso %s no está esperando esta acción.', caso.codigo))

    def _reanudar(self, evento):
        """Tras la acción de una persona (Almacén, Finanzas, gerente) el orquestador retoma el caso con sus propios permisos."""
        for caso in self.sudo():
            caso.activity_ids.action_done()
            self.env['mys.orquestador'].sudo().with_context(mys_evento=evento)._avanzar(caso)

    def action_validar_conteo(self):
        """Almacén valida el conteo físico del 15/12. Se registra la validación; el agente no ajusta el stock."""
        self._parada('a_logistica', ('mys_erp.group_mys_almacen', 'mys_erp.group_mys_manager'), _('El conteo lo valida Almacén.'))
        for caso in self.sudo():
            caso.write({'conteo_validado_por': self.env.uid, 'conteo_validado_en': fields.Datetime.now()})
            caso.message_post(body=_('%s validó el conteo del 15/12/2026 (diferencia de −3 unidades).', self.env.user.name))
        self._reanudar('conteo validado')
        return True

    def action_aprobar_caja(self):
        """Finanzas aprueba la corrección de −S/ 230 del cierre de cajas."""
        self._parada('a_finanzas', ('mys_erp.group_mys_finanzas', 'mys_erp.group_mys_manager'),
                     _('La corrección de caja la aprueba Finanzas.'))
        for caso in self.sudo():
            caso.write({'caja_aprobada_por': self.env.uid, 'caja_aprobada_en': fields.Datetime.now()})
            caso.message_post(body=_('%s aprobó la corrección de caja de −S/ 230.', self.env.user.name))
        self._reanudar('corrección de caja aprobada')
        return True

    def decidir_compra(self, opcion, motivo=None):
        """El gerente elige A, B o C con su motivo; es la última parada humana del caso."""
        self._parada('a_ceo', ('mys_erp.group_mys_manager',), _('Solo el gerente decide la compra.'))
        for caso in self.sudo():
            texto = (motivo if motivo is not None else caso.motivo_decision or '').strip()
            if not texto:
                raise UserError(_('Escriba el motivo de la decisión.'))
            caso.write({'decision_compra': opcion, 'motivo_decision': texto, 'decidida_por': self.env.uid,
                        'decidida_en': fields.Datetime.now()})
            caso.message_post(body=_('%(u)s decidió la alternativa %(o)s. Motivo: %(m)s', u=self.env.user.name, o=opcion, m=texto))
        self._reanudar('decisión del gerente')
        return True

    def decidir_trimoto(self, aprobar, motivo):
        """El gerente decide la excepción de la trimoto desde el caso (la misma que ve en «Excepciones»)."""
        self._parada('a_mantenimiento', ('mys_erp.group_mys_manager',), _('Solo el gerente decide sobre la trimoto.'))
        if not (motivo or '').strip():
            raise UserError(_('Escriba el motivo de la decisión.'))
        for caso in self:
            exc = self.env['mys.excepcion.operativa'].sudo().search([('tipo', '=', 'MANTENIMIENTO_VENCIDO'), ('resumen', 'ilike', caso.codigo),
                                                              ('estado', 'in', ('abierta', 'escalada'))], limit=1, order='id desc')
            if not exc:
                raise UserError(_('El caso %s no tiene una excepción de la trimoto por decidir.', caso.codigo))
            exc.write({'motivo': motivo.strip()})
            exc = exc.with_user(self.env.user)       # _decidir comprueba que quien decide es el gerente
            exc.action_aprobar() if aprobar else exc.action_rechazar()   # el evento «decisión» reactiva el orquestador
        return True

    def action_decidir_a(self):
        return self.decidir_compra('A')

    def action_decidir_b(self):
        return self.decidir_compra('B')

    def action_decidir_c(self):
        return self.decidir_compra('C')

    def action_entrega_tercero(self):
        """Almacén registra la entrega hecha por el transportista tercero (constancia de entrega)."""
        if not (self.env.user.has_group('mys_erp.group_mys_almacen') or self.env.user.has_group('mys_erp.group_mys_manager')):
            raise AccessError(_('La entrega la registra Almacén.'))
        for caso in self:
            if caso.transporte != 'tercero':
                raise UserError(_('Este caso no está autorizado para despacho por tercero.'))
            picking = caso.sale_id.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel'))
            if not picking:
                raise UserError(_('No hay despacho pendiente.'))
            for move in picking.move_ids:
                move.quantity = move.product_uom_qty
            picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
            picking.message_post(body=_('Entregado por transportista tercero (inDrive). Constancia: cliente recibió conforme.'))
        return True

    def action_emitir_factura(self):
        """Contabilidad emite la factura cuando el agente de finanzas la declaró lista (hay entrega aceptada)."""
        if not self.env.user.has_group('mys_erp.group_mys_finanzas'):
            raise AccessError(_('La factura la emite Contabilidad.'))
        for caso in self:
            r = self.env['mys.orquestador']._agente_factura(caso)
            if r['estado'] != 'espera' or 'lista' not in r['resultado']:
                raise UserError(r['resultado'])
            factura = caso.sale_id._create_invoices()
            factura.action_post()
        return True

    def action_abrir_venta(self):
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.sale_id.id, 'views': [[False, 'form']]}


class Paso(models.Model):
    _name = 'mys.caso.paso'
    _description = 'Paso del caso: qué recibió el agente, qué regla aplicó y qué entregó'
    _order = 'caso_id, secuencia'

    caso_id = fields.Many2one('mys.caso', required=True, ondelete='cascade', index=True)
    secuencia = fields.Integer()
    agente = fields.Char(required=True)
    etapa = fields.Char()
    actor = fields.Selection([('orquestador', 'Orquestador'), ('agente', 'Agente'), ('persona', 'Persona')], default='agente')
    entrada = fields.Text('Información recibida')
    regla = fields.Text('Regla del negocio aplicada')
    resultado = fields.Text('Resultado entregado')
    siguiente = fields.Char('Continúa con')
    estado = fields.Selection([('ok', 'Cumple'), ('espera', 'Espera a una persona'), ('bloqueado', 'Bloqueado')], default='ok')
    evidencia = fields.Char('Evidencia')
    fecha = fields.Datetime(default=fields.Datetime.now)


class Orquestador(models.AbstractModel):
    _name = 'mys.orquestador'
    _description = 'Orquestador por eventos del caso integrado'

    # ------------------------------------------------------------------ motor
    @api.model
    def _evento(self, tipo, registro=None):
        """Un evento del negocio reactiva los casos abiertos (solo avanzan si su regla ya se cumple)."""
        for caso in self.env['mys.caso'].sudo().search([('estado', '!=', 'cerrado')]):
            if caso.tipo == 'abastecimiento' and tipo in ('entrega', 'factura', 'conciliacion', 'mantenimiento_cerrado'):
                continue    # esos eventos son del caso de venta; el de abastecimiento reacciona a las decisiones
            if tipo == 'entrega' and registro and registro.sale_id != caso.sale_id:
                continue
            if tipo == 'factura' and registro and caso.sale_id not in registro.line_ids.sale_line_ids.order_id:
                continue
            self.with_context(mys_evento=tipo)._avanzar(caso)

    def _paso(self, caso, agente, etapa, actor='agente', **kw):
        return self.env['mys.caso.paso'].sudo().create(dict(kw, caso_id=caso.id, agente=agente, etapa=etapa, actor=actor,
                                                           secuencia=len(caso.paso_ids) + 1))

    @api.model
    def _avanzar(self, caso):
        for _vuelta in range(len(RUTA)):
            if caso.etapa == 'cerrado':
                caso.write({'estado': 'cerrado', 'pendiente': False})
                return
            etapa = caso.etapa
            r = getattr(self, '_agente_' + etapa)(caso)
            ultimo = caso.paso_ids.filtered(lambda p: p.actor == 'agente')[-1:]
            repetido = ultimo and ultimo.etapa == etapa and ultimo.resultado == r['resultado'] and ultimo.estado == r['estado']
            if not repetido:
                self._paso(caso, dict(RUTA)[etapa], etapa, 'agente', entrada=r['entrada'], regla=r['regla'],
                           resultado=r['resultado'], estado=r['estado'], evidencia=r.get('evidencia', ''),
                           siguiente=dict(RUTA)[SIGUIENTE[etapa]] if r['estado'] == 'ok' else r.get('persona', ''))
            if r['estado'] != 'ok':
                if caso.estado != 'espera' or caso.pendiente != r.get('persona'):
                    caso.write({'estado': 'espera', 'pendiente': r.get('persona')})
                    self._tarea(caso, etapa, r.get('persona'))
                return
            caso.write({'etapa': SIGUIENTE[etapa], 'estado': 'en_curso', 'pendiente': False})
            if not repetido:
                evento = self.env.context.get('mys_evento')
                self._paso(caso, 'Orquestador', SIGUIENTE[etapa], 'orquestador',
                           entrada=(_('Evento «%s» · ', evento) if evento else '') + r['resultado'][:200],
                           regla=_('Tabla de ruta: después de %s corresponde %s.', dict(RUTA)[etapa], dict(RUTA)[SIGUIENTE[etapa]]),
                           resultado=(_('Cierra el caso con la decisión registrada.') if SIGUIENTE[etapa] == 'cerrado'
                                      else _('Envía el caso a %s.', dict(RUTA)[SIGUIENTE[etapa]])), siguiente=dict(RUTA)[SIGUIENTE[etapa]])

    def _tarea(self, caso, etapa, texto):
        grupo = self.env.ref(RESPONSABLE[etapa], raise_if_not_found=False)
        for u in (grupo.sudo().users if grupo else self.env['res.users'])[:3]:
            caso.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=u.id,
                                          summary=_('%s · %s', caso.codigo, dict(RUTA)[etapa]), note=texto or '')

    # ------------------------------------------------------------------ agentes
    def _salida(self, so):
        return so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state != 'cancel').sorted('id')[-1:]

    def _agente_comercial(self, caso):
        so = caso.sale_id
        descuento = max(so.order_line.mapped('discount') or [0.0])
        entrada = _('Venta %(v)s · cliente %(c)s · %(n)s línea(s) · total S/ %(t).2f · descuento máximo %(d)g %% · entrega: %(e)s',
                    v=so.name, c=so.partner_id.name, n=len(so.order_line), t=so.amount_total, d=descuento,
                    e=dict(so._fields['mys_modalidad_entrega'].selection).get(so.mys_modalidad_entrega))
        regla = _('El pedido debe estar confirmado, con cliente identificado (documento) y descuento ≤ 5 % o aprobado por el gerente.')
        if so.state != 'sale':
            return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'resultado': _('El pedido aún no está confirmado.'),
                    'persona': _('Vendedor: registrar la aceptación, evaluar y confirmar la venta.')}
        if descuento > 5 and not so.mys_approval_hash:
            return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado', 'resultado': _('Descuento mayor a 5 % sin aprobación.'),
                    'persona': _('Gerente: decidir el descuento en Decisiones del dueño.')}
        return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': so.name,
                'resultado': _('Pedido válido: confirmado, cliente %(c)s con documento %(d)s, descuento %(x)g %%.',
                               c=so.partner_id.name, d=so.partner_id.vat or '—', x=descuento)}

    def _agente_abastecimiento(self, caso):
        so = caso.sale_id
        picking = self._salida(so)
        filas, falta, reponer = [], False, []
        for m in picking.move_ids:
            reservado = m.quantity if picking.state == 'done' else sum(m.move_line_ids.mapped('quantity'))
            p = m.product_id
            filas.append('%s: pide %g, reservado %g, ubicación %s' % (p.default_code, m.product_uom_qty, reservado, p.mys_codigo_ubicacion or '—'))
            falta = falta or reservado < m.product_uom_qty
            linea = self.env['mys.reposicion.linea'].sudo().search([('product_id', '=', p.id)], limit=1)
            if linea and (linea.pedir or linea.riesgo_quiebre):
                reponer.append('%s: pedir %s (mínimo %.0f)' % (p.default_code, linea.pedir, linea.punto_pedido))
        entrada = _('Despacho %(p)s · %(f)s', p=picking.name or '—', f='; '.join(filas) or _('sin líneas'))
        regla = _('Solo se despacha lo reservado (disponible = físico − reservado). Si tras la venta la posición queda bajo el '
                  'mínimo, se sugiere reponer; la orden de compra la decide Compras.')
        if not picking:
            return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado', 'resultado': _('La venta no tiene orden de despacho.'),
                    'persona': _('Almacén: generar la orden de entrega.')}
        if falta:
            return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'resultado': _('Stock insuficiente: no está todo reservado.'),
                    'persona': _('Compras: reponer (ver Reposición inteligente) o acordar entrega parcial con el cliente.')}
        texto = _('Todo el pedido está reservado en almacén.')
        texto += (' ' + _('Sugerencia a Compras: %s.', '; '.join(reponer))) if reponer else (' ' + _('No requiere reposición.'))
        return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'resultado': texto, 'evidencia': picking.name}

    def _km_estimados(self, caso):
        base = self.env['mys.zona.reparto'].search([('es_base', '=', True)], limit=1)
        zona = caso.sale_id.mys_zona_id
        if not base or not zona:
            return 0.0
        grafo = self.env['mys.hoja.ruta']._grafo()
        dist, _p = dijkstra(grafo, base.id)
        return round(2 * dist.get(zona.id, 0.0), 1)

    def _agente_mantenimiento(self, caso):
        so = caso.sale_id
        if so.mys_modalidad_entrega != 'domicilio':
            caso.transporte = 'no_aplica'
            return {'entrada': _('Entrega: recojo en tienda.'), 'regla': _('Solo se revisa el vehículo si hay reparto.'),
                    'estado': 'ok', 'resultado': _('No requiere vehículo.')}
        vehiculo = self.env['mys.vehiculo'].search([], limit=1)
        equipo = vehiculo.equipment_id
        km = self._km_estimados(caso)
        regla = _('Un activo no se usa si tiene orden correctiva abierta o el preventivo vencido (por días o km). '
                  'Si se bloquea, decide el gerente: mantenimiento y despacho por tercero, o postergar.')
        if not equipo:
            return {'entrada': vehiculo.name or '—', 'regla': regla, 'estado': 'ok', 'resultado': _('Vehículo sin plan de mantenimiento.')}
        r = equipo._mys_evaluar(km)
        entrada = _('%(c)s %(n)s · %(d)s días desde el último preventivo (máx. %(md)s) · %(k)s km desde el servicio (máx. %(mk)s) · '
                    'esta entrega añade ~%(km)s km (ida y vuelta a %(z)s, Dijkstra)',
                    c=r['codigo'] or '', n=r['activo'], d=r['dias_desde_servicio'], md=r['dias_intervalo'],
                    k=r['km_desde_servicio'], mk=r['km_intervalo'], km=km, z=so.mys_zona_id.name)
        exc = self.env['mys.excepcion.operativa'].sudo().search([('tipo', '=', 'MANTENIMIENTO_VENCIDO'),
                                                                 ('referencia', '=', equipo.mys_codigo)], limit=1, order='id desc')
        if r['disponible']:
            caso.transporte = 'propio'
            return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': equipo.mys_codigo,
                    'resultado': _('%(n)s disponible: %(m)s Reparto con vehículo propio.', n=r['activo'], m=r['motivo'])}
        if exc and exc.estado == 'aprobada':
            caso.transporte = 'tercero'
            if not equipo.maintenance_ids.filtered(lambda m: not m.stage_id.done and m.maintenance_type == 'preventive'):
                equipo.sudo().action_mys_solicitar_preventivo()
            return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': exc.codigo,
                    'resultado': _('El gerente aprobó (%(c)s): preventivo programado para %(n)s y despacho por tercero (inDrive, '
                                   'costo estimado S/ %(s).2f).', c=exc.codigo, n=r['activo'], s=caso.costo_transporte)}
        if exc and exc.estado == 'rechazada':
            return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado', 'evidencia': exc.codigo,
                    'resultado': _('El gerente decidió postergar (%s). La entrega espera el mantenimiento.', exc.codigo),
                    'persona': _('Mantenimiento: cerrar la orden preventiva para liberar el vehículo.')}
        exc = self.env['mys.excepcion.operativa']._registrar(
            'MANTENIMIENTO_VENCIDO', equipo.mys_codigo,
            _('Caso %(c)s · venta %(v)s a %(z)s: %(n)s no está disponible. %(m)s Opciones: hacer el preventivo y despachar por '
              'tercero (inDrive, ~S/ %(s).2f) o postergar la entrega (también se posterga la factura y el cobro).',
              c=caso.codigo, v=so.name, z=so.mys_zona_id.name, n=r['activo'], m=r['motivo'], s=caso.costo_transporte),
            impacto=caso.costo_transporte, registro=equipo, opciones='mantenimiento_y_tercero,postergar')
        return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado', 'evidencia': exc.codigo,
                'resultado': _('Vehículo NO disponible: %(m)s Excepción %(c)s escalada al gerente.', m=r['motivo'], c=exc.codigo),
                'persona': _('Gerente: decidir %s (aprobar = preventivo + despacho por tercero; rechazar = postergar).', exc.codigo)}

    def _agente_logistica(self, caso):
        so = caso.sale_id
        picking = self._salida(so)
        regla = _('La factura exige constancia de entrega: la entrega se valida con quién y cuándo entregó (POD). '
                  'Con vehículo propio va en una hoja de ruta; con tercero, Almacén registra la entrega.')
        entrada = _('Despacho %(p)s · transporte: %(t)s · distrito %(z)s', p=picking.name, z=so.mys_zona_id.name or '—',
                    t=dict(caso._fields['transporte'].selection).get(caso.transporte, '—'))
        if picking.state == 'done':
            return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': picking.name,
                    'resultado': _('Entrega aceptada el %(f)s; registrada por %(u)s (%(t)s).',
                                   f=fields.Datetime.context_timestamp(self, picking.date_done).strftime('%d/%m/%Y %H:%M'),
                                   u=picking.mys_responsable_id.name or '—',
                                   t=dict(caso._fields['transporte'].selection).get(caso.transporte, ''))}
        if caso.transporte == 'tercero':
            return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'resultado': _('Despacho por tercero autorizado; falta la constancia.'),
                    'persona': _('Almacén: entregar con inDrive y pulsar «Registrar entrega por tercero» en el caso.')}
        if caso.transporte == 'no_aplica':
            return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'resultado': _('Recojo en tienda: falta la constancia de entrega.'),
                    'persona': _('Almacén: validar la salida cuando el cliente recoja y firme la recepción.')}
        parada = self.env['mys.hoja.ruta.parada'].sudo().search([('picking_id', '=', picking.id)], limit=1)
        if parada:
            return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'evidencia': parada.hoja_id.name,
                    'resultado': _('En la ruta %(h)s, parada %(s)s.', h=parada.hoja_id.name, s=parada.secuencia),
                    'persona': _('Repartidor: marcar «Entregado» en la hoja de ruta.')}
        return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'resultado': _('Listo para programar en una ruta.'),
                'persona': _('Almacén: «Planificar rutas de hoy».')}

    def _agente_factura(self, caso):
        so = caso.sale_id
        picking = self._salida(so)
        facturas = so.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')
        regla = _('Solo se factura lo entregado y aceptado: factura con constancia de entrega (POD). Factura si el cliente tiene '
                  'RUC; si no, boleta. Los precios incluyen IGV.')
        entrada = _('Entrega %(p)s: %(e)s · facturas emitidas: %(f)s', p=picking.name,
                    e=_('aceptada') if picking.state == 'done' else _('pendiente'), f=', '.join(facturas.mapped('name')) or _('ninguna'))
        if facturas:
            f = facturas[0]
            return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': f.name,
                    'resultado': _('%(d)s %(n)s emitida: base S/ %(b).2f + IGV S/ %(i).2f = S/ %(t).2f; vence el %(v)s. '
                                   'Nace la cuenta por cobrar (12).', d=f.l10n_latam_document_type_id.name or '', n=f.mys_serie_numero,
                                   b=f.amount_untaxed, i=f.amount_tax, t=f.amount_total, v=f.invoice_date_due.strftime('%d/%m/%Y'))}
        if picking.state != 'done':
            return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado',
                    'resultado': _('Factura BLOQUEADA: falta la constancia de entrega aceptada.'),
                    'persona': _('Esperar la entrega (Logística).')}
        return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'evidencia': picking.name,
                'resultado': _('Factura lista para emitir: la entrega %s fue aceptada.', picking.name),
                'persona': _('Contabilidad: pulsar «Emitir factura» en el caso (o desde la venta).')}

    def _agente_cobro(self, caso):
        f = caso.sale_id.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')[:1]
        regla = _('El cobro se aplica cuando el abono del banco coincide en monto y referencia con la factura; un abono sin '
                  'referencia no se aplica: se escala antes.')
        entrada = _('%(n)s · saldo S/ %(s).2f · estado %(e)s', n=f.mys_serie_numero, s=f.amount_residual, e=f.payment_state)
        lineas = self.env['mys.extracto.linea'].sudo().search([('referencia', '=ilike', f.mys_serie_numero)]) if f else self.env['mys.extracto.linea']
        conciliada = lineas.filtered(lambda l: l.estado == 'conciliado')
        if f and f.payment_state in ('paid', 'in_payment') and conciliada:
            return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': conciliada[0].extracto_id.name,
                    'resultado': _('Abono del %(d)s por S/ %(m).2f conciliado con %(n)s: CxC en cero y banco (104) actualizado.',
                                   d=conciliada[0].fecha.strftime('%d/%m/%Y'), m=conciliada[0].monto, n=f.mys_serie_numero)}
        sin_ref = self.env['mys.extracto.linea'].sudo().search([('estado', '=', 'sin_identificar'), ('monto', '=', f.amount_total)], limit=1) if f else False
        if sin_ref:
            return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado', 'evidencia': sin_ref.extracto_id.name,
                    'resultado': _('Hay un abono de S/ %.2f SIN referencia: no se aplica automáticamente.', sin_ref.monto),
                    'persona': _('Contabilidad: identificar al cliente con el banco antes de aplicar (excepción BANCO_SIN_IDENTIFICAR).')}
        return {'entrada': entrada, 'regla': regla, 'estado': 'espera', 'resultado': _('Esperando el abono del cliente.'),
                'persona': _('Contabilidad: registrar el cobro e importar/conciliar el extracto bancario.')}

    def _agente_ceo(self, caso):
        so = caso.sale_id
        picking = self._salida(so)
        f = so.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state == 'posted')[:1]
        costo = -sum(picking.move_ids.stock_valuation_layer_ids.mapped('value'))
        flete = caso.costo_transporte if caso.transporte == 'tercero' else 0.0
        margen = f.amount_untaxed - costo - flete
        inicio = so.date_order
        cobro = max(f.line_ids.matched_credit_ids.mapped('max_date') or [None]) if f else None
        excs = self.env['mys.excepcion.operativa'].sudo().search([('resumen', 'ilike', caso.codigo)])
        resumen = _(
            'Venta %(v)s a %(c)s: ingreso S/ %(i).2f sin IGV, costo de ventas S/ %(k).2f, transporte tercero S/ %(fl).2f → '
            'margen bruto S/ %(m).2f (%(p).1f %%). Pedido→entrega %(de)s días; pedido→cobro %(dc)s días. '
            'Excepciones: %(e)s.', v=so.name, c=so.partner_id.name, i=f.amount_untaxed, k=costo, fl=flete, m=margen,
            p=100 * margen / f.amount_untaxed if f.amount_untaxed else 0,
            de=(picking.date_done - inicio).days if picking.date_done else '—',
            dc=(datetime.combine(cobro, datetime.min.time()) - inicio).days if cobro else '—',
            e='; '.join('%s %s (%s)' % (x.codigo, x.tipo, x.decision or x.estado) for x in excs) or _('ninguna'))
        decision = _('Gerente: aprobar un plan preventivo para la trimoto ACT-TRI-01 (cada 90 días o 1 500 km) y su presupuesto, '
                     'para no volver a pagar transporte tercero ni retrasar facturas y cobros; revisar el stock de lo que se vende.')
        caso.write({'resumen_ceo': resumen, 'decision_humana': decision})
        return {'entrada': _('Recorrido completo del caso, factura, costo del despacho y excepciones.'),
                'regla': _('El CEO resume ingreso, costo, margen, tiempos y riesgos, y recomienda; la decisión es del gerente.'),
                'estado': 'ok', 'resultado': resumen + ' ' + decision, 'evidencia': caso.codigo}

    # ------------------------------------------------------------------ agentes del caso de abastecimiento
    # Las cifras salen de mys.ops.api._abast_calcular (las mismas que leen los chats W4, W8, W6, W9 y W7). Cada agente
    # recibe lo que entregó el anterior, aplica su regla y se detiene si la regla exige a una persona.
    def _abast(self):
        return self.env['mys.ops.api'].sudo()._abast_calcular()

    @staticmethod
    def _num(x):
        return ('%g' % round(x, 2))

    @staticmethod
    def _fecha(iso):
        return datetime.fromisoformat(iso).strftime('%d/%m/%Y') if iso else '—'

    def _agente_a_comercial(self, caso):
        """W4 · Comercial: demanda de 90 días por modelo (promedio de 6 meses frente a 3 y 12) y clasificación ABC."""
        c = self._abast()['comercial']
        n = self._num

        def tendencia(m):   # misma regla que lee el chat W4 (caso_abastecimiento._abast_tendencia)
            return {'en subida': '↑', 'en bajada': '↓'}.get(m['tendencia'], 'estable')
        filas = ['%s: %s al mes (últimos 3 meses %s, %s), %s en 90 días, clase %s' % (
            m['modelo'], n(m['demanda_mensual']), n(m['demanda_3m']), tendencia(m), n(m['demanda_90d']), m['clase'])
            for m in sorted(c['modelos'], key=lambda m: (-m['demanda_mensual'], m['modelo']))]
        ventas = self.env['sale.order'].sudo().search_count([('name', '=like', 'NV-%')])
        resultado = _('%(f)s. Total: %(t)s consolas al mes; los 5 modelos son el %(p)s %% de la demanda y %(s)s de %(m)s modelos no '
                      'vendieron nada entre junio y noviembre. %(d)s', f='; '.join(filas), t=n(c['consolas_por_mes']),
                      p=round(100 * c['participacion_5_criticos']), s=c['modelos_sin_venta_6_meses'], m=c['modelos_en_catalogo'],
                      d=c['kit_consola_pantalla'])
        return {'entrada': _('Ventas de 12 meses por modelo (01/12/2025 al corte del 15/12/2026): %(m)s modelos de consola y %(v)s '
                             'ventas de las dos tiendas (La 50 y Carabayllo).', m=c['modelos_en_catalogo'], v=ventas),
                'regla': c['regla'], 'estado': 'ok', 'resultado': resultado, 'evidencia': 'NV-00001…NV-%05d' % ventas}

    def _agente_a_logistica(self, caso):
        """W8 · Logística: conteo frente al ERP, cobertura, fecha de agotamiento y venta en riesgo. Se detiene hasta que Almacén valide."""
        r = self._abast()
        l = r['logistica']
        causas = self.env['mys.ops.api'].sudo()._caso_abast().get('conteo_causas', {})
        n, f = self._num, self._fecha
        filas, difs = [], []
        for m in l['modelos']:
            dif = ' (%s%d)' % ('−' if m['diferencia'] < 0 else '+', abs(m['diferencia'])) if m['diferencia'] else ''
            cob = _('cobertura %s días, se agota el %s', n(m['cobertura_dias']), f(m['se_agota'])) if m['se_agota'] else \
                _('cobertura %s días, sin riesgo de agotarse antes de la importación', n(m['cobertura_dias']))
            filas.append('%s: ERP %s, conteo %s%s, %s, %s, venta en riesgo %s' % (
                m['modelo'], m['stock_erp'], m['conteo'], dif, cob, m['estado'], soles(m['venta_en_riesgo'], 0)))
            if m['diferencia']:
                difs.append('%s %s%d%s' % (m['modelo'], '−' if m['diferencia'] < 0 else '+', abs(m['diferencia']),
                                           ' (%s)' % causas[m['codigo']] if causas.get(m['codigo']) else ''))
        resultado = _('%(f)s. El ERP muestra %(e)s consolas y el conteo %(c)s: diferencia de %(d)s unidades (%(x)s). '
                      'Venta en riesgo hasta la importación: %(v)s.', f='; '.join(filas), e=l['stock_erp'], c=l['conteo'],
                      d=('−' if l['diferencia'] < 0 else '') + str(abs(l['diferencia'])), x='; '.join(difs),
                      v=soles(l['venta_en_riesgo'], 0))
        base = {'entrada': _('Stock del ERP, conteo físico del 15/12/2026 (tienda y almacén) y la demanda de 90 días de Comercial (W4).'),
                'regla': l['regla'], 'evidencia': 'CONTEO-%s' % r['fecha_corte']}
        if not caso.conteo_validado_por:
            return dict(base, estado='espera', resultado=resultado + ' ' + _('El ajuste del conteo queda pendiente: el agente no corrige el stock.'),
                        persona=_('Almacén: validar el conteo (diferencia de %s unidades) con «Validar conteo».', l['diferencia']))
        return dict(base, estado='ok', resultado=resultado + ' ' + _('Almacén validó el conteo (%(u)s, %(f)s).', u=caso.conteo_validado_por.name,
                    f=fields.Datetime.context_timestamp(self, caso.conteo_validado_en).strftime('%d/%m/%Y %H:%M')))

    def _agente_a_compra(self, caso):
        """W6 · Operaciones: compra local en Perú frente a importación, con los tres precios y los plazos."""
        r = self._abast()
        o = r['operaciones']
        datos = self.env['mys.ops.api'].sudo()._caso_abast()
        P = datos['parametros']
        n = self._num
        local = ['%s %s (%s)' % (m['modelo'], m['compra_local'], soles(m['costo_compra_local'])) for m in o['modelos']]
        lote = o['lote']
        imp = ['%s %s' % (m['modelo'], m['unidades']) for m in lote['modelos'][:5]]
        resultado = _('Compra local en Perú (llega en %(d)s días; recojo el %(r)s): %(l)s → %(lu)s unidades, %(lc)s. '
                      'Lote de temporada a China (llega el %(i)s): %(iu)s consolas de %(mi)s modelos que rotan (%(im)s…), %(ic)s '
                      '(US$ %(usd)s); mínimo %(min)s consolas.', d=P['dias_compra_local'],
                      r=self._fecha(datos['fechas']['recojo_compra_local']), l='; '.join(local), lu=o['compra_local_unidades'],
                      lc=soles(o['compra_local_costo']), i=self._fecha(r['llegada_importacion']), im='; '.join(imp),
                      iu=lote['unidades'], mi=lote['modelos_incluidos'], ic=soles(lote['costo']), usd='{:,.0f}'.format(lote['usd']),
                      min=lote['minimo'])
        _espera, b, c = o['plan']['alternativas']
        resultado += (f" El cálculo con reserva es C, con {soles(c['sobrecosto'])} de sobrecosto. "
                      f"Por urgencia (B), {b['unidades_locales']} locales por {soles(b['compra_local'])} "
                      f"y {soles(b['sobrecosto'])} de sobrecosto.")
        return {'entrada': _('Cobertura de Logística (W8), tres precios por consola (venta, proveedor local e importado) y plazos: '
                             'compra local en %(l)s días, importación en %(i)s.', l=P['dias_compra_local'], i=P['dias_importacion']),
                'regla': o['regla'] + ' ' + _('Reserva de %s días.', P['dias_reserva']), 'estado': 'ok', 'resultado': resultado,
                'evidencia': '%s/COMPRA' % caso.codigo}

    def _agente_a_mantenimiento(self, caso):
        """W6 · Operaciones: ¿puede la trimoto recoger la compra local? Preventivo cada 180 días o 1 500 km."""
        datos = self.env['mys.ops.api'].sudo()._caso_abast()
        t, P = datos['trimoto'], datos['parametros']
        equipo = self.env['maintenance.equipment'].sudo().search([('mys_codigo', '=', t['codigo'])], limit=1)
        regla = _('Un vehículo no se usa si el preventivo venció: cada %(d)s días o %(k)s km. Si se bloquea, decide el gerente: '
                  'hacer el preventivo y recoger con transporte externo, o arriesgar el vehículo.',
                  d=t['intervalo_dias'], k=self._num(t['intervalo_km']))
        entrada = _('%(c)s · último preventivo el %(u)s con %(k)s km · hoy %(h)s km → %(d)s días y %(r)s km desde el servicio '
                    '(máximo %(md)s días o %(mk)s km). Recojo de la compra local el %(f)s.', c=t['codigo'], u=self._fecha(t['ultimo_preventivo']),
                    k=self._num(t['km_ultimo']), h=self._num(t['km_actual']), d=t['dias'], r=self._num(t['km_recorridos']),
                    md=t['intervalo_dias'], mk=self._num(t['intervalo_km']), f=self._fecha(datos['fechas']['recojo_compra_local']))
        if t['dias'] <= t['intervalo_dias'] and t['km_recorridos'] <= t['intervalo_km']:
            return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': t['codigo'],
                    'resultado': _('La trimoto está disponible para el recojo.')}
        Exc = self.env['mys.excepcion.operativa']
        exc = Exc.sudo().search([('tipo', '=', 'MANTENIMIENTO_VENCIDO'), ('resumen', 'ilike', caso.codigo)], limit=1, order='id desc')
        costo = P['preventivo'] + P['transporte_externo']
        if exc and exc.estado == 'aprobada':
            if equipo and not equipo.maintenance_ids.filtered(lambda m: not m.stage_id.done and m.maintenance_type == 'preventive'):
                equipo.action_mys_solicitar_preventivo()
            return {'entrada': entrada, 'regla': regla, 'estado': 'ok', 'evidencia': exc.codigo,
                    'resultado': _('El gerente aprobó (%(c)s): preventivo de la trimoto (%(p)s) y recojo con transporte externo (%(t)s).',
                                   c=exc.codigo, p=soles(P['preventivo'], 0), t=soles(P['transporte_externo'], 0))}
        if exc and exc.estado == 'rechazada':
            return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado', 'evidencia': exc.codigo,
                    'resultado': _('El gerente decidió arriesgar el vehículo o postergar (%s). El recojo espera el mantenimiento.', exc.codigo),
                    'persona': _('Mantenimiento: cerrar el preventivo para liberar la trimoto.')}
        exc = Exc._registrar(
            'MANTENIMIENTO_VENCIDO', '%s · %s' % (t['codigo'], caso.codigo),
            _('Caso %(c)s: la trimoto %(t)s lleva %(d)s días y %(k)s km sin preventivo (máximo %(md)s días o %(mk)s km) y está '
              'bloqueada para recoger la compra local del %(f)s. Opciones: preventivo (%(p)s) y recojo con transporte externo '
              '(%(x)s), o arriesgar el vehículo.', c=caso.codigo, t=t['codigo'], d=t['dias'], k=self._num(t['km_recorridos']),
              md=t['intervalo_dias'], mk=self._num(t['intervalo_km']), f=self._fecha(datos['fechas']['recojo_compra_local']),
              p=soles(P['preventivo'], 0), x=soles(P['transporte_externo'], 0)),
            impacto=costo, registro=equipo, opciones='mantenimiento_y_tercero,postergar')
        return {'entrada': entrada, 'regla': regla, 'estado': 'bloqueado', 'evidencia': exc.codigo,
                'resultado': _('Trimoto BLOQUEADA (%(d)s días y %(k)s km). Propone el preventivo (%(p)s) y el recojo con transporte '
                               'externo (%(x)s). Excepción %(c)s escalada al gerente.', d=t['dias'], k=self._num(t['km_recorridos']),
                               p=soles(P['preventivo'], 0), x=soles(P['transporte_externo'], 0), c=exc.codigo),
                'persona': _('Gerente: decidir %s (aprobar = preventivo + transporte externo; rechazar = arriesgar el vehículo).', exc.codigo)}

    def _agente_a_finanzas(self, caso):
        """W9 · Finanzas: cierre de cajas (importe, fecha y referencia), dinero disponible y costo de proteger la venta."""
        r = self._abast()
        f = r['finanzas']
        causas = '; '.join('%s %s' % (x['causa'], soles(x['importe'], 0)) for x in f['causas'])
        resultado = _('Cierre de cajas al 15/12: sistema %(s)s, conciliado %(c)s → diferencia de %(d)s (%(x)s). Disponible para comprar: '
                      '%(c)s − %(o)s de obligaciones − %(r)s de reserva = %(disp)s. Pago de B del 16/12 (Rio y Star, adelanto del 20 %% de la '
                      'importación, preventivo y transporte): %(p)s. Sobrecosto de B: %(sc)s. Saldo de la importación: %(si)s.',
                      s=soles(f['total_sistema'], 0), c=soles(f['total_conciliado'], 0), d=soles(f['diferencia'], 0), x=causas,
                      o=soles(f['obligaciones'], 0), r=soles(f['reserva_minima'], 0), disp=soles(f['disponible'], 0),
                      p=soles(f['pago_16_12']), sc=soles(f['sobrecosto_compra_local']), si=soles(f['saldo_importacion']))
        er = f['estado_resultados']
        resultado += ' ' + _('Estado de resultados estimado de B frente a A (%(n)s consolas que faltarían): ventas %(v)s − consolas '
                             'locales %(cc)s − pantallas %(cp)s = margen bruto %(m)s; − preventivo y transporte %(g)s = utilidad '
                             'operativa %(u)s, que con A se pierde. Sin instalación ni IGV.',
                             n=er['consolas'], v=soles(er['ingresos'], 0), cc=soles(er['costo_consolas_local'], 0),
                             cp=soles(er['costo_pantallas'], 0), m=soles(er['margen_bruto'], 0), g=soles(er['gastos_operativos'], 0),
                             u=soles(er['utilidad_operativa'], 0))
        base = {'entrada': _('Cobros de diciembre (60 %% por Yape), saldos del sistema y del extracto, y el pago que propone Operaciones (W6).'),
                'regla': f['regla'], 'evidencia': 'YP-88412'}
        if not caso.caja_aprobada_por:
            return dict(base, estado='espera', resultado=resultado,
                        persona=_('Finanzas: aprobar la corrección de %s con «Aprobar corrección de caja».', soles(f['diferencia'], 0)))
        return dict(base, estado='ok', resultado=resultado + ' ' + _('Finanzas aprobó la corrección (%(u)s, %(f)s).', u=caso.caja_aprobada_por.name,
                    f=fields.Datetime.context_timestamp(self, caso.caja_aprobada_en).strftime('%d/%m/%Y %H:%M')))

    def _agente_a_ceo(self, caso):
        """W7 · CEO: alternativas A, B y C con su sobrecosto y la venta que protegen. Propone; decide el gerente."""
        r = self._abast()
        alt = {a['opcion']: a for a in r['ceo']['alternativas']}
        a, b, c = (alt[k] for k in 'ABC')
        plan = r['ceo']

        def lote(datos):
            if not datos:
                return ''
            modelos = ', '.join('%s %s' % (m['unidades'], m['modelo']) for m in datos['modelos'])
            return '%s · %s (%s)' % (self._fecha(datos['fecha']), modelos, soles(datos['costo']))

        texto = (
            f"A. Esperar. Faltarían {a['faltan']} consolas y se arriesgan {soles(a['venta_en_riesgo'], 0)}. "
            f"B. Comprar por urgencia, {b['unidades_locales']} locales. {lote(b['compra_inicial'])}. "
            + (f"{lote(b['compra_diferida'])}. " if b['compra_diferida'] else '')
            + f"Pago inicial {soles(b['pago_hoy'])}. Sobrecosto {soles(b['sobrecosto'])}. "
            f"C. Comprar {c['unidades_locales']} locales por {soles(c['compra_local'])}. "
            f"Pago inicial {soles(c['pago_hoy'])}. Sobrecosto {soles(c['sobrecosto'])}. "
            f"B y C incluyen el adelanto de {soles(plan['adelanto_importacion'])} y servicios de "
            f"{soles(plan['servicios'])}. Saldo {soles(plan['saldo_importacion'])} el {self._fecha(plan['fecha_saldo'])}. "
            f"Importación de {plan['importacion_bc']['unidades']} unidades. Llegada {lote(plan['importacion_bc'])}. "
            f"Recomendación {plan['recomendacion']}")
        decision = _('Gerente: elegir A, B o C con su motivo. El agente recomienda %s.', plan['opcion_recomendada'])
        base = {'entrada': _('Demanda (W4), cobertura (W8), compra local e importación (W6), caja y sobrecosto (W9).'),
                'regla': _('Sobrecosto de comprar en Perú frente a la venta en riesgo; el CEO recomienda y la decisión es del gerente.'),
                'evidencia': caso.codigo}
        if not caso.decision_compra:
            caso.write({'resumen_ceo': texto, 'decision_humana': decision})
            return dict(base, estado='espera', resultado=texto,
                        persona=_('Gerente: decidir la alternativa A, B o C con su motivo.'))
        elegida = dict(caso._fields['decision_compra'].selection)[caso.decision_compra]
        cierre = _('El gerente decidió la alternativa %(o)s (%(u)s, %(f)s). Motivo: %(m)s', o=elegida, u=caso.decidida_por.name,
                   f=fields.Datetime.context_timestamp(self.with_context(tz='America/Lima'), caso.decidida_en).strftime('%d/%m/%Y %H:%M'), m=caso.motivo_decision)
        caso.write({'resumen_ceo': texto, 'decision_humana': cierre})
        return dict(base, estado='ok', resultado=texto + ' ' + cierre)


class EventosPicking(models.Model):
    _inherit = 'stock.picking'

    def _action_done(self):
        r = super()._action_done()
        for p in self.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state == 'done' and p.sale_id):
            self.env['mys.orquestador'].sudo()._evento('entrega', p)
        return r


class EventosFactura(models.Model):
    _inherit = 'account.move'

    def _post(self, soft=True):
        r = super()._post(soft=soft)
        for m in self.filtered(lambda m: m.move_type == 'out_invoice'):
            self.env['mys.orquestador'].sudo()._evento('factura', m)
        return r


class EventosExcepcion(models.Model):
    _inherit = 'mys.excepcion.operativa'

    def _decidir(self, aprobar):
        r = super()._decidir(aprobar)
        self.env['mys.orquestador'].sudo()._evento('decision', self)
        return r


class EventosBanco(models.Model):
    _inherit = 'mys.extracto.bancario'

    def action_conciliar(self):
        r = super().action_conciliar()
        self.env['mys.orquestador'].sudo()._evento('conciliacion', self)
        return r
