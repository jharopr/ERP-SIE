"""Algoritmos de logística y reposición en Python puro (sin Odoo ni numpy).

Se prueban por separado con pytest (tests/test_algoritmos.py) y los usan los modelos de Odoo:
- dijkstra / matriz_distancias: camino más corto entre zonas de reparto sobre un grafo de tramos.
- ordenar_paradas: orden de visita (vecino más cercano + mejora 2-opt) que sale y vuelve a la tienda.
- mochila: qué entregas caben en la cuatrimoto (programación dinámica 0/1 por peso, con control de volumen).
- RegresionLogistica: probabilidad de que una cotización termine en venta.
- politica_reposicion: punto de pedido, stock de seguridad, lote económico (EOQ) y cantidad sugerida.
"""
from __future__ import annotations

import heapq
import math


# ---------------------------------------------------------------- rutas
def dijkstra(grafo: dict, origen):
    """grafo = {nodo: [(vecino, km), ...]} no dirigido. Devuelve (distancia, previo) desde origen."""
    distancia = {origen: 0.0}
    previo = {}
    cola = [(0.0, origen)]
    visitados = set()
    while cola:
        d, nodo = heapq.heappop(cola)
        if nodo in visitados:
            continue
        visitados.add(nodo)
        for vecino, km in grafo.get(nodo, ()):
            nueva = d + km
            if nueva < distancia.get(vecino, math.inf):
                distancia[vecino] = nueva
                previo[vecino] = nodo
                heapq.heappush(cola, (nueva, vecino))
    return distancia, previo


def camino(previo: dict, origen, destino) -> list:
    if origen == destino:
        return [origen]
    if destino not in previo:
        return []
    ruta = [destino]
    while ruta[-1] != origen:
        ruta.append(previo[ruta[-1]])
    return ruta[::-1]


def matriz_distancias(grafo: dict, nodos):
    """Distancia y camino más corto entre cada par de nodos (un Dijkstra por nodo)."""
    dist, caminos = {}, {}
    for a in nodos:
        d, previo = dijkstra(grafo, a)
        for b in nodos:
            dist[a, b] = d.get(b, math.inf)
            caminos[a, b] = camino(previo, a, b)
    return dist, caminos


def largo_recorrido(orden, dist) -> float:
    return sum(dist[orden[i], orden[i + 1]] for i in range(len(orden) - 1))


def ordenar_paradas(base, paradas, dist):
    """Recorrido base → paradas → base. Vecino más cercano y luego 2-opt hasta no mejorar."""
    pendientes = list(dict.fromkeys(paradas))
    orden = [base]
    while pendientes:
        siguiente = min(pendientes, key=lambda p: (dist[orden[-1], p], str(p)))
        orden.append(siguiente)
        pendientes.remove(siguiente)
    orden.append(base)
    mejora = True
    while mejora and len(orden) > 4:
        mejora = False
        for i in range(1, len(orden) - 2):
            for j in range(i + 1, len(orden) - 1):
                antes = dist[orden[i - 1], orden[i]] + dist[orden[j], orden[j + 1]]
                despues = dist[orden[i - 1], orden[j]] + dist[orden[i], orden[j + 1]]
                if despues + 1e-9 < antes:
                    orden[i:j + 1] = reversed(orden[i:j + 1])
                    mejora = True
    return orden


def mochila(items, capacidad_kg: float, capacidad_m3: float, resolucion: float = 0.5):
    """Elige entregas que caben en el vehículo maximizando la prioridad total.

    items = [(clave, peso_kg, volumen_m3, prioridad)]. Programación dinámica 0/1 sobre el peso
    (redondeado a `resolucion` kg hacia arriba, para no sobrecargar nunca); si el volumen se excede,
    se retira la entrega con menor prioridad por m3 hasta cumplir.
    """
    unidades = int(capacidad_kg / resolucion)
    pesos = [max(0, math.ceil(p / resolucion)) for _, p, _, _ in items]
    mejor = [0.0] * (unidades + 1)
    toma = [[False] * (unidades + 1) for _ in items]
    for i, (_, _, _, valor) in enumerate(items):
        for w in range(unidades, pesos[i] - 1, -1):
            candidato = mejor[w - pesos[i]] + valor
            if candidato > mejor[w] + 1e-12:
                mejor[w] = candidato
                toma[i][w] = True
    elegidos, w = [], unidades
    for i in range(len(items) - 1, -1, -1):
        if toma[i][w]:
            elegidos.append(items[i])
            w -= pesos[i]
    elegidos.reverse()
    while elegidos and sum(v for _, _, v, _ in elegidos) > capacidad_m3 + 1e-9:
        elegidos.remove(min(elegidos, key=lambda it: it[3] / max(it[2], 1e-6)))
    return [it[0] for it in elegidos]


# ---------------------------------------------------------------- probabilidad de venta
def _sigmoide(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


class RegresionLogistica:
    """Regresión logística con regularización L2 y variables estandarizadas (descenso de gradiente)."""

    def __init__(self, nombres, l2: float = 0.5, iteraciones: int = 3000, paso: float = 0.1):
        self.nombres, self.l2, self.iteraciones, self.paso = list(nombres), l2, iteraciones, paso
        self.media = self.desvio = self.pesos = None
        self.sesgo = 0.0

    def _escalar(self, x):
        return [(v - m) / d for v, m, d in zip(x, self.media, self.desvio)]

    def entrenar(self, X, y):
        n, k = len(X), len(self.nombres)
        self.media = [sum(f[j] for f in X) / n for j in range(k)]
        self.desvio = [max(math.sqrt(sum((f[j] - self.media[j]) ** 2 for f in X) / n), 1e-6) for j in range(k)]
        Z = [self._escalar(f) for f in X]
        positivos = min(max(sum(y) / n, 1e-3), 1 - 1e-3)
        self.pesos, self.sesgo = [0.0] * k, math.log(positivos / (1 - positivos))
        for _ in range(self.iteraciones):
            grad_w, grad_b = [self.l2 * w / n for w in self.pesos], 0.0
            for z, objetivo in zip(Z, y):
                error = _sigmoide(self.sesgo + sum(w * v for w, v in zip(self.pesos, z))) - objetivo
                grad_b += error / n
                for j in range(k):
                    grad_w[j] += error * z[j] / n
            self.pesos = [w - self.paso * g for w, g in zip(self.pesos, grad_w)]
            self.sesgo -= self.paso * grad_b
        return self

    def probabilidad(self, x) -> float:
        return _sigmoide(self.sesgo + sum(w * v for w, v in zip(self.pesos, self._escalar(x))))

    def metricas(self, X, y) -> dict:
        p = [self.probabilidad(f) for f in X]
        aciertos = sum((pi >= 0.5) == bool(yi) for pi, yi in zip(p, y))
        return {"muestras": len(y), "exactitud": round(aciertos / len(y), 3),
                "brier": round(sum((pi - yi) ** 2 for pi, yi in zip(p, y)) / len(y), 4),
                "tasa_real": round(sum(y) / len(y), 3)}

    def a_dict(self) -> dict:
        return {"nombres": self.nombres, "media": self.media, "desvio": self.desvio, "pesos": self.pesos,
                "sesgo": self.sesgo, "l2": self.l2}

    @classmethod
    def desde_dict(cls, datos: dict):
        modelo = cls(datos["nombres"], datos.get("l2", 0.5))
        modelo.media, modelo.desvio, modelo.pesos, modelo.sesgo = datos["media"], datos["desvio"], datos["pesos"], datos["sesgo"]
        return modelo

    def importancia(self) -> list:
        """Efecto de cada variable (peso estandarizado): positivo sube la probabilidad de compra."""
        return sorted(((n, round(w, 3)) for n, w in zip(self.nombres, self.pesos)), key=lambda t: -abs(t[1]))


# ---------------------------------------------------------------- reposición
Z_SERVICIO = {"A": 1.96, "B": 1.65, "C": 1.28}      # 97,5 % · 95 % · 90 % de nivel de servicio
NIVEL_SERVICIO = {"A": 0.975, "B": 0.95, "C": 0.90}


def clasificar_abc(valores: dict) -> dict:
    """Pareto sobre el valor vendido: A hasta 80 % acumulado, B hasta 95 %, el resto C (sin ventas = C)."""
    total = sum(v for v in valores.values() if v > 0)
    clases, acumulado = {}, 0.0
    for clave, valor in sorted(valores.items(), key=lambda kv: -kv[1]):
        if valor <= 0 or not total:
            clases[clave] = "C"
            continue
        acumulado += valor
        clases[clave] = "A" if acumulado - valor < 0.80 * total else "B" if acumulado - valor < 0.95 * total else "C"
    return clases


def politica_reposicion(*, demanda_diaria: float, desvio_diario: float, pipeline: list, lead_time: float,
                        revision: float, clase: str, costo_unitario: float, costo_pedido: float,
                        tasa_mantener_anual: float, posicion: float, cobertura_max_dias: float) -> dict:
    """Política (s, S) con demanda probabilística.

    pipeline = [(cantidad, probabilidad)] de cotizaciones abiertas: suma demanda esperada q·p y varianza
    de Bernoulli q²·p·(1−p). El horizonte es lead time + periodo de revisión.
    """
    horizonte = lead_time + revision
    esperado_pipeline = sum(q * p for q, p in pipeline)
    var_pipeline = sum(q * q * p * (1 - p) for q, p in pipeline)
    media = demanda_diaria * horizonte + esperado_pipeline
    desvio = math.sqrt(desvio_diario ** 2 * horizonte + var_pipeline)
    z = Z_SERVICIO.get(clase, 1.28)
    seguridad = z * desvio
    punto_pedido = media + seguridad
    anual = demanda_diaria * 365 + esperado_pipeline
    mantener = costo_unitario * tasa_mantener_anual
    eoq = math.sqrt(2 * anual * costo_pedido / mantener) if anual > 0 and mantener > 0 else 0.0
    maximo = punto_pedido + eoq
    tope = None
    if clase == "C" and demanda_diaria > 0:
        # Evita saturarse de lo que rota poco: el máximo no supera la cobertura permitida.
        tope = max(punto_pedido, demanda_diaria * cobertura_max_dias)
        maximo = min(maximo, tope)
    sin_demanda = media <= 1e-9
    if sin_demanda:
        punto_pedido = seguridad = eoq = maximo = 0.0
    pedir = max(0.0, maximo - posicion) if (not sin_demanda and posicion <= punto_pedido) else 0.0
    return {"horizonte_dias": horizonte, "demanda_esperada": media, "pipeline_esperado": esperado_pipeline,
            "desvio_horizonte": desvio, "z": z, "nivel_servicio": NIVEL_SERVICIO.get(clase, 0.90),
            "stock_seguridad": seguridad, "punto_pedido": punto_pedido, "lote_economico": eoq, "maximo": maximo,
            "tope_cobertura": tope, "pedir": math.ceil(pedir - 1e-9) if pedir > 0 else 0,
            "costo_mantener_unidad_anual": mantener, "sin_demanda": sin_demanda}


def numero_a_letras(monto: float, moneda: str = "SOLES") -> str:
    """Importe en letras para comprobantes peruanos: «MIL VEINTISÉIS CON 50/100 SOLES»."""
    unidades = ["", "UNO", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE", "DIEZ", "ONCE", "DOCE",
                "TRECE", "CATORCE", "QUINCE", "DIECISÉIS", "DIECISIETE", "DIECIOCHO", "DIECINUEVE", "VEINTE",
                "VEINTIUNO", "VEINTIDÓS", "VEINTITRÉS", "VEINTICUATRO", "VEINTICINCO", "VEINTISÉIS", "VEINTISIETE",
                "VEINTIOCHO", "VEINTINUEVE"]
    decenas = ["", "", "", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA", "SETENTA", "OCHENTA", "NOVENTA"]
    centenas = ["", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS", "QUINIENTOS", "SEISCIENTOS",
                "SETECIENTOS", "OCHOCIENTOS", "NOVECIENTOS"]

    def hasta_999(n):
        if n == 0:
            return ""
        if n == 100:
            return "CIEN"
        c, r = divmod(n, 100)
        partes = [centenas[c]] if c else []
        if r < 30:
            partes.append(unidades[r])
        else:
            d, u = divmod(r, 10)
            partes.append(decenas[d] + (" Y " + unidades[u] if u else ""))
        return " ".join(p for p in partes if p)

    entero = int(round(monto * 100)) // 100
    centimos = int(round(monto * 100)) % 100
    if entero == 0:
        texto = "CERO"
    else:
        millones, resto = divmod(entero, 1_000_000)
        miles, cientos = divmod(resto, 1000)
        partes = []
        if millones:
            partes.append("UN MILLÓN" if millones == 1 else hasta_999(millones) + " MILLONES")
        if miles:
            partes.append("MIL" if miles == 1 else hasta_999(miles) + " MIL")
        if cientos:
            partes.append(hasta_999(cientos))
        texto = " ".join(partes).replace("VEINTIUNO MIL", "VEINTIÚN MIL").replace("UNO MIL", "UN MIL")
    return f"{texto} CON {centimos:02d}/100 {moneda}"
