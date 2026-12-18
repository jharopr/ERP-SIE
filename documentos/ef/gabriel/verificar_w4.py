"""Comprueba, sin Odoo, que los datos del caso producen las cifras oficiales de W4 (Comercial).

Repite la regla de models/caso_abastecimiento.py con los CSV de app/datos/caso_abastecimiento:
  demanda mensual = promedio de 6 meses (jun–nov 2026); se compara con 3 meses (sep–nov) y 12 meses (dic-25–nov-26)
  demanda de 90 días = demanda mensual × 3
  clase por volumen: A desde 2 consolas al mes, B desde 1, C menos de 1

Uso:  python documentos/ef/gabriel/verificar_w4.py
"""
import csv
import json
import sys
from pathlib import Path

DATOS = Path(__file__).resolve().parents[3] / 'app' / 'datos' / 'caso_abastecimiento'
ESPERADO = {
    'consolas_mes': 30.0, 'criticos_mes': 16.0, 'participacion': 53, 'sin_venta_6m': 120, 'modelos': 179,
    'demanda_90d': {'MSK0545': 18, 'MSCA1219': 12, 'MST181': 9, 'MSHY099': 6, 'MS-CA-26': 3},
}


def clase(mensual):
    return 'A' if mensual >= 2 else 'B' if mensual >= 1 else 'C'


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    caso = json.loads((DATOS / 'caso.json').read_text(encoding='utf-8'))
    periodos = caso['periodos']
    with open(DATOS / 'productos.csv', encoding='utf-8') as f:
        modelos = [r['codigo'] for r in csv.DictReader(f)]
    ventas = {c: [0] * len(periodos) for c in modelos}
    with open(DATOS / 'ventas.csv', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['codigo'] in ventas:
                ventas[r['codigo']][periodos.index(r['fecha'][:7])] += int(r['cantidad'])

    seis = slice(6, 12)                                   # jun–nov 2026
    total_mes = sum(sum(v[seis]) for v in ventas.values()) / 6
    sin_venta = sum(1 for v in ventas.values() if not sum(v[seis]))
    nombres = {c: d['modelo'] for c, d in caso['resultados_esperados']['criticos'].items()}

    print('%-15s %5s %6s %6s %6s %8s %5s' % ('Modelo', 'Clase', '6 m', '3 m', '12 m', '90 días', 'Tend.'))
    criticos_mes, d90 = 0, {}
    for c in caso['criticos']:
        v = ventas[c]
        m6, m3, m12 = sum(v[seis]) / 6, sum(v[9:12]) / 3, sum(v[:12]) / 12
        criticos_mes += m6
        d90[c] = round(m6 * 3)
        dif = m3 - m6
        tend = '↑' if dif >= 0.5 else '↓' if dif <= -0.5 else 'estable'
        print('%-15s %5s %6.2f %6.2f %6.2f %8d %5s' % (nombres.get(c, c), clase(m6), m6, m3, m12, d90[c], tend))

    obtenido = {'consolas_mes': round(total_mes, 1), 'criticos_mes': round(criticos_mes, 1),
                'participacion': round(100 * criticos_mes / total_mes), 'sin_venta_6m': sin_venta,
                'modelos': len(modelos), 'demanda_90d': d90}
    print('\nConsolas al mes: %.0f · 5 modelos: %.0f (%d %%) · sin ventas jun–nov: %d de %d modelos' % (
        obtenido['consolas_mes'], obtenido['criticos_mes'], obtenido['participacion'], sin_venta, len(modelos)))
    ok = obtenido == ESPERADO
    print('\nRESULTADO:', 'OK, coincide con las cifras oficiales' if ok else 'NO COINCIDE: avisar a Jharo')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
