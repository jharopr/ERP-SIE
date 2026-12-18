"""Genera los datos simulados del caso «La consola que bloquea la venta» (examen final, 16/12/2026).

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
TOTAL_CONSOLAS = [14, 14, 16, 17, 18, 19, 20, 24, 26, 30, 38, 42, 20]
VENTANA = slice(6, 12)                                                      # junio a noviembre de 2026
OCASIONALES = 54                                   # modelos que venden de vez en cuando entre junio y noviembre

# Cinco modelos críticos: ventas por periodo y precios fijados (los resultados esperados dependen de ellos).
CRITICOS = {
    'MSK0545': ('Kia Rio 2017', [2, 2, 3, 3, 3, 4, 4, 5, 5, 6, 8, 8, 4], 43.90),
    'MSCA1219': ('Changan Star', [1, 1, 1, 2, 2, 2, 2, 3, 3, 4, 6, 6, 3], 42.29),
    'MST181': ('Toyota Yaris 2018+', [1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 4, 4, 2], 42.25),
    'MSHY099': ('Hyundai Accent', [1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 3, 2, 1], 37.39),
    'MS-CA-26': ('Changan CS35', [0, 0, 1, 0, 1, 0, 0, 1, 1, 1, 1, 2, 1], 43.97),
}
# Stock inicial e importaciones recibidas (periodo → unidades) de los críticos.
INICIAL = {'MSK0545': 16, 'MSCA1219': 11, 'MST181': 11, 'MSHY099': 15, 'MS-CA-26': 11}
ENTRADAS = {'MSK0545': {3: 20, 9: 25}, 'MSCA1219': {3: 12, 9: 15}, 'MST181': {3: 12, 9: 12},
            'MSHY099': {3: 10}, 'MS-CA-26': {3: 6}}
# Stock del ERP y conteo del 15/12 por ubicación: (erp_tienda, erp_almacen, conteo_tienda, conteo_almacen, causa).
CONTEO = {'MSK0545': (3, 1, 1, 1, 'Dos consolas instaladas sin registrar la salida'),
          'MSCA1219': (0, 2, 0, 1, 'Una consola dañada al manipularla'),
          'MST181': (2, 3, 2, 3, ''), 'MSHY099': (2, 4, 2, 4, ''), 'MS-CA-26': (2, 6, 2, 6, '')}
PANTALLAS = ['MS100.1-9', 'MS100.1-10', 'MS200.1-9', 'MS200.1-10']
PESO_PANTALLA = [7, 9, 7, 9]                       # 10" algo más vendida que 9" (18 frente a 14 menciones reales)
CON_PANTALLA, PANTALLA_SOLA = 0.77, 0.40           # 77 % de las consolas va con pantalla; 1,17 pantallas por consola
PAGOS = [('YAPE', 60), ('EFECTIVO', 30), ('CULQI', 3), ('TRANSFERENCIA', 3), ('PLIN', 2), ('OTRO', 2)]
VENDEDORES = ['Adrián (vendedor)', 'Bryan (vendedor)', 'Jhampier (vendedor)']
PESO_MARCA = {'TOYOTA': 3, 'KIA': 2.5, 'HYUNDAI': 2.5, 'UNIVERSAL': 2, 'NISSAN': 1.5, 'CHEVROLET': 1.5,
              'SUZUKI': 1.2, 'CHANGAN': 1.2}
MARCAS = ['TOYOTA', 'KIA', 'HYUNDAI', 'NISSAN', 'CHEVROLET', 'SUZUKI', 'RENAULT', 'CHANGAN', 'SUBARU',
          'MITSUBISHI', 'FOTON', 'HONDA', 'JAC', 'MAZDA', 'BYD', 'VOLKSWAGEN', 'DONGFENG']
ALIAS = {'CHANA': 'CHANGAN', 'REAULT': 'RENAULT', 'FENGGUANG': 'DONGFENG', 'GLORY': 'DONGFENG', 'MARCO': 'UNIVERSAL'}

PARAMETROS = {'dias_importacion': 90, 'dias_compra_local': 3, 'dias_reserva': 15, 'cobertura_critica': 15,
              'cobertura_riesgo': 90, 'cobertura_sobrestock': 180, 'adelanto_importacion': Fraction(1, 5),
              'venta_kit': 605, 'venta_consola_sola': 73, 'reserva_minima': 5000, 'obligaciones': 8000,
              'preventivo': 180, 'transporte_externo': 25}
VALOR_FALTANTE = 483                                # 77 % × S/ 605 + 23 % × S/ 73 = 482,64

# Resultados del PDF: el generador se detiene si los datos no los reproducen.
ESPERADO = {
    'demanda_mensual': {'MSK0545': 6, 'MSCA1219': 4, 'MST181': 3, 'MSHY099': 2, 'MS-CA-26': 1},
    'stock_erp': 25, 'conteo': 22, 'diferencia': -3,
    'agota': {'MSCA1219': '2026-12-23', 'MSK0545': '2026-12-26', 'MST181': '2027-02-04', 'MSHY099': '2027-03-16'},
    'riesgo': {'MSK0545': 7728, 'MSCA1219': 5313, 'MST181': 1932, 'MSHY099': 0},
    'compra_local': {'MSK0545': 19, 'MSCA1219': 13, 'MST181': 6, 'MSHY099': 1, 'MS-CA-26': 0},
    'importacion': {'MSK0545': 18, 'MSCA1219': 12, 'MST181': 9, 'MSHY099': 6, 'MS-CA-26': 0},
    'costo_local': 1674.76, 'costo_importacion': 406.59, 'sobrecosto_b': 1267.10, 'pago_16_12': 1670.19,
    'riesgo_total': 14973, 'caja_sistema': 30230, 'caja_conciliada': 30000, 'disponible': 17000,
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
                            'vendedor': rng.choice(VENDEDORES), 'lineas': ls})
    pedidos.sort(key=lambda p: p['fecha'])
    filas = []
    for n, p in enumerate(pedidos, 1):
        ref = 'SIM-ABAST-%04d' % n
        for cod, cant in p['lineas']:
            filas.append({'pedido': ref, 'fecha': p['fecha'].strftime('%Y-%m-%d %H:%M'), 'vendedor': p['vendedor'],
                          'pago': p['pago'], 'codigo': cod, 'cantidad': cant, 'precio': precio[cod]})
    return filas


def armar_stock(consolas, ventas, rng):
    stock, kardex = [], []
    for c in consolas:
        cod, vendidas = c['codigo'], ventas[c['codigo']]
        if cod in CRITICOS:
            et, ea, ct, ca, causa = CONTEO[cod]
            s, entradas = INICIAL[cod], ENTRADAS[cod]
            for i, periodo in enumerate(PERIODOS):
                ini = s
                s += entradas.get(i, 0) - vendidas[i]
                if s < 0:
                    raise SystemExit('Stock negativo en %s %s.' % (cod, periodo))
                kardex.append({'codigo': cod, 'periodo': periodo, 'stock_inicial': ini, 'entradas': entradas.get(i, 0),
                               'ventas': vendidas[i], 'stock_final': s})
            if s != et + ea:
                raise SystemExit('El kárdex de %s termina en %s y el ERP dice %s.' % (cod, s, et + ea))
        else:
            final = rng.randint(1, 5) if sum(vendidas) else rng.randint(2, 6)
            et = min(final, rng.randint(0, 2))
            ea, ct, ca, causa = final - et, et, final - et, ''
        stock.append({'codigo': cod, 'erp_tienda': et, 'erp_almacen': ea, 'conteo_tienda': ct, 'conteo_almacen': ca,
                      'stock_inicial': INICIAL.get(cod, et + ea + sum(vendidas)),
                      'entradas': sum(ENTRADAS.get(cod, {}).values()), 'ventas': sum(vendidas), 'causa': causa})
    return stock, kardex


def armar_caja(filas):
    """Cobros del 1 al 15/12 a partir de las ventas simuladas, más el Yape duplicado que explica la diferencia."""
    total = defaultdict(float)
    for f in filas:
        if f['fecha'] >= '2026-12-01':
            total[(f['pedido'], f['fecha'][:10], f['pago'])] += f['precio'] * f['cantidad']
    cobros = [{'fecha': d, 'pedido': p, 'medio': m, 'importe': round(v, 2), 'referencia': 'OP-%s' % p[-4:], 'observacion': ''}
              for (p, d, m), v in sorted(total.items(), key=lambda x: x[0][1])]
    cobros.append({'fecha': '2026-12-14', 'pedido': 'SIM-YAPE-150', 'medio': 'YAPE', 'importe': 150.0,
                   'referencia': 'YP-88412', 'observacion': 'Abono real'})
    cobros.append({'fecha': '2026-12-14', 'pedido': 'SIM-YAPE-150', 'medio': 'YAPE', 'importe': 150.0,
                   'referencia': 'YP-88412', 'observacion': 'Registrado dos veces: misma referencia, fecha e importe'})
    saldos = [{'cuenta': 'Efectivo · cajas 1 y 2', 'sistema': 6000, 'conciliado': 6000, 'causa': 'Coincide con el arqueo'},
              {'cuenta': 'Yape', 'sistema': 4150, 'conciliado': 4000, 'causa': 'Abono YP-88412 de S/ 150 registrado dos veces'},
              {'cuenta': 'Plin', 'sistema': 2000, 'conciliado': 2000, 'causa': 'Coincide'},
              {'cuenta': 'Bancos y Culqi', 'sistema': 18080, 'conciliado': 18000, 'causa': 'Comisión Culqi de S/ 80 sin registrar'}]
    return cobros, saldos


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
        conteo = st[cod]['conteo_tienda'] + st[cod]['conteo_almacen']
        erp = st[cod]['erp_tienda'] + st[cod]['erp_almacen']
        cobertura = conteo / dia if dia else None
        local = max(0, math.ceil(mes * 3 + dia * P['dias_reserva'] - conteo))
        al_llegar = conteo + local - mes * 3
        imp = max(0, math.ceil(mes * 3 + dia * P['dias_reserva'] - al_llegar))
        faltan = max(0, math.ceil(mes * 3 - conteo)) if dia else 0
        estado = ('sin_rotacion' if cobertura is None else 'critico' if cobertura < P['cobertura_critica'] else
                  'riesgo' if cobertura < P['cobertura_riesgo'] else 'al_limite' if cobertura == P['cobertura_riesgo'] else
                  'sobrestock' if cobertura > P['cobertura_sobrestock'] else 'normal')
        tres = Fraction(sum(ventas[cod][9:12]), 3)
        criticos[cod] = {
            'modelo': CRITICOS[cod][0], 'precio_venta': info[cod]['precio_venta'], 'precio_local': info[cod]['precio_local'],
            'costo_importado': info[cod]['costo_importado'], 'demanda_mensual': float(mes), 'demanda_3m': round(float(tres), 2),
            'demanda_12m': round(sum(ventas[cod][:12]) / 12, 2), 'demanda_90d': float(mes * 3),
            'erp': erp, 'conteo': conteo, 'diferencia': conteo - erp, 'cobertura_dias': round(float(cobertura), 1) if cobertura else None,
            'agota': (DECISION + timedelta(days=int(cobertura))).isoformat() if cobertura and cobertura <= 180 else None,
            'estado': estado, 'faltan_hasta_llegada': faltan, 'venta_en_riesgo': faltan * VALOR_FALTANTE,
            'compra_local': local, 'costo_local': round(local * info[cod]['precio_local'], 2),
            'importacion': imp, 'costo_importacion': round(imp * info[cod]['costo_importado'], 2)}
    urg = ['MSK0545', 'MSCA1219']
    costo_imp = round(sum(c['costo_importacion'] for c in criticos.values()), 2)
    sobrecosto = round(sum(criticos[c]['compra_local'] * (criticos[c]['precio_local'] - criticos[c]['costo_importado'])
                           for c in ('MSK0545', 'MSCA1219', 'MST181')), 2)
    pago = round(sum(criticos[c]['costo_local'] for c in urg) + costo_imp * float(P['adelanto_importacion'])
                 + P['preventivo'] + P['transporte_externo'], 2)
    sin_venta = sum(1 for v in ventas.values() if not sum(v[VENTANA]))
    return {
        'consolas_mes': total6 / 6, 'criticos_mes': sum(c['demanda_mensual'] for c in criticos.values()),
        'participacion_criticos': round(sum(c['demanda_mensual'] for c in criticos.values()) / (total6 / 6), 3),
        'modelos_sin_venta_6m': sin_venta, 'criticos': criticos,
        'stock_erp': sum(c['erp'] for c in criticos.values()), 'conteo': sum(c['conteo'] for c in criticos.values()),
        'costo_local': round(sum(c['costo_local'] for c in criticos.values()), 2), 'costo_importacion': costo_imp,
        'adelanto_importacion': round(costo_imp * float(P['adelanto_importacion']), 2),
        'saldo_importacion': round(costo_imp * (1 - float(P['adelanto_importacion'])), 2),
        'riesgo_total': sum(c['venta_en_riesgo'] for c in criticos.values()),
        'alternativas': {
            'A': {'descripcion': 'Esperar la importación', 'pago_hoy': 0,
                  'venta_en_riesgo': sum(c['venta_en_riesgo'] for c in criticos.values())},
            'B': {'descripcion': 'Rio y Star hoy, Yaris el 15/01, Accent no', 'pago_hoy': pago,
                  'pago_15_01': criticos['MST181']['costo_local'], 'sobrecosto': sobrecosto, 'recomendada': True},
            'C': {'descripcion': 'Comprar todo hoy', 'compra_local': round(sum(c['costo_local'] for c in criticos.values()), 2),
                  'pago_hoy': round(sum(c['costo_local'] for c in criticos.values()) + round(costo_imp * float(P['adelanto_importacion']), 2)
                                    + P['preventivo'] + P['transporte_externo'], 2),
                  'sobrecosto': round(sum(c['compra_local'] * (c['precio_local'] - c['costo_importado']) for c in criticos.values()), 2)}},
        'sobrecosto_b': sobrecosto, 'pago_16_12': pago,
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
    for k in ('agota', 'riesgo', 'compra_local', 'importacion'):
        campo = {'agota': 'agota', 'riesgo': 'venta_en_riesgo', 'compra_local': 'compra_local', 'importacion': 'importacion'}[k]
        for cod, v in e[k].items():
            igual('%s %s' % (k, cod), c[cod][campo], v)
    for k in ('costo_local', 'costo_importacion', 'sobrecosto_b', 'pago_16_12', 'riesgo_total'):
        igual(k, r[k], e[k])
    igual('caja sistema', sum(s['sistema'] for s in saldos), e['caja_sistema'])
    igual('caja conciliada', sum(s['conciliado'] for s in saldos), e['caja_conciliada'])
    igual('disponible', e['caja_conciliada'] - PARAMETROS['obligaciones'] - PARAMETROS['reserva_minima'], e['disponible'])
    igual('consolas al mes', r['consolas_mes'], 30)
    igual('modelos sin ventas Jun–Nov', r['modelos_sin_venta_6m'], 120)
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
    cobros, saldos = armar_caja(filas)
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
        'nombre': 'La consola que bloquea la venta', 'semilla': SEMILLA, 'origen': 'sintetico (calibrado con datos reales)',
        'fechas': {'inicio': INICIO.isoformat(), 'corte': CORTE.isoformat(), 'decision': DECISION.isoformat(),
                   'llegada_importacion': LLEGADA.isoformat(), 'recojo_compra_local': '2026-12-19',
                   'compra_diferida': '2027-01-15', 'saldo_importacion': '2027-03-10'},
        'periodos': PERIODOS, 'parametros': {k: (float(v) if isinstance(v, Fraction) else v) for k, v in PARAMETROS.items()},
        'valor_por_consola_faltante': VALOR_FALTANTE, 'criticos': list(CRITICOS),
        'proveedores': {'local': 'Distribuidora local de consolas · Lima (sintético)',
                        'importador': 'Importador de consolas · Guangzhou (sintético)'},
        'caja': {'saldos': saldos, 'obligaciones': PARAMETROS['obligaciones'], 'reserva_minima': PARAMETROS['reserva_minima'],
                 'disponible': ESPERADO['disponible'],
                 'diferencias': [{'causa': 'Yape YP-88412 registrado dos veces', 'importe': -150},
                                 {'causa': 'Comisión Culqi sin registrar', 'importe': -80}]},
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
    print('  Resultados esperados comprobados: stock 25 → conteo 22, compra local S/ %.2f, importación S/ %.2f, '
          'riesgo S/ %s' % (r['costo_local'], r['costo_importacion'], r['riesgo_total']))


if __name__ == '__main__':
    main()
