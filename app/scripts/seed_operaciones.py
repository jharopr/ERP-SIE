"""Carga el escenario PC4 (abastecimiento, almacén, despacho y finanzas) en la base Odoo existente.

Idempotente: si ya está cargado, solo completa lo que falte. Lo llama scripts/iniciar.py; también se puede
ejecutar solo:  python scripts/seed_operaciones.py
"""
import subprocess
import sys

from configurar import ROOT, leer_env


def main():
    env = leer_env()
    script = (ROOT / 'odoo' / 'seed_operaciones.py').read_text(encoding='utf-8')
    r = subprocess.run(['docker', 'compose', 'run', '--rm', '--no-deps', '-T', 'odoo', 'shell', '-d', env['ODOO_DB'],
                        '--no-http', '--log-level=error'], cwd=ROOT, input=script, text=True, capture_output=True,
                       encoding='utf-8', errors='replace')
    salida = [l for l in r.stdout.splitlines() if l.startswith('[PC4]')]
    print('\n'.join(salida))
    if r.returncode or not any('Escenario PC4 listo' in l for l in salida):
        print(r.stderr[-4000:])
        raise SystemExit('No se pudo cargar el escenario PC4; la base quedó como estaba (transacción revertida).')


if __name__ == '__main__':
    sys.exit(main())
