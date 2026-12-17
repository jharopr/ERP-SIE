"""Entender nombres, encargos de varios pasos, aprobación humana y respaldo sin IA."""
import pytest

from app.entender import Indice
from test_operaciones import preparar

ENTIDADES = [
    {"tipo": "producto", "clave": "RAD-10X", "nombre": "Autorradio Android 10 pulgadas"},
    {"tipo": "producto", "clave": "RAD-7BT", "nombre": "Autorradio Bluetooth 7 pulgadas"},
    {"tipo": "producto", "clave": "BASS-10", "nombre": "SUBWOOFER ACTIVO DE 10\" 300 RMS | 7POWER"},
    {"tipo": "producto", "clave": "BASSPRONANO", "nombre": "SUBWOOFER ACTIVO COMPACTO BASS PRO NANO | JBL"},
    {"tipo": "cliente", "clave": "CLI-1", "nombre": "Carlos Alberto Condori Mamani"},
    {"tipo": "equipo", "clave": "ACT-TRI-01", "nombre": "Trimoto carguera de reparto"},
    {"tipo": "equipo", "clave": "ACT-FUE-01", "nombre": "Fuente conmutada 7POWER tienda 1"},
    {"tipo": "equipo", "clave": "ACT-FUE-02", "nombre": "Fuente conmutada 7POWER tienda 2"},
    {"tipo": "venta", "clave": "S00345", "nombre": "Carlos Alberto Condori Mamani", "detalle": "8 × BASS-10", "pistas": "subwoofer activo"},
    {"tipo": "venta", "clave": "S00032", "nombre": "Carlos Alberto Condori Mamani", "detalle": "5 × DEH-S4250BT", "pistas": "autorradio pioneer"},
    {"tipo": "venta", "clave": "S00344", "nombre": "Ana Patricia Villanueva León", "detalle": "12 × LGY-12-4D", "pistas": "parlante"},
]
TODOS = {e["tipo"] for e in ENTIDADES}


@pytest.mark.parametrize("texto, clave", [
    ("rad 10x", "RAD-10X"), ("el RAD-10X por favor", "RAD-10X"), ("rad10x", "RAD-10X"),
    ("autorradio bluetooth", "RAD-7BT"), ("la radio de 7 pulgadas", "RAD-7BT"), ("sub jbl", "BASSPRONANO"),
    ("la moto", "ACT-TRI-01"), ("trimto", "ACT-TRI-01"), ("villanueba", "S00344"), ("pedido de ana patricia", "S00344"), ("s00345", "S00345"),
])
def test_entiende_nombres_incompletos_y_con_errores(texto, clave):
    r = Indice(ENTIDADES).resolver(texto, TODOS)
    assert r["estado"] == "claro" and r["elegido"]["clave"] == clave, r


def test_si_hay_varios_pregunta_con_opciones():
    i = Indice(ENTIDADES)
    r = i.resolver("condori", {"venta"})
    assert r["estado"] == "elegir" and {o["codigo"] for o in r["opciones"]} == {"S00345", "S00032"}
    assert all("Condori" in o["etiqueta"] for o in r["opciones"])
    assert i.resolver("subwoofer", {"producto"})["coincidencias"] == 2
    assert i.resolver("fuente", {"equipo"})["estado"] == "elegir"
    # La respuesta del botón lleva el código, así que la segunda vez queda claro.
    assert i.resolver(r["opciones"][0]["etiqueta"], {"venta"})["estado"] == "claro"


def test_si_no_existe_no_inventa():
    r = Indice(ENTIDADES).resolver("refrigeradora industrial", TODOS)
    assert r["estado"] == "nada" and r["opciones"] == []


ENTREGA = {"venta": "S00345", "cliente": "Carlos Condori", "total": 3200.0, "modalidad": "domicilio", "distrito": "Rímac", "entregada": False,
           "entregas": [{"id": 7, "entrega": "WH/OUT/7", "reservada": True, "en_ruta": False, "peso_kg": 72.0, "volumen_m3": .48,
                         "lineas": [{"sku": "BASS-10", "nombre": "Subwoofer", "pedido": 8, "reservado": 8, "disponible_libre": 29}]}],
           "recorrido": {"paradas": [{"n": 1, "piso": 2, "items": [{"ubicacion": "C-09-2"}]}], "metros": 55.2, "minutos": 2.1},
           "vehiculo": {"capacidad_kg": 250, "capacidad_m3": 1.2}}


def con_datos(entorno, **cambios):
    c, fuente, llamar = preparar(entorno)
    datos = {"agente_indice": {"entidades": ENTIDADES}, "agente_entrega": ENTREGA,
             "agente_mantenimiento": {"equipos": [{"activo": "Trimoto", "disponible": True, "motivo": "Al día."}]},
             "agente_excepciones": {"excepciones": [{"codigo": "EXC-2026-0003", "estado": "Abierta", "tipo": "Atraso", "prioridad": "alta"}]},
             "agente_compras": {"ordenes": []}, "agente_rutas": {"hojas": [], "entregas_listas_sin_ruta": 2}, **cambios}
    base = fuente.ops

    def ops(metodo, **kw):
        base(metodo, **kw)
        return datos.get(metodo, {"metodo": metodo, **kw})
    fuente.ops = ops
    return fuente, llamar


def test_un_encargo_encadena_pasos_y_propone_sin_ejecutar(entorno):
    fuente, llamar = con_datos(entorno)
    r = llamar("GET", "/encargos/ejecutar?objetivo=PREPARAR_ENTREGA&sobre=s00345", "ALMACEN", agente="hacer_encargo").json()
    assert "lista para salir a Rímac" in r["conclusion"] and len(r["pasos"]) == 5
    assert [m for m, _k in fuente.llamadas][-2:] == ["agente_entrega", "agente_mantenimiento"]
    e = llamar("GET", "/interaccion?desde=0", "ALMACEN").json()["encargo"]
    assert [a["accion"] for a in e["acciones"]] == ["ver_gemelo", "planificar_reparto", "abrir_venta"]
    ruta = f"/encargos/{e['encargo']}/acciones/1"
    assert llamar("GET", ruta, "ALMACEN", agente="x").status_code == 403           # el agente no aprueba
    assert llamar("GET", ruta, "GERENCIA").status_code == 404                      # nadie aprueba lo propuesto a otro
    assert llamar("GET", ruta, "ALMACEN").json()["accion"] == "planificar_reparto"
    assert llamar("POST", ruta + "/resultado", "ALMACEN", json={"ok": True, "detalle": "1 hoja"}).status_code == 200
    vistos = llamar("GET", "/encargos", "GERENCIA", agente="encargos_recientes").json()["encargos"]
    assert vistos[0]["acciones"][1]["hecha"] is True and llamar("GET", "/encargos", "COMPRAS").json()["encargos"] == []


def test_cambia_de_plan_segun_lo_que_encuentra(entorno):
    _f, llamar = con_datos(entorno, agente_mantenimiento={"equipos": [{"activo": "Trimoto", "disponible": False, "motivo": "Preventivo vencido."}]})
    r = llamar("GET", "/encargos/ejecutar?objetivo=PREPARAR_ENTREGA&sobre=s00345", "ALMACEN").json()
    assert "no puede salir" in r["conclusion"] and not any("Planificar" in a for a in r["acciones_propuestas"])
    vieja = {**ENTREGA, "entregas": [{**ENTREGA["entregas"][0], "en_ruta": "RUTA/1", "ruta_id": 5, "ruta_fecha": "2026-12-12", "ruta_atrasada": True}]}
    _f, llamar = con_datos(entorno, agente_entrega=vieja)
    r = llamar("GET", "/encargos/ejecutar?objetivo=PREPARAR_ENTREGA&sobre=s00345", "ALMACEN").json()
    assert "sigue pendiente" in r["conclusion"] and any("hoja de ruta" in a for a in r["acciones_propuestas"])
    sin_stock = {**ENTREGA, "recorrido": None, "entregas": [{**ENTREGA["entregas"][0], "lineas": [
        {"sku": "BASS-10", "nombre": "Subwoofer", "pedido": 8, "reservado": 2, "disponible_libre": 0}]}]}
    _f, llamar = con_datos(entorno, agente_entrega=sin_stock)
    r = llamar("GET", "/encargos/ejecutar?objetivo=PREPARAR_ENTREGA&sobre=s00345", "GERENCIA").json()
    assert "falta stock" in r["conclusion"] and any(p["que"] == "Buscar compras en camino" for p in r["pasos"])
    assert any("compra en borrador" in a for a in r["acciones_propuestas"])


def test_encargo_ambiguo_devuelve_opciones_y_respeta_roles(entorno):
    _f, llamar = con_datos(entorno)
    r = llamar("GET", "/encargos/ejecutar?objetivo=PREPARAR_ENTREGA&sobre=condori", "ALMACEN", agente="hacer_encargo").json()
    assert r["necesita_elegir"] and len(r["opciones"]) == 2
    assert len(llamar("GET", "/interaccion?desde=0", "ALMACEN").json()["opciones"]) == 2
    assert llamar("GET", "/encargos/ejecutar?objetivo=CERRAR_VENTA&sobre=s00345", "ALMACEN").status_code == 403
    assert llamar("GET", "/encargos/ejecutar?objetivo=BORRAR&sobre=x", "GERENCIA").status_code == 422
    assert llamar("GET", "/ops/mantenimiento?activo=fuente", "ALMACEN").json()["necesita_elegir"]
    assert llamar("GET", "/ops/factura?venta=ana+villanueva", "FINANZAS").json()["venta"] == "S00344"


def test_respaldo_sin_ia(entorno):
    _f, llamar = con_datos(entorno)

    def preguntar(texto, rol="ALMACEN", **kw):
        return llamar("POST", "/sin-ia", rol, json={"texto": texto}, **kw)
    assert preguntar("¿La trimoto puede salir hoy?").json()["texto"] == "Trimoto: disponible. Al día."
    assert "lista para salir" in preguntar("prepara la entrega s00345").json()["texto"]
    assert "¿Cuál" in preguntar("prepara el pedido de Condori").json()["texto"]
    assert "entregas sin ruta" in preguntar("¿qué tengo que hacer hoy?").json()["texto"]
    assert "no corresponde a su rol" in preguntar("¿ya puedo facturar la s00345?").json()["texto"]
    assert preguntar("hola", agente="x").status_code == 403


def test_si_odoo_cae_el_encargo_lo_dice(entorno):
    fuente, llamar = preparar(entorno)[1:]
    fuente.caido = True
    assert llamar("GET", "/encargos/ejecutar?objetivo=REVISAR_DIA", "GERENCIA").status_code == 503
    assert llamar("GET", "/entender?texto=trimoto", "ALMACEN").status_code == 503
