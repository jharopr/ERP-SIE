"""Genera los datos del caso «La consola que bloquea la venta» (examen final, 16/12/2026).

    python datos/caso_abastecimiento/generar_datos.py      (desde app/; requiere openpyxl)

Lee el catálogo y el reporte de ventas reales de app/docs/final/Datos, aplica las reglas de
docs/final/DATA_A_IMPLEMENTAR.md con semilla fija (2026) y escribe en esta carpeta:

    productos.csv  pantallas.csv  ventas.csv  stock.csv  kardex.csv  cobros.csv  caso.json

caso.json reúne parámetros, cierre de cajas y resultados esperados. Al final comprueba que los
resultados coincidan con los del PDF del problema: si algo no cuadra, se detiene sin escribir.
La app solo lee estos archivos (scripts/seed_caso_abastecimiento.py); no necesita openpyxl.
"""
from __future__ import annotations

import csv
import io
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

import openpyxl

AQUI = Path(__file__).resolve().parent
APP = AQUI.parents[1]
FUENTE = APP / 'docs' / 'final' / 'Datos'
CATALOGO = FUENTE / 'LISTA_PRODUCTOS_EMPRESA_18717.xls'          # en realidad es .xlsx
REPORTE = FUENTE / 'REPORTE_GENERAL_DE_VENTAS_20261217_001343.xlsx'

SEMILLA = 2026
INICIO, CORTE, DECISION, LLEGADA = date(2025, 12, 1), date(2026, 12, 15), date(2026, 12, 16), date(2027, 3, 16)
PERIODOS = ['2025-12', '2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06', '2026-07', '2026-08',
            '2026-09', '2026-10', '2026-11', '2026-12']                        # el último solo del 1 al 15
# Dos tiendas (La 50 y Carabayllo): 75 consolas al mes de junio a noviembre, 105 en noviembre.
TOTAL_CONSOLAS = [35, 35, 40, 43, 45, 48, 50, 60, 65, 75, 95, 105, 50]
TIENDAS = [('La 50', 60), ('Carabayllo', 40)]
VENTANA = slice(6, 12)                                                      # junio a noviembre de 2026
OCASIONALES = 54                                   # modelos que venden de vez en cuando entre junio y noviembre

# Cinco modelos críticos: ventas por periodo y precios fijados (los resultados esperados dependen de ellos).
CRITICOS = {
    'MSK0545': ('Kia Rio 2017', [5, 5, 6, 7, 8, 9, 10, 12, 13, 15, 20, 20, 10], 43.90),
    'MSCA1219': ('Changan Star', [2, 3, 3, 4, 5, 5, 7, 8, 9, 12, 18, 18, 8], 42.29),
    'MST181': ('Toyota Yaris 2018+', [2, 3, 4, 4, 5, 5, 5, 6, 7, 9, 13, 14, 7], 42.25),
    'MSHY099': ('Hyundai Accent', [2, 2, 3, 3, 3, 3, 3, 4, 5, 5, 7, 6, 3], 37.39),
    'MS-CA-26': ('Changan CS35', [1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 1], 43.97),
}
# Stock inicial y entradas (periodo → unidades) de los críticos: el lote de temporada de marzo (1 000 consolas,
# repartidas casi por igual entre los 179 modelos) y la compra de emergencia en Perú de septiembre (solo clase A).
INICIAL = {'MSK0545': 20, 'MSCA1219': 15, 'MST181': 15, 'MSHY099': 20, 'MS-CA-26': 10}
ENTRADAS = {'MSK0545': {3: 55, 9: 72}, 'MSCA1219': {3: 40, 9: 51}, 'MST181': {3: 35, 9: 49},
            'MSHY099': {3: 44}, 'MS-CA-26': {3: 25}}
LOTE_MARZO, EMERGENCIA_SEP = 1000, {'MSK0545': 72, 'MSCA1219': 51, 'MST181': 49}
# Stock del ERP y conteo del 15/12 por ubicación:
# (erp La 50, erp Carabayllo, erp almacén, conteo La 50, conteo Carabayllo, conteo almacén, causa).
CONTEO = {'MSK0545': (3, 1, 3, 2, 0, 3, 'Dos consolas instaladas sin registrar la salida (una en cada tienda)'),
          'MSCA1219': (1, 1, 2, 1, 0, 2, 'Una consola dañada al manipularla en Carabayllo'),
          'MST181': (4, 3, 8, 4, 3, 8, ''), 'MSHY099': (3, 2, 10, 3, 2, 10, ''), 'MS-CA-26': (3, 3, 10, 3, 3, 10, '')}
PANTALLAS = ['MS100.1-9', 'MS100.1-10', 'MS200.1-9', 'MS200.1-10']
PESO_PANTALLA = [7, 9, 7, 9]                       # 10" algo más vendida que 9" (18 frente a 14 menciones reales)
CON_PANTALLA, PANTALLA_SOLA = 0.77, 0.40           # 77 % de las consolas va con pantalla; 1,17 pantallas por consola
PAGOS = [('YAPE', 50), ('PLIN', 10), ('EFECTIVO', 20), ('CULQI', 10), ('TRANSFERENCIA', 10)]
VENDEDORES = ['Adrián (vendedor)', 'Bryan (vendedor)', 'Jhampier (vendedor)']
PESO_MARCA = {'TOYOTA': 3, 'KIA': 2.5, 'HYUNDAI': 2.5, 'UNIVERSAL': 2, 'NISSAN': 1.5, 'CHEVROLET': 1.5,
              'SUZUKI': 1.2, 'CHANGAN': 1.2}
MARCAS = ['TOYOTA', 'KIA', 'HYUNDAI', 'NISSAN', 'CHEVROLET', 'SUZUKI', 'RENAULT', 'CHANGAN', 'SUBARU',
          'MITSUBISHI', 'FOTON', 'HONDA', 'JAC', 'MAZDA', 'BYD', 'VOLKSWAGEN', 'DONGFENG']
ALIAS = {'CHANA': 'CHANGAN', 'REAULT': 'RENAULT', 'FENGGUANG': 'DONGFENG', 'GLORY': 'DONGFENG', 'MARCO': 'UNIVERSAL'}

PARAMETROS = {'dias_importacion': 90, 'dias_compra_local': 3, 'dias_reserva': 15, 'cobertura_critica': 15,
              'cobertura_riesgo': 90, 'cobertura_sobrestock': 180, 'adelanto_importacion': Fraction(1, 5),
              'venta_kit': 605, 'venta_consola_sola': 73, 'reserva_minima': 10000, 'obligaciones': 16000,
              'preventivo': 180, 'transporte_externo': 25, 'dias_alerta': 14, 'minimo_importacion': 900,
              'temporada_desde': 1, 'temporada_hasta': 4, 'meses_lote': 12, 'clase_a': 5, 'clase_b': 2,
              'tipo_cambio': 3.75}
VALOR_FALTANTE = 483                                # 77 % × S/ 605 + 23 % × S/ 73 = 482,64

# Resultados del PDF: el generador se detiene si los datos no los reproducen.
ESPERADO = {
    'demanda_mensual': {'MSK0545': 15, 'MSCA1219': 12, 'MST181': 9, 'MSHY099': 5, 'MS-CA-26': 2},
    'stock_erp': 57, 'conteo': 54, 'diferencia': -3,
    'agota': {'MSCA1219': '2026-12-23', 'MSK0545': '2026-12-26', 'MST181': '2027-02-04', 'MSHY099': '2027-03-16'},
    'riesgo': {'MSK0545': 19320, 'MSCA1219': 15939, 'MST181': 5796, 'MSHY099': 0},
    'compra_local': {'MSK0545': 48, 'MSCA1219': 39, 'MST181': 17, 'MSHY099': 3, 'MS-CA-26': 0},
    'costo_local': 4586.93, 'sobrecosto_b': 3456.74, 'riesgo_total': 41055,
    'caja_sistema': 60230, 'caja_conciliada': 60000, 'disponible': 34000,
}


def hoja(path):
    """openpyxl rechaza la extensión .xls aunque el contenido sea .xlsx: se abre desde memoria."""
    wb = openpyxl.load_workbook(io.BytesIO(path.read_bytes()), read_only=True, data_only=True)
    return list(wb.worksheets[0].iter_rows(values_only=True))


def marca(nombre):
    palabras = re.sub(r'[^A-Z0-9 ]', ' ', nombre.upper().replace('PARA ', '')).split()
    for p in palabras[:5]:
        p = ALIAS.get(p, p)
        if p in MARCAS or p == 'UNIVERSAL':
            return p
    return 'OTROS'


def leer_catalogo():
    filas = hoja(CATALOGO)
    consolas, pantallas = [], {}
    for r in filas[2:]:
        if not r[0]:
            continue
        if r[21]:                                   # columna «Consolas»
            consolas.append({'codigo': str(r[5]).strip(), 'nombre': str(r[1]).strip(), 'marca': marca(str(r[1])),
                             'precio_venta': float(r[2]), 'costo_importado': float(r[3]), 'fila_fuente': r[0]})
        if str(r[5]).strip() in PANTALLAS:
            pantallas[str(r[5]).strip()] = {'codigo': str(r[5]).strip(), 'nombre': str(r[1]).strip(),
                                            'precio_venta': float(r[2]), 'costo_importado': float(r[3])}
    if len(consolas) != 179 or len(pantallas) != 4:
        raise SystemExit('El catálogo cambió: %s consolas y %s pantallas.' % (len(consolas), len(pantallas)))
    return consolas, [pantallas[c] for c in PANTALLAS]


def resumen_reporte():
    """Solo totales del reporte real (sin datos de clientes): se guardan como referencia en caso.json."""
    filas = [r for r in hoja(REPORTE)[2:] if isinstance(r[0], int) and r[8] != 'ANULADO']
    cab = hoja(REPORTE)[1]
    pagos = {cab[i]: round(sum(r[i] or 0 for r in filas), 2) for i in range(9, 50)}
    return {'notas_validas': len(filas), 'total': round(sum(r[56] or 0 for r in filas), 2),
            'desde': '2026-08-25', 'hasta': '2026-12-13', 'pagos': {k: v for k, v in pagos.items() if v},
            'consolas_con_pantalla': '40 de 52 (77 %)', 'venta_promedio_kit': 605}


def precios_locales(consolas, rng):
    for c in consolas:
        c['precio_local'] = round(c['precio_venta'] * (1 - rng.uniform(0.26, 0.33)), 2)
        if c['codigo'] in CRITICOS:
            c['precio_local'] = CRITICOS[c['codigo']][2]


def repartir_ventas(consolas, rng):
    """Unidades por modelo y periodo: los críticos son fijos; el resto se reparte con peso por marca.

    De junio a noviembre solo venden 54 modelos de rotación ocasional (cada uno al menos una vez): así 5 críticos +
    54 ocasionales + 120 sin ventas = 179, como en PROBLEMA_DE_NEGOCIO.pdf. Fuera de esa ventana venden todos.
    """
    resto = [c for c in consolas if c['codigo'] not in CRITICOS]
    peso = [PESO_MARCA.get(c['marca'], 0.8) * rng.lognormvariate(0, 0.8) for c in resto]
    ventas = {c['codigo']: [0] * len(PERIODOS) for c in consolas}
    for cod, (_n, serie, _p) in CRITICOS.items():
        ventas[cod] = list(serie)
    libres = [total - sum(s[i] for _n, s, _p in CRITICOS.values()) for i, total in enumerate(TOTAL_CONSOLAS)]
    pool, ocasionales = list(range(len(resto))), []
    while len(ocasionales) < OCASIONALES:                     # muestreo ponderado sin reposición
        i = rng.choices(pool, weights=[peso[j] for j in pool])[0]
        ocasionales.append(i)
        pool.remove(i)
    for i in range(len(PERIODOS)):
        if i not in range(*VENTANA.indices(len(PERIODOS))):
            for c in rng.choices(resto, weights=peso, k=libres[i]):
                ventas[c['codigo']][i] += 1
    huecos = [i for i in range(*VENTANA.indices(len(PERIODOS))) for _ in range(libres[i])]
    rng.shuffle(huecos)
    if len(huecos) < OCASIONALES:
        raise SystemExit('Hay menos ventas en la ventana (%s) que modelos ocasionales (%s).' % (len(huecos), OCASIONALES))
    for modelo, i in zip(ocasionales, huecos):                # una venta a cada ocasional
        ventas[resto[modelo]['codigo']][i] += 1
    for i in huecos[OCASIONALES:]:                            # el resto, según el peso
        elegido = rng.choices(ocasionales, weights=[peso[j] for j in ocasionales])[0]
        ventas[resto[elegido]['codigo']][i] += 1
    return ventas


def fecha_en(periodo, rng):
    a, m = map(int, periodo.split('-'))
    ultimo = 15 if periodo == '2026-12' else ((date(a + m // 12, m % 12 + 1, 1) - timedelta(days=1)).day)
    return datetime(a, m, rng.randint(1, ultimo), rng.randint(10, 18), rng.randint(0, 59))


def armar_pedidos(consolas, pantallas, ventas, rng):
    precio = {c['codigo']: c['precio_venta'] for c in consolas} | {p['codigo']: p['precio_venta'] for p in pantallas}
    pedidos = []
    for i, periodo in enumerate(PERIODOS):
        unidades = [cod for cod, serie in ventas.items() for _ in range(serie[i])]
        rng.shuffle(unidades)
        kits = round(CON_PANTALLA * len(unidades))
        lineas = [[(cod, 1)] + ([(rng.choices(PANTALLAS, PESO_PANTALLA)[0], 1)] if j < kits else [])
                  for j, cod in enumerate(unidades)]
        lineas += [[(rng.choices(PANTALLAS, PESO_PANTALLA)[0], 1)] for _ in range(round(PANTALLA_SOLA * len(unidades)))]
        for ls in lineas:
            pedidos.append({'fecha': fecha_en(periodo, rng), 'pago': rng.choices([p for p, _ in PAGOS], [w for _, w in PAGOS])[0],
                            'vendedor': rng.choice(VENDEDORES), 'tienda': rng.choices([t for t, _ in TIENDAS], [w for _, w in TIENDAS])[0],
                            'lineas': ls})
    pedidos.sort(key=lambda p: p['fecha'])
    filas = []
    for n, p in enumerate(pedidos, 1):
        ref = 'NV-%05d' % n
        for cod, cant in p['lineas']:
            filas.append({'pedido': ref, 'fecha': p['fecha'].strftime('%Y-%m-%d %H:%M'), 'vendedor': p['vendedor'],
                          'tienda': p['tienda'], 'pago': p['pago'], 'codigo': cod, 'cantidad': cant, 'precio': precio[cod]})
    return filas


def armar_stock(consolas, ventas, rng):
    """Kárdex por modelo: stock inicial + lote de marzo (casi por igual) + emergencia de septiembre − ventas.

    Los no críticos reciben su parte del lote de marzo (4–5 consolas cada uno, sin mirar ventas): por eso los modelos
    sin rotación terminan con la mayor parte del stock. Conteo por ubicación: La 50, Carabayllo y almacén central.
    """
    resto = [c for c in consolas if c['codigo'] not in CRITICOS]
    lote_resto = LOTE_MARZO - sum(ENTRADAS[c][3] for c in CRITICOS)
    base, extra = divmod(lote_resto, len(resto))
    stock, kardex = [], []
    for k, c in enumerate(consolas):
        cod, vendidas = c['codigo'], ventas[c['codigo']]
        if cod in CRITICOS:
            e1, e2, ea, c1, c2, ca, causa = CONTEO[cod]
            s, entradas = INICIAL[cod], ENTRADAS[cod]
            for i, periodo in enumerate(PERIODOS):
                ini = s
                s += entradas.get(i, 0) - vendidas[i]
                if s < 0:
                    raise SystemExit('Stock negativo en %s %s.' % (cod, periodo))
                kardex.append({'codigo': cod, 'periodo': periodo, 'stock_inicial': ini, 'entradas': entradas.get(i, 0),
                               'ventas': vendidas[i], 'stock_final': s})
            if s != e1 + e2 + ea:
                raise SystemExit('El kárdex de %s termina en %s y el ERP dice %s.' % (cod, s, e1 + e2 + ea))
            inicial, recibido = INICIAL[cod], sum(entradas.values())
        else:
            recibido = base + (1 if resto.index(c) < extra else 0)
            vendido = sum(vendidas)
            final = rng.randint(1, 4) if sum(vendidas[VENTANA]) else rng.randint(1, 4) + recibido // 2
            inicial = max(0, final + vendido - recibido)
            final = inicial + recibido - vendido
            e1 = min(final, rng.randint(0, 1)); e2 = min(final - e1, rng.randint(0, 1)); ea = final - e1 - e2
            c1, c2, ca, causa = e1, e2, ea, ''
        stock.append({'codigo': cod, 'erp_tienda': e1, 'erp_carabayllo': e2, 'erp_almacen': ea,
                      'conteo_tienda': c1, 'conteo_carabayllo': c2, 'conteo_almacen': ca,
                      'stock_inicial': inicial, 'entradas': recibido, 'ventas': sum(vendidas), 'causa': causa})
    return stock, kardex


def armar_caja(filas):
    """Cobros del 1 al 15/12 de las dos tiendas, más el Yape duplicado que explica parte de la diferencia."""
    total = defaultdict(float)
    for f in filas:
        if f['fecha'] >= '2026-12-01':
            total[(f['pedido'], f['fecha'][:10], f['pago'], f['tienda'])] += f['precio'] * f['cantidad']
    cobros = [{'fecha': d, 'pedido': p, 'tienda': t, 'medio': m, 'importe': round(v, 2), 'referencia': 'OP-%s' % p[-5:],
               'observacion': ''} for (p, d, m, t), v in sorted(total.items(), key=lambda x: x[0][1])]
    cobros.append({'fecha': '2026-12-14', 'pedido': 'YAPE-88412', 'tienda': 'La 50', 'medio': 'YAPE', 'importe': 150.0,
                   'referencia': 'YP-88412', 'observacion': 'Abono del cliente'})
    cobros.append({'fecha': '2026-12-14', 'pedido': 'YAPE-88412', 'tienda': 'La 50', 'medio': 'YAPE', 'importe': 150.0,
                   'referencia': 'YP-88412', 'observacion': 'Registrado dos veces: misma referencia, fecha e importe'})
    saldos = [{'cuenta': 'Efectivo · caja La 50', 'sistema': 8000, 'conciliado': 8000, 'causa': 'Coincide con el arqueo'},
              {'cuenta': 'Efectivo · caja Carabayllo', 'sistema': 4000, 'conciliado': 4000, 'causa': 'Coincide con el arqueo'},
              {'cuenta': 'BCP · Yape y Plin', 'sistema': 28150, 'conciliado': 28000, 'causa': 'Abono YP-88412 de S/ 150 registrado dos veces'},
              {'cuenta': 'Culqi · tarjetas', 'sistema': 6080, 'conciliado': 6000, 'causa': 'Comisión de S/ 80 sin registrar'},
              {'cuenta': 'Interbank · transferencias', 'sistema': 14000, 'conciliado': 14000, 'causa': 'Coincide con el extracto'}]
    obligaciones = [{'concepto': 'Planilla de diciembre', 'importe': 7500}, {'concepto': 'Alquiler de las dos tiendas', 'importe': 4000},
                    {'concepto': 'Proveedores por pagar', 'importe': 2500}, {'concepto': 'Servicios e impuestos', 'importe': 2000}]
    return cobros, saldos, obligaciones


def calcular(consolas, ventas, stock):
    """Las mismas fórmulas que aplican los agentes; se usan para comprobar y como resultados esperados."""
    P = PARAMETROS
    info = {c['codigo']: c for c in consolas}
    st = {s['codigo']: s for s in stock}
    total6 = sum(sum(v[VENTANA]) for v in ventas.values())
    criticos = {}
    for cod in CRITICOS:
        mes = Fraction(sum(ventas[cod][VENTANA]), 6)
        dia = mes / 30
        conteo = st[cod]['conteo_tienda'] + st[cod]['conteo_carabayllo'] + st[cod]['conteo_almacen']
        erp = st[cod]['erp_tienda'] + st[cod]['erp_carabayllo'] + st[cod]['erp_almacen']
        cobertura = conteo / dia if dia else None
        local = max(0, math.ceil(mes * 3 + dia * P['dias_reserva'] - conteo))
        faltan = max(0, math.ceil(mes * 3 - conteo)) if dia else 0
        estado = ('sin_rotacion' if cobertura is None else 'critico' if cobertura < P['cobertura_critica'] else
                  'riesgo' if cobertura < P['cobertura_riesgo'] else 'al_limite' if cobertura == P['cobertura_riesgo'] else
                  'sobrestock' if cobertura > P['cobertura_sobrestock'] else 'normal')
        tres = Fraction(sum(ventas[cod][9:12]), 3)
        agota = DECISION + timedelta(days=int(cobertura)) if cobertura and cobertura <= 180 else None
        criticos[cod] = {
            'modelo': CRITICOS[cod][0], 'precio_venta': info[cod]['precio_venta'], 'precio_local': info[cod]['precio_local'],
            'costo_importado': info[cod]['costo_importado'], 'demanda_mensual': float(mes), 'demanda_3m': round(float(tres), 2),
            'demanda_12m': round(sum(ventas[cod][:12]) / 12, 2), 'demanda_90d': float(mes * 3),
            'erp': erp, 'conteo': conteo, 'diferencia': conteo - erp, 'cobertura_dias': round(float(cobertura), 1) if cobertura else None,
            'agota': agota.isoformat() if agota else None,
            'alerta': (agota - timedelta(days=P['dias_alerta'])).isoformat() if agota else None,
            'limite_importar': (agota - timedelta(days=P['dias_importacion'] + P['dias_alerta'])).isoformat() if agota else None,
            'estado': estado, 'faltan_hasta_llegada': faltan, 'venta_en_riesgo': faltan * VALOR_FALTANTE,
            'compra_local': local, 'costo_local': round(local * info[cod]['precio_local'], 2)}
    # Lote de temporada: 12 meses de demanda de los modelos que rotan (clase A primero), mínimo 900 consolas.
    rotan = [c for c in consolas if sum(ventas[c['codigo']][VENTANA])]
    lote = {c['codigo']: math.ceil(Fraction(sum(ventas[c['codigo']][VENTANA]), 6) * P['meses_lote']) for c in rotan}
    while sum(lote.values()) < P['minimo_importacion']:
        for cod in sorted(lote, key=lambda k: -lote[k]):
            lote[cod] += 1
            if sum(lote.values()) >= P['minimo_importacion']:
                break
    costo_lote = round(sum(u * info[c]['costo_importado'] for c, u in lote.items()), 2)
    ahorro = round(sum(u * (info[c]['precio_local'] - info[c]['costo_importado']) for c, u in lote.items()), 2)
    adelanto = round(costo_lote * float(P['adelanto_importacion']), 2)
    hoy = ['MSK0545', 'MSCA1219']
    b_local = [c for c in criticos if criticos[c]['faltan_hasta_llegada']]
    sobrecosto_b = round(sum(criticos[c]['compra_local'] * (criticos[c]['precio_local'] - criticos[c]['costo_importado'])
                             for c in b_local), 2)
    servicios = P['preventivo'] + P['transporte_externo']
    pago_b = round(sum(criticos[c]['costo_local'] for c in hoy) + adelanto + servicios, 2)
    sin_venta = [c for c in consolas if not sum(ventas[c['codigo']][VENTANA])]
    sv_unid = sum(st[c['codigo']]['conteo_tienda'] + st[c['codigo']]['conteo_carabayllo'] + st[c['codigo']]['conteo_almacen'] for c in sin_venta)
    stock_total = sum(s['conteo_tienda'] + s['conteo_carabayllo'] + s['conteo_almacen'] for s in stock)
    return {
        'consolas_mes': total6 / 6, 'criticos_mes': sum(c['demanda_mensual'] for c in criticos.values()),
        'participacion_criticos': round(sum(c['demanda_mensual'] for c in criticos.values()) / (total6 / 6), 3),
        'modelos_sin_venta_6m': len(sin_venta), 'criticos': criticos,
        'stock_erp': sum(c['erp'] for c in criticos.values()), 'conteo': sum(c['conteo'] for c in criticos.values()),
        'stock_total_contado': stock_total, 'sin_rotacion_unidades': sv_unid,
        'sin_rotacion_valor': round(sum((st[c['codigo']]['conteo_tienda'] + st[c['codigo']]['conteo_carabayllo'] + st[c['codigo']]['conteo_almacen'])
                                        * c['costo_importado'] for c in sin_venta), 2),
        'costo_local': round(sum(c['costo_local'] for c in criticos.values()), 2),
        'lote_unidades': sum(lote.values()), 'lote_costo': costo_lote, 'lote_usd': round(costo_lote / P['tipo_cambio'], 2),
        'lote_ahorro_frente_a_peru': ahorro, 'adelanto_importacion': adelanto, 'saldo_importacion': round(costo_lote - adelanto, 2),
        'riesgo_total': sum(c['venta_en_riesgo'] for c in criticos.values()),
        'faltan_total': sum(c['faltan_hasta_llegada'] for c in criticos.values()),
        'sobrecosto_b': sobrecosto_b, 'pago_16_12': pago_b,
    }


def comprobar(r, saldos):
    e, c = ESPERADO, r['criticos']
    fallas = []
    def igual(nombre, a, b):
        if (round(a, 2) if isinstance(a, float) else a) != b:
            fallas.append('%s: sale %s, se esperaba %s' % (nombre, a, b))
    for cod, v in e['demanda_mensual'].items():
        igual('demanda ' + cod, c[cod]['demanda_mensual'], v)
    igual('stock ERP', r['stock_erp'], e['stock_erp'])
    igual('conteo', r['conteo'], e['conteo'])
    for k, campo in (('agota', 'agota'), ('riesgo', 'venta_en_riesgo'), ('compra_local', 'compra_local')):
        for cod, v in e[k].items():
            igual('%s %s' % (k, cod), c[cod][campo], v)
    for k in ('costo_local', 'sobrecosto_b', 'riesgo_total'):
        igual(k, r[k], e[k])
    igual('caja sistema', sum(s['sistema'] for s in saldos), e['caja_sistema'])
    igual('caja conciliada', sum(s['conciliado'] for s in saldos), e['caja_conciliada'])
    igual('disponible', e['caja_conciliada'] - PARAMETROS['obligaciones'] - PARAMETROS['reserva_minima'], e['disponible'])
    igual('consolas al mes', r['consolas_mes'], 75)
    igual('modelos sin ventas Jun–Nov', r['modelos_sin_venta_6m'], 120)
    if r['lote_unidades'] < PARAMETROS['minimo_importacion']:
        fallas.append('el lote de temporada tiene %s consolas (mínimo %s)' % (r['lote_unidades'], PARAMETROS['minimo_importacion']))
    if not 0.6 <= r['sin_rotacion_unidades'] / r['stock_total_contado'] <= 0.75:
        fallas.append('las consolas sin rotación son el %.0f %% del stock' % (100 * r['sin_rotacion_unidades'] / r['stock_total_contado']))
    if fallas:
        raise SystemExit('Los datos no reproducen los resultados esperados:\n  ' + '\n  '.join(fallas))


def escribir(nombre, filas):
    with (AQUI / nombre).open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rng = random.Random(SEMILLA)
    consolas, pantallas = leer_catalogo()
    precios_locales(consolas, rng)
    ventas = repartir_ventas(consolas, rng)
    filas = armar_pedidos(consolas, pantallas, ventas, rng)
    stock, kardex = armar_stock(consolas, ventas, rng)
    cobros, saldos, obligaciones = armar_caja(filas)
    r = calcular(consolas, ventas, stock)
    comprobar(r, saldos)

    for c in consolas:
        c['ventas_por_periodo'] = '·'.join(map(str, ventas[c['codigo']]))
    escribir('productos.csv', consolas)
    escribir('pantallas.csv', pantallas)
    escribir('ventas.csv', filas)
    escribir('stock.csv', stock)
    escribir('kardex.csv', kardex)
    escribir('cobros.csv', cobros)
    caso = {
        'nombre': 'La consola que bloquea la venta', 'semilla': SEMILLA, 'origen': 'estimado a partir del reporte de ventas y el catálogo de la empresa',
        'fechas': {'inicio': INICIO.isoformat(), 'corte': CORTE.isoformat(), 'decision': DECISION.isoformat(),
                   'llegada_importacion': LLEGADA.isoformat(), 'recojo_compra_local': '2026-12-19',
                   'compra_diferida': '2027-01-15', 'saldo_importacion': '2027-03-10'},
        'periodos': PERIODOS, 'parametros': {k: (float(v) if isinstance(v, Fraction) else v) for k, v in PARAMETROS.items()},
        'valor_por_consola_faltante': VALOR_FALTANTE, 'criticos': list(CRITICOS),
        'proveedores': {'local': 'Distribuidora de Consolas Lima S.A.C.', 'importador': 'Guangzhou MS Auto Parts Co.'},
        'tiendas': [{'codigo': 'TIENDA-01', 'nombre': 'La 50 · Independencia', 'participacion': 0.6},
                    {'codigo': 'TIENDA-02', 'nombre': 'Carabayllo', 'participacion': 0.4}],
        'conteo_causas': {k: v[6] for k, v in CONTEO.items() if v[6]},
        'lote_marzo': LOTE_MARZO, 'emergencia_septiembre': EMERGENCIA_SEP,
        'caja': {'saldos': saldos, 'obligaciones': PARAMETROS['obligaciones'], 'reserva_minima': PARAMETROS['reserva_minima'],
                 'detalle_obligaciones': obligaciones,
                 'disponible': ESPERADO['disponible'],
                 'diferencias': [{'causa': 'Yape YP-88412 registrado dos veces', 'importe': -150},
                                 {'causa': 'Comisión de Culqi sin registrar', 'importe': -80}]},
        'trimoto': {'codigo': 'ACT-TRI-01', 'ultimo_preventivo': '2025-12-01', 'km_ultimo': 1900, 'km_actual': 4860,
                    'intervalo_dias': 180, 'intervalo_km': 1500, 'dias': 380, 'km_recorridos': 2960, 'estado': 'bloqueada'},
        'reporte_real': resumen_reporte(),
        'resultados_esperados': r,
    }
    with (AQUI / 'caso.json').open('w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(caso, ensure_ascii=False, indent=1, default=float))
    pedidos = len({f['pedido'] for f in filas})
    print('Datos generados en %s' % AQUI)
    print('  %s consolas · %s pantallas · %s pedidos (%s líneas) · %s modelos sin ventas Jun–Nov'
          % (len(consolas), len(pantallas), pedidos, len(filas), r['modelos_sin_venta_6m']))
    print('  Comprobado: stock %s → conteo %s · faltan %s · riesgo S/ %s · lote %s consolas S/ %.2f (US$ %.2f) · '
          'sin rotación %s de %s (S/ %.2f) · pago B 16/12 S/ %.2f · sobrecosto B S/ %.2f · ahorro del lote S/ %.2f'
          % (r['stock_erp'], r['conteo'], r['faltan_total'], r['riesgo_total'], r['lote_unidades'], r['lote_costo'], r['lote_usd'],
             r['sin_rotacion_unidades'], r['stock_total_contado'], r['sin_rotacion_valor'], r['pago_16_12'], r['sobrecosto_b'],
             r['lote_ahorro_frente_a_peru']))


if __name__ == '__main__':
    main()
