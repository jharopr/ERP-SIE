"""Construye el modelo 3D del local en Blender a partir de plano.json, saca vistas y exporta el GLB del visor de Odoo.

    blender -b -P gemelo/construir_blender.py -- [--sin-vistas] [--muestras 48]

Mismo método que el escenario de referencia: medidas en un plano aparte, piezas geométricas simples (Lote), una función
construir_* por parte del local y una paleta de materiales. Cada objeto se llama <grupo>__<material>; el visor usa el
grupo para mostrar u ocultar un piso. Las cajas con mercadería NO van en el GLB: el visor las dibuja según el stock de Odoo.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

RAIZ = Path(__file__).resolve().parents[1]
ESTATICO = RAIZ / 'odoo' / 'addons' / 'mys_erp' / 'static' / 'gemelo'
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PLANO = json.loads((ESTATICO / 'plano.json').read_text(encoding='utf-8'))
C = PLANO['config']
ANCHO, FONDO, MURO, H1, H2, Z2, YD = C['ANCHO'], C['FONDO'], C['MURO'], C['ALTO_PISO_1'], C['ALTO_PISO_2'], C['Z2'], C['Y_DIVISION']

# material: (color, rugosidad, metal, textura, metros por repetición, transparencia, emisión)
PALETA = {
    'cemento': ((.36, .34, .31), .95, 0, 'cemento.jpg', 2.4, 1, 0), 'piso': ((.5, .48, .44), .85, 0, 'piso.jpg', 3.0, 1, 0),
    'blanco': ((.8, .78, .73), .9, 0, 'blanco.jpg', 2.0, 1, 0), 'madera': ((.35, .2, .11), .6, 0, 'madera.jpg', 1.2, 1, 0),
    'madera_oscura': ((.09, .045, .03), .4, 0, None, 1, 1, 0), 'marco_rojizo': ((.28, .09, .05), .5, 0, None, 1, 1, 0),
    'reja_azul': ((.06, .2, .42), .4, .3, None, 1, 1, 0), 'reja_crema': ((.8, .72, .52), .45, .2, None, 1, 1, 0),
    'vidrio': ((.72, .85, .86), .35, 0, None, 1, .38, 0), 'linea': ((.82, .8, .66), .8, 0, None, 1, 1, 0),
    'plastico_blanco': ((.85, .85, .83), .4, 0, None, 1, 1, 0), 'plastico_azul': ((.03, .16, .5), .4, 0, None, 1, 1, 0),
    'metal': ((.45, .46, .48), .35, .8, None, 1, 1, 0), 'negro': ((.02, .02, .022), .6, 0, None, 1, 1, 0),
    'rojo_mys': ((.5, .03, .05), .35, .1, None, 1, 1, 0), 'bolsa': ((.75, .78, .8), .25, 0, None, 1, .7, 0),
    'foco': ((1, .9, .7), .3, 0, None, 1, 1, 6), 'asfalto': ((.1, .1, .11), .95, 0, None, 1, 1, 0), 'vereda': ((.42, .41, .39), .9, 0, 'piso.jpg', 2, 1, 0),
    'tapiz': ((.45, .36, .27), .9, 0, None, 1, 1, 0), 'sotma': ((.55, .36, .18), .85, 0, 'caja_sotma.jpg', 0, 1, 0),
    'pioneer': ((.62, .45, .26), .85, 0, 'caja_pioneer.jpg', 0, 1, 0), 'carton': ((.46, .3, .15), .9, 0, None, 1, 1, 0),
}


class Lote:
    """Acumula geometría por grupo y material; al final crea un objeto por pareja (pocas llamadas de dibujo en el visor)."""

    def __init__(self):
        self.datos = defaultdict(lambda: ([], [], []))

    def caras(self, grupo, mat, verts, caras, uv=None):
        vs, fs, us = self.datos[grupo, mat]
        base, escala = len(vs), PALETA[mat][4] or 1
        vs.extend(tuple(v) for v in verts)
        for n, f in enumerate(caras):
            fs.append([base + i for i in f])
            if uv:
                us.append(uv[n % len(uv)][:len(f)])
                continue
            a, b, c = (Vector(verts[i]) for i in f[:3])
            nrm = (b - a).cross(c - a)
            eje = max(range(3), key=lambda k: abs(nrm[k]))
            plano = [k for k in range(3) if k != eje]
            us.append([(verts[i][plano[0]] / escala, verts[i][plano[1]] / escala) for i in f])

    def caja(self, g, m, p0, p1, uv=False):
        x0, y0, z0 = (min(a, b) for a, b in zip(p0, p1)); x1, y1, z1 = (max(a, b) for a, b in zip(p0, p1))
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self.caras(g, m, v, f, [[(0, 0), (1, 0), (1, 1), (0, 1)]] if uv else None)

    def girada(self, g, m, centro, medida, grados):
        cx, cy, cz = centro; l, a, h = (d / 2 for d in medida); r = math.radians(grados); co, se = math.cos(r), math.sin(r)
        v = [(cx + x * co - y * se, cy + x * se + y * co, cz + z) for z in (-h, h) for x, y in ((-l, -a), (l, -a), (l, a), (-l, a))]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self.caras(g, m, v, f, [[(0, 0), (1, 0), (1, 1), (0, 1)]])

    def tubo(self, g, m, a, b, r, n=10, r2=None):
        a, b = Vector(a), Vector(b); eje = (b - a).normalized()
        u = eje.cross(Vector((0, 0, 1)) if abs(eje.z) < .9 else Vector((1, 0, 0))).normalized(); w = eje.cross(u)
        r2 = r if r2 is None else r2
        an = [2 * math.pi * i / n for i in range(n)]
        v = [a + (u * math.cos(t) + w * math.sin(t)) * r for t in an] + [b + (u * math.cos(t) + w * math.sin(t)) * r2 for t in an]
        f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        self.caras(g, m, v, f)

    def bola(self, g, m, c, r, achatar=1.0, n=10):
        v, f = [], []
        for i in range(n + 1):
            t = math.pi * i / n
            for j in range(n):
                p = 2 * math.pi * j / n
                v.append((c[0] + r * math.sin(t) * math.cos(p), c[1] + r * math.sin(t) * math.sin(p), c[2] + r * achatar * math.cos(t)))
        for i in range(n):
            for j in range(n):
                f.append((i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n))
        self.caras(g, m, v, f)

    def crear(self, materiales):
        for (grupo, mat), (vs, fs, us) in self.datos.items():
            malla = bpy.data.meshes.new(grupo + '__' + mat)
            malla.from_pydata(vs, [], fs)
            capa = malla.uv_layers.new(name='UVMap')
            plano = [c for cara in us for c in cara]
            for i, uv in enumerate(plano):
                capa.data[i].uv = uv
            malla.materials.append(materiales[mat])
            malla.validate()
            bpy.context.scene.collection.objects.link(bpy.data.objects.new(grupo + '__' + mat, malla))


def muro(l, g, mat, a, b, z, alto, vanos=(), t=MURO):
    """Muro recto paralelo a un eje, con vanos (desde, hasta, z inferior, z superior) medidos sobre el eje."""
    horizontal = a[1] == b[1]
    ini, fin = (a[0], b[0]) if horizontal else (a[1], b[1])
    fijo = a[1] if horizontal else a[0]

    if not horizontal:
        alto -= .002                                                       # evita caras superpuestas en los cruces de muros

    def bloque(s0, s1, z0, z1):
        if s1 - s0 < 1e-4 or z1 - z0 < 1e-4:
            return
        if horizontal:
            l.caja(g, mat, (s0, fijo - t / 2, z + z0), (s1, fijo + t / 2, z + z1))
        else:
            l.caja(g, mat, (fijo - t / 2, s0, z + z0), (fijo + t / 2, s1, z + z1))
    s = ini
    for d, h, zb, zt in sorted(vanos):
        bloque(s, d, 0, alto); bloque(d, h, 0, zb); bloque(d, h, zt, alto)
        s = h
    bloque(s, fin, 0, alto)


def ventana(l, g, eje, fijo, s0, s1, z0, z1, reja):
    """Marco, vidrio texturado y reja de fierro. eje 'x': ventana en un muro paralelo a X; 'y': paralelo a Y."""
    P = (lambda s, n, z: (s, fijo + n, z)) if eje == 'x' else (lambda s, n, z: (fijo + n, s, z))
    l.caja(g, 'vidrio', P(s0, -.01, z0), P(s1, .01, z1))
    for a, b, c, d in ((s0, s1, z0, z0 + .05), (s0, s1, z1 - .05, z1), (s0, s0 + .05, z0 + .05, z1 - .05), (s1 - .05, s1, z0 + .05, z1 - .05), ((s0 + s1) / 2 - .02, (s0 + s1) / 2 + .02, z0 + .05, z1 - .05)):
        l.caja(g, 'reja_crema', P(a, -.04, c), P(b, .04, d))
    n = max(3, round((s1 - s0) / .16))
    for i in range(1, n):
        s = s0 + (s1 - s0) * i / n
        l.caja(g, reja, P(s - .009, .07, z0), P(s + .009, .088, z1))
    for k in (.25, .75):
        z = z0 + (z1 - z0) * k
        l.caja(g, reja, P(s0, .065, z - .012), P(s1, .093, z + .012))
    for i in range(n):                                                    # rombos de la reja
        s = s0 + (s1 - s0) * (i + .5) / n; z = (z0 + z1) / 2; d = (s1 - s0) / n * .42
        for q in ((-d, 0, 0, d * 1.6), (0, d * 1.6, d, 0), (d, 0, 0, -d * 1.6), (0, -d * 1.6, -d, 0)):
            l.tubo(g, reja, P(s + q[0], .08, z + q[1]), P(s + q[2], .08, z + q[3]), .007, 5)


def puerta_madera(l, g, x0, x1, y, z, abierta):
    for a, b in ((x0 - .07, x0), (x1, x1 + .07)):
        l.caja(g, 'marco_rojizo', (a, y - .1, z), (b, y + .1, z + 2.12))
    l.caja(g, 'marco_rojizo', (x0 - .07, y - .1, z + 2.121), (x1 + .07, y + .1, z + 2.17))
    an = x1 - x0; r = math.radians(abierta); c = (x0 + math.cos(r) * an / 2, y + math.sin(r) * an / 2, z + 1.02)
    l.girada(g, 'madera', c, (an, .045, 2.03), abierta)
    m = (x0 + math.cos(r) * an * .9, y + math.sin(r) * an * .9, z + 1.0)
    l.tubo(g, 'metal', (m[0] - .07, m[1], m[2]), (m[0] + .07, m[1], m[2]), .012)


def construir_losas(l):
    e = C['ESCALERA']; x0, x1 = e['x'][0] - .1, ANCHO
    l.caja('P1', 'piso', (0, 0, -.12), (ANCHO, FONDO, 0))
    for p, q in (((0, 0), (x0, FONDO)), ((x0, 0), (x1, e['y_llegada'])), ((x0, e['y_pie']), (x1, FONDO))):   # hueco de la escalera
        l.caja('P2', 'cemento', (p[0], p[1], H1), (q[0], q[1], Z2))
    l.caja('TECHO', 'cemento', (0, 0, Z2 + H2), (ANCHO, FONDO, Z2 + H2 + .15))
    l.caja('P1', 'linea', (.6, 6.0, .001), (6.6, 6.07, .004)); l.caja('P1', 'linea', (3.55, .4, .001), (3.62, 6.0, .004))
    l.caja('EXTERIOR', 'vereda', (-1.2, -1.2, -.14), (ANCHO + 1.2, 0, -.02)); l.caja('EXTERIOR', 'asfalto', (-1.2, -4.6, -.26), (ANCHO + 1.2, -1.2, -.14))


def construir_piso_1(l):
    g = 'P1'
    muro(l, 'P1F', 'blanco', (0, 0), (ANCHO, 0), 0, H1, [(.8, 3.3, .95, 2.45), (4.0, 5.2, 0, 2.7), (5.9, 7.5, .95, 2.45)])
    muro(l, g, 'blanco', (0, 0), (0, FONDO), 0, H1, [(11.2, 12.7, 1.0, 2.2)])
    muro(l, g, 'blanco', (ANCHO, 0), (ANCHO, FONDO), 0, H1); muro(l, g, 'blanco', (0, FONDO), (ANCHO, FONDO), 0, H1)
    muro(l, g, 'blanco', (0, YD), (ANCHO, YD), 0, H1, [(4.0, 4.9, 0, 2.1)])
    ventana(l, 'P1F', 'x', 0, .8, 3.3, .95, 2.45, 'reja_azul'); ventana(l, 'P1F', 'x', 0, 5.9, 7.5, .95, 2.45, 'reja_azul')
    ventana(l, g, 'y', 0, 11.2, 12.7, 1.0, 2.2, 'reja_crema')
    # Puerta en arco: dovelas entre el semicírculo y el borde recto del vano.
    cx, r, z0, n = 4.6, .6, 2.1, 14
    for i in range(n):
        a, b = math.pi * i / n, math.pi * (i + 1) / n
        pts = [(cx + r * math.cos(a), z0 + r * math.sin(a)), (cx + r * math.cos(a), 2.701), (cx + r * math.cos(b), 2.701), (cx + r * math.cos(b), z0 + r * math.sin(b))]
        v = [(x, y, z) for y in (-MURO / 2, MURO / 2) for x, z in pts]
        l.caras('P1F', 'blanco', v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        l.tubo('P1F', 'reja_crema', (cx + r * math.cos(a), .08, z0 + r * math.sin(a)), (cx + r * math.cos(b), .08, z0 + r * math.sin(b)), .022, 6)
    for lado in (-1, 1):                                                   # dos hojas abiertas hacia adentro
        x = cx + lado * .6
        for i in range(7):
            l.caja('P1F', 'reja_azul', (x - .012, .1 + i * .085, .05), (x + .012, .118 + i * .085, 2.08))
        for z in (.05, .9, 2.05):
            l.caja('P1F', 'reja_crema', (x - .018, .08, z), (x + .018, .66, z + .06))
    l.caja(g, 'blanco', (3.75, 3.0, 0), (4.05, 3.3, H1 - .28)); l.caja('VIGA1', 'blanco', (0, 3.0, H1 - .28), (ANCHO, 3.3, H1))
    puerta_madera(l, g, 4.0, 4.9, YD, 0, 88)
    for x, y, z in ((2.2, 5.6, H1), (5.6, 7.4, H1), (3.6, 12.0, H1)):
        foco(l, 'LUZ1', x, y, z)


def construir_muebles_piso_1(l):
    g = 'P1'
    # Escritorio de despacho junto a la ventana derecha y tres sillas plásticas (foto 2).
    l.caja(g, 'madera', (5.95, .35, .72), (6.85, .95, .76))
    for x in (5.99, 6.79):
        for y in (.39, .89):
            l.caja(g, 'negro', (x, y, 0), (x + .035, y + .035, .72))
    l.caja(g, 'negro', (6.2, .45, .76), (6.62, .47, 1.04)); l.caja(g, 'negro', (6.36, .42, .76), (6.46, .52, .79))
    for x, y, rot, m in ((6.35, 1.18, 180, 'plastico_azul'), (2.6, 4.3, 25, 'plastico_blanco'), (3.1, 5.2, -50, 'plastico_blanco')):
        silla(l, g, x, y, rot, m)
    # Mesa de comedor oscura y silla tapizada (foto 1).
    l.caja(g, 'madera_oscura', (2.1, 11.2, .72), (3.8, 12.1, .78))
    for x in (2.18, 3.64):
        for y in (11.28, 11.94):
            l.caja(g, 'madera_oscura', (x, y, 0), (x + .08, y + .08, .72))
    l.caja(g, 'tapiz', (2.6, 10.62, .4), (3.1, 11.08, .52)); l.caja(g, 'tapiz', (2.6, 10.6, .5), (3.1, 10.68, 1.02))
    for x in (2.62, 3.04):
        for y in (10.63, 11.02):
            l.caja(g, 'madera_oscura', (x, y, 0), (x + .045, y + .045, .42))
    abierta(l, g, 5.6, 11.5, 0, 20)                                        # caja abierta en el piso (foto 1)
    for i, (x, y) in enumerate(((.55, 10.95), (.75, 11.35), (.45, 11.75))):
        l.bola(g, 'bolsa', (x, y, .2), .24, .8)


def silla(l, g, x, y, rot, m):
    r = math.radians(rot); co, se = math.cos(r), math.sin(r)
    P = lambda a, b, z: (x + a * co - b * se, y + a * se + b * co, z)
    l.girada(g, m, P(0, 0, .43), (.44, .42, .035), rot); l.girada(g, m, P(0, .21, .66), (.42, .03, .42), rot)
    for a in (-.19, .19):
        for b in (-.18, .18):
            l.tubo(g, m, P(a * 1.12, b * 1.12, 0), P(a, b, .42), .017, 6)
        l.tubo(g, m, P(a * 1.08, -.16, .64), P(a * 1.08, .2, .64), .018, 6); l.tubo(g, m, P(a * 1.08, -.16, .43), P(a * 1.08, -.16, .64), .016, 6)


def abierta(l, g, x, y, z, rot):
    for (dx, dy, a, b) in ((-.3, 0, .012, .5), (.3, 0, .012, .5), (0, -.25, .6, .012), (0, .25, .6, .012)):
        r = math.radians(rot)
        l.girada(g, 'carton', (x + dx * math.cos(r) - dy * math.sin(r), y + dx * math.sin(r) + dy * math.cos(r), z + .2), (a, b, .4), rot)
    l.girada(g, 'carton', (x, y, z + .01), (.6, .5, .015), rot)


def foco(l, g, x, y, z):
    l.tubo(g, 'negro', (x, y, z), (x, y, z - .28), .006, 5); l.tubo(g, 'plastico_blanco', (x, y, z - .28), (x, y, z - .36), .028, 8)
    l.bola(g, 'foco', (x, y, z - .42), .055, 1.15)


def construir_escalera(l):
    e = C['ESCALERA']; n = e['pasos']; x0, x1 = e['x']; dy = (e['y_pie'] - e['y_llegada']) / n
    for i in range(n):
        y = e['y_pie'] - dy * i; z = Z2 / n * (i + 1)
        l.caja('ESCALERA', 'cemento', (x0, y - dy, max(0, z - .42)), (x1, y, z))
    for z in (.45, .9):
        l.tubo('ESCALERA', 'reja_azul', (x0 - .04, e['y_pie'], z + .1), (x0 - .04, e['y_llegada'], z + Z2), .02, 8)
        l.tubo('P2', 'reja_azul', (x0 - .06, e['y_llegada'] + .05, Z2 + z), (x0 - .06, e['y_pie'], Z2 + z), .02, 8)
        l.tubo('P2', 'reja_azul', (x0 - .06, e['y_pie'], Z2 + z), (x1 + .05, e['y_pie'], Z2 + z), .02, 8)
    for i in (0, 5, 10, 15):
        y = e['y_pie'] - dy * (i + .5); z = Z2 / n * (i + 1)
        l.tubo('ESCALERA', 'reja_azul', (x0 - .04, y, max(0, z - .3)), (x0 - .04, y, z + .86), .018, 8)
    for y in (5.05, 6.4, 7.8, 9.3):
        l.tubo('P2', 'reja_azul', (x0 - .06, y, Z2), (x0 - .06, y, Z2 + .92), .02, 8)


def construir_piso_2(l):
    g, z = 'P2', Z2
    muro(l, 'P2F', 'cemento', (0, 0), (ANCHO, 0), z, H2, [(6.4, 7.6, 1.6, 2.4)])
    muro(l, g, 'cemento', (0, 0), (0, FONDO), z, H2); muro(l, g, 'cemento', (ANCHO, 0), (ANCHO, FONDO), z, H2)
    muro(l, g, 'cemento', (0, FONDO), (ANCHO, FONDO), z, H2, [(.7, 1.6, 1.9, 2.45), (4.0, 5.0, 1.9, 2.45)])
    ventana(l, 'P2F', 'x', 0, 6.4, 7.6, z + 1.6, z + 2.4, 'reja_crema')
    ventana(l, g, 'x', FONDO, .7, 1.6, z + 1.9, z + 2.45, 'reja_crema'); ventana(l, g, 'x', FONDO, 4.0, 5.0, z + 1.9, z + 2.45, 'reja_crema')
    muro(l, g, 'cemento', (0, YD), (6.5, YD), z, H2, [(.7, 1.5, 0, 2.05), (4.05, 4.95, 0, 2.05)])
    muro(l, g, 'cemento', (2.3, YD), (2.3, FONDO), z, H2); muro(l, g, 'cemento', (6.5, YD), (6.5, FONDO), z, H2)
    puerta_madera(l, g, 4.05, 4.95, YD, z, 82)
    l.caja(g, 'cemento', (3.75, 3.0, z), (4.05, 3.3, z + H2 - .25)); l.caja('VIGA2', 'cemento', (0, 3.0, z + H2 - .25), (ANCHO, 3.3, z + H2))
    for x, y in ((2.2, 2.2), (4.2, 5.2), (4.2, 9.2), (1.1, 12.0), (4.5, 11.8)):
        foco(l, 'LUZ2', x, y, z + H2)
    # Rincón de repuestos: jabas azules, banco y bolsas con piezas envueltas (fotos 3 a 5).
    for i, (x, y, k) in enumerate(((7.4, 13.4, 0), (7.4, 13.4, 1), (6.95, 12.8, 0), (7.45, 12.7, 0), (7.45, 12.7, 1))):
        jaba(l, g, x, y, z + k * .3)
    for x, y, r in ((7.5, 11.9, .27), (7.1, 11.5, .24), (7.55, 11.2, .25), (1.8, 13.4, .26), (1.35, 13.5, .22), (1.85, 12.8, .24)):
        l.bola(g, 'bolsa', (x, y, z + r * .75), r, .78)
    abierta(l, g, 1.7, 11.6, z, -12)
    silla(l, g, 7.15, 10.4, 200, 'plastico_azul')
    l.tubo(g, 'negro', (5.3, 13.85, z + 2.45), (5.1, 13.85, z + 1.3), .008, 5)     # cable que cuelga (foto 6)


def jaba(l, g, x, y, z):
    a, b, h = .25, .18, .27
    l.caja(g, 'plastico_azul', (x - a, y - b, z), (x + a, y + b, z + .02))
    for k in range(3):
        zz = z + .03 + k * .085
        for p, q in (((x - a, y - b), (x + a, y - b + .015)), ((x - a, y + b - .015), (x + a, y + b)), ((x - a, y - b), (x - a + .015, y + b)), ((x + a - .015, y - b), (x + a, y + b))):
            l.caja(g, 'plastico_azul', (*p, zz), (*q, zz + .055))
    for sx in (-1, 1):
        for sy in (-1, 1):
            l.caja(g, 'plastico_azul', (x + sx * a - .015 * (sx > 0), y + sy * b - .015 * (sy > 0), z), (x + sx * a + .015 * (sx < 0), y + sy * b + .015 * (sy < 0), z + h))


def construir_trimoto(l):
    g = 'TRIMOTO'; x, y, s = *PLANO['trimoto']['posicion'][:2], -.14
    for cx, cy in ((x - 1.35, y), (x + .75, y - .58), (x + .75, y + .58)):
        l.tubo(g, 'negro', (cx, cy - .06, s + .27), (cx, cy + .06, s + .27), .27, 20); l.tubo(g, 'metal', (cx, cy - .07, s + .27), (cx, cy + .07, s + .27), .13, 12)
    l.caja(g, 'negro', (x - 1.0, y - .12, s + .32), (x + 1.3, y + .12, s + .42))
    l.caja(g, 'rojo_mys', (x - .15, y - .55, s + .55), (x + 1.45, y + .55, s + .62))
    for p, q in (((x - .15, y - .55), (x + 1.45, y - .51)), ((x - .15, y + .51), (x + 1.45, y + .55)), ((x - .15, y - .51), (x - .11, y + .51)), ((x + 1.41, y - .51), (x + 1.45, y + .51))):
        l.caja(g, 'rojo_mys', (*p, s + .62), (*q, s + 1.0))
    l.caja(g, 'rojo_mys', (x - 1.0, y - .13, s + .45), (x - .5, y + .13, s + .78)); l.caja(g, 'negro', (x - .78, y - .16, s + .781), (x - .22, y + .16, s + .87))
    l.tubo(g, 'metal', (x - 1.35, y, s + .27), (x - 1.08, y, s + 1.08), .035); l.tubo(g, 'negro', (x - 1.05, y - .36, s + 1.1), (x - 1.05, y + .36, s + 1.1), .018)
    l.bola(g, 'metal', (x - 1.24, y, s + .86), .085); l.caja(g, 'rojo_mys', (x - .5, y - .5, s + .38), (x - .12, y + .5, s + .42)); l.girada(g, 'rojo_mys', (x - 1.36, y, s + .57), (.5, .17, .03), 0)


def construir_cajas(l):
    """Solo para las vistas de Blender: todos los bloques llenos. En Odoo las dibuja el visor según el stock."""
    for cod, u in PLANO['ubicaciones'].items():
        for tipo, x, y, z, giro in u['cajas']:
            m = PLANO['cajas'][tipo]['medida']
            l.girada('CAJAS%d' % u['piso'], 'pioneer' if tipo == 'PIONEER' else 'sotma', (x, y, z), [d - .012 for d in m], giro)


def materiales():
    salida = {}
    for nombre, (color, rug, metal, tex, _m, alfa, emision) in PALETA.items():
        mat = bpy.data.materials.new(nombre); mat.use_nodes = True
        p = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Roughness'].default_value = rug; p.inputs['Metallic'].default_value = metal
        if tex:
            t = mat.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(RAIZ / 'gemelo' / 'texturas' / tex), check_existing=True)
            mat.node_tree.links.new(t.outputs['Color'], p.inputs['Base Color'])
        if alfa < 1:
            p.inputs['Alpha'].default_value = alfa
            try: mat.surface_render_method = 'BLENDED'
            except (AttributeError, TypeError): pass
        if emision:
            p.inputs['Emission Color'].default_value = (*color, 1); p.inputs['Emission Strength'].default_value = emision
        salida[nombre] = mat
    return salida


def visibles(ocultos):
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.hide_render = o.name.split('__')[0] in ocultos


def vistas(muestras):
    esc = bpy.context.scene
    esc.render.engine = 'CYCLES'; esc.cycles.samples = muestras; esc.cycles.use_denoising = True
    # CPU: la GPU integrada se queda sin memoria con el reductor de ruido.
    esc.cycles.device = 'CPU'; esc.cycles.tile_size = 512; esc.render.use_persistent_data = False
    for opcion, valor in (('denoising_use_gpu', False), ('denoising_prefilter', 'FAST')):
        if hasattr(esc.cycles, opcion): setattr(esc.cycles, opcion, valor)
    esc.render.resolution_x, esc.render.resolution_y = 1200, 760
    try: esc.view_settings.view_transform = 'AgX'
    except TypeError: pass
    mundo = bpy.data.worlds.new('Cielo'); esc.world = mundo; mundo.use_nodes = True
    fondo = next(n for n in mundo.node_tree.nodes if n.type == 'BACKGROUND'); fondo.inputs[0].default_value = (.86, .9, .95, 1)
    sol = bpy.data.lights.new('Sol', 'SUN'); sol.energy = 2.6; sol.angle = .05; so = bpy.data.objects.new('Sol', sol); so.rotation_euler = (math.radians(42), math.radians(18), math.radians(-28)); esc.collection.objects.link(so)
    focos = []
    for x, y, z in ((2.2, 5.6, H1 - .55), (5.6, 7.4, H1 - .55), (3.6, 12.0, H1 - .55), (2.2, 2.2, Z2 + H2 - .55), (4.2, 5.2, Z2 + H2 - .55), (4.2, 9.2, Z2 + H2 - .55), (4.5, 11.8, Z2 + H2 - .55)):
        luz = bpy.data.lights.new('Foco', 'POINT'); luz.energy = 75; luz.color = (1, .87, .68); luz.shadow_soft_size = .06
        o = bpy.data.objects.new('Foco', luz); o.location = (x, y, z); esc.collection.objects.link(o); focos.append(o)
    cam = bpy.data.cameras.new('Camara'); co = bpy.data.objects.new('Camara', cam); esc.collection.objects.link(co); esc.camera = co

    solo = ARGS[ARGS.index('--solo') + 1].split(',') if '--solo' in ARGS else None

    def tomar(nombre, desde, hacia, lente, ocultos, cielo, sol_e):
        if solo and nombre[0] not in solo:
            return
        visibles(ocultos); co.location = desde; cam.lens = lente
        co.rotation_euler = (Vector(hacia) - Vector(desde)).to_track_quat('-Z', 'Y').to_euler()
        fondo.inputs[1].default_value = cielo; sol.energy = sol_e
        esc.render.filepath = str(RAIZ / 'gemelo' / 'renders' / (nombre + '.png')); bpy.ops.render.render(write_still=True); print('[GEMELO] vista', nombre)
    ESC = {'TECHO', 'VIGA2', 'LUZ2'}
    tomar('1_local_completo', (-7.5, -11.5, 13.5), (4, 6.2, 2.4), 38, ESC | {'P2F'}, .8, 2.6)
    tomar('2_primer_piso', (-5.5, -8.5, 12.5), (4, 6.4, .6), 38, ESC | {'P2', 'P2F', 'CAJAS2', 'VIGA1', 'LUZ1', 'P1F'}, .8, 2.6)
    tomar('3_segundo_piso', (-6.5, -7.5, 15.5), (4, 6.6, 3.4), 40, ESC | {'P2F'}, .8, 2.6)
    tomar('4_interior_recepcion', (5.7, 9.2, 1.65), (3.2, .4, 1.1), 22, set(), .7, 2)
    tomar('5_interior_pasillo', (4.3, 2.4, Z2 + 1.6), (4.0, 10.5, Z2 + 1.15), 20, set(), .25, 0)
    tomar('6_interior_pioneer', (4.35, 10.45, Z2 + 1.65), (4.75, 14, Z2 + 1.05), 19, set(), .25, 0)
    tomar('7_almacen_blanco', (5.9, 10.7, 1.65), (1.9, 13.6, .95), 20, set(), .7, 2)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    l = Lote()
    for parte in (construir_losas, construir_piso_1, construir_muebles_piso_1, construir_escalera, construir_piso_2, construir_trimoto):
        parte(l)
    mats = materiales(); l.crear(mats)
    bpy.ops.export_scene.gltf(filepath=str(ESTATICO / 'local_mys.glb'), export_format='GLB', export_image_format='JPEG', export_apply=True)
    print('[GEMELO] GLB %.0f KB' % ((ESTATICO / 'local_mys.glb').stat().st_size / 1024))
    cajas = Lote(); construir_cajas(cajas); cajas.crear(mats)
    bpy.ops.wm.save_as_mainfile(filepath=str(RAIZ / 'gemelo' / 'local_mys.blend'))
    if '--sin-vistas' not in ARGS:
        vistas(int(ARGS[ARGS.index('--muestras') + 1]) if '--muestras' in ARGS else 48)


main()
