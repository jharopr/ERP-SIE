"""Plano del local de Importaciones MYS Hermanos: única fuente de medidas, ubicaciones y recorridos del gemelo.

    python gemelo/plano_local.py      escribe odoo/addons/mys_erp/static/gemelo/plano.json y las texturas

Lo leen tres piezas: el generador de Blender (construir_blender.py), el visor 3D de Odoo y los cálculos de Odoo
(capacidad de cada ubicación y camino más corto del recolector). Cambiar una medida aquí la cambia en las tres.

ORIGEN DE CADA DATO
  «etiqueta»  leído en la etiqueta de una caja (fotos del 08/12/2026)
  «foto»      se ve en las fotos o el video; la posición es interpretada
  «supuesto»  no se ve; se puso para que el local funcione (escalera, ancho y fondo). Hay que medirlo en el local.
"""
import json
import math
import random
from pathlib import Path

# ------------------------------------------------------------------ 1. CONFIGURACIÓN (metros)
CONFIG = {
    'ANCHO': 8.0, 'FONDO': 14.0,          # supuesto: no hay medidas reales del local
    'ALTO_PISO_1': 3.0, 'LOSA': 0.2, 'ALTO_PISO_2': 2.8,
    'MURO': 0.15,
    'Y_DIVISION': 10.3,                   # tabique que separa el ambiente del fondo en los dos pisos
    'ESCALERA': {'x': (6.9, 7.85), 'y_pie': 9.3, 'y_llegada': 5.0, 'pasos': 16},
    'CAJAS_DE_ALTO': 5,                   # foto: pilas de 4 a 5 cajas
    'CAPAS_POR_NIVEL': {1: (0, 1), 2: (2, 3), 3: (4,)},   # nivel 3 = la última caja de arriba
    'SEMILLA': 20261208,
}
# Medidas leídas en las etiquetas (largo, ancho, alto en m).
CAJAS = {
    'SOTMA_A': {'medida': (0.82, 0.50, 0.35), 'etiqueta': 'SOTMA 82×35×50 cm'},
    'SOTMA_B': {'medida': (0.625, 0.54, 0.395), 'etiqueta': 'SOTMA 62.5×54×39.5 cm'},
    'SOTMA_C': {'medida': (0.60, 0.55, 0.45), 'etiqueta': 'SOTMA 60×55×45 cm'},
    'PIONEER': {'medida': (0.585, 0.405, 0.50), 'etiqueta': 'PIONEER 585×405×500 mm'},
}
Z2 = CONFIG['ALTO_PISO_1'] + CONFIG['LOSA']

# ------------------------------------------------------------------ 2. BLOQUES DE APILAMIENTO
# En el local no hay estanterías: la mercadería se apila en el piso. Cada «rack» del código ZONA-RACK-NIVEL es un
# bloque de cajas y el nivel es la altura dentro del bloque (1 abajo, 3 arriba).
# rack: (piso, [(x0, y0, x1, y1, tipo de caja)], punto donde se para el recolector, sala, origen)
RACKS = {
    'A-01': (1, [(6.95, 1.30, 7.85, 4.10, 'SOTMA_B')], (6.45, 2.8), 'Recepción y despacho', 'foto 2: pila alta a la derecha'),
    'A-02': (1, [(0.15, 2.00, 1.10, 5.30, 'SOTMA_C')], (1.55, 3.6), 'Recepción y despacho', 'foto 2: cajas en la pared izquierda'),
    'A-03': (1, [(1.20, 13.00, 6.60, 13.85, 'SOTMA_A'), (7.00, 10.60, 7.85, 12.80, 'SOTMA_A')], (4.45, 12.4), 'Almacén blanco', 'foto 1: cajas al fondo y a la derecha'),
    'B-04': (2, [(4.75, 3.00, 6.45, 4.05, 'SOTMA_C')], (5.6, 4.7), 'Almacén principal', 'fotos 3 a 5'),
    'B-05': (2, [(5.60, 0.20, 7.85, 1.50, 'SOTMA_B')], (6.7, 2.2), 'Almacén principal', 'fotos 3 a 5'),
    'B-06': (2, [(4.50, 0.20, 5.50, 1.50, 'SOTMA_B')], (5.0, 2.2), 'Almacén principal', 'fotos 3 a 5'),
    'C-07': (2, [(4.75, 5.40, 6.70, 9.40, 'SOTMA_B')], (4.2, 7.4), 'Almacén principal', 'fotos 3 a 5: pasillo angosto'),
    'C-08': (2, [(0.20, 0.25, 3.65, 3.30, 'SOTMA_A')], (3.95, 2.2), 'Almacén principal', 'indicación del grupo: el frente está lleno y sin tablero'),
    'C-09': (2, [(0.20, 3.45, 3.70, 5.70, 'SOTMA_A'), (0.20, 6.50, 3.70, 8.80, 'SOTMA_C')], (2.0, 6.1), 'Almacén principal', 'fotos 3 a 5 y video: pilas a ambos lados del pasillo'),
    'C-10': (2, [(2.45, 10.60, 3.45, 13.80, 'SOTMA_B'), (3.45, 12.80, 5.50, 13.80, 'SOTMA_B'), (5.50, 10.60, 6.40, 13.80, 'PIONEER')],
             (4.5, 12.0), 'Cuarto Pioneer', 'foto 6: cajas numeradas a la izquierda y Pioneer a la derecha'),
}
# Mercadería que Odoo tiene en «Existencias» sin ubicación: se muestra abierta bajo las ventanas.
RECEPCION = (1, [(0.95, 0.30, 3.20, 1.15, 'SOTMA_C')], (2.1, 1.7), 'Recepción y despacho', 'foto 2: cajas abiertas bajo las ventanas')

# ------------------------------------------------------------------ 3. PASILLOS (grafo para Dijkstra)
NODOS = {
    'DESPACHO': (1, 4.6, 1.2), 'HALL': (1, 4.6, 3.6), 'FONDO1': (1, 4.6, 9.7), 'BLANCO': (1, 4.45, 10.4), 'PIE': (1, 7.37, 9.7),
    'LLEGADA': (2, 7.37, 4.7), 'FRENTE_D': (2, 7.2, 2.2), 'FRENTE': (2, 4.2, 2.2), 'CRUCE1': (2, 4.2, 4.7),
    'CRUCE2': (2, 4.2, 6.1), 'CRUCE3': (2, 4.2, 9.6), 'PIONEER': (2, 4.5, 10.4),
}
TRAMOS = [('DESPACHO', 'HALL'), ('HALL', 'FONDO1'), ('FONDO1', 'BLANCO'), ('FONDO1', 'PIE'), ('LLEGADA', 'FRENTE_D'),
          ('LLEGADA', 'CRUCE1'), ('FRENTE', 'CRUCE1'), ('CRUCE1', 'CRUCE2'), ('CRUCE3', 'PIONEER'),
          ('DESPACHO', 'A-01'), ('HALL', 'A-01'), ('HALL', 'A-02'), ('DESPACHO', 'RECEPCION'), ('RECEPCION', 'A-02'), ('BLANCO', 'A-03'),
          ('LLEGADA', 'B-04'), ('B-04', 'CRUCE1'), ('FRENTE_D', 'B-05'), ('B-05', 'B-06'), ('B-06', 'FRENTE'),
          ('CRUCE2', 'C-07'), ('C-07', 'CRUCE3'), ('FRENTE', 'C-08'), ('CRUCE2', 'C-09'), ('PIONEER', 'C-10')]

SALAS = [
    {'piso': 1, 'nombre': 'Recepción y despacho', 'centro': (4.0, 6.4), 'origen': 'foto 2'},
    {'piso': 1, 'nombre': 'Almacén blanco', 'centro': (3.0, 12.0), 'origen': 'foto 1'},
    {'piso': 2, 'nombre': 'Almacén principal', 'centro': (2.0, 2.9), 'origen': 'fotos 3 a 5 y video'},
    {'piso': 2, 'nombre': 'Cuarto angosto', 'centro': (1.1, 12.0), 'origen': 'video, segundo 25'},
    {'piso': 2, 'nombre': 'Cuarto Pioneer', 'centro': (4.5, 11.4), 'origen': 'foto 6 y video'},
]
SUPUESTOS = [
    'El ancho (8 m), el fondo (14 m) y las alturas son estimados: no hay medidas del local.',
    'La escalera no aparece en las fotos ni en el video; se ubicó donde deja libres los pasillos.',
    'Que la sala de la foto 2 esté en el primer piso se dedujo por su puerta y sus ventanas a la calle.',
    'Las cajas sí tienen medida real, leída en sus etiquetas. Se dibujan tantas como el volumen que registra Odoo.',
]


def llenar(rect, tipo, azar):
    """Posiciones (x, y, z, giro) de las cajas de un bloque, capa por capa, con un pequeño desorden real."""
    x0, y0, x1, y1 = rect
    largo, ancho, alto = CAJAS[tipo]['medida']
    ancho_b, fondo_b = x1 - x0, y1 - y0
    def cuantas(a, b):
        return int((ancho_b + 0.04) // a), int((fondo_b + 0.04) // b)
    directa, girada = cuantas(largo, ancho), cuantas(ancho, largo)
    giro = girada[0] * girada[1] > directa[0] * directa[1]
    a, b = (ancho, largo) if giro else (largo, ancho)
    nx, ny = girada if giro else directa
    px, py = ancho_b / nx, fondo_b / ny
    capas = []
    for capa in range(CONFIG['CAJAS_DE_ALTO']):
        fila = [(round(x0 + px * (i + .5) + azar.uniform(-.012, .012), 3), round(y0 + py * (j + .5) + azar.uniform(-.012, .012), 3),
                 round(alto * (capa + .5), 3), round((90 if giro else 0) + azar.uniform(-1.6, 1.6), 2))
                for j in range(ny) for i in range(nx)]
        capas.append(fila)
    return capas


def construir():
    azar = random.Random(CONFIG['SEMILLA'])
    ubicaciones, bloques = {}, {}
    for rack, (piso, rects, acceso, sala, origen) in list(RACKS.items()) + [('RECEPCION', RECEPCION)]:
        z = 0 if piso == 1 else Z2
        capas_rack = [(tipo, llenar(r[:4], tipo, azar)) for *r, tipo in rects]
        bloques[rack] = {'piso': piso, 'sala': sala, 'origen': origen, 'acceso': acceso, 'rects': [list(r[:4]) for r in rects]}
        niveles = CONFIG['CAPAS_POR_NIVEL'].items() if rack != 'RECEPCION' else [(0, (0, 1))]
        for nivel, capas in niveles:
            cajas, m3 = [], 0.0
            for capa in capas:
                for tipo, todas in capas_rack:
                    l, a, h = CAJAS[tipo]['medida']
                    for x, y, zc, giro in todas[capa]:
                        cajas.append([tipo, x, y, round(z + zc, 3), giro])
                        m3 += l * a * h
            codigo = '%s-%d' % (rack, nivel) if nivel else rack
            ubicaciones[codigo] = {'rack': rack, 'nivel': nivel, 'piso': piso, 'sala': sala, 'capacidad_m3': round(m3, 2), 'cajas': cajas}
    nodos = {n: [p, x, y, 0 if p == 1 else Z2] for n, (p, x, y) in NODOS.items()}
    nodos.update({r: [b['piso'], *b['acceso'], 0 if b['piso'] == 1 else Z2] for r, b in bloques.items()})
    tramos = [[a, b, round(math.dist(nodos[a][1:3], nodos[b][1:3]), 2)] for a, b in TRAMOS]
    e = CONFIG['ESCALERA']
    tramos.append(['PIE', 'LLEGADA', round(math.hypot(e['y_pie'] - e['y_llegada'], Z2) + .7, 2)])
    return {'version': '1.0', 'config': {**CONFIG, 'CAPAS_POR_NIVEL': None, 'Z2': Z2}, 'cajas': CAJAS, 'salas': SALAS, 'supuestos': SUPUESTOS,
            'bloques': bloques, 'ubicaciones': ubicaciones, 'nodos': nodos, 'tramos': tramos,
            'trimoto': {'codigo': 'ACT-TRI-01', 'posicion': [4.6, -2.3, 0.0]}}


def texturas(carpeta):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    rng = np.random.default_rng(7)

    def ruido(n, escalas):
        total = np.zeros((n, n))
        for tam, peso in escalas:
            base = rng.random((n // tam, n // tam))
            base = np.pad(base, ((0, 1), (0, 1)), mode='wrap')      # repite sin costura
            img = Image.fromarray((base * 255).astype('uint8')).resize((n + tam, n + tam), Image.BICUBIC).crop((0, 0, n, n))
            total += np.asarray(img) / 255. * peso
        return (total - total.min()) / (total.max() - total.min())

    def guardar(nombre, color, escalas, contraste, n=512):
        r = ruido(n, escalas)[..., None]
        img = np.clip(np.array(color)[None, None] * (1 - contraste / 2 + contraste * r), 0, 255)
        Image.fromarray(img.astype('uint8')).save(carpeta / nombre, quality=88)

    guardar('cemento.jpg', (150, 146, 138), [(128, 1), (32, .5), (4, .25), (2, .15)], .28)
    guardar('piso.jpg', (168, 163, 153), [(128, 1), (64, .5), (8, .2), (2, .2)], .28)
    guardar('blanco.jpg', (232, 229, 220), [(128, 1), (32, .25), (2, .08)], .10)
    n = 512
    v = ruido(n, [(64, 1), (2, .5)])
    vetas = np.sin(np.linspace(0, 12 * np.pi, n)[None, :] + v * 1.6) * .5 + .5
    Image.fromarray(np.clip(np.array((150, 104, 64))[None, None] * (.75 + .4 * vetas[..., None]), 0, 255).astype('uint8')).save(carpeta / 'madera.jpg', quality=88)

    fuente = lambda t: ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', t)
    def caja(nombre, marca, medidas, color):
        base = np.clip(np.array(color)[None, None] * (.92 + .13 * ruido(512, [(64, 1), (2, .6)])[..., None]), 0, 255).astype('uint8')
        img = Image.fromarray(base)
        d = ImageDraw.Draw(img, 'RGBA')
        d.rectangle((0, 236, 512, 276), fill=(205, 178, 128, 120))          # cinta
        d.rectangle((0, 0, 511, 511), outline=(95, 68, 40, 255), width=5)
        d.text((34, 40), marca, font=fuente(66), fill=(60, 42, 30, 235))
        d.text((36, 120), medidas, font=fuente(27), fill=(60, 42, 30, 225))
        d.rectangle((330, 330, 478, 462), fill=(238, 235, 226, 245))
        for i in range(17):
            d.rectangle((342 + i * 7, 345, 344 + i * 7 + (i * 5) % 3, 408), fill=(30, 30, 30, 255))
        d.text((342, 420), 'MYS', font=fuente(25), fill=(30, 30, 30, 255))
        img.filter(ImageFilter.GaussianBlur(.4)).save(carpeta / nombre, quality=88)
    caja('caja_sotma.jpg', 'SOTMA', 'C/No. 133   20 PCS', (190, 148, 98))
    caja('caja_pioneer.jpg', 'Pioneer', '585 x 405 x 500 mm', (203, 170, 122))


if __name__ == '__main__':
    raiz = Path(__file__).resolve().parents[1]
    plano = construir()
    salida = raiz / 'odoo' / 'addons' / 'mys_erp' / 'static' / 'gemelo'
    salida.mkdir(parents=True, exist_ok=True)
    (salida / 'plano.json').write_text(json.dumps(plano, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    texturas(raiz / 'gemelo' / 'texturas')
    for n in ('caja_sotma.jpg', 'caja_pioneer.jpg'):
        (salida / n).write_bytes((raiz / 'gemelo' / 'texturas' / n).read_bytes())
    for rack in plano['bloques']:
        u = [(c, v) for c, v in plano['ubicaciones'].items() if v['rack'] == rack]
        print(rack, [(c, len(v['cajas']), v['capacidad_m3']) for c, v in u])
    print('Total m3:', round(sum(v['capacidad_m3'] for v in plano['ubicaciones'].values()), 1), '· cajas:', sum(len(v['cajas']) for v in plano['ubicaciones'].values()))
