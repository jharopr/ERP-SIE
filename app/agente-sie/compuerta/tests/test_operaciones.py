"""PC4 · Agente de Operaciones: roles firmados por Odoo, lectura por rol y escalamiento solo como solicitud."""
from fastapi.testclient import TestClient

from app.main import crear_app
from app.odoo_cliente import DependenciaNoDisponible
from app.seguridad import identificar
from test_integracion_odoo import config, firma

KPIS = {"tiempo_reposicion": {"promedio_solo_recibidas_dias": 8.7, "promedio_incluyendo_pendientes_dias": 14.8},
        "cuentas_por_cobrar": 2125.0, "cuentas_por_pagar": 3171.84, "dias_cobro": 12.2, "dias_pago": 26.4, "ciclo_caja_dias": 40.0}
EXCEPCIONES = {"excepciones": [{"codigo": "EXC-2026-0001", "estado": "Escalada al gerente", "tipo_codigo": "DIFERENCIA_FACTURA_PROVEEDOR"},
                               {"codigo": "EXC-2026-0003", "estado": "Abierta", "tipo_codigo": "ATRASO_PROVEEDOR"}]}


class OpsSimulado:
    caido = False

    def __init__(self, base):
        self.base, self.llamadas = base, []

    def __getattr__(self, nombre):
        return getattr(self.base, nombre)

    def ops(self, metodo, **kwargs):
        if self.caido:
            raise DependenciaNoDisponible("sin Odoo")
        self.llamadas.append((metodo, kwargs))
        return {"agente_kpis": dict(KPIS), "agente_excepciones": EXCEPCIONES}.get(metodo, {"metodo": metodo, **kwargs})


def preparar(entorno):
    c = config(entorno)
    fuente = OpsSimulado(entorno.odoo)
    cliente = TestClient(crear_app(c, fuente, entorno.reloj))

    def llamar(metodo, ruta, rol, agente=False, **kw):
        actor = {"VENTAS": "VEN", "GERENCIA": "GER", "ALMACEN": "ALM", "COMPRAS": "COM", "FINANZAS": "FIN"}[rol] + "-DEMO-01"
        cabeceras = {"Authorization": "Bearer " + ("privado-agente" if agente else "privado-odoo"),
                     "X-MYS-Context": firma(c, rol=rol, actor_id=actor)}
        if agente:
            cabeceras["X-Agent-Tool"] = agente
        return cliente.request(metodo, ruta, headers=cabeceras, **kw)
    return c, fuente, llamar


def test_odoo_firma_roles_de_operaciones_con_su_prefijo(entorno):
    c = config(entorno)
    assert identificar(c, "Bearer privado-odoo", None, firma(c, rol="ALMACEN", actor_id="ALM-DEMO-01")).rol == "ALMACEN"
    assert identificar(c, "Bearer privado-odoo", None, firma(c, rol="FINANZAS", actor_id="VEN-DEMO-01")) is None
    assert identificar(c, "Bearer privado-odoo", None, firma(c, rol="CONTADOR", actor_id="CON-DEMO-01")) is None


def test_cada_rol_lee_solo_lo_suyo(entorno):
    _c, fuente, llamar = preparar(entorno)
    assert llamar("GET", "/ops/reposicion?producto=radio", "ALMACEN", agente="reposicion_sugerida").status_code == 200
    assert fuente.llamadas[-1] == ("agente_reposicion", {"producto": "radio", "solo_pedir": False, "limite": 10})
    assert llamar("GET", "/ops/caja", "ALMACEN").status_code == 403
    assert llamar("GET", "/ops/rutas", "FINANZAS").status_code == 403
    assert llamar("GET", "/ops/comprobantes", "ALMACEN").status_code == 403
    assert llamar("GET", "/ops/caja?semanas=4", "FINANZAS").status_code == 200
    assert llamar("GET", "/ops/reposicion", "VENTAS").status_code == 403          # el vendedor usa el agente comercial
    assert llamar("GET", "/ops/movimientos?tipo=conteos", "ALMACEN", agente="movimientos_almacen").status_code == 200
    assert fuente.llamadas[-1] == ("agente_movimientos", {"tipo": "conteos"})
    assert llamar("GET", "/ops/movimientos", "FINANZAS").status_code == 403
    assert llamar("GET", "/ops/plazos?producto=amplificador%20black", "COMPRAS", agente="plazo_reposicion").status_code == 200
    assert fuente.llamadas[-1] == ("agente_plazo_reposicion", {"producto": "amplificador black"})
    assert llamar("GET", "/ops/plazos?producto=x", "COMPRAS").status_code == 422          # al menos 2 letras
    assert llamar("GET", "/ops/plazos?producto=BH-114", "VENTAS").status_code == 403
    assert llamar("GET", "/ops/finanzas?tipo=cobrar&texto=lucia", "FINANZAS", agente="situacion_financiera").status_code == 200
    assert fuente.llamadas[-1] == ("agente_finanzas", {"tipo": "cobrar", "texto": "lucia"})
    assert llamar("GET", "/ops/finanzas", "COMPRAS").status_code == 403                   # lo financiero es de Finanzas
    assert llamar("GET", "/ops/finanzas?tipo=pagar_ya", "FINANZAS").status_code == 422
    assert llamar("GET", "/ops/resultados?meses=3", "FINANZAS", agente="resultados_gerenciales").status_code == 200
    assert fuente.llamadas[-1] == ("agente_resultados", {"meses": 3})
    assert llamar("GET", "/ops/resultados?meses=24", "GERENCIA").status_code == 422
    assert llamar("GET", "/ops/trazabilidad?documento=B001-00000001", "FINANZAS", agente="trazabilidad_financiera").status_code == 200
    assert fuente.llamadas[-1] == ("agente_trazabilidad", {"documento": "B001-00000001"})
    assert llamar("GET", "/ops/trazabilidad?documento=x;drop", "FINANZAS").status_code == 422
    assert llamar("GET", "/ops/entrega-factura", "ALMACEN").status_code == 403
    assert llamar("GET", "/ops/simular-caja?documento=F001-00000263&dias=14", "FINANZAS", agente="simular_caja").status_code == 200
    assert fuente.llamadas[-1] == ("agente_simular_caja", {"documento": "F001-00000263", "dias": 14, "fecha": ""})
    assert llamar("GET", "/ops/simular-caja?fecha=31/12/2026", "FINANZAS").status_code == 422
    assert llamar("GET", "/ops/presupuesto?mes=2026-11", "GERENCIA", agente="presupuesto_vs_real").status_code == 200
    assert fuente.llamadas[-1] == ("agente_presupuesto", {"mes": "2026-11"})
    assert llamar("GET", "/ops/presupuesto", "ALMACEN").status_code == 403
    assert llamar("GET", "/ops/presupuesto?mes=11/2026", "FINANZAS").status_code == 422
    assert llamar("GET", "/ops/movimientos?tipo=borrar", "ALMACEN").status_code == 422   # solo lecturas conocidas


def test_indicadores_ocultan_lo_financiero_a_almacen_y_compras(entorno):
    _c, _f, llamar = preparar(entorno)
    compras = llamar("GET", "/ops/indicadores", "COMPRAS").json()
    assert "tiempo_reposicion" in compras and "cuentas_por_cobrar" not in compras and "ciclo_caja_dias" not in compras
    finanzas = llamar("GET", "/ops/indicadores", "FINANZAS").json()
    assert finanzas["cuentas_por_cobrar"] == 2125.0


def test_escalar_solo_registra_la_solicitud_y_odoo_la_sincroniza(entorno):
    _c, _f, llamar = preparar(entorno)
    r = llamar("POST", "/ops/escalamientos", "COMPRAS", agente="escalar_excepcion", json={"codigo": "EXC-2026-0003", "nota": "Urge"})
    assert r.status_code == 200 and r.json()["estado"] == "SOLICITADO"
    again = llamar("POST", "/ops/escalamientos", "COMPRAS", agente="escalar_excepcion", json={"codigo": "EXC-2026-0003"})
    assert again.json()["estado"] == "YA_SOLICITADO"
    assert llamar("POST", "/ops/escalamientos", "COMPRAS", agente="x", json={"codigo": "EXC-2026-0099"}).status_code == 404
    assert llamar("POST", "/ops/escalamientos", "GERENCIA", agente="x", json={"codigo": "EXC-2026-0003"}).status_code == 403
    assert llamar("POST", "/ops/escalamientos", "COMPRAS", agente="x", json={"codigo": "borrar todo"}).status_code == 422
    assert llamar("GET", "/ops/escalamientos", "COMPRAS", agente="x").status_code == 403   # el agente no sincroniza
    pendientes = llamar("GET", "/ops/escalamientos?pendientes=true", "COMPRAS").json()["escalamientos"]
    assert [(p["codigo"], p["nota"]) for p in pendientes] == [("EXC-2026-0003", "Urge")]
    llamar("POST", f"/ops/escalamientos/{pendientes[0]['id']}/sincronizado", "COMPRAS")
    assert llamar("GET", "/ops/escalamientos?pendientes=true", "COMPRAS").json()["escalamientos"] == []


def test_si_odoo_no_responde_no_inventa(entorno):
    _c, fuente, llamar = preparar(entorno)
    fuente.caido = True
    r = llamar("GET", "/ops/compras", "COMPRAS", agente="ordenes_compra")
    assert r.status_code == 503 and "No suponga" in r.json()["detail"]
