"""Agente de Operaciones (PC4): abastecimiento, almacén, despacho y finanzas operativas.

Todos los GET leen cifras calculadas por Odoo (mys.ops.api) con el usuario técnico de solo lectura.
El único POST registra una SOLICITUD de escalamiento en la compuerta; Odoo la recoge, crea la tarea y el correo
al gerente. El agente nunca aprueba, paga, recibe ni cambia documentos.

Permisos por rol (sale del contexto firmado por Odoo, nunca del cuerpo):
  reposición / plazos / ubic. . ALMACEN, COMPRAS, GERENCIA
  compras / comprobantes ...... COMPRAS, FINANZAS, GERENCIA (+ ALMACEN para compras por recibir)
  rutas ....................... ALMACEN, GERENCIA
  movimientos de almacén ...... ALMACEN, COMPRAS, GERENCIA
  caja / situación financiera . FINANZAS, GERENCIA
  indicadores / excepciones ... todos los de operaciones (Odoo recorta lo financiero si no corresponde)
"""
from __future__ import annotations

import re

from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .odoo_cliente import DependenciaNoDisponible

OPS = ("ALMACEN", "COMPRAS", "FINANZAS", "GERENCIA")
FINANCIERO = ("cuentas_por_cobrar", "cuentas_por_pagar", "dias_cobro", "dias_pago", "ciclo_caja_dias")


class SolicitudEscalamiento(BaseModel):
    codigo: str = Field(pattern=r"^EXC-\d{4}-\d{4}$")
    nota: str = Field(default="", max_length=400)


def registrar_operaciones(app, config, repo, exigir, fuente, huella_agente, reloj):
    with repo.conexion() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS escalamientos_ops(
                        id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT NOT NULL, nota TEXT, actor_id TEXT NOT NULL,
                        actor_type TEXT NOT NULL, rol TEXT NOT NULL, creado TEXT NOT NULL, sincronizado TEXT)""")

    def leer(request, quien, metodo, clave, **kwargs):
        if not hasattr(fuente, "ops"):
            raise HTTPException(503, "Las operaciones requieren Odoo.")
        try:
            datos = fuente.ops(metodo, **kwargs)
        except DependenciaNoDisponible:
            raise HTTPException(503, "Odoo no responde; no se pudo leer la información. No suponga datos.")
        huella_agente(request, quien, clave.encode(), None)
        return datos

    @app.get("/ops/reposicion")
    def reposicion(request: Request, producto: str = Query(default="", max_length=80), solo_pedir: bool = False,
                   limite: int = Query(default=10, ge=1, le=30), quien=Depends(exigir("ALMACEN", "COMPRAS", "GERENCIA"))):
        return leer(request, quien, "agente_reposicion", f"{producto}|{solo_pedir}|{limite}",
                    producto=producto, solo_pedir=solo_pedir, limite=limite)

    @app.get("/ops/plazos")
    def plazos(request: Request, producto: str = Query(min_length=2, max_length=80),
               quien=Depends(exigir("ALMACEN", "COMPRAS", "GERENCIA"))):
        return leer(request, quien, "agente_plazo_reposicion", producto, producto=producto)

    @app.get("/ops/compras")
    def compras(request: Request, estado: str = Query(default="abiertas", pattern="^(abiertas|atrasadas|todas|borrador)$"),
                sobre: str = Query(default="", max_length=80), quien=Depends(exigir(*OPS))):
        if not sobre.strip():
            return leer(request, quien, "agente_compras", estado, estado=estado)
        elegido, duda = app.state.identificar_uno(quien, sobre, "compra", "proveedor", "producto")
        if duda:
            return duda
        # Se busca en todas: quien pregunta por una compra concreta la quiere ver aunque ya esté cerrada.
        ordenes = leer(request, quien, "agente_compras", sobre, estado="todas", limite=40)["ordenes"]
        calza = {"compra": lambda o: o["oc"] == elegido["clave"], "proveedor": lambda o: o["proveedor"] == elegido["nombre"],
                 "producto": lambda o: any(l["sku"] == elegido["clave"] for l in o["lineas"])}[elegido["tipo"]]
        return {"sobre": elegido["nombre"], "ordenes": [o for o in ordenes if calza(o)]}

    @app.get("/ops/comprobantes")
    def comprobantes(request: Request, texto: str = Query(default="", max_length=80),
                     quien=Depends(exigir("COMPRAS", "FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_comprobantes", texto, texto=texto)

    @app.get("/ops/ubicacion")
    def ubicacion(request: Request, producto: str = Query(min_length=2, max_length=80),
                  quien=Depends(exigir("ALMACEN", "COMPRAS", "GERENCIA"))):
        elegido, duda = app.state.identificar_uno(quien, producto, "producto")
        if duda:
            return duda
        datos = leer(request, quien, "agente_ubicacion", elegido["clave"], producto=elegido["clave"])
        return {**datos, "productos": [p for p in datos.get("productos", []) if p["sku"] == elegido["clave"]]}

    @app.get("/ops/rutas")
    def rutas(request: Request, fecha: str = Query(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
              quien=Depends(exigir("ALMACEN", "GERENCIA"))):
        return leer(request, quien, "agente_rutas", fecha, fecha=fecha or False)

    @app.get("/ops/movimientos")
    def movimientos(request: Request, tipo: str = Query(default="todos", pattern="^(todos|recepciones|despachos|conteos)$"),
                    quien=Depends(exigir("ALMACEN", "COMPRAS", "GERENCIA"))):
        return leer(request, quien, "agente_movimientos", tipo, tipo=tipo)

    @app.get("/ops/finanzas")
    def finanzas(request: Request, tipo: str = Query(default="todo", pattern="^(todo|cobrar|pagar|bancos)$"),
                 texto: str = Query(default="", max_length=80), quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_finanzas", f"{tipo}|{texto}", tipo=tipo, texto=texto)

    @app.get("/ops/resultados")
    def resultados(request: Request, meses: int = Query(default=1, ge=1, le=6), quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_resultados", str(meses), meses=meses)

    @app.get("/ops/trazabilidad")
    def trazabilidad(request: Request, documento: str = Query(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9 /\-]+$"),
                     quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_trazabilidad", documento, documento=documento)

    @app.get("/ops/entrega-factura")
    def entrega_factura(request: Request, dias: int = Query(default=90, ge=7, le=365), quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_entrega_factura", str(dias), dias=dias)

    @app.get("/ops/simular-caja")
    def simular_caja(request: Request, documento: str = Query(default="", max_length=40, pattern=r"^[A-Za-z0-9 /\-]*$"),
                     dias: int = Query(default=0, ge=-120, le=120), fecha: str = Query(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
                     quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_simular_caja", f"{documento}|{dias}|{fecha}", documento=documento, dias=dias, fecha=fecha)

    @app.get("/ops/presupuesto")
    def presupuesto(request: Request, mes: str = Query(default="", pattern=r"^(\d{4}-\d{2})?$"),
                    quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_presupuesto", mes or "actual", mes=mes)

    @app.get("/ops/caja")
    def caja(request: Request, semanas: int = Query(default=6, ge=1, le=12), quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        return leer(request, quien, "agente_caja", str(semanas), semanas=semanas)

    @app.get("/ops/indicadores")
    def indicadores(request: Request, quien=Depends(exigir(*OPS))):
        datos = leer(request, quien, "agente_kpis", "kpis")
        if quien.rol not in ("FINANZAS", "GERENCIA"):
            for clave in FINANCIERO:
                datos.pop(clave, None)
        return datos

    @app.get("/ops/excepciones")
    def excepciones(request: Request, estado: str = Query(default="abiertas", pattern="^(abiertas|todas)$"),
                    quien=Depends(exigir(*OPS))):
        return leer(request, quien, "agente_excepciones", estado, estado=estado)

    @app.get("/ops/caso")
    def caso(request: Request, codigo: str = Query(default="", max_length=80), quien=Depends(exigir(*OPS))):
        if codigo.strip():
            elegido, duda = app.state.identificar_uno(quien, codigo, "caso")
            if duda:
                return duda
            codigo = elegido["clave"]
        return leer(request, quien, "agente_caso", codigo, codigo=codigo)

    @app.get("/ops/mantenimiento")
    def mantenimiento(request: Request, activo: str = Query(default="", max_length=60),
                      quien=Depends(exigir("ALMACEN", "GERENCIA", "COMPRAS"))):
        if activo.strip():
            elegido, duda = app.state.identificar_uno(quien, activo, "equipo")
            if duda:
                return duda
            activo = elegido["clave"]
        return leer(request, quien, "agente_mantenimiento", activo, activo=activo)

    @app.get("/ops/factura")
    def factura(request: Request, venta: str = Query(min_length=2, max_length=80), quien=Depends(exigir("FINANZAS", "GERENCIA"))):
        elegido, duda = app.state.identificar_uno(quien, venta, "venta")
        if duda:
            return duda
        venta = elegido["clave"]
        return leer(request, quien, "agente_factura", venta, venta=venta)

    # Caso del examen final «La consola que bloquea la venta»: cada rol lee la parte que le corresponde.
    VISTA_CASO = {"VENTAS": "comercial", "ALMACEN": "logistica", "COMPRAS": "operaciones", "FINANZAS": "finanzas"}

    @app.get("/ops/abastecimiento")
    def abastecimiento(request: Request, agente: str = Query(default="", pattern="^(comercial|logistica|operaciones|finanzas|ceo)?$"),
                       quien=Depends(exigir("VENTAS", "ALMACEN", "COMPRAS", "FINANZAS", "GERENCIA"))):
        if quien.rol != "GERENCIA":
            propio = VISTA_CASO[quien.rol]
            if agente and agente != propio:
                raise HTTPException(403, f"Su rol solo puede ver la parte «{propio}» del caso.")
            agente = propio
        return leer(request, quien, "agente_abastecimiento", agente or "todo", agente=agente)

    @app.post("/ops/escalamientos")
    async def escalar(datos: SolicitudEscalamiento, request: Request, quien=Depends(exigir("ALMACEN", "COMPRAS", "FINANZAS"))):
        """Solo registra la solicitud; Odoo crea la tarea y el correo al gerente al sincronizar."""
        abiertas = leer(request, quien, "agente_excepciones", datos.codigo, estado="abiertas")["excepciones"]
        exc = next((e for e in abiertas if e["codigo"] == datos.codigo), None)
        if not exc:
            raise HTTPException(404, "No hay una excepción abierta con ese código.")
        nota = re.sub(r"\s+", " ", datos.nota).strip()
        with repo.conexion(exclusiva=True) as db:
            previa = db.execute("SELECT id FROM escalamientos_ops WHERE codigo=? AND sincronizado IS NULL", (datos.codigo,)).fetchone()
            if previa:
                return {"codigo": datos.codigo, "estado": "YA_SOLICITADO", "mensaje": "El escalamiento ya estaba pedido."}
            db.execute("INSERT INTO escalamientos_ops(codigo, nota, actor_id, actor_type, rol, creado) VALUES(?,?,?,?,?,?)",
                       (datos.codigo, nota, quien.actor_id, quien.actor_type, quien.rol, reloj().isoformat()))
        return {"codigo": datos.codigo, "estado": "SOLICITADO", "ya_estaba_escalada": exc["estado"].startswith("Escalada"),
                "mensaje": "Solicitud registrada. Odoo avisará al gerente (tarea y correo). El gerente decide con su motivo."}

    @app.get("/ops/escalamientos")
    def escalamientos(pendientes: bool = True, quien=Depends(exigir(*OPS))):
        if quien.actor_type != "HUMANO":
            raise HTTPException(403, "Solo Odoo sincroniza escalamientos.")
        with repo.conexion() as db:
            filas = db.execute("SELECT id, codigo, nota, actor_id, creado FROM escalamientos_ops"
                               + (" WHERE sincronizado IS NULL" if pendientes else "") + " ORDER BY id").fetchall()
        return {"escalamientos": [dict(f) for f in filas]}

    @app.post("/ops/escalamientos/{id_}/sincronizado")
    def sincronizado(id_: int, quien=Depends(exigir(*OPS))):
        if quien.actor_type != "HUMANO":
            raise HTTPException(403, "Solo Odoo sincroniza escalamientos.")
        with repo.conexion(exclusiva=True) as db:
            db.execute("UPDATE escalamientos_ops SET sincronizado=? WHERE id=? AND sincronizado IS NULL", (reloj().isoformat(), id_))
        return {"ok": True}
