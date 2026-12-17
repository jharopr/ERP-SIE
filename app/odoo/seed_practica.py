"""Escenarios de PRÁCTICA para la defensa individual. Se ejecuta con `odoo shell` (ver scripts/seed_practica.py).

No forman parte del caso del video (CASO-2026-001) y no lo modifican. Todos los datos son SINTÉTICOS:
- Logística: cuatro ventas a domicilio con subwoofers (9 kg y 0,06 m³ cada uno). Juntas no caben en un viaje de la
  trimoto (300 kg / 1 m³) y una sola de ellas supera la capacidad: sirven para ver la mochila, Dijkstra y los avisos.
- Mantenimiento: multímetro con el preventivo por vencer y fuente de la tienda 2 con un correctivo abierto.
Idempotente: si ya se cargaron, no duplica nada.
"""
from datetime import datetime, time, timedelta

from odoo import fields

env = env(context=dict(env.context, tz='America/Lima', lang='es_PE', tracking_disable=True))  # noqa: F821
log = lambda *a: print('[PR]', *a)
HOY = fields.Date.context_today(env.user)

# 1. Ventas a domicilio para planificar rutas (referencia PRACTICA-n)
VENTAS = [
    ('PRACTICA-1', 'San Martín de Porres', 'LGY-12-4D', 12),   # 108 kg · 0,72 m³
    ('PRACTICA-2', 'Rímac', 'BASS-10', 8),                      # 72 kg · 0,48 m³
    ('PRACTICA-3', 'Independencia', 'SWA10', 6),                # 54 kg · 0,36 m³
    ('PRACTICA-4', 'Los Olivos', 'R3-12', 18),                  # 162 kg · 1,08 m³: no cabe ni sola
]
SO = env['sale.order']
clientes = env['res.partner'].search([('mys_demo', '=', True), ('vat', '!=', False), ('is_company', '=', False)], limit=8)
promesa = datetime.combine(HOY, time(17, 0)) + timedelta(hours=5)  # 17:00 de Lima expresado en UTC
for i, (ref, distrito, sku, qty) in enumerate(VENTAS):
    if SO.search_count([('client_order_ref', '=', ref)]):
        continue
    producto = env['product.product'].search([('default_code', '=', sku)], limit=1)
    zona = env['mys.zona.reparto'].search([('name', '=', distrito)], limit=1)
    if not producto or not zona or producto.qty_available < qty:
        raise SystemExit('Falta el producto %s, su stock o la zona %s.' % (sku, distrito))
    so = SO.create({'partner_id': clientes[i % len(clientes)].id, 'client_order_ref': ref,
                    'mys_modalidad_entrega': 'domicilio', 'mys_zona_id': zona.id, 'commitment_date': promesa,
                    'mys_referencia_entrega': 'Práctica: referencia sintética %s' % (i + 1),
                    'order_line': [(0, 0, {'product_id': producto.id, 'product_uom_qty': qty})]})
    so.with_context(mys_seed=True).action_confirm()
    so.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')).action_assign()
    log('%s · %s · %s × %s → %s' % (so.name, ref, qty, sku, distrito))

# 2. Estados de mantenimiento que faltaban: por vencer y en reparación
Equipo = env['maintenance.equipment']
mul = Equipo.search([('mys_codigo', '=', 'ACT-MUL-01')], limit=1)
if mul and mul._mys_evaluar()['estado'] == 'disponible':
    mul.write({'mys_ultimo_servicio': HOY - timedelta(days=mul.mys_dias_intervalo - 4)})
    log('ACT-MUL-01: preventivo por vencer (vence en 4 días).')
fue = Equipo.search([('mys_codigo', '=', 'ACT-FUE-02')], limit=1)
nombre = 'Correctivo ACT-FUE-02: no entrega 12 V (práctica)'
if fue and not env['maintenance.request'].search_count([('name', '=', nombre)]):
    env['maintenance.request'].create({'name': nombre, 'equipment_id': fue.id, 'maintenance_type': 'corrective',
                                       'description': 'La fuente de la tienda 2 se apaga con carga. Sin ella no hay demostración en mostrador.',
                                       'schedule_date': fields.Datetime.now() + timedelta(hours=4), 'mys_costo': 90.0})
    log('ACT-FUE-02: correctivo abierto (en reparación).')

env.cr.commit()
log('Escenarios de práctica listos.')
