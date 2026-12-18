"""Base de conocimiento: las reglas del negocio que usan los agentes y el orquestador, editables por Gerencia."""
from odoo import api, fields, models

from .ops_api import _salida


class Conocimiento(models.Model):
    _name = 'mys.conocimiento'
    _description = 'Regla del negocio (base de conocimiento de los agentes)'
    _order = 'orden, id'

    codigo = fields.Char('Código', required=True)
    name = fields.Char('Regla', required=True)
    descripcion = fields.Text('Cómo se aplica', required=True)
    valor = fields.Float('Valor')
    unidad = fields.Char('Unidad')
    parametro = fields.Char('Parámetro del cálculo', help='Clave que lee el cálculo del caso (por ejemplo minimo_importacion).')
    responsable = fields.Char('Responsable')
    agentes = fields.Char('Agentes que la usan')
    orden = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [('codigo_unico', 'unique(codigo)', 'El código de la regla debe ser único.')]

    @api.model
    def _parametros(self):
        """Valores vigentes que reemplazan a los del caso (solo reglas activas con parámetro)."""
        salida = {}
        for r in self.sudo().search([('parametro', '!=', False)]):
            for clave in r.parametro.split(','):
                clave = clave.strip()
                if clave:
                    salida[clave] = int(r.valor) if float(r.valor).is_integer() else r.valor
        return salida


class ConocimientoApi(models.AbstractModel):
    _inherit = 'mys.ops.api'

    @api.model
    @_salida
    def agente_conocimiento(self):
        """Reglas del negocio vigentes para los chats (base_conocimiento)."""
        self._permitir()
        return {'reglas': [{'codigo': r.codigo, 'regla': r.name, 'como_se_aplica': r.descripcion,
                            'valor': r.valor if r.unidad else None, 'unidad': r.unidad or '', 'responsable': r.responsable or '',
                            'agentes': r.agentes or ''} for r in self.env['mys.conocimiento'].sudo().search([])]}
