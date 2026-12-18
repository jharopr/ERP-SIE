"""Deja el sistema listo antes de exponer y mide cuánto tarda cada parte.

    python scripts/calentar.py            # pantallas, gemelo y un mensaje a cada agente
    python scripts/calentar.py --sin-ia   # lo mismo sin gastar cuota del modelo

Después de reiniciar, el primer uso es lento: Odoo y n8n cargan sus módulos en ese momento. Este script paga esa
espera. Solo consulta; no crea ni cambia documentos (los agentes guardan su encargo en la bitácora).
"""
import http.cookiejar
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from configurar import leer_env  # noqa: E402

BASE = "http://127.0.0.1:8088"      # no «localhost»: en Windows prueba IPv6 primero y suma unos 2 s
MENSAJES = [("almacen01", "logistica", "¿la moto puede salir hoy?"), ("vendedor01", "comercial", "¿qué tienen de subwoofer jbl?"),
            ("compras01", "operaciones", "¿qué hay que reponer?"),
            ("contador01", "finanzas", "Explícame el cierre de cajas del 15/12: cuánto difiere y por qué."),
            ("gerente", "ceo", "¿qué pasa hoy en la empresa?")]


class Sesion:
    def __init__(self, db, usuario):
        self.web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.pedir("/web/session/authenticate", db=db, login=usuario, password=usuario)

    def pedir(self, ruta, **params):
        pedido = urllib.request.Request(BASE + ruta, data=json.dumps({"jsonrpc": "2.0", "params": params}).encode(),
                                        headers={"Content-Type": "application/json"})
        r = json.load(self.web.open(pedido, timeout=120))
        if "error" in r:
            raise RuntimeError(r["error"]["data"]["message"])
        return r["result"]


def main():
    for salida in (sys.stdout, sys.stderr):
        salida.reconfigure(encoding="utf-8", errors="replace")
    db, con_ia, fallos = leer_env().get("ODOO_DB", "mys_demo"), "--sin-ia" not in sys.argv, 0

    def medir(nombre, hacer):
        nonlocal fallos
        t = time.perf_counter()
        try:
            detalle, bien = hacer() or "", True
        except Exception as exc:  # noqa: BLE001 - se informa y se sigue con lo demás
            detalle, bien = str(exc), False
            fallos += 1
        print(f"{'ok   ' if bien else 'FALLA'} {time.perf_counter() - t:6.1f} s  {nombre}  {detalle[:90]}")

    for usuario, agente, texto in MENSAJES:
        caja = {}
        medir(f"entrar como {usuario}", lambda: caja.update(s=Sesion(db, usuario)))
        if "s" not in caja:
            continue
        medir("  sesión y rol", lambda: caja["s"].pedir("/mys/session")["agent"]["message"])
        medir("  centro de agentes", lambda: caja["s"].pedir("/mys/agent/centro", agente=agente) and "")
        if usuario in ("almacen01", "compras01", "gerente"):
            medir("  gemelo digital", lambda: caja["s"].pedir("/mys/gemelo") and "")
        if usuario == "gerente":
            medir("  caso de abastecimiento", lambda: caja["s"].pedir("/mys/caso") and "")
        if con_ia:
            def hablar():
                for intento in range(5):      # n8n tarda hasta un minuto en publicar sus flujos al arrancar
                    r = caja["s"].pedir("/mys/agent/chat", message=texto, agente=agente)
                    if r.get("code") != "AGENTE_NO_RESPONDE":
                        break
                    time.sleep(15)
                if not r.get("ok"):
                    raise RuntimeError(r.get("message", "sin respuesta"))
                return ("[SIN IA: " + r["aviso"] + "] " if r.get("sin_ia") else "") + r["message"].replace("\n", " ")
            medir(f"  agente {agente}", hablar)
    print("Listo para exponer." if not fallos else f"{fallos} parte(s) fallaron: revíselas antes de exponer.")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
