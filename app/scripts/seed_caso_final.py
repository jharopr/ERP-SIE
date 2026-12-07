"""Carga (o reinicia) el escenario del examen final: equipos de la PC3 y casos integrados.

    python scripts/seed_caso_final.py              idempotente; lo llama scripts/iniciar.py
    python scripts/seed_caso_final.py --reiniciar  vuelve los casos al evento inicial (solo si aún no hubo entrega)
"""
import subprocess
import sys

from configurar import ROOT, leer_env


def main():
    env = leer_env()
    script = (ROOT / 'odoo' / 'seed_caso_final.py').read_text(encoding='utf-8')
    if '--reiniciar' in sys.argv:
        script = 'REINICIAR = True\n' + script
    r = subprocess.run(['docker', 'compose', 'run', '--rm', '--no-deps', '-T', 'odoo', 'shell', '-d', env['ODOO_DB'],
                        '--no-http', '--log-level=error'], cwd=ROOT, input=script, text=True, capture_output=True,
                       encoding='utf-8', errors='replace')
    salida = [l for l in r.stdout.splitlines() if l.startswith('[EF]')]
    print('\n'.join(salida))
    if r.returncode or not any('listo' in l for l in salida):
        print(r.stderr[-3000:] or r.stdout[-3000:])
        raise SystemExit('No se pudo cargar el escenario del examen final.')


if __name__ == '__main__':
    main()
