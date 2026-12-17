"""Escenario PC4 (abastecimiento, almacén, despacho y finanzas). Se ejecuta con `odoo shell` (variable `env`).

    python scripts/seed_operaciones.py          (lo llama scripts/iniciar.py)

Idempotente: cada bloque comprueba si ya existe. TODOS los datos son SINTÉTICOS (proveedores, RUC, montos,
comprobantes, extracto bancario y coordenadas aproximadas de distritos) y así se declaran en docs/PC4_OPERACIONES_FINANZAS.md.
No modifica cotizaciones ni reglas de la PC3.
"""
import base64
import io
import math
from datetime import date, datetime, timedelta

MARCA = 'PC4-DEMO'
HOY = date(2026, 11, 26)
env = env(context=dict(env.context, tz='America/Lima', lang='es_PE', tracking_disable=True, mail_notrack=True))  # noqa: F821
company = env.ref('base.main_company')
log = lambda *a: print('[PC4]', *a)


def ruc(base10):
    """RUC sintético con dígito verificador válido (módulo 11 de SUNAT)."""
    suma = sum(int(d) * w for d, w in zip(base10, (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)))
    r = 11 - suma % 11
    return base10 + str({10: 0, 11: 1}.get(r, r))


def cuenta(codigo):
    a = env['account.account'].search([('code', '=', codigo)], limit=1)
    if not a:
        raise RuntimeError('Falta la cuenta %s del PCGE' % codigo)
    return a


# ------------------------------------------------------------------ 1. Plan contable peruano (PCGE) e IGV
def contabilidad():
    if company.chart_template != 'pe':
        if company.root_id._existing_accounting():
            raise RuntimeError('La compañía ya tiene asientos con otro plan; no se reemplaza el plan de cuentas.')
        company.country_id = env.ref('base.pe')
        env['account.chart.template'].try_loading('pe', company, install_demo=False)
        log('Plan contable PCGE (l10n_pe) cargado con IGV 18 %.')
    company.write({'vat': ruc('2000000000'), 'street': company.street or 'Av. Ejemplo 123 (dirección sintética)',
                   'city': company.city or 'Lima', 'country_id': env.ref('base.pe').id,
                   'email': company.email or 'ventas@mys-demo.local', 'phone': company.phone or '+51 1 000 0000'})
    Tax = env['account.tax']
    igv = Tax.search([('company_id', '=', company.id), ('type_tax_use', '=', 'sale'), ('amount', '=', 18),
                      ('price_include_override', '!=', 'tax_included')], limit=1)
    if not Tax.search([('company_id', '=', company.id), ('type_tax_use', '=', 'sale'), ('price_include_override', '=', 'tax_included'),
                       ('amount', '=', 18)]):
        igv.copy({'name': 'IGV 18% incluido', 'description': 'IGV 18% (precio incluye IGV)', 'price_include_override': 'tax_included'})
    igv_compra = Tax.search([('company_id', '=', company.id), ('type_tax_use', '=', 'purchase'), ('amount', '=', 18)], limit=1)
    banco = env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', company.id)], limit=1)
    banco.write({'name': 'Banco · Cta. Cte. MN (sintético)'})
    venta = env['account.journal'].search([('type', '=', 'sale'), ('company_id', '=', company.id)], limit=1)
    venta.write({'name': 'Facturas y boletas de venta'})
    productos = env['product.template'].with_context(active_test=False).search([('mys_catalogo', '=', True)]) \
        | env['product.template'].search([('is_storable', '=', True)])
    productos.write({'supplier_taxes_id': [(6, 0, igv_compra.ids)], 'invoice_policy': 'delivery', 'purchase_method': 'receive'})
    cats = env['product.category'].search([])
    if any(c.property_valuation != 'real_time' for c in cats):
        stj = env['account.journal'].search([('code', '=', 'STJ'), ('company_id', '=', company.id)], limit=1)
        cats.write({'property_account_expense_categ_id': cuenta('6011000').id, 'property_account_income_categ_id': cuenta('7012100').id,
                    'property_stock_valuation_account_id': cuenta('2011100').id,
                    # Apertura: el stock existente entra como aporte (20 Mercaderías / 50 Capital).
                    'property_stock_account_input_categ_id': cuenta('5011000').id,
                    'property_stock_account_output_categ_id': cuenta('6911100').id, 'property_stock_journal': stj.id})
        cats.with_context(force_period_date=date(2026, 3, 1)).write({'property_cost_method': 'average', 'property_valuation': 'real_time'})
        cats.write({'property_stock_account_input_categ_id': cuenta('6111000').id})
        apertura = env['account.move'].search([('journal_id', '=', stj.id), ('line_ids.account_id', '=', cuenta('5011000').id)])
        apertura.button_draft()   # la apertura va al inicio del ejercicio, no a la fecha en que se configuró
        apertura.write({'name': '/', 'date': date(2026, 3, 1), 'ref': 'Asiento de apertura de inventario'})
        apertura.action_post()
        log('Inventario permanente valorizado (costo promedio) con asiento de apertura.')
    if not env['account.move'].search_count([('ref', '=', 'Apertura de cuenta bancaria (sintético)')]):
        m = env['account.move'].with_context(mys_asiento_sistema=True).create({
            'move_type': 'entry', 'journal_id': banco.id, 'date': date(2026, 3, 1), 'ref': 'Apertura de cuenta bancaria (sintético)',
            'line_ids': [(0, 0, {'account_id': banco.default_account_id.id, 'name': 'Saldo inicial', 'debit': 120000.0}),
                         (0, 0, {'account_id': cuenta('5011000').id, 'name': 'Aporte de capital en efectivo', 'credit': 120000.0})]})
        m.action_post()
    return banco, igv_compra


# ------------------------------------------------------------------ 2. Usuarios y roles
def usuarios():
    datos = [('almacen01', 'Almacén 01 (Recepción y despacho)', 'mys_erp.group_mys_almacen'),
             ('compras01', 'Compras 01', 'mys_erp.group_mys_compras'),
             ('contador01', 'Contador 01', 'mys_erp.group_mys_finanzas')]
    Users = env['res.users'].with_context(no_reset_password=True)
    salida = {}
    for login, nombre, grupo in datos:
        u = Users.with_context(active_test=False).search([('login', '=', login)], limit=1)
        valores = {'name': nombre, 'email': '%s@mys-demo.local' % login, 'company_id': company.id, 'company_ids': [(6, 0, company.ids)],
                   'groups_id': [(4, env.ref('base.group_user').id), (4, env.ref(grupo).id)], 'active': True}
        if u:
            u.write(valores)
        else:
            u = Users.create(dict(valores, login=login, password=login))
        salida[login] = u
    for g in env.ref('mys_erp.group_mys_manager').users:
        if not g.partner_id.email:
            g.partner_id.email = 'dueno@mys-demo.local'
    return salida


# ------------------------------------------------------------------ 3. Proveedores, pesos y abastecimiento
PROVEEDORES = [
    ('Audio Pacífico Distribuciones S.A.C. (sintético)', ruc('2000000001'), 10, 30, ('Radios', 'Medios', 'Tweeters')),
    ('Electro Import Andina S.A.C. (sintético)', ruc('2000000002'), 15, 30, ('Amplificadores', 'Subwoofers', 'Ecualizadores')),
    ('Cables y Conexiones del Sur E.I.R.L. (sintético)', ruc('2000000003'), 7, 15, ('Cables', 'Accesorios')),
    ('Tecno Car Accesorios S.A.C. (sintético)', ruc('2000000004'), 20, 30, ('Seguridad', 'Aire', 'Ecualizadores')),
]
PESO_VOLUMEN = [('Pantallas', 2.5, 0.012), ('Radios', 1.2, 0.004), ('Amplificadores', 2.5, 0.006), ('Subwoofers', 9.0, 0.060),
                ('Medios', 2.0, 0.010), ('Tweeters', 0.3, 0.001), ('Kits', 2.5, 0.008), ('Cables', 0.5, 0.002),
                ('Seguridad', 0.8, 0.003), ('Ecualizadores', 0.8, 0.003), ('Accesorios', 0.4, 0.002), ('Aire', 13.0, 0.030)]


def tipo_id(nombre):
    return env['l10n_latam.identification.type'].search([('name', '=', nombre)], limit=1)


def proveedores():
    t_ruc = tipo_id('RUC')
    salida = []
    for nombre, numero, demora, dias, categorias in PROVEEDORES:
        p = env['res.partner'].search([('vat', '=', numero)], limit=1)
        plazo = env['account.payment.term'].search([('line_ids.nb_days', '=', dias)], limit=1)
        valores = {'name': nombre, 'is_company': True, 'vat': numero, 'l10n_latam_identification_type_id': t_ruc.id,
                   'country_id': env.ref('base.pe').id, 'city': 'Lima', 'supplier_rank': 1,
                   'email': numero + '@proveedor-demo.local', 'property_supplier_payment_term_id': plazo.id}
        p = p.write(valores) and p if p else env['res.partner'].create(valores)
        salida.append((p, demora, categorias))
    for prod in env['product.product'].search([('is_storable', '=', True)]):
        ruta = prod.categ_id.complete_name or ''
        peso = next(((w, v) for clave, w, v in PESO_VOLUMEN if clave.lower() in ruta.lower()), (1.0, 0.004))
        prod.write({'weight': prod.weight or peso[0], 'volume': prod.volume or peso[1]})
        if prod.seller_ids:
            continue
        elegido = next(((p, d) for p, d, cats in salida if any(c.lower() in ruta.lower() for c in cats)), (salida[3][0], salida[3][1]))
        env['product.supplierinfo'].create({'partner_id': elegido[0].id, 'product_tmpl_id': prod.product_tmpl_id.id,
                                            'price': round(prod.standard_price or prod.lst_price * 0.6, 2), 'delay': elegido[1]})
    log('%s proveedores sintéticos y fichas de abastecimiento listos.' % len(salida))
    return {p.vat: p for p, _d, _c in salida}


# ------------------------------------------------------------------ 4. Ubicaciones del almacén (zona-rack-nivel)
def ubicaciones():
    almacen = env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
    stock = almacen.lot_stock_id
    Loc = env['stock.location']
    racks = {'A': (1, 3, 5), 'B': (4, 6, 22), 'C': (7, 10, 38)}
    for zona, (desde, hasta, metros) in racks.items():
        for rack in range(desde, hasta + 1):
            for nivel in (1, 2, 3):
                codigo = '%s-%02d-%d' % (zona, rack, nivel)
                if not Loc.search([('mys_codigo', '=', codigo)]):
                    Loc.create({'name': codigo, 'location_id': stock.id, 'usage': 'internal', 'mys_zona': zona,
                                'mys_codigo': codigo, 'barcode': 'MYS-' + codigo,
                                'mys_distancia_m': metros + (rack - desde) * 4 + nivel})
    Loc.mys_aplicar_plano()      # metros reales del plano del gemelo digital
    log('Ubicaciones codificadas creadas en %s.' % stock.complete_name)


# ------------------------------------------------------------------ 5. Mapa de reparto de Lima y trimoto
ZONAS = [('La Victoria', 'La Victoria', -12.0730, -77.0170, False), ('Cercado de Lima', 'Lima', -12.0464, -77.0428, False),
         ('Rímac', 'Rímac', -12.0290, -77.0280, False), ('Breña', 'Breña', -12.0590, -77.0520, False),
         ('Jesús María', 'Jesús María', -12.0770, -77.0480, False), ('Lince', 'Lince', -12.0840, -77.0350, False),
         ('San Isidro', 'San Isidro', -12.0970, -77.0360, False), ('Pueblo Libre', 'Pueblo Libre', -12.0740, -77.0630, False),
         ('Magdalena del Mar', 'Magdalena del Mar', -12.0910, -77.0700, False), ('San Miguel', 'San Miguel', -12.0770, -77.0910, False),
         ('Miraflores', 'Miraflores', -12.1210, -77.0300, False), ('Surquillo', 'Surquillo', -12.1130, -77.0140, False),
         ('San Borja', 'San Borja', -12.1010, -76.9990, False), ('San Luis', 'San Luis', -12.0760, -76.9950, False),
         ('Santiago de Surco', 'Santiago de Surco', -12.1450, -76.9930, False), ('Barranco', 'Barranco', -12.1490, -77.0210, False),
         ('Chorrillos', 'Chorrillos', -12.1700, -77.0150, False), ('El Agustino', 'El Agustino', -12.0450, -76.9950, False),
         ('Ate', 'Ate', -12.0260, -76.9230, False), ('San Juan de Lurigancho', 'San Juan de Lurigancho', -11.9950, -77.0000, False),
         ('San Martín de Porres', 'San Martín de Porres', -12.0000, -77.0600, False), ('Independencia', 'Independencia', -11.9900, -77.0500, False),
         ('Los Olivos', 'Los Olivos', -11.9700, -77.0700, False),
         ('Tienda MYS · La 50 (Independencia)', 'Independencia', -11.9790, -77.0590, True)]
VECINOS = {'Tienda MYS · La 50 (Independencia)': ['Independencia', 'Los Olivos', 'San Martín de Porres'],
           'La Victoria': ['Cercado de Lima', 'Lince', 'San Isidro', 'San Borja', 'San Luis', 'El Agustino'],
           'Cercado de Lima': ['Rímac', 'Breña', 'Jesús María', 'El Agustino', 'Pueblo Libre', 'San Martín de Porres'],
           'Rímac': ['San Juan de Lurigancho', 'Independencia', 'El Agustino', 'San Martín de Porres'],
           'Breña': ['Jesús María', 'Pueblo Libre'], 'Jesús María': ['Lince', 'San Isidro', 'Magdalena del Mar', 'Pueblo Libre'],
           'Lince': ['San Isidro'], 'San Isidro': ['Magdalena del Mar', 'Miraflores', 'Surquillo', 'San Borja'],
           'Pueblo Libre': ['Magdalena del Mar', 'San Miguel'], 'Magdalena del Mar': ['San Miguel'],
           'Miraflores': ['Surquillo', 'Santiago de Surco', 'Barranco'], 'Surquillo': ['San Borja', 'Santiago de Surco'],
           'San Borja': ['Santiago de Surco', 'San Luis', 'Ate'], 'San Luis': ['Ate', 'El Agustino'],
           'Santiago de Surco': ['Barranco', 'Chorrillos', 'Ate'], 'Barranco': ['Chorrillos'],
           'El Agustino': ['Ate', 'San Juan de Lurigancho'], 'San Martín de Porres': ['Los Olivos', 'Independencia'],
           'Independencia': ['Los Olivos']}


def km_via(a, b):
    """Distancia en línea recta (haversine) × 1,3 de factor de calles. Aproximación sintética documentada."""
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(h)) * 1.3, 1)


def mapa():
    Zona = env['mys.zona.reparto']
    if Zona.search_count([]):
        return {z.name: z for z in Zona.search([])}
    District = env['l10n_pe.res.city.district']
    zonas = {}
    for nombre, distrito, lat, lon, base in ZONAS:
        d = District.search([('name', '=ilike', distrito), ('city_id.state_id.name', 'ilike', 'Lima')], limit=1)
        zonas[nombre] = Zona.create({'name': nombre, 'district_id': d.id, 'es_base': base, 'latitud': lat, 'longitud': lon})
    for a, vecinos in VECINOS.items():
        for b in vecinos:
            za, zb = zonas[a], zonas[b]
            env['mys.tramo'].create({'zona_a_id': za.id, 'zona_b_id': zb.id,
                                     'km': km_via((za.latitud, za.longitud), (zb.latitud, zb.longitud))})
    if not env['mys.vehiculo'].search_count([]):
        env['mys.vehiculo'].create({'name': 'Trimoto carguera ACT-TRI-01', 'capacidad_kg': 300, 'capacidad_m3': 1.0,
                                    'velocidad_kmh': 22, 'minutos_por_parada': 8, 'max_viajes': 3, 'costo_km': 0.45})
    log('Mapa de reparto: %s zonas y %s tramos.' % (len(zonas), env['mys.tramo'].search_count([])))
    return zonas


# ------------------------------------------------------------------ 6. Clientes: documento y distrito
def clientes(zonas):
    t_dni, t_ruc = tipo_id('DNI'), tipo_id('RUC')
    nombres_zona = ['Miraflores', 'San Isidro', 'Santiago de Surco', 'San Borja', 'Lince', 'Jesús María', 'San Miguel', 'Surquillo',
                    'Los Olivos', 'San Juan de Lurigancho']
    for i, p in enumerate(env['res.partner'].search([('mys_demo', '=', True), ('ref', '=like', 'CLI-DEMO-%')], order='ref')):
        digitos = ''.join(ch for ch in (p.mys_documento_demo or '') if ch.isdigit())
        numero = digitos if len(digitos) == 8 else '%08d' % (40000000 + i * 7919)   # DNI sintético de 8 dígitos
        mayorista = p.mys_nivel == 'mayorista' or p.ref == 'CLI-DEMO-003'
        zona = zonas[nombres_zona[i % len(nombres_zona)]]
        p.write({'vat': ruc('10' + numero) if mayorista else numero,
                 'l10n_latam_identification_type_id': (t_ruc if mayorista else t_dni).id,
                 'l10n_pe_district': zona.district_id.id, 'country_id': env.ref('base.pe').id,
                 'street': p.street or 'Calle sintética %s' % (100 + i), 'city': 'Lima'})


# ------------------------------------------------------------------ 7. Compras: OC, recepciones, comprobantes, facturas
def recibir(po, fecha, cantidades=None, usuario=None):
    picking = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))[:1]
    for move in picking.move_ids:
        move.quantity = (cantidades or {}).get(move.product_id.default_code, move.product_uom_qty)
    picking.with_context(skip_backorder=True, skip_sms=True, force_period_date=fecha).button_validate()
    momento = datetime.combine(fecha, datetime.min.time()) + timedelta(hours=15)
    picking.write({'date_done': momento})
    if usuario:
        picking.write({'mys_responsable_id': usuario.id, 'mys_validado_en': momento})
    po.order_line.invalidate_recordset()
    return picking


def crear_oc(proveedor, lineas, confirmada, prometida):
    po = env['purchase.order'].create({
        'partner_id': proveedor.id, 'origin': MARCA, 'date_order': datetime.combine(confirmada, datetime.min.time()) + timedelta(hours=10),
        'date_planned': datetime.combine(prometida, datetime.min.time()) + timedelta(hours=12),
        'payment_term_id': proveedor.property_supplier_payment_term_id.id,
        'order_line': [(0, 0, {'product_id': env['product.product'].search([('default_code', '=', sku)], limit=1).id,
                               'product_qty': q, 'date_planned': datetime.combine(prometida, datetime.min.time())}) for sku, q in lineas]})
    po.button_confirm()
    po.write({'date_approve': datetime.combine(confirmada, datetime.min.time()) + timedelta(hours=11)})
    return po


def comprobante(po, serie, numero, fecha, cantidades=None, origen='digitado', imagen=None, precios=None):
    valores = po._mys_valores_comprobante(origen)
    for _a, _b, linea in valores['linea_ids']:
        pl = env['purchase.order.line'].browse(linea['purchase_line_id'])
        linea['cantidad'] = (cantidades or {}).get(pl.product_id.default_code, pl.qty_received)
        linea['precio_unitario'] = (precios or {}).get(pl.product_id.default_code, linea['precio_unitario'])
    base = round(sum(l['cantidad'] * l['precio_unitario'] for _a, _b, l in valores['linea_ids']), 2)
    valores.update(serie=serie, numero=numero, fecha_emision=fecha, base=base, igv=round(base * 0.18, 2),
                   total=round(base * 1.18, 2), adjunto=imagen, adjunto_nombre='%s-%s.png' % (serie, numero) if imagen else False)
    c = env['mys.comprobante.proveedor'].create(valores)
    c.action_conciliar()
    return c


def imagen_comprobante(proveedor, serie, numero, fecha, filas, total):
    """Imagen sintética de una factura física (para mostrar que el proveedor sube foto)."""
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (760, 520), 'white')
    d = ImageDraw.Draw(img)
    d.rectangle([10, 10, 750, 510], outline='black', width=2)
    d.text((24, 24), proveedor.name, fill='black')
    d.text((24, 44), 'RUC %s · Lima' % proveedor.vat, fill='black')
    d.rectangle([520, 20, 740, 90], outline='black', width=2)
    d.text((540, 30), 'FACTURA ELECTRONICA', fill='black')
    d.text((560, 55), '%s-%s' % (serie, numero), fill='black')
    d.text((24, 110), 'Cliente: Importaciones MYS Hermanos   Fecha: %s' % fecha.strftime('%d/%m/%Y'), fill='black')
    y = 150
    d.text((24, y), 'CANT.   CODIGO            DESCRIPCION                         P.UNIT     IMPORTE', fill='black')
    for cant, sku, nombre, precio in filas:
        y += 24
        d.text((24, y), '%-7g %-17s %-35s %8.2f %10.2f' % (cant, sku, nombre[:35], precio, cant * precio), fill='black')
    d.text((480, 430), 'OP. GRAVADA  %10.2f' % (total / 1.18), fill='black')
    d.text((480, 450), 'IGV 18%%      %10.2f' % (total - total / 1.18), fill='black')
    d.text((480, 470), 'TOTAL S/     %10.2f' % total, fill='black')
    d.text((24, 490), 'Documento SINTETICO para la demostracion GE703', fill='gray')
    salida = io.BytesIO()
    img.save(salida, format='PNG')
    return base64.b64encode(salida.getvalue())


def pagar(moves, fecha, banco):
    wiz = env['account.payment.register'].with_context(active_model='account.move', active_ids=moves.ids).create(
        {'payment_date': fecha, 'journal_id': banco.id})
    return wiz._create_payments()


def compras(prov, banco, users):
    if env['purchase.order'].search_count([('origin', '=', MARCA)]):
        log('Compras de la demo ya existen.')
        return
    alm = users['almacen01']
    p1, p2, p3, p4 = prov[ruc('2000000001')], prov[ruc('2000000002')], prov[ruc('2000000003')], prov[ruc('2000000004')]
    # OC1: completa, conforme, facturada y pagada.
    oc1 = crear_oc(p1, [('DEH-S4250BT', 10), ('MVH-S215BT', 10), ('TS-G1620F-2', 12)], date(2026, 10, 20), date(2026, 10, 30))
    recibir(oc1, date(2026, 10, 29), usuario=alm)
    c1 = comprobante(oc1, 'F001', '00000245', date(2026, 10, 29))
    c1.action_generar_factura()
    pagar(c1.move_id, date(2026, 11, 10), banco)
    # OC2: recepción parcial y atrasada (queda saldo por llegar).
    oc2 = crear_oc(p2, [('GM-A6704', 6), ('STAGE2634', 8)], date(2026, 10, 28), date(2026, 11, 12))
    recibir(oc2, date(2026, 11, 14), {'GM-A6704': 4}, usuario=alm)
    # OC3: el proveedor sube foto del comprobante y factura 50 cables cuando el almacén recibió 40 → excepción prioritaria.
    oc3 = crear_oc(p3, [('16GA', 50), ('SSK4ANL', 10), ('BH-FS2', 20)], date(2026, 11, 5), date(2026, 11, 15))
    recibir(oc3, date(2026, 11, 14), {'16GA': 40}, usuario=alm)
    oc3.action_mys_enlace_proveedor()
    # Tres diferencias: 50 cables facturados vs 40 recibidos, kit a S/ 138 vs S/ 120 de la OC, 24 portafusibles vs 20.
    facturado, precios = {'16GA': 50, 'BH-FS2': 24}, {'SSK4ANL': 138.0}
    filas = [(facturado.get(l.product_id.default_code, l.qty_received), l.product_id.default_code, l.product_id.name,
              precios.get(l.product_id.default_code, l.price_unit)) for l in oc3.order_line]
    total = round(sum(q * pr for q, _s, _n, pr in filas) * 1.18, 2)
    comprobante(oc3, 'F002', '00001877', date(2026, 11, 15), facturado, origen='proveedor', precios=precios,
                imagen=imagen_comprobante(p3, 'F002', '00001877', date(2026, 11, 15), filas, total))
    # OC4: confirmada, por llegar.
    crear_oc(p4, [('T3S', 30), ('SD-YT0905PRO', 6)], date(2026, 11, 20), date(2026, 12, 2))
    # OC5: recibida y conforme; factura por pagar (vence en diciembre).
    oc5 = crear_oc(p1, [('RAD-7BT', 6), ('RAD-10X', 4)], date(2026, 11, 10), date(2026, 11, 18))
    recibir(oc5, date(2026, 11, 18), usuario=alm)
    c5 = comprobante(oc5, 'F001', '00000263', date(2026, 11, 18))
    c5.action_generar_factura()
    log('5 órdenes de compra: pagada, parcial atrasada, con diferencia (3 vías), por llegar y por pagar.')


# ------------------------------------------------------------------ 8. Ventas: despacho, factura/boleta y cobro
ENTREGADAS = ['S00037', 'S00026', 'S00038', 'S00027', 'S00033', 'S00028', 'S00036', 'S00039', 'S00029', 'S00034', 'S00031']
DOMICILIO = ['S00032', 'S00001', 'S00002', 'S00035', 'S00040']


def despacho_pendiente(so):
    """Las ventas históricas se cargaron con el despacho cancelado: se vuelve a generar la orden de entrega."""
    picking = so.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
    if not picking:
        so.order_line.filtered(lambda l: l.product_id.is_storable)._action_launch_stock_rule()
        picking = so.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
    picking.action_assign()
    return picking


def ventas(banco, users, zonas):
    if env['account.move'].search_count([('move_type', '=', 'out_invoice')]):
        log('Ventas de la demo ya facturadas.')
        return
    for nombre in ENTREGADAS:
        so = env['sale.order'].search([('name', '=', nombre), ('state', '=', 'sale')], limit=1)
        if not so:
            continue
        fecha = so.date_order.date() + timedelta(days=1)
        picking = despacho_pendiente(so)
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
        picking.with_context(skip_backorder=True, skip_sms=True, force_period_date=fecha).button_validate()
        momento = datetime.combine(fecha, datetime.min.time()) + timedelta(hours=11)
        picking.write({'date_done': momento, 'mys_responsable_id': users['almacen01'].id, 'mys_validado_en': momento})
        so.write({'payment_term_id': env['account.payment.term'].search([('line_ids.nb_days', '=', 30)], limit=1).id})
        factura = so._create_invoices()
        factura.write({'invoice_date': fecha})
        factura.action_post()
        if nombre != 'S00031':                     # S00031 queda por cobrar y VENCIDA (dato para el flujo de caja).
            pagar(factura, min(fecha + timedelta(days=12), HOY - timedelta(days=2)), banco)
    for i, nombre in enumerate(DOMICILIO):
        so = env['sale.order'].search([('name', '=', nombre)], limit=1)
        if so:
            despacho_pendiente(so)
            zona = zonas[['Miraflores', 'Santiago de Surco', 'San Borja', 'Jesús María', 'San Miguel'][i]]
            so.partner_shipping_id.write({'l10n_pe_district': zona.district_id.id})
            so.write({'mys_modalidad_entrega': 'domicilio', 'mys_zona_id': zona.id, 'commitment_date': datetime.combine(HOY, datetime.min.time()) + timedelta(hours=17),
                      'mys_referencia_entrega': 'Referencia sintética %s' % (i + 1)})
    log('11 ventas despachadas y facturadas (10 cobradas, 1 vencida); 5 entregas a domicilio por programar.')


# ------------------------------------------------------------------ 9. Gasto manual, extracto y conciliación bancaria
def finanzas(banco, users):
    if not env['account.move'].search_count([('ref', '=', 'Alquiler del local · noviembre 2026')]):
        alquiler = env['account.account'].search([('code', '=like', '635%')], limit=1) or env['account.account'].search([('code', '=like', '63%')], limit=1)
        m = env['account.move'].create({'move_type': 'entry', 'journal_id': env['account.journal'].search([('code', '=', 'MISC')], limit=1).id,
                                        'date': date(2026, 11, 5), 'ref': 'Alquiler del local · noviembre 2026',
                                        'line_ids': [(0, 0, {'account_id': alquiler.id, 'name': 'Alquiler tienda (sintético)', 'debit': 3500.0}),
                                                     (0, 0, {'account_id': banco.default_account_id.id, 'name': 'Transferencia al arrendador', 'credit': 3500.0})]})
        env['ir.attachment'].create({'name': 'Contrato de alquiler (sintético).txt', 'res_model': 'account.move', 'res_id': m.id,
                                     'datas': base64.b64encode(b'Contrato de alquiler sintetico - demo GE703')})
        m.action_post()
    if env['mys.extracto.bancario'].search_count([]):
        return
    pagos = env['account.payment'].search([('journal_id', '=', banco.id), ('state', 'in', ('in_process', 'paid'))], order='date')
    lineas = ['fecha;descripcion;referencia;monto']
    for p in pagos:
        docs = (p.invoice_ids | p.reconciled_invoice_ids | p.reconciled_bill_ids)
        ref = (docs[:1].name or p.memo or '').split(' ', 1)[-1]
        signo = 1 if p.payment_type == 'inbound' else -1
        lineas.append('%s;%s;%s;%.2f' % (p.date + timedelta(days=1), ('ABONO ' if signo > 0 else 'CARGO ') + (p.partner_id.name or '')[:28],
                                         ref, signo * p.amount))
    lineas.append('%s;DEPOSITO EN EFECTIVO AG. 045;;1250.00' % date(2026, 11, 21))
    lineas.append('%s;CARGO ALQUILER LOCAL;ALQ-NOV;-3500.00' % date(2026, 11, 6))
    extracto = env['mys.extracto.bancario'].create({'name': 'Extracto banco marzo–noviembre 2026 (sintético)', 'journal_id': banco.id,
                                                   'fecha': HOY, 'archivo': base64.b64encode('\n'.join(lineas).encode())})
    extracto.action_importar()
    # El alquiler se pagó con asiento manual (no es un cobro/pago): se marca conciliado contra ese asiento.
    alquiler = extracto.linea_ids.filtered(lambda l: l.referencia == 'ALQ-NOV')
    alquiler.write({'estado': 'conciliado', 'move_id': env['account.move'].search([('ref', '=', 'Alquiler del local · noviembre 2026')], limit=1).id})
    extracto.action_conciliar()
    log('Extracto: %s conciliados, %s sin identificar.' % (extracto.conciliados, extracto.pendientes))


# ------------------------------------------------------------------ 10. Analítica: ABC, slotting, probabilidad, reposición, rutas
def analitica():
    env['product.product'].mys_recalcular_slotting()
    if env['mys.zona.reparto'].search_count([]):
        pass
    try:
        picking = env['product.product'].mys_crear_reubicacion()
        p = env['stock.picking'].browse(picking['res_id'])
        for move in p.move_ids:
            move.quantity = move.product_uom_qty
        p.with_context(skip_backorder=True).button_validate()
        log('Stock reubicado por zonas ABC (%s movimientos).' % len(p.move_ids))
    except Exception as exc:  # noqa: BLE001
        log('Reubicación no necesaria:', exc)
    modelo = env['mys.modelo.conversion'].mys_entrenar()
    log('Modelo de probabilidad: %s muestras (%s reales), exactitud %.2f, Brier %.3f.' % (
        modelo.muestras, modelo.muestras_reales, modelo.exactitud, modelo.brier))
    resumen = env['mys.reposicion.linea'].mys_calcular()
    log('Reposición: %s' % resumen)
    env['purchase.order']._cron_mys_atrasos()
    if not env['mys.hoja.ruta'].search_count([('fecha', '=', HOY)]):
        try:
            ids = env['mys.hoja.ruta'].mys_planificar(HOY)
            env['mys.hoja.ruta'].browse(ids).write({'repartidor_id': env['res.users'].search([('login', '=', 'almacen01')]).id})
            for h in env['mys.hoja.ruta'].browse(ids):
                log('Ruta %s: %.1f km, %s paradas, %s %% de capacidad.' % (h.name, h.km_total, len(h.parada_ids), h.uso_capacidad))
        except Exception as exc:  # noqa: BLE001
            log('Rutas:', exc)


banco, _igv = contabilidad()
users = usuarios()
prov = proveedores()
ubicaciones()
zonas = mapa()
clientes(zonas)
compras(prov, banco, users)
ventas(banco, users, zonas)
finanzas(banco, users)
if not env['ir.config_parameter'].get_param('mys.pc4.escenario'):   # la analítica inicial corre una sola vez
    analitica()
# El generador de PDF corre dentro del contenedor: logo y QR se piden a Odoo por su puerto interno.
env['ir.config_parameter'].set_param('report.url', 'http://127.0.0.1:8069')
env['ir.config_parameter'].set_param('mys.pc4.escenario', MARCA)
env.cr.commit()
log('Escenario PC4 listo.')
