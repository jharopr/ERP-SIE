"""Pruebas de los algoritmos puros (no requieren Odoo): py -3.11 -m pytest app/odoo/pruebas/test_algoritmos.py"""
import importlib.util
import itertools
import math
import pathlib
import random

_ruta = pathlib.Path(__file__).resolve().parents[1] / "addons" / "mys_erp" / "models" / "algoritmos.py"
_spec = importlib.util.spec_from_file_location("algoritmos", _ruta)
alg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(alg)

GRAFO = {"T": [("A", 2), ("B", 5)], "A": [("T", 2), ("B", 1), ("C", 7)],
         "B": [("T", 5), ("A", 1), ("C", 2)], "C": [("A", 7), ("B", 2)]}


def test_dijkstra_elige_el_camino_mas_corto_y_no_el_directo():
    dist, previo = alg.dijkstra(GRAFO, "T")
    assert dist["B"] == 3 and dist["C"] == 5
    assert alg.camino(previo, "T", "C") == ["T", "A", "B", "C"]


def test_ordenar_paradas_iguala_al_optimo_por_fuerza_bruta():
    random.seed(7)
    puntos = {n: (random.random() * 10, random.random() * 10) for n in "TABCDEFG"}
    dist = {(a, b): math.dist(puntos[a], puntos[b]) for a in puntos for b in puntos}
    orden = alg.ordenar_paradas("T", list("ABCDEFG"), dist)
    assert orden[0] == orden[-1] == "T" and sorted(orden[1:-1]) == list("ABCDEFG")
    optimo = min(alg.largo_recorrido(["T", *p, "T"], dist) for p in itertools.permutations("ABCDEFG"))
    assert alg.largo_recorrido(orden, dist) <= optimo * 1.10


def test_mochila_respeta_peso_y_volumen_y_prioriza():
    items = [("urgente", 60, 0.10, 10), ("grande", 90, 0.30, 6), ("chico", 20, 0.05, 3), ("medio", 50, 0.10, 5)]
    elegidos = alg.mochila(items, capacidad_kg=130, capacidad_m3=0.30)
    peso = sum(i[1] for i in items if i[0] in elegidos)
    volumen = sum(i[2] for i in items if i[0] in elegidos)
    assert peso <= 130 and volumen <= 0.30 + 1e-9
    assert "urgente" in elegidos and set(elegidos) == {"urgente", "chico", "medio"}


def test_regresion_logistica_aprende_la_direccion_de_los_efectos():
    random.seed(1)
    X, y = [], []
    for _ in range(400):
        descuento, frecuente = random.uniform(0, 15), random.random() < 0.4
        p = 1 / (1 + math.exp(-(-1 + 0.15 * descuento + 1.5 * frecuente)))
        X.append([descuento, float(frecuente)])
        y.append(1 if random.random() < p else 0)
    modelo = alg.RegresionLogistica(["descuento", "frecuente"]).entrenar(X, y)
    pesos = dict(modelo.importancia())
    assert pesos["descuento"] > 0 and pesos["frecuente"] > 0
    assert modelo.probabilidad([12, 1]) > modelo.probabilidad([0, 0])
    assert modelo.metricas(X, y)["exactitud"] > 0.6
    copia = alg.RegresionLogistica.desde_dict(modelo.a_dict())
    assert abs(copia.probabilidad([5, 0]) - modelo.probabilidad([5, 0])) < 1e-12


def test_reposicion_suma_las_ventas_probables_de_cotizaciones_abiertas():
    base = dict(demanda_diaria=1.0, desvio_diario=0.5, lead_time=14, revision=7, clase="A", costo_unitario=100,
                costo_pedido=60, tasa_mantener_anual=0.25, posicion=10, cobertura_max_dias=60)
    sin = alg.politica_reposicion(pipeline=[], **base)
    con = alg.politica_reposicion(pipeline=[(10, 0.8), (20, 0.1)], **base)
    assert con["pipeline_esperado"] == 10 and con["punto_pedido"] > sin["punto_pedido"]
    assert sin["pedir"] > 0 and con["pedir"] > sin["pedir"]


def test_reposicion_no_satura_productos_c_ni_pide_sin_demanda():
    c = alg.politica_reposicion(demanda_diaria=0.1, desvio_diario=0.3, pipeline=[], lead_time=20, revision=7, clase="C",
                                costo_unitario=50, costo_pedido=60, tasa_mantener_anual=0.25, posicion=0, cobertura_max_dias=60)
    assert c["maximo"] <= max(c["punto_pedido"], 0.1 * 60) + 1e-9
    nada = alg.politica_reposicion(demanda_diaria=0, desvio_diario=0, pipeline=[], lead_time=20, revision=7, clase="C",
                                   costo_unitario=50, costo_pedido=60, tasa_mantener_anual=0.25, posicion=40, cobertura_max_dias=60)
    assert nada["pedir"] == 0 and nada["sin_demanda"]


def test_abc_y_monto_en_letras():
    clases = alg.clasificar_abc({"x": 800, "y": 150, "z": 50, "w": 0})
    assert clases == {"x": "A", "y": "B", "z": "C", "w": "C"}
    assert alg.numero_a_letras(1026.5) == "MIL VEINTISÉIS CON 50/100 SOLES"
    assert alg.numero_a_letras(21096) == "VEINTIÚN MIL NOVENTA Y SEIS CON 00/100 SOLES"
    assert alg.numero_a_letras(100) == "CIEN CON 00/100 SOLES"
