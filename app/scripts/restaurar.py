"""Vuelve la demo a un respaldo hecho con scripts/backup.py (por ejemplo, antes de grabar el video).

    python scripts/restaurar.py backups/20261212T150000Z

Reemplaza la base de Odoo, sus adjuntos y la base de la compuerta. Los flujos de n8n no se tocan: se generan
desde el código y se importan con importar_n8n.py. Verifica las sumas SHA-256 antes de borrar nada.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from configurar import ROOT, leer_env


def compose(*args, **kwargs):
    return subprocess.run(['docker', 'compose', *args], cwd=ROOT, check=True, **kwargs)


def volumen(servicio, destino):
    contenedor = compose('ps', '-a', '-q', servicio, capture_output=True, text=True).stdout.strip()
    datos = json.loads(subprocess.check_output(['docker', 'inspect', contenedor], text=True))[0]
    return next(m['Name'] for m in datos['Mounts'] if m['Destination'] == destino)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    origen = Path(sys.argv[1])
    origen = origen if origen.is_absolute() else ROOT / origen
    sumas = json.loads((origen / 'sha256.json').read_text(encoding='utf-8'))
    for nombre in ('odoo.dump', 'odoo.tar.gz', 'compuerta.tar.gz'):
        if hashlib.sha256((origen / nombre).read_bytes()).hexdigest() != sumas.get(nombre):
            raise SystemExit('El respaldo está incompleto o alterado: ' + nombre)
    env = leer_env()
    usuario, base = env['POSTGRES_USER'], env['ODOO_DB']
    compose('stop', 'odoo', 'compuerta', 'n8n')
    try:
        compose('exec', '-T', 'db', 'dropdb', '-U', usuario, '--if-exists', '--force', base)
        compose('exec', '-T', 'db', 'createdb', '-U', usuario, '-O', usuario, base)
        with (origen / 'odoo.dump').open('rb') as dump:
            compose('exec', '-T', 'db', 'pg_restore', '-U', usuario, '-d', base, '--no-owner', stdin=dump)
        for servicio, destino in [('odoo', '/var/lib/odoo'), ('compuerta', '/data')]:
            subprocess.run(['docker', 'run', '--rm', '--network', 'none', '-v', volumen(servicio, destino) + ':/target',
                            '-v', str(origen) + ':/backup:ro', 'alpine:3.21', 'sh', '-c',
                            'rm -rf /target/* /target/.[!.]* && tar -xzf /backup/%s.tar.gz -C /target' % servicio], check=True)
    finally:
        compose('start', 'odoo', 'compuerta', 'n8n')
    print('Demo restaurada desde ' + str(origen) + '. Recargue el navegador con Ctrl+F5.')


if __name__ == '__main__':
    main()
