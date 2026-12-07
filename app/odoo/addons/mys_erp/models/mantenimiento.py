"""Mantenimiento de equipos (activos de la PC3) sobre el módulo nativo de Odoo.

Regla de disponibilidad que usan el agente de mantenimiento y el orquestador:
  un activo NO está disponible si tiene una orden correctiva abierta, o si su mantenimiento preventivo
  está vencido por tiempo (días desde el último servicio > intervalo) o por uso (km desde el último servicio
  > intervalo). Si el siguiente uso lo haría superar el intervalo, queda «por vencer» (se avisa, no se bloquea).
Los códigos, ubicaciones funcionales y criticidades vienen del inventario de activos de la PC3.
"""
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class Equipo(models.Model):
    _inherit = 'maintenance.equipment'

    mys_codigo = fields.Char('Código de activo', index=True, help='Código propuesto en la PC3, p. ej. ACT-TRI-01.')
    mys_ubicacion_funcional = fields.Char('Ubicación funcional')
    mys_criticidad = fields.Selection([('alta', 'Alta'), ('media', 'Media'), ('baja', 'Baja')], 'Criticidad', default='media')
    mys_funcion = fields.Char('Función en el negocio')
    mys_ultimo_servicio = fields.Date('Último mantenimiento preventivo')
    mys_dias_intervalo = fields.Integer('Preventivo cada (días)', default=180)
    mys_usa_km = fields.Boolean('Controla kilometraje')
    mys_km_actual = fields.Float('Kilometraje actual')
    mys_km_ultimo_servicio = fields.Float('Km en el último servicio')
    mys_km_intervalo = fields.Float('Preventivo cada (km)', default=3000)
    mys_estado = fields.Selection([('disponible', 'Disponible'), ('por_vencer', 'Preventivo por vencer'),
                                   ('vencido', 'Preventivo vencido'), ('en_reparacion', 'Con orden abierta')],
                                  compute='_compute_estado', string='Estado de mantenimiento')
    mys_motivo = fields.Char(compute='_compute_estado', string='Motivo')

    @api.depends('mys_ultimo_servicio', 'mys_dias_intervalo', 'mys_km_actual', 'mys_km_ultimo_servicio', 'mys_km_intervalo',
                 'maintenance_ids.stage_id', 'maintenance_ids.maintenance_type')
    def _compute_estado(self):
        for e in self:
            r = e._mys_evaluar(0.0)
            e.mys_estado, e.mys_motivo = r['estado'], r['motivo']

    def _mys_evaluar(self, km_previstos=0.0):
        """Regla del agente de mantenimiento. km_previstos: lo que añadiría el siguiente uso (p. ej. una ruta)."""
        self.ensure_one()
        hoy = fields.Date.context_today(self.with_context(tz='America/Lima'))
        abiertas = self.maintenance_ids.filtered(lambda m: not m.stage_id.done and not m.archive)
        correctivas = abiertas.filtered(lambda m: m.maintenance_type == 'corrective')
        dias = (hoy - self.mys_ultimo_servicio).days if self.mys_ultimo_servicio else None
        km = self.mys_km_actual - self.mys_km_ultimo_servicio
        datos = {'codigo': self.mys_codigo, 'activo': self.name, 'criticidad': self.mys_criticidad,
                 'dias_desde_servicio': dias, 'dias_intervalo': self.mys_dias_intervalo,
                 'km_desde_servicio': round(km, 1) if self.mys_usa_km else None,
                 'km_intervalo': self.mys_km_intervalo if self.mys_usa_km else None, 'km_previstos': km_previstos,
                 'ordenes_abiertas': [m.name for m in abiertas]}
        if correctivas:
            return dict(datos, estado='en_reparacion', disponible=False,
                        motivo=_('Tiene la orden correctiva «%s» abierta.', correctivas[0].name))
        if dias is None:
            return dict(datos, estado='vencido', disponible=False, motivo=_('No hay registro de mantenimiento preventivo.'))
        if dias > self.mys_dias_intervalo:
            return dict(datos, estado='vencido', disponible=False,
                        motivo=_('Preventivo vencido: %(d)s días desde el último servicio (máximo %(m)s).', d=dias, m=self.mys_dias_intervalo))
        if self.mys_usa_km and km > self.mys_km_intervalo:
            return dict(datos, estado='vencido', disponible=False,
                        motivo=_('Preventivo vencido: %(k).0f km desde el último servicio (máximo %(m).0f).', k=km, m=self.mys_km_intervalo))
        if self.mys_usa_km and km + km_previstos > self.mys_km_intervalo:
            return dict(datos, estado='por_vencer', disponible=True,
                        motivo=_('Con este uso llegaría a %(k).0f km (máximo %(m).0f): programar el preventivo.', k=km + km_previstos, m=self.mys_km_intervalo))
        if dias + 7 > self.mys_dias_intervalo:
            return dict(datos, estado='por_vencer', disponible=True, motivo=_('El preventivo vence en menos de 7 días.'))
        return dict(datos, estado='disponible', disponible=True, motivo=_('Al día con su plan preventivo.'))

    def action_mys_solicitar_preventivo(self):
        for e in self:
            self.env['maintenance.request'].create({
                'name': _('Preventivo %s', e.mys_codigo or e.name), 'equipment_id': e.id, 'maintenance_type': 'preventive',
                'schedule_date': fields.Datetime.now() + timedelta(hours=2), 'user_id': e.technician_user_id.id or self.env.uid})
        return True


class Solicitud(models.Model):
    _inherit = 'maintenance.request'

    mys_km_servicio = fields.Float('Km al cerrar el servicio')
    mys_costo = fields.Float('Costo del servicio (S/)')

    def write(self, vals):
        resultado = super().write(vals)
        if 'stage_id' in vals:
            for r in self.filtered(lambda r: r.stage_id.done and r.equipment_id):
                if r.maintenance_type == 'preventive':
                    e = r.equipment_id
                    e.sudo().write({'mys_ultimo_servicio': fields.Date.context_today(self),
                                    'mys_km_ultimo_servicio': r.mys_km_servicio or e.mys_km_actual})
                self.env['mys.orquestador'].sudo()._evento('mantenimiento_cerrado', r)
        return resultado


class VehiculoEquipo(models.Model):
    _inherit = 'mys.vehiculo'

    equipment_id = fields.Many2one('maintenance.equipment', 'Activo (mantenimiento)')


class HojaRutaMantenimiento(models.Model):
    _inherit = 'mys.hoja.ruta'

    @api.model
    def mys_planificar(self, fecha=None, vehiculo_id=None):
        """Antes de planificar, el vehículo debe estar disponible según su plan de mantenimiento."""
        vehiculo = self.env['mys.vehiculo'].browse(vehiculo_id) if vehiculo_id else self.env['mys.vehiculo'].search([], limit=1)
        if vehiculo.equipment_id:
            r = vehiculo.equipment_id._mys_evaluar()
            if not r['disponible']:
                with self.env.registry.cursor() as cr:
                    env = self.env(cr=cr)
                    env['mys.excepcion.operativa']._registrar(
                        'MANTENIMIENTO_VENCIDO', vehiculo.equipment_id.mys_codigo or vehiculo.name,
                        _('No se puede programar reparto con %(v)s: %(m)s Opciones: hacer el preventivo y despachar por un '
                          'tercero (inDrive), o postergar las entregas.', v=vehiculo.name, m=r['motivo']),
                        registro=env['maintenance.equipment'].browse(vehiculo.equipment_id.id),
                        opciones='mantenimiento_y_tercero,postergar')
                raise UserError(_('%(v)s no está disponible: %(m)s Se pidió la decisión del gerente.', v=vehiculo.name, m=r['motivo']))
        return super().mys_planificar(fecha, vehiculo_id)

    def write(self, vals):
        resultado = super().write(vals)
        if vals.get('estado') == 'cerrada':
            for h in self.filtered(lambda h: h.vehiculo_id.equipment_id.mys_usa_km):
                h.vehiculo_id.equipment_id.sudo().mys_km_actual += h.km_total
        return resultado
