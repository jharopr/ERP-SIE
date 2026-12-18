"""Caso del EXAMEN FINAL «La consola que bloquea la venta». Se ejecuta con `odoo shell`.

    python scripts/seed_caso_abastecimiento.py              (lo llama scripts/iniciar.py; idempotente)
    python scripts/seed_caso_abastecimiento.py --reiniciar  (vuelve stock, conteo y ventas al 15/12/2026)

El lanzador antepone DATOS (los CSV y caso.json de app/datos/caso_abastecimiento). Todo lo que carga es
SINTÉTICO, calibrado con el catálogo y el reporte de ventas reales: 179 consolas y 4 pantallas con precios
reales, dos proveedores (local a 3 días e importador a 90), ventas históricas SIM-ABAST-xxxx, stock por
tienda y almacén, y el conteo del 15/12 como ajuste pendiente que Almacén debe validar.
"""
import json
from datetime import datetime

env = env(context=dict(env.context, tz='America/Lima', lang='es_PE', tracking_disable=True,  # noqa: F821
                       mail_create_nolog=True, mail_notrack=True))
REINICIAR = globals().get('REINICIAR', False)
D = DATOS  # noqa: F821
log = lambda *a: print('[ABAST]', *a)
ICP = env['ir.config_parameter'].sudo()
company = env.company


def categoria(nombre, padre=None):
    Cat = env['product.category']
    dominio = [('name', '=', nombre), ('parent_id', '=', padre.id if padre else False)]
    return Cat.search(dominio, limit=1) or Cat.create({'name': nombre, 'parent_id': padre.id if padre else False})


def proveedor(nombre, pais):
    P = env['res.partner'].with_context(active_test=False)
    socio = P.search([('name', '=', nombre)], limit=1) or P.create({'name': nombre, 'is_company': True, 'supplier_rank': 1,
                                                                    'comment': 'Proveedor de consolas y pantallas.'})
    socio.country_id = env.ref('base.' + pais)    # nacional (pe) o extranjero (cn): lo usa el plazo de reposición
    return socio


# 1. Productos y proveedores ---------------------------------------------------------------------------------
cat_consolas = categoria('Marcos de plástico', categoria('Consolas'))
cat_pantallas = categoria('Pantallas Android', categoria('Radios y Pantallas'))
local = proveedor(D['caso']['proveedores']['local'], 'pe')
importador = proveedor(D['caso']['proveedores']['importador'], 'cn')
T = env['product.template'].with_context(active_test=False)
plantillas = {t.default_code: t for t in T.search([('default_code', 'in', [p['codigo'] for p in D['productos'] + D['pantallas']])])}
Info = env['product.supplierinfo']
# mys_catalogo queda en False: es la marca del catálogo de 167 productos de la demo. seed_sistema.py la usa para reconocer una
# instalación existente; si las consolas la llevaran, cada arranque repetiría el seed base y tocaría el stock de los RAD.
for p, cat in [(p, cat_consolas) for p in D['productos']] + [(p, cat_pantallas) for p in D['pantallas']]:
    vals = {'name': p['nombre'], 'default_code': p['codigo'], 'list_price': float(p['precio_venta']),
            'standard_price': float(p['costo_importado']), 'type': 'consu', 'is_storable': True, 'sale_ok': True,
            'purchase_ok': True, 'taxes_id': [(6, 0, [])], 'supplier_taxes_id': [(6, 0, [])], 'categ_id': cat.id,
            'mys_catalogo': False, 'mys_datos_sinteticos': True, 'mys_codigo_fuente': p['codigo'], 'active': True}
    t = plantillas.get(p['codigo'])
    if t:
        t.write(vals)
    else:
        plantillas[p['codigo']] = t = T.create(vals)
    precios = [(importador, float(p['costo_importado']), 90)]
    if p.get('precio_local'):
        precios.append((local, float(p['precio_local']), 3))
    for partner, precio, dias in precios:
        s = Info.search([('partner_id', '=', partner.id), ('product_tmpl_id', '=', t.id)], limit=1)
        datos = {'partner_id': partner.id, 'product_tmpl_id': t.id, 'price': precio, 'delay': dias, 'min_qty': 1}
        s.write(datos) if s else Info.create(datos)
productos = {c: t.product_variant_id for c, t in plantillas.items()}
log('%s consolas y %s pantallas con precio local e importado.' % (len(D['productos']), len(D['pantallas'])))

# 2. ¿Hay que cargar movimientos? -----------------------------------------------------------------------------
huella = D['huella']
cargado = ICP.get_param('mys_erp.caso_abastecimiento.huella') == huella
SO = env['sale.order'].with_context(active_test=False)
ventas_previas = SO.search(['|', ('name', '=like', 'SIM-ABAST-%'), ('name', '=like', 'NV-%')])
if cargado and ventas_previas and not REINICIAR:
    log('Ventas, stock y conteo ya cargados (huella %s): no se tocan.' % huella[:8])
else:
    # 3. Ventas históricas confirmadas, sin entregas ni facturas (solo alimentan la demanda) ------------------
    if REINICIAR:    # el caso del orquestador vuelve a empezar (no toca el caso de venta CASO-2026-001)
        casos = env['mys.caso'].search([('tipo', '=', 'abastecimiento')])
        for c in casos:
            env['mys.excepcion.operativa'].search([('resumen', 'ilike', c.codigo)]).unlink()
        casos.unlink()
        log('Casos de abastecimiento reiniciados: %s.' % len(casos))
    if ventas_previas:
        env['mys.operation.event'].sudo().search([('order_id', 'in', ventas_previas.ids)]).unlink()
        ventas_previas.write({'state': 'cancel'})
        ventas_previas.unlink()
    cliente = env['res.partner'].search([('name', '=', 'Cliente de mostrador')], limit=1) or \
        env['res.partner'].create({'name': 'Cliente de mostrador', 'comment': 'Ventas al por menor en tienda sin cliente identificado.'})
    vendedor = env['res.users'].search([('login', '=', 'vendedor01')], limit=1) or env.user
    pedidos = {}
    for f in D['ventas']:
        pedidos.setdefault(f['pedido'], {'fecha': f['fecha'], 'pago': f['pago'], 'vendedor': f['vendedor'],
                                         'tienda': f.get('tienda', 'La 50'), 'lineas': []})
        pedidos[f['pedido']]['lineas'].append((0, 0, {'product_id': productos[f['codigo']].id,
                                                      'product_uom_qty': int(f['cantidad']),
                                                      'price_unit': float(f['precio']), 'tax_id': [(6, 0, [])]}))
    vals = [{'name': ref, 'partner_id': cliente.id, 'user_id': vendedor.id, 'state': 'sale',
             'date_order': datetime.strptime(p['fecha'], '%Y-%m-%d %H:%M'), 'client_order_ref': ref,
             'origin': 'Tienda %s' % p['tienda'],
             'note': 'Pago %s · %s' % (p['pago'], p['vendedor']), 'order_line': p['lineas']}
            for ref, p in sorted(pedidos.items())]
    nuevas = SO.create(vals)
    for v, o in zip(vals, nuevas):
        if o.date_order != v['date_order']:
            o.date_order = v['date_order']
    env['mys.operation.event'].sudo().search([('order_id', 'in', nuevas.ids)]).unlink()
    log('%s ventas de las dos tiendas confirmadas (NV-00001…NV-%05d).' % (len(nuevas), len(nuevas)))

    # 4. Stock del ERP por ubicación y conteo del 15/12 como ajuste pendiente --------------------------------
    almacen = env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
    Loc = env['stock.location']
    tienda = Loc.search([('mys_codigo', '=', 'TIENDA-01')], limit=1) or Loc.create(
        {'name': 'Tienda La 50 · exhibición', 'location_id': almacen.lot_stock_id.id, 'usage': 'internal',
         'mys_codigo': 'TIENDA-01', 'mys_zona': 'A', 'barcode': 'MYS-TIENDA-01'})
    if tienda.name != 'Tienda La 50 · exhibición':
        tienda.name = 'Tienda La 50 · exhibición'
    carabayllo = Loc.search([('mys_codigo', '=', 'TIENDA-02')], limit=1) or Loc.create(
        {'name': 'Tienda Carabayllo · exhibición', 'location_id': almacen.lot_stock_id.id, 'usage': 'internal',
         'mys_codigo': 'TIENDA-02', 'mys_zona': 'A', 'barcode': 'MYS-TIENDA-02'})
    deposito = Loc.search([('mys_codigo', '=', 'B-04-1')], limit=1) or almacen.lot_stock_id
    Q = env['stock.quant'].with_context(inventory_mode=True)
    consolas = env['product.product'].browse([productos[s['codigo']].id for s in D['stock']])
    previos = Q.search([('product_id', 'in', consolas.ids), ('location_id.usage', '=', 'internal')])
    previos.filtered('inventory_quantity_set').action_clear_inventory_quantity()

    def fijar(producto, ubicacion, cantidad):
        q = Q.search([('product_id', '=', producto.id), ('location_id', '=', ubicacion.id)], limit=1)
        if q:
            q.inventory_quantity = cantidad
        elif cantidad:
            q = Q.create({'product_id': producto.id, 'location_id': ubicacion.id, 'inventory_quantity': cantidad})
        return q

    por_aplicar = Q
    objetivo = {}
    for s in D['stock']:
        prod = productos[s['codigo']]
        objetivo[(prod.id, tienda.id)] = int(s['erp_tienda'])
        objetivo[(prod.id, carabayllo.id)] = int(s.get('erp_carabayllo') or 0)
        objetivo[(prod.id, deposito.id)] = int(s['erp_almacen'])
    for q in previos:   # cualquier otra ubicación de estas consolas queda en cero
        objetivo.setdefault((q.product_id.id, q.location_id.id), 0)
    for (pid, lid), cantidad in objetivo.items():
        q = fijar(env['product.product'].browse(pid), Loc.browse(lid), cantidad)
        if q and q.inventory_quantity != q.quantity:
            por_aplicar |= q
        elif q:
            q.action_clear_inventory_quantity()
    if por_aplicar:
        por_aplicar.with_context(inventory_name='Saldo al 15/12/2026').action_apply_inventory()
    contador = env['res.users'].search([('login', '=', 'almacen01')], limit=1)
    pendientes = 0
    for s in D['stock']:
        if s['codigo'] not in D['caso']['criticos']:
            continue
        prod = productos[s['codigo']]
        for ubicacion, erp, conteo in ((tienda, s['erp_tienda'], s['conteo_tienda']),
                                       (carabayllo, s.get('erp_carabayllo') or 0, s.get('conteo_carabayllo') or 0),
                                       (deposito, s['erp_almacen'], s['conteo_almacen'])):
            q = Q.search([('product_id', '=', prod.id), ('location_id', '=', ubicacion.id)], limit=1)
            if q:
                q.write({'inventory_quantity': int(conteo), 'user_id': contador.id or False})
                pendientes += int(conteo) != int(erp)
    log('Stock al 15/12 cargado; conteo de los 5 modelos críticos pendiente de validar (%s ubicaciones con diferencia).'
        % pendientes)
    ICP.set_param('mys_erp.caso_abastecimiento.huella', huella)

# 4b. Las ventas históricas solo alimentan la demanda: sus órdenes de entrega (y las que quedaron de cargas
# anteriores, cuyas ventas se borraron) se cancelan. Si quedaran abiertas reservarían las consolas del 15/12
# (libre 0) y el panel de Logística mostraría cientos de entregas pendientes que no existen.
abiertas = env['stock.picking'].search(['|', ('origin', '=like', 'SIM-ABAST-%'), ('origin', '=like', 'NV-%'),
                                        ('state', 'not in', ('done', 'cancel'))])
if abiertas:
    abiertas.action_cancel()
    log('%s órdenes de entrega de ventas históricas canceladas (no reservan stock).' % len(abiertas))

# 5. Parámetros, cierre de cajas, kárdex y resultados esperados (los lee mys.ops.api.agente_abastecimiento) --
caso = dict(D['caso'], kardex=D['kardex'], cobros=D['cobros'],
            conteo_causas={s['codigo']: s['causa'] for s in D['stock'] if s['causa']})
ICP.set_param('mys_erp.caso_abastecimiento', json.dumps(caso, ensure_ascii=False))
env.cr.commit()

# 6. Comprobación inmediata contra los resultados esperados -------------------------------------------------
gerente = env['res.users'].search([('login', '=', 'gerente')], limit=1)
r = env['mys.ops.api'].with_user(gerente or env.user)._abast_calcular()
e = D['caso']['resultados_esperados']
f = r['finanzas']
log('Comprobación: stock %s → conteo %s · faltan %s · riesgo S/ %s · lote %s consolas · pago 16/12 S/ %.2f · caja −S/ %s'
    % (r['logistica']['stock_erp'], r['logistica']['conteo'], r['logistica']['faltan'], r['logistica']['venta_en_riesgo'],
       r['operaciones']['lote']['unidades'], f['pago_16_12'], -f['diferencia']))
fallas = [n for n, a, b in [
    ('stock ERP', r['logistica']['stock_erp'], e['stock_erp']), ('conteo', r['logistica']['conteo'], e['conteo']),
    ('venta en riesgo', r['logistica']['venta_en_riesgo'], e['riesgo_total']),
    ('lote', r['operaciones']['lote']['unidades'], e['lote_unidades']),
    ('sobrecosto', f['sobrecosto_compra_local'], e['sobrecosto_b']),
    ('pago 16/12', f['pago_16_12'], e['pago_16_12'])] if round(a, 2) != round(b, 2)]
if fallas:
    log('ATENCIÓN · no coincide con lo esperado: ' + ', '.join(fallas))
else:
    log('Caso de abastecimiento listo: los resultados coinciden con los esperados.')
