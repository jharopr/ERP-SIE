"""Comprueba, sin Odoo, que los datos del caso producen las cifras oficiales de W6 (Operaciones).

Repite la regla de models/caso_abastecimiento.py con los CSV de app/datos/caso_abastecimiento:
  compra local = ceil(demanda 90 días + 15 días de reserva − conteo)
  importación  = ceil(demanda 90 días + 15 días de reserva − stock al llegar)
  trimoto: preventivo cada 180 días o 1 500 km

Uso:  python documentos/ef/shirley/verificar_w6.py
"""
import csv
import json
import math
import sys
from datetime import date
from pathlib import Path

DATOS = Path(__file__).resolve().parents[3] / 'app' / 'datos' / 'caso_abastecimiento'
ESPERADO = {'local': (39, 1674.76), 'importacion': (45, 406.59), 'trimoto': (380, 2960)}


def leer(nombre):
    with open(DATOS / nombre, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    caso = json.loads((DATOS / 'caso.json').read_text(encoding='utf-8'))
    P, periodos = caso['parametros'], caso['periodos']
    productos = {r['codigo']: r for r in leer('productos.csv')}
    stock = {r['codigo']: r for r in leer('stock.csv')}
    ventas = {}
    for r in leer('ventas.csv'):
        ventas.setdefault(r['codigo'], [0] * len(periodos))[periodos.index(r['fecha'][:7])] += int(r['cantidad'])

    tot = {'local': [0, 0.0], 'importacion': [0, 0.0]}
    print('%-10s %6s %6s %6s %9s %6s %9s' % ('Modelo', 'Mes', 'Conteo', 'Local', 'S/', 'Import', 'S/'))
    for codigo in caso['criticos']:
        mes = sum(ventas.get(codigo, [0] * 13)[6:12]) / 6          # promedio de 6 meses (jun–nov)
        dia = mes / 30
        conteo = int(stock[codigo]['conteo_tienda']) + int(stock[codigo]['conteo_almacen'])
        local = max(0, math.ceil(round(mes * 3 + dia * P['dias_reserva'] - conteo, 6)))
        al_llegar = conteo + local - mes * 3
        imp = max(0, math.ceil(round(mes * 3 + dia * P['dias_reserva'] - al_llegar, 6)))
        c_local = local * float(productos[codigo]['precio_local'])
        c_imp = imp * float(productos[codigo]['costo_importado'])
        tot['local'][0] += local; tot['local'][1] += c_local
        tot['importacion'][0] += imp; tot['importacion'][1] += c_imp
        print('%-10s %6.2f %6d %6d %9.2f %6d %9.2f' % (codigo, mes, conteo, local, c_local, imp, c_imp))

    t = caso['trimoto']
    dias = (date.fromisoformat(caso['fechas']['decision']) - date.fromisoformat(t['ultimo_preventivo'])).days
    km = t['km_actual'] - t['km_ultimo']
    bloqueada = dias > t['intervalo_dias'] or km > t['intervalo_km']

    obtenido = {k: (v[0], round(v[1], 2)) for k, v in tot.items()}
    obtenido['trimoto'] = (dias, km)
    ok = obtenido == ESPERADO and bloqueada
    print('\nCompra local: %d consolas, S/ %.2f' % obtenido['local'])
    print('Importación:  %d consolas, S/ %.2f' % obtenido['importacion'])
    print('Trimoto: %d días y %d km → %s' % (dias, km, 'BLOQUEADA' if bloqueada else 'disponible'))
    print('\nRESULTADO:', 'OK, coincide con las cifras oficiales' if ok else 'NO COINCIDE: avisar a Jharo')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
