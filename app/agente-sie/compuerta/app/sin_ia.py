"""Respaldo sin IA: si el proveedor del modelo se cae o agota su cuota, las preguntas frecuentes siguen funcionando.

Reconoce la intención por palabras clave, usa las mismas lecturas y permisos que el agente y arma una respuesta fija.
No conversa ni recuerda: si no reconoce la pregunta, dice qué sí puede responder.
"""
from __future__ import annotations

import re

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from .encargos import TODOS, n
from .entender import limpiar
from .odoo_cliente import DependenciaNoDisponible

# (intención, patrón sobre el texto sin tildes). Se prueban en orden.
INTENCIONES = [
    ("REVISAR_DIA", r"\b(pendientes?|resumen|excepciones|revisa\w* el dia|como (vamos|va todo)|que (tengo|hay|debo|deberia) (que )?(hacer|decidir|pendiente)\w*)\b"),
    ("DONDE", r"\b(donde|ubicacion|ubicado|en que piso)\b"),
    ("PREPARAR_ENTREGA", r"\b(prepar\w*|despach\w*|entreg\w*|enviar|reparto|alist\w*)\b"),
    ("CERRAR_VENTA", r"\b(factur\w*|cobr\w*|pago|debe|deuda)\b"),
    ("REPONER_PRODUCTO", r"\b(repon\w*|reposicion|comprar|pedir|agota\w*)\b"),
    ("EQUIPO", r"\b(trimoto|moto|mantenimiento|multimetro|fuente|manometros?|servidor)\b"),
    ("STOCK", r"\b(stock|cuant[oa]s?|quedan?|disponible)\b")]
QUITAR = (r"\b(donde|esta|estan|hay|quedan?|encuentro|ubico|ubicacion|ubicado|que|piso|cuant[oa]s?|stock|tenemos|disponible|prepar\w*|despach\w*|"
          r"entreg\w*|enviar|reparto|alist\w*|ya|se|puede|puedo|factur\w*|cobr\w*|pago|debe|deuda|repon\w*|reposicion|comprar|pedir|agota\w*|debo|"
          r"salir|hoy|el|la|los|las|de|del|en|mantenimiento|como|me|pedido|productos?)\b")
AYUDA = ("Sin la IA puedo responder: qué pendientes hay, dónde está un producto, cuánto stock queda, preparar una entrega, "
         "si se puede facturar o cobrar una venta, qué reponer y si un equipo está disponible.")


class Pregunta(BaseModel):
    texto: str = Field(min_length=2, max_length=400)


def preguntar(duda):
    if duda.get("necesita_elegir"):
        return {"texto": "¿Cuál de estos es?"}
    return {"texto": "No lo encontré con ese nombre." + (" ¿Quiso decir uno de estos?" if duda["opciones"] else " Pruebe con otra seña. " + AYUDA)}


def registrar_sin_ia(app, exigir, fuente, stock_de):
    def responder(quien, intencion, resto):
        uno = app.state.identificar_uno
        if intencion == "STOCK" or (quien.rol == "VENTAS" and intencion == "DONDE"):
            p, duda = uno(quien, resto, "producto")
            if duda:
                return preguntar(duda)
            s = stock_de(p["clave"])
            return {"texto": f"{p['nombre']} ({p['clave']}): {n(s['fisico'] - s['reservado'])} disponibles de {n(s['fisico'])} en físico."}
        if intencion == "DONDE":
            p, duda = uno(quien, resto, "producto")
            if duda:
                return preguntar(duda)
            f = next((x for x in fuente.ops("agente_ubicacion", producto=p["clave"])["productos"] if x["sku"] == p["clave"]), None)
            if not f or not f["stock_por_ubicacion"]:
                return {"texto": f"{p['nombre']} no tiene stock en el almacén."}
            donde = "; ".join(f"{u['ubicacion']} ({n(u['fisico'])} unidades)" for u in f["stock_por_ubicacion"])
            return {"texto": f"{p['nombre']} está en {donde}. Piso {f['piso']}, {f['sala'].lower()}, a {n(f['metros_desde_despacho'])} m del despacho."}
        if intencion == "EQUIPO":
            e, duda = uno(quien, resto, "equipo")
            if duda:
                return preguntar(duda)
            f = fuente.ops("agente_mantenimiento", activo=e["clave"])["equipos"][0]
            return {"texto": f"{f['activo']}: {'disponible' if f['disponible'] else 'NO disponible'}. {f['motivo']}"}
        r = app.state.ejecutar_encargo(quien, intencion, resto)
        return {"texto": r["conclusion"]} if "pasos" in r else preguntar(r)

    @app.post("/sin-ia")
    def sin_ia(datos: Pregunta, quien=Depends(exigir(*TODOS))):
        if quien.actor_type != "HUMANO":
            raise HTTPException(403, "Solo Odoo usa el respaldo.")
        t = limpiar(datos.texto)
        if re.fullmatch(r"(hola|buenas|buenos dias|buenas tardes|buenas noches|gracias|ayuda|que puedes hacer)[ .!?]*", t.strip()):
            return {"texto": AYUDA}
        resto = re.sub(r"\s+", " ", re.sub(QUITAR, " ", t)).strip()
        intencion = next((i for i, patron in INTENCIONES if re.search(patron, t)), "STOCK" if quien.rol == "VENTAS" else "DONDE")
        if not resto and intencion not in ("REVISAR_DIA", "REPONER_PRODUCTO"):
            return {"texto": AYUDA}
        if quien.rol == "FINANZAS" and intencion in ("STOCK", "DONDE", "EQUIPO"):
            return {"texto": AYUDA}
        try:
            return responder(quien, intencion, resto)
        except DependenciaNoDisponible:
            raise HTTPException(503, "Odoo no responde. No se puede afirmar nada.")
        except HTTPException as exc:
            if exc.status_code == 403:
                return {"texto": "Eso no corresponde a su rol. Consulte con el área responsable."}
            raise
