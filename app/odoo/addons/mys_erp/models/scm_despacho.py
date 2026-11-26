"""Despacho a domicilio en cuatrimoto: dónde entregar, qué cabe y en qué orden.

- La modalidad (recojo en tienda o envío a domicilio) y el distrito se registran en la COTIZACIÓN, porque ahí el
  cliente acepta condiciones; se proponen desde la dirección del cliente (contacto o lead) y deben estar antes
  de «1. Preparar / enviar».
- Planificar: elige las entregas que caben en la cuatrimoto (mochila 0/1 por peso y control de volumen,
  priorizando lo comprometido para hoy), calcula los caminos más cortos entre distritos con Dijkstra y ordena
  las paradas (vecino más cercano + 2-opt). Si no cabe todo, arma un segundo viaje.
"""
from datetime import datetime, time, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .algoritmos import matriz_distancias, mochila, ordenar_paradas, largo_recorrido


class ZonaReparto(models.Model):
    _name = 'mys.zona.reparto'
    _description = 'Zona de reparto (nodo del grafo de rutas)'
    _order = 'es_base desc, name'

    name = fields.Char('Zona', required=True)
    district_id = fields.Many2one('l10n_pe.res.city.district', 'Distrito')
    es_base = fields.Boolean('Es la tienda / almacén')
    latitud = fields.Float(digits=(10, 6))
    longitud = fields.Float(digits=(10, 6))
    tramo_ids = fields.One2many('mys.tramo', 'zona_a_id', 'Tramos')


class Tramo(models.Model):
    _name = 'mys.tramo'
    _description = 'Tramo de calle entre dos zonas (arista del grafo)'

    zona_a_id = fields.Many2one('mys.zona.reparto', required=True, ondelete='cascade')
    zona_b_id = fields.Many2one('mys.zona.reparto', required=True, ondelete='cascade')
    km = fields.Float('Km por vía', required=True)


class Vehiculo(models.Model):
    _name = 'mys.vehiculo'
    _description = 'Vehículo de reparto'

    name = fields.Char(required=True)
    capacidad_kg = fields.Float('Carga máxima (kg)', required=True)
    capacidad_m3 = fields.Float('Volumen de la caja (m³)', required=True, digits=(6, 3))
    velocidad_kmh = fields.Float('Velocidad media en ciudad (km/h)', default=22)
    minutos_por_parada = fields.Float('Minutos por entrega', default=8)
    max_viajes = fields.Integer('Viajes por día', default=3)
    costo_km = fields.Float('Costo por km (S/)', default=0.45)
    active = fields.Boolean(default=True)


class SaleOrderEntrega(models.Model):
    _inherit = 'sale.order'

    mys_modalidad_entrega = fields.Selection([('recojo', 'Recojo en tienda'), ('domicilio', 'Envío a domicilio')],
                                             'Modalidad de entrega', default='recojo', tracking=True)
    mys_zona_id = fields.Many2one('mys.zona.reparto', 'Distrito de entrega', tracking=True,
                                  compute='_compute_zona', store=True, readonly=False)
    mys_referencia_entrega = fields.Char('Referencia de la dirección')

    @api.depends('partner_shipping_id', 'mys_modalidad_entrega')
    def _compute_zona(self):
        Zona = self.env['mys.zona.reparto'].sudo()
        for o in self:
            distrito = o.partner_shipping_id.l10n_pe_district if 'l10n_pe_district' in o.partner_shipping_id._fields else False
            propuesta = Zona.search([('district_id', '=', distrito.id)], limit=1) if distrito else Zona
            o.mys_zona_id = o.mys_zona_id or propuesta

    def _mys_check_entrega(self):
        for o in self:
            if o.mys_modalidad_entrega == 'domicilio' and not (o.mys_zona_id and o.partner_shipping_id.street):
                raise UserError(_('Envío a domicilio: complete la dirección (calle) del cliente y el distrito de entrega '
                                  'antes de presentar la cotización.'))

    def action_mys_send(self):
        self._mys_check_entrega()
        return super().action_mys_send()


class HojaRuta(models.Model):
    _name = 'mys.hoja.ruta'
    _description = 'Hoja de ruta de reparto'
    _inherit = ['mail.thread']
    _order = 'fecha desc, viaje'

    name = fields.Char(readonly=True, default='/', copy=False)
    fecha = fields.Date(required=True, default=fields.Date.context_today)
    viaje = fields.Integer(default=1)
    vehiculo_id = fields.Many2one('mys.vehiculo', required=True)
    repartidor_id = fields.Many2one('res.users', 'Repartidor', default=lambda s: s.env.uid)
    estado = fields.Selection([('planificada', 'Planificada'), ('en_ruta', 'En ruta'), ('cerrada', 'Cerrada')],
                              default='planificada', tracking=True)
    parada_ids = fields.One2many('mys.hoja.ruta.parada', 'hoja_id', 'Paradas')
    km_total = fields.Float('Km del recorrido', readonly=True, digits=(8, 1))
    minutos_total = fields.Float('Minutos estimados', readonly=True)
    carga_kg = fields.Float('Carga (kg)', readonly=True)
    carga_m3 = fields.Float('Volumen (m³)', readonly=True, digits=(6, 3))
    uso_capacidad = fields.Float('Uso de la capacidad (%)', readonly=True)
    costo_estimado = fields.Float('Costo estimado (S/)', readonly=True)
    recorrido = fields.Text('Recorrido por distritos', readonly=True)
    nota = fields.Text(readonly=True)

    @api.model
    def _grafo(self):
        grafo = {}
        for t in self.env['mys.tramo'].sudo().search([]):
            grafo.setdefault(t.zona_a_id.id, []).append((t.zona_b_id.id, t.km))
            grafo.setdefault(t.zona_b_id.id, []).append((t.zona_a_id.id, t.km))
        return grafo

    @api.model
    def _pendientes(self):
        ocupadas = self.env['mys.hoja.ruta.parada'].sudo().search([('estado', '=', 'pendiente')]).mapped('picking_id')
        pickings = self.env['stock.picking'].sudo().search([
            ('picking_type_code', '=', 'outgoing'), ('state', '=', 'assigned'),
            ('sale_id.mys_modalidad_entrega', '=', 'domicilio'), ('sale_id.mys_zona_id', '!=', False)])
        return pickings - ocupadas

    @api.model
    def mys_planificar(self, fecha=None, vehiculo_id=None):
        """Crea las hojas de ruta del día. No valida entregas: eso lo hace el repartidor en cada parada."""
        if not (self.env.user.has_group('mys_erp.group_mys_almacen') or self.env.user.has_group('mys_erp.group_mys_manager')
                or self.env.su):
            raise AccessError(_('Solo Almacén o el gerente planifican rutas.'))
        fecha = fields.Date.to_date(fecha) if fecha else fields.Date.context_today(self)
        vehiculo = self.env['mys.vehiculo'].browse(vehiculo_id) if vehiculo_id else self.env['mys.vehiculo'].search([], limit=1)
        base = self.env['mys.zona.reparto'].search([('es_base', '=', True)], limit=1)
        if not vehiculo or not base:
            raise UserError(_('Configure el vehículo y la zona base (tienda) antes de planificar.'))
        pendientes = self._pendientes()
        if not pendientes:
            raise UserError(_('No hay entregas a domicilio listas (reservadas) sin ruta.'))
        grafo = self._grafo()
        nodos = [base.id] + list({p.sale_id.mys_zona_id.id for p in pendientes})
        dist, caminos = matriz_distancias(grafo, nodos)
        sin_camino = [p for p in pendientes if dist[base.id, p.sale_id.mys_zona_id.id] == float('inf')]
        if sin_camino:
            raise UserError(_('Faltan tramos en el mapa para: %s.', ', '.join(set(p.sale_id.mys_zona_id.name for p in sin_camino))))
        limite = datetime.combine(fecha, time.max)
        hojas = self.browse()
        restantes = pendientes
        excedidas = self.env['stock.picking']
        existentes = self.search_count([('fecha', '=', fecha)])
        for n in range(vehiculo.max_viajes):
            if not restantes:
                break
            items = []
            for p in restantes:
                peso = sum(m.product_id.weight * m.product_uom_qty for m in p.move_ids)
                volumen = sum(m.product_id.volume * m.product_uom_qty for m in p.move_ids)
                compromiso = p.mys_entrega_prometida or p.scheduled_date
                urgencia = 30 if compromiso and compromiso <= limite else 10
                atraso = max(0, (fecha - compromiso.date()).days) * 5 if compromiso else 0
                items.append((p.id, peso, volumen, urgencia + atraso + min(p.sale_id.amount_total / 1000.0, 5)))
            demasiado = [i for i in items if i[1] > vehiculo.capacidad_kg or i[2] > vehiculo.capacidad_m3]
            excedidas |= self.env['stock.picking'].browse([i[0] for i in demasiado])
            restantes -= excedidas
            elegidos = mochila([i for i in items if i not in demasiado], vehiculo.capacidad_kg, vehiculo.capacidad_m3)
            if not elegidos:
                break
            elegidas = self.env['stock.picking'].browse(elegidos)
            zonas = [p.sale_id.mys_zona_id.id for p in elegidas]
            orden = ordenar_paradas(base.id, zonas, dist)
            hoja = self.create({'fecha': fecha, 'viaje': existentes + n + 1, 'vehiculo_id': vehiculo.id,
                                'name': 'RUTA/%s/%s' % (fecha.strftime('%Y%m%d'), existentes + n + 1)})
            minutos, secuencia, km_total = 0.0, 0, 0.0
            Zona = self.env['mys.zona.reparto']
            texto = [base.name]
            salida = datetime.combine(fecha, time(9, 0))
            for i in range(1, len(orden)):
                tramo_km = dist[orden[i - 1], orden[i]]
                km_total += tramo_km
                minutos += tramo_km / vehiculo.velocidad_kmh * 60
                via = ' → '.join(Zona.browse(caminos[orden[i - 1], orden[i]]).mapped('name'))
                if orden[i] == base.id:
                    texto.append('(regreso) ' + via)
                    continue
                for p in elegidas.filtered(lambda x: x.sale_id.mys_zona_id.id == orden[i]):
                    secuencia += 1
                    minutos += vehiculo.minutos_por_parada
                    self.env['mys.hoja.ruta.parada'].create({
                        'hoja_id': hoja.id, 'secuencia': secuencia, 'picking_id': p.id, 'zona_id': orden[i],
                        'km_tramo': tramo_km, 'camino': via, 'llegada_estimada': salida + timedelta(minutes=minutos),
                        'peso': next(it[1] for it in items if it[0] == p.id),
                        'volumen': next(it[2] for it in items if it[0] == p.id)})
                    tramo_km = 0.0
                texto.append(via)
            carga = sum(p.peso for p in hoja.parada_ids)
            vol = sum(p.volumen for p in hoja.parada_ids)
            hoja.write({'km_total': km_total, 'minutos_total': round(minutos), 'carga_kg': carga, 'carga_m3': vol,
                        'uso_capacidad': round(100 * max(carga / vehiculo.capacidad_kg, vol / vehiculo.capacidad_m3), 1),
                        'costo_estimado': round(km_total * vehiculo.costo_km, 2), 'recorrido': '\n'.join(texto),
                        'nota': _('Distancias por Dijkstra sobre %s tramos; orden por vecino más cercano + 2-opt.',
                                  sum(len(v) for v in grafo.values()) // 2)})
            hojas |= hoja
            restantes -= elegidas
        if excedidas and hojas:
            hojas[-1:].nota = (hojas[-1:].nota or '') + '\n' + _(
                '%s entrega(s) superan la capacidad de la cuatrimoto (%s): dividir el despacho o usar otro vehículo.',
                len(excedidas), ', '.join(excedidas.mapped('name')))
        if restantes:
            hojas[-1:].nota = (hojas[-1:].nota or '') + '\n' + _('%s entrega(s) no caben hoy en la cuatrimoto: quedan para el siguiente día.',
                                                                len(restantes))
        return hojas.ids

    def action_iniciar(self):
        self.write({'estado': 'en_ruta'})

    def action_planificar_hoy(self):
        ids = self.mys_planificar()
        return {'type': 'ir.actions.act_window', 'res_model': 'mys.hoja.ruta', 'views': [[False, 'list'], [False, 'form']],
                'domain': [('id', 'in', ids)], 'name': _('Rutas planificadas')}


class Parada(models.Model):
    _name = 'mys.hoja.ruta.parada'
    _description = 'Parada de una hoja de ruta'
    _order = 'hoja_id, secuencia'

    hoja_id = fields.Many2one('mys.hoja.ruta', required=True, ondelete='cascade')
    secuencia = fields.Integer()
    picking_id = fields.Many2one('stock.picking', 'Entrega', required=True)
    cliente = fields.Char(related='picking_id.partner_id.name')
    direccion = fields.Char(related='picking_id.partner_id.street')
    referencia = fields.Char(related='picking_id.sale_id.mys_referencia_entrega')
    zona_id = fields.Many2one('mys.zona.reparto', 'Distrito')
    km_tramo = fields.Float('Km desde la parada anterior', digits=(6, 1))
    camino = fields.Char('Camino más corto')
    llegada_estimada = fields.Datetime()
    peso = fields.Float('Kg')
    volumen = fields.Float('m³', digits=(6, 3))
    estado = fields.Selection([('pendiente', 'Pendiente'), ('entregado', 'Entregado'), ('no_entregado', 'No entregado')],
                              default='pendiente')
    entregado_en = fields.Datetime(readonly=True)

    def action_entregar(self):
        for parada in self:
            picking = parada.picking_id
            for move in picking.move_ids:
                move.quantity = move.product_uom_qty
            picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
            parada.write({'estado': 'entregado', 'entregado_en': fields.Datetime.now()})
        for hoja in self.mapped('hoja_id'):
            if all(p.estado != 'pendiente' for p in hoja.parada_ids):
                hoja.estado = 'cerrada'
        return True

    def action_no_entregado(self):
        for parada in self:
            parada.estado = 'no_entregado'
            self.env['mys.excepcion.operativa']._registrar(
                'ENTREGA_NO_REALIZADA', parada.picking_id.name,
                _('La entrega %s a %s no se realizó en la ruta %s. Reprogramar y avisar al cliente.',
                  parada.picking_id.name, parada.zona_id.name, parada.hoja_id.name),
                registro=parada.picking_id, opciones='reprogramar,cancelar', escalar=False)
        return True
