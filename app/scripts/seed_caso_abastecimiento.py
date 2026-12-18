"""Carga el caso del examen final «La consola que bloquea la venta» (datos de app/datos/caso_abastecimiento).

    python scripts/seed_caso_abastecimiento.py              idempotente; lo llama scripts/iniciar.py
    python scripts/seed_caso_abastecimiento.py --reiniciar  vuelve ventas, stock y conteo al 15/12/2026

Los CSV se generan con `python datos/caso_abastecimiento/generar_datos.py` (solo si cambian las reglas).
"""
import csv
import hashlib
import json
import subprocess
import sys

from configurar import ROOT, leer_env

DATOS = ROOT / 'datos' / 'caso_abastecimiento'
ARCHIVOS = ['productos.csv', 'pantallas.csv', 'ventas.csv', 'stock.csv', 'kardex.csv', 'cobros.csv', 'caso.json']


def leer_datos():
    faltan = [a for a in ARCHIVOS if not (DATOS / a).is_file()]
    if faltan:
        raise SystemExit('Faltan datos del caso (%s): ejecute python datos/caso_abastecimiento/generar_datos.py' % ', '.join(faltan))
    h = hashlib.sha256()
    datos = {}
    for a in ARCHIVOS:
        crudo = (DATOS / a).read_bytes()
        h.update(crudo)
        texto = crudo.decode('utf-8')
        datos[a.split('.')[0]] = json.loads(texto) if a.endswith('.json') else list(csv.DictReader(texto.splitlines()))
    datos['huella'] = h.hexdigest()
    return datos


def main():
    env = leer_env()
    datos = leer_datos()
    script = 'import json\nDATOS = json.loads(%r)\n' % json.dumps(datos, ensure_ascii=False)
    if '--reiniciar' in sys.argv:
        script += 'REINICIAR = True\n'
    script += (ROOT / 'odoo' / 'seed_caso_abastecimiento.py').read_text(encoding='utf-8')
    r = subprocess.run(['docker', 'compose', 'run', '--rm', '--no-deps', '-T', 'odoo', 'shell', '-d', env['ODOO_DB'],
                        '--no-http', '--log-level=error'], cwd=ROOT, input=script, text=True, capture_output=True,
                       encoding='utf-8', errors='replace')
    salida = [l for l in r.stdout.splitlines() if l.startswith('[ABAST]')]
    print('\n'.join(salida))
    if r.returncode or not any('listo' in l or 'ATENCIÓN' in l for l in salida):
        print(r.stderr[-3000:] or r.stdout[-3000:])
        raise SystemExit('No se pudo cargar el caso de abastecimiento.')


if __name__ == '__main__':
    main()
