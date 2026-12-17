"""Encargos: la persona pide un resultado y el agente hace varias consultas por su cuenta.

Diferencia con un chatbot: un chatbot responde una pregunta con un dato. Un encargo tiene un objetivo, decide el
siguiente paso según lo que encontró en el anterior, cruza áreas y termina con acciones listas para aprobar.

Límite que no cambia: el agente no escribe en Odoo. Cada acción propuesta sale de una lista cerrada (ACCIONES), la
aprueba una persona con un clic y Odoo la ejecuta con los permisos de ESA persona. Todo queda en la tabla `encargos`,
que leen los demás agentes: así el agente CEO sabe lo que Operaciones preparó.
"""
from __future__ import annotations

import json
import threading
import time

from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .entender import Reconocedor, pregunta
from .odoo_cliente import DependenciaNoDisponible

# acción: (texto del botón, roles que pueden aprobarla)
ACCIONES = {"planificar_reparto": ("Planificar el reparto de hoy", ("ALMACEN", "GERENCIA")),
            "reservar_stock": ("Intentar reservar el stock", ("ALMACEN", "GERENCIA")),
            "crear_compra": ("Crear la compra en borrador", ("COMPRAS", "GERENCIA")),
            "escalar_excepcion": ("Avisar al gerente", ("ALMACEN", "COMPRAS", "FINANZAS")),
            "abrir_venta": ("Abrir la venta", ("ALMACEN", "FINANZAS", "GERENCIA")),
            "abrir_factura": ("Abrir la factura", ("FINANZAS", "GERENCIA")),
            "abrir_ruta": ("Abrir la hoja de ruta", ("ALMACEN", "GERENCIA")),
            "abrir_excepciones": ("Ver las excepciones", ("ALMACEN", "COMPRAS", "FINANZAS", "GERENCIA")),
            "ver_gemelo": ("Ver el recorrido en 3D", ("ALMACEN", "GERENCIA"))}
OBJETIVOS = {"PREPARAR_ENTREGA": ("ALMACEN", "GERENCIA"), "REPONER_PRODUCTO": ("COMPRAS", "GERENCIA"),
             "CERRAR_VENTA": ("FINANZAS", "GERENCIA"), "REVISAR_DIA": ("ALMACEN", "COMPRAS", "FINANZAS", "GERENCIA")}
OPS = OBJETIVOS["REVISAR_DIA"]
TODOS = ("VENTAS", *OPS)
PATRON = "^(" + "|".join(OBJETIVOS) + ")$"


def soles(v) -> str:
    return f"S/ {float(v or 0):,.2f}".replace(",", " ")


def n(v) -> str:
    return f"{round(float(v or 0), 2):g}" if abs(float(v or 0)) < 1e5 else f"{float(v):.0f}"


class NecesitaElegir(Exception):
    def __init__(self, respuesta):
        self.respuesta = respuesta


class Ejecucion:
    """Cuaderno de un encargo: pasos hechos, con su resultado, y acciones propuestas."""

    def __init__(self, fuente, quien, reconocedor: Reconocedor):
        self.fuente, self.rol, self.reconocedor = fuente, quien.rol, reconocedor
        self.pasos, self.acciones = [], []

    def paso(self, que, resultado, estado="ok"):
        self.pasos.append({"n": len(self.pasos) + 1, "que": que, "resultado": resultado, "estado": estado})

    def proponer(self, accion, detalle="", **datos):
        texto, roles = ACCIONES[accion]
        if self.rol in roles and not any(a["accion"] == accion and a["datos"] == datos for a in self.acciones):
            self.acciones.append({"accion": accion, "texto": texto, "detalle": detalle, "datos": datos})

    def cual(self, texto, *tipos, preferir=""):
        r = self.reconocedor.resolver(texto, self.rol, *tipos, preferir=preferir)
        if r["estado"] != "claro":
            raise NecesitaElegir(pregunta(r))
        return r["elegido"]

    def leer(self, metodo, **kw):
        return self.fuente.ops(metodo, **kw)

    # ------------------------------------------------------------------ PREPARAR_ENTREGA
    def preparar_entrega(self, texto):
        venta = self.cual(texto, "venta", preferir="por_entregar")["clave"]
        d = self.leer("agente_entrega", venta=venta)
        if d.get("error"):
            self.paso("Buscar la venta", d["error"], "bloqueo")
            return d["error"]
        self.paso("Identificar la venta", f"{d['venta']} de {d['cliente']}, {soles(d['total'])}")
        if d["entregada"] or not d["entregas"]:
            self.paso("Revisar la entrega", "Ya fue entregada: no queda nada por despachar.")
            return self._factura_y_cobro(venta) if self.rol == "GERENCIA" else f"{venta} ya está entregada."
        lineas = [l for e in d["entregas"] for l in e["lineas"]]
        faltan = [(e, l) for e in d["entregas"] for l in e["lineas"] if l["reservado"] < l["pedido"]]
        if not faltan:
            self.paso("Revisar el stock", "Todo está reservado: " + ", ".join(f"{n(l['pedido'])} de {l['sku']}" for l in lineas) + ".")
        for e, l in faltan:
            falta = l["pedido"] - l["reservado"]
            hay = l["disponible_libre"]
            if hay >= falta:
                self.paso("Revisar el stock", f"{l['nombre']}: faltan reservar {n(falta)} y hay {n(hay)} libres.", "alerta")
                self.proponer("reservar_stock", e["entrega"], entrega_id=e["id"])
            else:                                            # no alcanza: busca si viene en camino
                self.paso("Revisar el stock", f"{l['nombre']}: faltan {n(falta)} y solo hay {n(max(hay, 0))} libres.", "bloqueo")
                self._compras_en_camino(l["sku"], l["nombre"])
        r = d.get("recorrido") or {}
        if r.get("paradas"):
            donde = "; ".join(f"{p['n']}) {', '.join(sorted({i['ubicacion'] for i in p['items']}))}, piso {p['piso']}" for p in r["paradas"])
            self.paso("Calcular el recojo en el almacén", f"{donde}. Son {n(r['metros'])} m y unos {n(r['minutos'])} min.")
            self.proponer("ver_gemelo", d["venta"], entregas=[e["id"] for e in d["entregas"]])
        if d["modalidad"] != "domicilio":
            self.paso("Revisar la modalidad", "El cliente recoge en tienda: no necesita trimoto.")
            fin = "Falta stock antes de avisar al cliente." if faltan else "Está lista para que el cliente la recoja."
        else:
            fin = self._reparto(d, faltan)
        self.proponer("abrir_venta", venta, venta=venta)
        return f"{venta}: {fin}"

    def _reparto(self, d, faltan):
        hoja = next((e for e in d["entregas"] if e["en_ruta"]), None)
        if hoja:
            en_ruta = hoja["en_ruta"]
            if hoja.get("ruta_atrasada"):
                self.paso("Revisar el reparto", f"Está en la hoja {en_ruta}, que era para el {hoja['ruta_fecha']} y sigue sin cerrarse.", "alerta")
                self.proponer("abrir_ruta", en_ruta, ruta_id=hoja["ruta_id"])
                return (f"su hoja de ruta {en_ruta} era para el {hoja['ruta_fecha']} y la entrega sigue pendiente. "
                        "Marque si se entregó; si no se entregó, regístrelo para poder planificarla de nuevo.")
            self.paso("Revisar el reparto", f"Ya está en la hoja {en_ruta}.")
            return f"ya tiene ruta asignada ({en_ruta})."
        peso, vol = sum(e["peso_kg"] for e in d["entregas"]), sum(e["volumen_m3"] for e in d["entregas"])
        v = d.get("vehiculo") or {}
        kg, m3 = v.get("capacidad_kg") or 0, v.get("capacidad_m3") or 0
        cabe = peso <= kg and vol <= m3
        self.paso("Comprobar si cabe en la trimoto", f"Pesa {n(peso)} kg y ocupa {n(vol)} m³; la trimoto lleva hasta {n(kg)} kg y {n(m3)} m³."
                  + ("" if cabe else " No cabe en un viaje."), "ok" if cabe else "bloqueo")
        equipos = self.leer("agente_mantenimiento", activo="ACT-TRI-01").get("equipos", [])
        listo = bool(equipos) and bool(equipos[0].get("disponible"))
        self.paso("Comprobar el mantenimiento de la trimoto", equipos[0]["motivo"] if equipos else "No está registrada.", "ok" if listo else "bloqueo")
        if faltan:
            return "todavía no se puede despachar, falta stock."
        if not cabe:
            return "no cabe en un viaje de la trimoto. Hay que dividir la entrega o usar otro transporte."
        if not listo:
            self.proponer("abrir_excepciones")
            return "el pedido está listo, pero la trimoto no puede salir hasta resolver su mantenimiento."
        self.proponer("planificar_reparto", "incluye todas las entregas listas")
        return f"lista para salir a {d['distrito'] or 'reparto'}. Solo falta planificar el reparto."

    def _compras_en_camino(self, sku, nombre):
        for o in self.leer("agente_compras", estado="abiertas")["ordenes"]:
            for l in o["lineas"]:
                if l["sku"] == sku and l["pedido"] > l["recibido"]:
                    atraso = o["dias_atraso"] or 0
                    self.paso("Buscar compras en camino", f"{o['oc']} trae {n(l['pedido'] - l['recibido'])} de {sku}, prometidas para {o['fecha_prometida']}"
                              + (f", con {n(atraso)} días de atraso." if atraso > 0 else "."), "alerta" if atraso > 0 else "ok")
                    return
        self.paso("Buscar compras en camino", f"No hay ninguna compra abierta de {nombre}.", "bloqueo")
        self.proponer("crear_compra", sku, sku=sku)

    # ------------------------------------------------------------------ REPONER_PRODUCTO
    def reponer_producto(self, texto):
        if texto.strip():
            p = self.cual(texto, "producto")
            self.paso("Identificar el producto", f"{p['nombre']} ({p['clave']})")
            filas = [f for f in self.leer("agente_reposicion", producto=p["clave"], limite=10)["productos"] if f["sku"] == p["clave"]]
        else:
            filas = self.leer("agente_reposicion", solo_pedir=True, limite=3)["productos"]
            self.paso("Buscar lo más urgente", f"{len(filas)} productos encabezan la lista por riesgo de quiebre.")
        if not filas:
            return "No está en el último cálculo de reposición. Compras puede recalcularlo."
        total, abiertas = 0.0, self.leer("agente_compras", estado="abiertas")["ordenes"]
        for f in filas:
            pedir = f["pedir_ahora"]
            self.paso(f"Comparar stock y demanda de {f['sku']}",
                      f"Hay {n(f['disponible'])} disponibles y {n(f['en_camino'])} en camino; el mínimo es {n(f['minimo_punto_pedido'])}. "
                      + (f"Conviene pedir {n(pedir)} a {f['proveedor'] or 'un proveedor por definir'} por {soles(f['inversion'])}; tarda {n(f['lead_time_dias'])} días."
                         if pedir > 0 else "No hace falta pedir."), "bloqueo" if f["riesgo_quiebre"] else "alerta" if pedir > 0 else "ok")
            if pedir > 0:
                total += f["inversion"]
                for o in abiertas:
                    if (o["dias_atraso"] or 0) > 0 and any(l["sku"] == f["sku"] and l["pedido"] > l["recibido"] for l in o["lineas"]):
                        self.paso("Revisar el proveedor", f"{o['oc']} de {o['proveedor']} ya lleva {n(o['dias_atraso'])} días de atraso.", "alerta")
                self.proponer("crear_compra", f"{n(pedir)} de {f['sku']}", sku=f["sku"])
        if not total:
            return "No hace falta comprar ahora."
        if self.rol == "GERENCIA":
            saldos = [s["saldo_final"] for s in self.leer("agente_caja", semanas=4).get("semanas", []) if "saldo_final" in s]
            if saldos:
                alcanza = min(saldos) >= total
                self.paso("Comprobar si la caja alcanza", f"El saldo más bajo de las próximas 4 semanas es {soles(min(saldos))} y la compra cuesta {soles(total)}.",
                          "ok" if alcanza else "bloqueo")
                if not alcanza:
                    return f"Conviene comprar por {soles(total)}, pero la caja proyectada no alcanza."
        else:
            self.paso("Comprobar la caja", "Ese dato lo ven Finanzas y Gerencia.", "alerta")
        return f"Conviene comprar por {soles(total)}. La compra queda en borrador hasta que Compras la confirme."

    # ------------------------------------------------------------------ CERRAR_VENTA
    def cerrar_venta(self, texto):
        e = self.cual(texto, "venta", preferir="por_cobrar")
        self.paso("Identificar la venta", f"{e['clave']} de {e['nombre']}")
        return self._factura_y_cobro(e["clave"])

    def _factura_y_cobro(self, venta):
        f = self.leer("agente_factura", venta=venta)
        if f.get("error"):
            self.paso("Revisar si se puede facturar", f["error"], "bloqueo")
            return f["error"]
        self.paso("Revisar si se puede facturar", f["resultado"], {"EMITIDA": "ok", "LISTA PARA EMITIR": "alerta"}.get(f["estado"], "bloqueo"))
        self.proponer("abrir_venta", venta, venta=venta)
        if f["estado"] != "EMITIDA":
            return f"{venta}: {f['resultado']}"
        fin = f"{venta} está facturada y cobrada."
        for x in self.leer("agente_cobro", venta=venta).get("facturas", []):
            if x["saldo"] > 0.005:
                vencida = f" ({n(x['dias_vencida'])} días vencida)" if x["dias_vencida"] else ""
                self.paso("Revisar el cobro", f"{x['numero']}: falta cobrar {soles(x['saldo'])}, vence el {x['vence']}{vencida}.", "alerta")
                self.proponer("abrir_factura", x["numero"], factura_id=x["id"])
                fin = f"{venta}: falta cobrar {soles(x['saldo'])} de {x['numero']}."
            else:
                self.paso("Revisar el cobro", f"{x['numero']}: cobrada por completo.")
        return fin

    # ------------------------------------------------------------------ REVISAR_DIA
    def revisar_dia(self, _texto):
        pendientes = []

        def anotar(que, resultado, cantidad, nombre):
            self.paso(que, resultado, "alerta" if cantidad else "ok")
            if cantidad:
                uno, varios = nombre
                pendientes.append(f"{cantidad} {uno if cantidad == 1 else varios}")
        exc = self.leer("agente_excepciones", estado="abiertas")["excepciones"]
        altas = [e for e in exc if e.get("prioridad") == "alta"]
        anotar("Excepciones por decidir", f"{len(exc)} abiertas, {len(altas)} de prioridad alta."
               + "".join(f" {e['codigo']}: {e['tipo']}." for e in altas[:3]), len(exc), ("excepción por decidir", "excepciones por decidir"))
        if exc:
            self.proponer("abrir_excepciones")
            sin_avisar = next((e for e in altas if not e["estado"].startswith("Escalada")), None)
            if sin_avisar:
                self.proponer("escalar_excepcion", sin_avisar["codigo"], codigo=sin_avisar["codigo"])
        if self.rol != "FINANZAS":
            malos = [e for e in self.leer("agente_mantenimiento")["equipos"] if not e["disponible"]]
            anotar("Equipos", "; ".join(f"{e['activo']}: {e['motivo']}" for e in malos) or "Todos disponibles.", len(malos), ("equipo fuera de servicio", "equipos fuera de servicio"))
        tarde = self.leer("agente_compras", estado="atrasadas")["ordenes"]
        anotar("Compras atrasadas", "; ".join(f"{o['oc']} de {o['proveedor']}, {n(o['dias_atraso'])} días" for o in tarde[:4]) or "Ninguna.",
               len(tarde), ("compra atrasada", "compras atrasadas"))
        if self.rol in ("ALMACEN", "GERENCIA"):
            r = self.leer("agente_rutas", fecha=False)
            sin_ruta = r["entregas_listas_sin_ruta"]
            anotar("Reparto de hoy", f"Hojas de ruta: {len(r['hojas'])}. Entregas listas sin ruta: {sin_ruta}.", sin_ruta, ("entrega sin ruta", "entregas sin ruta"))
            viejas = r.get("hojas_atrasadas") or []
            if viejas:
                anotar("Reparto atrasado", "Hojas de días anteriores sin cerrar: " + ", ".join(viejas) + ".", len(viejas), ("hoja de ruta atrasada", "hojas de ruta atrasadas"))
            if sin_ruta:
                self.proponer("planificar_reparto", f"entregas listas: {sin_ruta}")
        if self.rol in ("COMPRAS", "GERENCIA"):
            r = self.leer("agente_reposicion", solo_pedir=True, limite=3).get("resumen") or {}
            riesgo = r.get("con_riesgo_de_quiebre", 0)
            anotar("Reposición", f"{r.get('por_pedir', 0)} productos por pedir, {riesgo} con riesgo de quiebre.", riesgo, ("producto por agotarse", "productos por agotarse"))
        return "Hoy requiere atención: " + ", ".join(pendientes) + "." if pendientes else "No hay pendientes urgentes."


class Resultado(BaseModel):
    ok: bool
    detalle: str = Field(default="", max_length=400)


def registrar_encargos(app, config, repo, exigir, fuente, huella_agente, reloj):
    with repo.conexion() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS encargos(
                        id INTEGER PRIMARY KEY AUTOINCREMENT, objetivo TEXT NOT NULL, sobre TEXT, actor_id TEXT NOT NULL,
                        rol TEXT NOT NULL, conclusion TEXT NOT NULL, pasos TEXT NOT NULL, acciones TEXT NOT NULL,
                        creado TEXT NOT NULL, duracion_ms INTEGER NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS encargos_actor ON encargos(actor_id, id)")
        # Última interacción de cada persona: lo que Odoo debe mostrar como botones al terminar la respuesta.
        db.execute("""CREATE TABLE IF NOT EXISTS interaccion(actor_id TEXT PRIMARY KEY, momento REAL NOT NULL, opciones TEXT,
                        encargo_id INTEGER, encargo_momento REAL)""")

    def leer_indice():
        if not hasattr(fuente, "ops"):
            raise DependenciaNoDisponible("sin Odoo")
        return fuente.ops("agente_indice").get("entidades", [])

    reconocedor = app.state.reconocedor = Reconocedor(leer_indice)

    def precalentar():
        """Al arrancar deja lista la sesión y el índice: la primera persona no paga esa espera."""
        for espera in (0, 10, 30):
            time.sleep(espera)
            try:
                reconocedor.indice()
                return
            except DependenciaNoDisponible:
                continue
    if getattr(config, "token_odoo", "") and type(fuente).__name__ == "OdooCliente":
        threading.Thread(target=precalentar, daemon=True).start()

    def recordar(quien, opciones=None, encargo_id=None):
        ahora = time.time()
        with repo.conexion(exclusiva=True) as db:
            db.execute("INSERT INTO interaccion(actor_id, momento, opciones) VALUES(?,?,?) ON CONFLICT(actor_id) DO UPDATE SET "
                       "momento=excluded.momento, opciones=excluded.opciones",
                       (quien.actor_id, ahora, json.dumps(opciones, ensure_ascii=False) if opciones else None))
            if encargo_id:
                db.execute("UPDATE interaccion SET encargo_id=?, encargo_momento=? WHERE actor_id=?", (encargo_id, ahora, quien.actor_id))

    def identificar_uno(quien, texto, *tipos):
        """(entidad, None) si está claro; (None, pregunta) si la persona debe elegir. Guarda las opciones para Odoo."""
        try:
            r = reconocedor.resolver(texto, quien.rol, *tipos)
        except DependenciaNoDisponible:
            raise HTTPException(503, "Odoo no responde; no se pudo buscar por nombre. No suponga datos.")
        if r["estado"] == "claro":
            recordar(quien)
            return r["elegido"], None
        recordar(quien, r["opciones"])
        return None, pregunta(r)

    def ejecutar(quien, objetivo, sobre):
        if quien.rol not in OBJETIVOS[objetivo]:
            raise HTTPException(403, f"El rol {quien.rol} no puede pedir {objetivo}.")
        inicio, e = time.perf_counter(), Ejecucion(fuente, quien, reconocedor)
        try:
            conclusion = getattr(e, objetivo.lower())(sobre)
        except NecesitaElegir as duda:
            recordar(quien, duda.respuesta["opciones"])
            return duda.respuesta
        except DependenciaNoDisponible:
            raise HTTPException(503, "Odoo no responde; el encargo no se completó. No suponga datos.")
        with repo.conexion(exclusiva=True) as db:
            id_ = db.execute("INSERT INTO encargos(objetivo, sobre, actor_id, rol, conclusion, pasos, acciones, creado, duracion_ms) VALUES(?,?,?,?,?,?,?,?,?)",
                             (objetivo, sobre, quien.actor_id, quien.rol, conclusion, json.dumps(e.pasos, ensure_ascii=False),
                              json.dumps(e.acciones, ensure_ascii=False), reloj().isoformat(), round((time.perf_counter() - inicio) * 1000))).lastrowid
        recordar(quien, encargo_id=id_)
        return {"encargo": id_, "conclusion": conclusion, "pasos": e.pasos,
                "acciones_propuestas": [a["texto"] + (f" ({a['detalle']})" if a["detalle"] else "") for a in e.acciones],
                "nota": "Nada se ha ejecutado. Odoo muestra las acciones como botones y la persona decide."}

    app.state.identificar_uno, app.state.ejecutar_encargo = identificar_uno, ejecutar

    @app.get("/entender")
    def entender(request: Request, texto: str = Query(min_length=2, max_length=120), quien=Depends(exigir(*TODOS))):
        elegido, duda = identificar_uno(quien, texto)
        huella_agente(request, quien, texto.encode(), None)
        return duda or {"identificado": {"tipo": elegido["tipo"], "codigo": elegido["clave"], "nombre": elegido["nombre"],
                                         "detalle": elegido.get("detalle")}}

    # GET porque no cambia nada en Odoo; solo deja constancia en la compuerta, igual que la huella de cada herramienta.
    @app.get("/encargos/ejecutar")
    def encargo(request: Request, objetivo: str = Query(pattern=PATRON), sobre: str = Query(default="", max_length=120), quien=Depends(exigir(*OPS))):
        huella_agente(request, quien, f"{objetivo}|{sobre}".encode(), None)
        return ejecutar(quien, objetivo, sobre)

    def fila(f):
        return {"encargo": f["id"], "objetivo": f["objetivo"], "sobre": f["sobre"], "rol": f["rol"], "conclusion": f["conclusion"],
                "creado": f["creado"], "pasos": json.loads(f["pasos"]), "acciones": json.loads(f["acciones"]), "duracion_ms": f["duracion_ms"]}

    @app.get("/encargos")
    def recientes(request: Request, limite: int = Query(default=5, ge=1, le=20), quien=Depends(exigir(*OPS))):
        """Memoria común: cada rol ve los de su área; Gerencia ve los de todas."""
        with repo.conexion() as db:
            filas = db.execute("SELECT * FROM encargos WHERE ?='GERENCIA' OR rol=? ORDER BY id DESC LIMIT ?", (quien.rol, quien.rol, limite)).fetchall()
        huella_agente(request, quien, b"encargos", None)
        return {"encargos": [fila(f) for f in filas]}

    @app.get("/interaccion")
    def interaccion(desde: float = Query(ge=0), quien=Depends(exigir(*TODOS))):
        """Odoo pregunta, al terminar la respuesta, si debe mostrar botones."""
        if quien.actor_type != "HUMANO":
            raise HTTPException(403, "Solo Odoo consulta los botones.")
        with repo.conexion() as db:
            i = db.execute("SELECT * FROM interaccion WHERE actor_id=?", (quien.actor_id,)).fetchone()
            e = None
            if i and (i["encargo_momento"] or 0) >= desde:
                e = db.execute("SELECT * FROM encargos WHERE id=? AND actor_id=?", (i["encargo_id"], quien.actor_id)).fetchone()
        return {"opciones": json.loads(i["opciones"]) if i and i["opciones"] and i["momento"] >= desde else [], "encargo": fila(e) if e else None}

    @app.get("/encargos/{id_}/acciones/{numero}")
    def accion(id_: int, numero: int, quien=Depends(exigir(*TODOS))):
        """Odoo pide la acción que la persona aprobó. Solo existe si el agente se la propuso a esa misma persona."""
        if quien.actor_type != "HUMANO":
            raise HTTPException(403, "El agente propone; solo una persona aprueba.")
        with repo.conexion() as db:
            e = db.execute("SELECT acciones FROM encargos WHERE id=? AND actor_id=?", (id_, quien.actor_id)).fetchone()
        acciones = json.loads(e["acciones"]) if e else []
        if not 0 <= numero < len(acciones) or quien.rol not in ACCIONES[acciones[numero]["accion"]][1]:
            raise HTTPException(404, "Esa acción no está disponible para usted.")
        return acciones[numero]

    @app.post("/encargos/{id_}/acciones/{numero}/resultado")
    def resultado(id_: int, numero: int, datos: Resultado, quien=Depends(exigir(*TODOS))):
        if quien.actor_type != "HUMANO":
            raise HTTPException(403, "Solo Odoo registra el resultado.")
        with repo.conexion(exclusiva=True) as db:
            e = db.execute("SELECT acciones FROM encargos WHERE id=? AND actor_id=?", (id_, quien.actor_id)).fetchone()
            acciones = json.loads(e["acciones"]) if e else []
            if not 0 <= numero < len(acciones):
                raise HTTPException(404, "Esa acción no existe.")
            acciones[numero].update(hecha=datos.ok, resultado=datos.detalle, aprobada_en=reloj().isoformat())
            db.execute("UPDATE encargos SET acciones=? WHERE id=?", (json.dumps(acciones, ensure_ascii=False), id_))
        return {"ok": True}
