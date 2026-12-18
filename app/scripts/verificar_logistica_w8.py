"""Comprueba que el Agente de Logística (W8) reproduce los resultados esperados del caso
«La consola que bloquea la venta» (PROBLEMA_DE_NEGOCIO.pdf, «Resultado por agente (1/3)»). Solo lee; no cambia nada en Odoo.

    py scripts/verificar_logistica_w8.py

Lee lo mismo que la herramienta caso_abastecimiento (agente=logistica) del chat W8, con la cuenta del gerente.
Termina con código 1 si alguna cifra no coincide.
"""
import subprocess
import sys

from configurar import ROOT, leer_env

PRUEBAS = r"""
import json
u = env['res.users'].search([('login', '=', 'gerente')], limit=1)
r = env['mys.ops.api'].with_user(u).agente_abastecimiento('logistica')
print('JSON>>' + json.dumps(r, ensure_ascii=False))
"""

# codigo: (modelo, ERP, conteo, cobertura, se agota, estado, venta en riesgo)
ESPERADO = {
    'MSCA1219': ('Changan Star', 4, 3, 7.5, '2026-12-23', 'crítico', 15939),
    'MSK0545': ('Kia Rio', 7, 5, 10.0, '2026-12-26', 'crítico', 19320),
    'MST181': ('Toyota Yaris', 15, 15, 50.0, '2027-02-04', 'en riesgo', 5796),
    'MSHY099': ('Hyundai Accent', 15, 15, 90.0, '2027-03-16', 'al límite', 0),
    'MS-CA-26': ('Changan CS35', 16, 16, 240.0, None, 'sobrestock', 0),
}
TOTALES = {'stock_erp': 57, 'conteo': 54, 'diferencia': -3, 'venta_en_riesgo': 41055}

fallos = []


def comprobar(nombre, obtenido, esperado):
    ok = obtenido == esperado
    print('  %s %-46s obtenido=%s esperado=%s' % ('✓' if ok else '✗', nombre, obtenido, esperado))
    if not ok:
        fallos.append(nombre)


def main():
    import json
    sys.stdout.reconfigure(encoding='utf-8')
    r = subprocess.run(['docker', 'compose', 'exec', '-T', 'odoo', '/entrypoint.sh', 'odoo', 'shell', '-d',
                        leer_env()['ODOO_DB'], '--no-http', '--log-level=error'], input=PRUEBAS, cwd=ROOT,
                       encoding='utf-8', errors='replace', capture_output=True)
    linea = next((l for l in r.stdout.splitlines() if l.startswith('JSON>>')), None)
    if not linea:
        raise SystemExit('No se pudo leer el caso (¿está cargado? py scripts/seed_caso_abastecimiento.py)\n' + (r.stderr or r.stdout)[-1500:])
    datos = json.loads(linea[6:])['logistica']
    print('W8 · Logística · corte 15/12/2026')
    for clave, valor in TOTALES.items():
        comprobar('total %s' % clave, datos[clave], valor)
    por_codigo = {m['codigo']: m for m in datos['modelos']}
    for codigo, (modelo, erp, conteo, cobertura, agota, estado, riesgo) in ESPERADO.items():
        m = por_codigo.get(codigo)
        if not m:
            comprobar('%s presente' % modelo, None, codigo)
            continue
        comprobar('%s · stock ERP' % modelo, m['stock_erp'], erp)
        comprobar('%s · conteo' % modelo, m['conteo'], conteo)
        comprobar('%s · cobertura (días)' % modelo, m['cobertura_dias'], cobertura)
        comprobar('%s · se agota' % modelo, m['se_agota'] or None, agota)  # XML-RPC convierte None en False
        comprobar('%s · estado' % modelo, m['estado'], estado)
        comprobar('%s · venta en riesgo' % modelo, m['venta_en_riesgo'], riesgo)
    # El conteo debe seguir como ajuste pendiente: lo aplica Almacén, no el agente.
    pendientes = sorted(c for c, m in por_codigo.items() if m['ajuste_pendiente'])
    comprobar('ajustes pendientes de validar (Almacén)', pendientes, ['MSCA1219', 'MSK0545'])
    print()
    if fallos:
        raise SystemExit('FALLÓ %d comprobación(es): %s' % (len(fallos), ', '.join(fallos)))
    print('W8 OK: todas las cifras de Logística coinciden con PROBLEMA_DE_NEGOCIO.pdf')


if __name__ == '__main__':
    main()
