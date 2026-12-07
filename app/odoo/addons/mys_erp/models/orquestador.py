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
"""
from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .algoritmos import dijkstra

RUTA = [('comercial', 'Agente Comercial'), ('abastecimiento', 'Agente de Abastecimiento y Almacén'),
        ('mantenimiento', 'Agente de Mantenimiento'), ('logistica', 'Agente de Logística'),
        ('factura', 'Agente de Finanzas · facturación'), ('cobro', 'Agente de Finanzas · cobro y conciliación'),
        ('ceo', 'Agente CEO'), ('cerrado', 'Caso cerrado')]
SIGUIENTE = {a: RUTA[i + 1][0] for i, (a, _n) in enumerate(RUTA[:-1])}
RESPONSABLE = {'comercial': 'mys_erp.group_mys_seller', 'abastecimiento': 'mys_erp.group_mys_compras',
               'mantenimiento': 'mys_erp.group_mys_manager', 'logistica': 'mys_erp.group_mys_almacen',
               'factura': 'mys_erp.group_mys_finanzas', 'cobro': 'mys_erp.group_mys_finanzas', 'ceo': 'mys_erp.group_mys_manager'}


class Caso(models.Model):
    _name = 'mys.caso'
    _description = 'Caso integrado coordinado por el orquestador'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    _rec_name = 'codigo'

    codigo = fields.Char(readonly=True, default='/', copy=False, index=True)
    nombre = fields.Char('Caso', required=True)
    sale_id = fields.Many2one('sale.order', 'Venta', required=True, readonly=True)
    cliente = fields.Char(related='sale_id.partner_id.name')
    total = fields.Monetary(related='sale_id.amount_total', currency_field='currency_id')
    currency_id = fields.Many2one(related='sale_id.currency_id')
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

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if v.get('codigo', '/') == '/':
                v['codigo'] = self.env['ir.sequence'].sudo().next_by_code('mys.caso') or '/'
        return super().create(vals_list)

    def action_avanzar(self):
        self.env['mys.orquestador'].sudo()._avanzar(self)
        return True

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
                           resultado=_('Envía el caso a %s.', dict(RUTA)[SIGUIENTE[etapa]]), siguiente=dict(RUTA)[SIGUIENTE[etapa]])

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
