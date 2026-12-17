"""Entiende cómo habla la gente: nombres incompletos, sin tildes, con errores o con otra palabra.

resolver(texto) devuelve uno de tres estados:
  claro   hay una sola cosa que calza: se usa sin preguntar
  elegir  calzan varias: se devuelven opciones para preguntar «¿es esta o esta?»
  nada    no calza nada: se ofrecen los nombres más parecidos, si los hay

No usa IA: es una comparación de palabras que da siempre el mismo resultado. Las palabras raras pesan más que las
comunes («condori» identifica; «autorradio» no).
"""
from __future__ import annotations

import math
import re
import threading
import time
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher

TIPOS = {"producto": "producto", "cliente": "cliente", "proveedor": "proveedor", "equipo": "equipo", "venta": "pedido",
         "compra": "orden de compra", "caso": "caso"}
# Qué puede reconocer cada rol. Reconocer no da acceso: cada lectura vuelve a comprobar el rol.
POR_ROL = {"VENTAS": ("producto", "cliente", "venta"),
           "ALMACEN": ("producto", "equipo", "venta", "compra", "proveedor", "caso"),
           "COMPRAS": ("producto", "proveedor", "compra", "equipo", "caso"),
           "FINANZAS": ("cliente", "proveedor", "venta", "compra", "caso"),
           "GERENCIA": tuple(TIPOS)}
SINONIMOS = {"moto": "trimoto", "motocarga": "trimoto", "cuatrimoto": "trimoto", "mototaxi": "trimoto",
             "radio": "autorradio", "autoradio": "autorradio", "autoestereo": "autorradio", "estereo": "autorradio",
             "bajo": "subwoofer", "woofer": "subwoofer", "bocina": "parlante",
             "altavoz": "parlante", "corneta": "parlante", "potencia": "amplificador", "tester": "multimetro"}
CLARO, MARGEN, POSIBLE = .72, .12, .55


def limpiar(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


VACIAS = set("""el la los las un una unos unas de del al a en y o que con por para su sus mi mis lo le se es esta este esa ese
 esto eso cual donde hay tiene tengo quiero ver dame dime busca buscar producto productos cliente clientes pedido pedidos
 venta entrega equipo numero codigo senor senora sr sra favor""".split())


def _singular(p: str) -> str:
    if len(p) > 4 and p.endswith("es") and p[-3] not in "aeiou":
        return p[:-2]
    return p[:-1] if len(p) > 3 and p.endswith("s") else p


def palabras(texto: str) -> list[str]:
    return [SINONIMOS.get(_singular(p), _singular(p)) for p in limpiar(texto).split() if p not in VACIAS]


class Indice:
    """Nombres leídos de Odoo, preparados para buscar. Se arma una vez y se reutiliza hasta que vence."""

    def __init__(self, entidades: list[dict]):
        self.filas, self.donde = [], defaultdict(set)
        for n, e in enumerate(entidades):
            compacto = limpiar(e["clave"]).replace(" ", "")
            fuertes = set(palabras(e["nombre"])) | set(palabras(e["clave"])) | {compacto}
            debiles = set(palabras(e.get("pistas", ""))) - fuertes
            self.filas.append((e, compacto, fuertes))
            for p in fuertes | debiles:
                self.donde[p].add(n)
        total = max(len(self.filas), 1)
        self.peso = {p: 1 + math.log(total / len(ns)) for p, ns in self.donde.items()}

    def _parecidas(self, palabra: str) -> dict[str, float]:
        """Palabras del índice que se parecen a la dicha, con su parecido (1 = igual)."""
        if palabra in self.donde:
            return {palabra: 1.0}
        salida = {}
        for p in self.donde:
            if len(palabra) >= 3 and (p.startswith(palabra) or (len(p) >= 4 and palabra.startswith(p))):
                salida[p] = .9
            elif len(palabra) >= 4 and abs(len(p) - len(palabra)) <= 2 and not any(c.isdigit() for c in palabra + p):
                r = SequenceMatcher(None, palabra, p).ratio()
                if r >= .78:
                    salida[p] = r * .92
        return salida

    def _por_codigo(self, texto: str, tipos) -> list[tuple[float, dict]]:
        """Código dicho completo, con o sin guiones: «rad 10x», «RAD-10X», «rad10x»."""
        limpio = limpiar(texto)
        junto, sueltas, salida = limpio.replace(" ", ""), set(limpio.split()), []
        for e, compacto, _f in self.filas:
            if e["tipo"] not in tipos or len(compacto) < 2 or (e["tipo"] == "proveedor"):
                continue
            con_numero = any(c.isdigit() for c in compacto)
            if junto == compacto or (compacto in sueltas and con_numero):
                salida.append((1.0, e))
            elif len(compacto) >= 5 and con_numero and compacto in junto:
                salida.append((.97, e))
        if len(salida) > 1:            # «rad10xpro» no debe quedar empatado con «rad10x»
            largo = max(len(limpiar(e["clave"])) for _s, e in salida)
            salida = [x for x in salida if len(limpiar(x[1]["clave"])) == largo]
        return salida

    def buscar(self, texto: str, tipos) -> list[tuple[float, dict]]:
        exactas = self._por_codigo(texto, tipos)
        if exactas:
            return exactas
        maximo, suma = 0.0, defaultdict(float)
        for palabra in dict.fromkeys(palabras(texto)):
            cerca = self._parecidas(palabra)
            peso = max((self.peso[p] for p in cerca), default=2.5)
            maximo += peso
            mejor = {}
            for p, parecido in cerca.items():
                for n in self.donde[p]:
                    e, _c, fuertes = self.filas[n]
                    if e["tipo"] in tipos:
                        mejor[n] = max(mejor.get(n, 0), parecido * (1 if p in fuertes else .85))
            for n, parecido in mejor.items():
                suma[n] += peso * parecido
        return sorted(((s / maximo, self.filas[n][0]) for n, s in suma.items()), key=lambda x: (-x[0], x[1]["nombre"]))

    def resolver(self, texto: str, tipos, maximo: int = 5, preferir: str = "") -> dict:
        filas = self.buscar(texto, tipos)
        if not filas or filas[0][0] < POSIBLE:
            return {"estado": "nada", "opciones": [opcion(e) for s, e in filas[:3] if s >= .38]}
        tope = filas[0][0]
        rivales = [e for s, e in filas if s >= max(POSIBLE, tope - MARGEN)]
        if preferir and len(rivales) > 1:            # p. ej. solo las ventas con entrega pendiente, si hay alguna
            rivales = [e for e in rivales if e.get(preferir)] or rivales
        if len(rivales) == 1 and tope >= CLARO:
            return {"estado": "claro", "elegido": rivales[0], "seguridad": round(tope, 2)}
        return {"estado": "elegir", "coincidencias": len(rivales), "opciones": [opcion(e) for e in rivales[:maximo]]}


def opcion(e: dict) -> dict:
    codigo = "" if e["tipo"] == "proveedor" else e["clave"]
    nombre = f"{codigo} de {e['nombre']}" if e["tipo"] in ("venta", "compra") else e["nombre"]
    detalle = e.get("detalle") or (codigo if codigo not in nombre else "")
    return {"tipo": TIPOS[e["tipo"]], "codigo": codigo, "nombre": nombre, "detalle": detalle,
            "etiqueta": nombre + (f" ({detalle})" if detalle else "")}


class Reconocedor:
    """Índice compartido por todos los agentes. Vence a los 60 s; mientras un hilo lo renueva, los demás usan el anterior."""
    VIGENCIA_S = 60

    def __init__(self, leer):
        self._leer, self._indice, self._vence, self._candado = leer, None, 0.0, threading.Lock()

    def indice(self) -> Indice:
        if self._indice and time.monotonic() < self._vence:
            return self._indice
        if not self._candado.acquire(blocking=self._indice is None):
            return self._indice
        try:
            if self._indice is None or time.monotonic() >= self._vence:
                self._indice = Indice(self._leer())
                self._vence = time.monotonic() + self.VIGENCIA_S
            return self._indice
        finally:
            self._candado.release()

    def resolver(self, texto: str, rol: str, *tipos, preferir: str = "") -> dict:
        permitidos = [t for t in (tipos or TIPOS) if t in POR_ROL.get(rol, ())]
        return self.indice().resolver(texto, permitidos, preferir=preferir)


def pregunta(r: dict) -> dict:
    """Respuesta común de las herramientas cuando hace falta que la persona elija."""
    if r["estado"] == "elegir":
        return {"necesita_elegir": True, "coincidencias": r["coincidencias"], "opciones": r["opciones"],
                "instruccion": "Pregunte cuál es en una frase corta y nombre las opciones. Odoo las mostrará como botones."}
    return {"no_encontrado": True, "opciones": r["opciones"],
            "instruccion": "Diga que no lo encontró con ese nombre."
                           + (" Pregunte si quiso decir una de las opciones." if r["opciones"] else " Pida otra seña.")}
