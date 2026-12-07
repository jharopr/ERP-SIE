"""Escenario del EXAMEN FINAL: equipos de la PC3, base de reparto real y caso integrado. Se ejecuta con `odoo shell`.

    python scripts/seed_caso_final.py            (lo llama scripts/iniciar.py; idempotente)
    python scripts/seed_caso_final.py --reiniciar (vuelve el caso al inicio si todavía no hubo entrega)

Hechos de la PC3 (declarados por el propietario): tiendas en Naranjal «La 50», Independencia; almacén en Carabayllo;
trimoto carguera propia (ACT-TRI-01) con ~1 año de uso SIN mantenimiento preventivo; fuentes 7POWER por tienda
(ACT-FUE-01/02, criticidad alta). Kilometraje, fechas, intervalos y costos de mantenimiento son SINTÉTICOS.
"""
import math
from datetime import date, datetime, timedelta

env = env(context=dict(env.context, tz='America/Lima', lang='es_PE', tracking_disable=True))  # noqa: F821
REINICIAR = globals().get('REINICIAR', False)
HOY = date(2026, 12, 6)
log = lambda *a: print('[EF]', *a)


def km_via(a, b):
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(h)) * 1.3, 1)


# 1. Base de reparto en La 50 (Independencia), como en la PC3
Zona, Tramo = env['mys.zona.reparto'], env['mys.tramo']
base = Zona.search([('es_base', '=', True)], limit=1)
if base and 'La 50' not in base.name:
    base.write({'name': 'La Victoria', 'es_base': False})
    nueva = Zona.create({'name': 'Tienda MYS · La 50 (Independencia)', 'es_base': True, 'latitud': -11.9790, 'longitud': -77.0590,
                         'district_id': Zona.search([('name', '=', 'Independencia')], limit=1).district_id.id})
    for vecino in ('Independencia', 'Los Olivos', 'San Martín de Porres'):
        z = Zona.search([('name', '=', vecino)], limit=1)
        Tramo.create({'zona_a_id': nueva.id, 'zona_b_id': z.id, 'km': km_via((nueva.latitud, nueva.longitud), (z.latitud, z.longitud))})
    log('Base de reparto movida a La 50 (Independencia).')

# 2. Equipos (inventario de activos de la PC3) sobre el módulo de Mantenimiento
Cat = env['maintenance.equipment.category']
def categoria(nombre):
    return Cat.search([('name', '=', nombre)], limit=1) or Cat.create({'name': nombre})

almacen01 = env['res.users'].search([('login', '=', 'almacen01')], limit=1)
EQUIPOS = [
    ('ACT-TRI-01', 'Trimoto carguera de reparto', 'Vehículos', 'SEDE-LA50/REPARTO-LOCAL', 'alta',
     'Reparto desde las tiendas, gestiones en La 50 y compra urgente de herramientas', date(2025, 12, 1), 180, True, 4860, 1900, 1500),
    ('ACT-FUE-01', 'Fuente conmutada 7POWER POWER-X120A · tienda 1', 'Demostración comercial', 'TIENDA-01/MOSTRADOR', 'alta',
     'Alimenta pantallas y parlantes de demostración: sin ella no se demuestra ni se vende', date(2026, 9, 15), 180, False, 0, 0, 0),
    ('ACT-FUE-02', 'Fuente conmutada 7POWER · tienda 2', 'Demostración comercial', 'TIENDA-02/MOSTRADOR', 'alta',
     'Alimenta el mostrador de la tienda 2 de forma independiente', date(2026, 9, 15), 180, False, 0, 0, 0),
    ('ACT-MAN-01', 'Juego de manómetros R-134a', 'Herramientas de instalación', 'TIENDA-01/BAHIAS', 'alta',
     'Medir presión en el servicio de climatización sin dañar el vehículo del cliente', date(2026, 10, 20), 90, False, 0, 0, 0),
    ('ACT-MUL-01', 'Multímetro digital (compartido)', 'Herramientas de instalación', 'TIENDAS/HERRAMIENTAS', 'media',
     'Diagnóstico de voltaje y continuidad en las instalaciones', date(2026, 11, 2), 120, False, 0, 0, 0),
    ('ACT-TI-DEMO-01', 'Servidor Odoo del prototipo', 'TI', 'TI-DEMO/ODOO', 'alta',
     'Datos confiables para los agentes; respaldo probado antes de cada demo', date(2026, 11, 26), 30, False, 0, 0, 0),
]
Equipo = env['maintenance.equipment']
for codigo, nombre, cat, ubic, crit, funcion, ultimo, dias, usa_km, km, km_ult, km_int in EQUIPOS:
    e = Equipo.search([('mys_codigo', '=', codigo)], limit=1)
    valores = {'name': nombre, 'category_id': categoria(cat).id, 'mys_ubicacion_funcional': ubic, 'mys_criticidad': crit,
               'mys_funcion': funcion, 'technician_user_id': almacen01.id, 'mys_dias_intervalo': dias, 'mys_usa_km': usa_km,
               'mys_km_intervalo': km_int or 3000}
    if not e:
        e = Equipo.create(dict(valores, mys_codigo=codigo, mys_ultimo_servicio=ultimo, mys_km_actual=km, mys_km_ultimo_servicio=km_ult))
    elif REINICIAR:
        e.write(dict(valores, mys_ultimo_servicio=ultimo, mys_km_actual=km, mys_km_ultimo_servicio=km_ult))
trimoto = Equipo.search([('mys_codigo', '=', 'ACT-TRI-01')], limit=1)
if not env['maintenance.request'].search_count([('equipment_id', '=', trimoto.id), ('name', 'ilike', 'Cambio de llanta')]):
    hecho = env['maintenance.stage'].search([('done', '=', True)], limit=1)
    env['maintenance.request'].create({'name': 'Cambio de llanta trasera (correctivo)', 'equipment_id': trimoto.id,
                                       'maintenance_type': 'corrective', 'request_date': date(2026, 8, 14),
                                       'close_date': date(2026, 8, 15), 'stage_id': hecho.id, 'duration': 6, 'mys_costo': 140})
vehiculo = env['mys.vehiculo'].search([], limit=1)
vehiculo.write({'name': 'Trimoto carguera ACT-TRI-01', 'equipment_id': trimoto.id, 'capacidad_kg': 300, 'capacidad_m3': 1.0,
                'velocidad_kmh': 20})
log('Equipos de la PC3 cargados; trimoto: %s' % trimoto._mys_evaluar()['motivo'])

# 3. Casos integrados
Caso = env['mys.caso']
if REINICIAR:
    for caso in Caso.search([]):
        so = caso.sale_id
        if so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state == 'done'):
            raise SystemExit('El caso %s ya tiene la entrega hecha: restaure el respaldo previo a la demo.' % caso.codigo)
    env['mys.excepcion.operativa'].search([('tipo', '=', 'MANTENIMIENTO_VENCIDO')]).unlink()
    env['maintenance.request'].search([('equipment_id', '=', trimoto.id), ('maintenance_type', '=', 'preventive')]).unlink()
    Caso.search([]).unlink()
    env['ir.sequence'].search([('code', '=', 'mys.caso')]).number_next_actual = 1
    log('Casos reiniciados.')

if not Caso.search_count([]):
    # Las rutas viejas de la PC4 se retiran para que el caso se programe en vivo.
    env['mys.hoja.ruta'].search([('estado', '=', 'planificada')]).unlink()
    los_olivos = Zona.search([('name', '=', 'Los Olivos')], limit=1)
    s2 = env['sale.order'].search([('name', '=', 'S00002')], limit=1)
    s2.partner_shipping_id.write({'l10n_pe_district': los_olivos.district_id.id})
    s2.write({'mys_modalidad_entrega': 'domicilio', 'mys_zona_id': los_olivos.id,
              'payment_term_id': env['account.payment.term'].search([('line_ids.nb_days', '=', 30)], limit=1).id,
              'commitment_date': datetime.combine(HOY, datetime.min.time()) + timedelta(hours=22),
              'mys_referencia_entrega': 'Frente al parque zonal (referencia sintética)'})
    s1 = env['sale.order'].search([('name', '=', 'S00001')], limit=1)
    s1.write({'mys_modalidad_entrega': 'recojo', 'mys_zona_id': False})
    c1 = Caso.create({'nombre': 'Pedido de 7 autorradios RAD-10X con entrega a domicilio', 'sale_id': s2.id})
    c2 = Caso.create({'nombre': 'Pedido de 2 autorradios RAD-7BT con recojo en tienda', 'sale_id': s1.id})
    for c in c1 | c2:
        env['mys.orquestador']._paso(c, 'Orquestador', 'comercial', 'orquestador',
                                     entrada='Evento inicial: venta %s confirmada (%s).' % (c.sale_id.name, c.cliente),
                                     regla='Toda venta confirmada abre un caso; la tabla de ruta empieza por el Agente Comercial.',
                                     resultado='Caso %s abierto.' % c.codigo, siguiente='Agente Comercial', evidencia=c.sale_id.name)
    log('Casos creados: %s (domicilio) y %s (recojo en tienda).' % (c1.codigo, c2.codigo))
env.cr.commit()
log('Escenario del examen final listo.')
