"""Prueba el centro contra la demo instalada sin consumir IA ni confirmar cambios."""
import subprocess
from configurar import ROOT, leer_env

PRUEBAS = """
from odoo.exceptions import AccessError
from uuid import uuid4

cuentas = dict(ceo='gerente', comercial='vendedor01', operaciones='compras01',
               logistica='almacen01', finanzas='contador01')
def hilos(agente):
    u = env['res.users'].search([('login', '=', cuentas[agente])], limit=1)
    assert u, cuentas[agente]
    return env['mys.ia.hilo'].with_user(u)

def denegado(consulta):
    try:
        consulta()
    except AccessError:
        return
    raise AssertionError('Se aceptó una consulta sin permisos')

for agente in cuentas:
    modelo = hilos(agente)
    for otro in cuentas:
        if agente != 'ceo' and agente != otro:
            denegado(lambda: modelo._panel(otro))
        else:
            assert len(modelo._panel(otro, 90)['tarjetas']) >= 4
    panel = modelo._panel(agente, 90)
    # Sin caso de reposición abierto, el CEO no toma otro caso por defecto: sugiere el problema del gerente.
    abierto = env['mys.caso'].sudo().search_count([('tipo', '=', 'abastecimiento'), ('estado', '!=', 'cerrado')])
    if agente == 'ceo' and not abierto:
        from odoo.addons.mys_erp.models.centro import PROBLEMA_GERENTE
        assert panel['sugerencia'] == PROBLEMA_GERENTE and not panel['contexto'], panel['sugerencia']
    else:
        assert panel['sugerencia'] and panel['contexto']
    pregunta = panel['sugerencia']
    datos = modelo._panel(agente, 90, panel['contexto'], texto=pregunta)
    clave = modelo._guardar(agente, None, pregunta, 'Prueba privada', datos, uuid4().hex)
    recuperado = modelo._panel(agente, conversation=clave)
    assert recuperado['mensajes'][0]['text'] == pregunta
    assert recuperado['mensajes'][1]['text'] == 'Prueba privada'
    assert recuperado['mensajes'][1]['fuentes']
    denegado(lambda: hilos('ceo')._panel('comercial' if agente == 'ceo' else 'ceo', conversation=clave))
    if agente != 'ceo':
        denegado(lambda: hilos('ceo')._panel(agente, conversation=clave))
        denegado(lambda: modelo._panel(agente, contexto={'model':'res.users', 'id':1}))
    print('OK', agente)
ceo = hilos('ceo')
casos = ceo._panel('ceo')['casos']
if len(casos) > 1:
    preguntas = [ceo._panel('ceo', contexto={'model':'mys.caso','id':c['id']})['sugerencia'] for c in casos[:2]]
    assert preguntas[0] != preguntas[1]
    for area in cuentas:
        centro = ceo._panel(area, contexto={'model':'mys.caso', 'id':casos[0]['id']}, texto='Explica el caso')
        assert centro['caso']['id'] == casos[0]['id']
env.cr.rollback()
print('CENTRO OK')
"""


if __name__ == '__main__':
    resultado = subprocess.run(['docker', 'compose', 'exec', '-T', 'odoo', '/entrypoint.sh', 'odoo',
                                'shell', '-d', leer_env()['ODOO_DB'], '--no-http', '--log-level=error'],
                               input=PRUEBAS, cwd=ROOT, encoding='utf-8', capture_output=True)
    print(resultado.stdout)
    if resultado.returncode or 'CENTRO OK' not in resultado.stdout:
        raise SystemExit(resultado.stderr[-1800:] or 'No se completó la validación.')
