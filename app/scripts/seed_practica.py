"""Carga los escenarios de práctica para la defensa individual (datos sintéticos, aparte del caso del video).

    python scripts/seed_practica.py                  respalda la base y luego carga la práctica
    python scripts/seed_practica.py --sin-respaldo   solo carga la práctica

Practicar el caso cambia la base que se usa en el video. Antes de grabar, volver al respaldo con:
    python scripts/restaurar.py backups/<carpeta que imprime este script>
"""
import subprocess
import sys

from configurar import ROOT, leer_env


def main():
    env = leer_env()
    if '--sin-respaldo' not in sys.argv:
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'backup.py')], cwd=ROOT, check=True)
    script = (ROOT / 'odoo' / 'seed_practica.py').read_text(encoding='utf-8')
    r = subprocess.run(['docker', 'compose', 'run', '--rm', '--no-deps', '-T', 'odoo', 'shell', '-d', env['ODOO_DB'],
                        '--no-http', '--log-level=error'], cwd=ROOT, input=script, text=True, capture_output=True,
                       encoding='utf-8', errors='replace')
    salida = [l for l in r.stdout.splitlines() if l.startswith('[PR]')]
    print('\n'.join(salida))
    if r.returncode or not any('listos' in l for l in salida):
        print(r.stderr[-3000:] or r.stdout[-3000:])
        raise SystemExit('No se pudieron cargar los escenarios de práctica.')
    print('Antes de grabar el video: python scripts/restaurar.py <carpeta del respaldo de arriba>')


if __name__ == '__main__':
    main()
