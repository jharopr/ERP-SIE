"""Arma GE703_EF_Agentes_G7_MYS.zip (examen final): agentes, orquestador, datos de prueba, evidencias y guía.

    python scripts/empaquetar_ef.py

Nunca incluye .env, respaldos, cachés ni dependencias descargadas. Verifica al final que no se haya colado un secreto.
"""
import pathlib
import re
import zipfile

RAIZ = pathlib.Path(__file__).resolve().parents[2]
SALIDA = RAIZ / 'documentos' / 'ef' / 'entregables' / 'GE703_EF_Agentes_G7_MYS.zip'
INCLUIR = ['app/odoo/addons/mys_erp', 'app/odoo/seed_operaciones.py', 'app/odoo/seed_caso_final.py', 'app/odoo/seed_practica.py', 'app/odoo/seed_sistema.py',
           'app/odoo/iniciar_odoo.sh', 'app/odoo/pruebas', 'app/agente-sie', 'app/scripts', 'app/nginx', 'app/datos',
           'app/docs', 'app/gemelo', 'app/compose.yaml', 'app/README.md', 'documentos/ef/GUIA_CARPETA_AGENTES.md',
           'documentos/ef/GUION_VIDEO_5MIN.md', 'documentos/ef/DEMO_S15.md', 'documentos/ef/GUIA_ESTUDIO_AGENTES.md', 'documentos/ef/GE703_EF_Sistema_y_Agentes_G7_MYS.docx', 'documentos/ef/evidencias', 'app/evidencias/pc4']
EXCLUIR = re.compile(r'(^|/)(\.env$|\.env\.|backups/|__pycache__/|node_modules/|\.pytest_cache/|.*\.pyc$|.*\.sqlite3|.*\.blend1$)')
SECRETO = re.compile(rb'(AIza[0-9A-Za-z_\-]{30,}|sk-ant-[0-9A-Za-z_\-]{20,})')


def main():
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    archivos = []
    for ruta in INCLUIR:
        p = RAIZ / ruta
        for f in ([p] if p.is_file() else sorted(x for x in p.rglob('*') if x.is_file())):
            rel = f.relative_to(RAIZ).as_posix()
            if not EXCLUIR.search(rel):
                archivos.append((f, rel))
    with zipfile.ZipFile(SALIDA, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(RAIZ / 'documentos/ef/GUIA_CARPETA_AGENTES.md', 'LEEME_GUIA_DE_AGENTES.md')
        for f, rel in archivos:
            datos = f.read_bytes()
            if SECRETO.search(datos):
                raise SystemExit('Posible clave privada en ' + rel + ': no se empaqueta.')
            z.writestr('G7_MYS/' + rel, datos)
    print('ZIP listo:', SALIDA, '·', len(archivos), 'archivos ·', round(SALIDA.stat().st_size / 1024), 'KB')


if __name__ == '__main__':
    main()
