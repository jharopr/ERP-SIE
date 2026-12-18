"""Verifica el caso «La consola que bloquea la venta» contra los resultados esperados de PROBLEMA_DE_NEGOCIO.pdf.

    py scripts/verificar_caso_abastecimiento.py

Parte A · cifras: lo que entregan W4, W8, W6, W9 y W7 (los mismos datos que leen los chats de IA).
Parte B · orquestador: abre el caso como el gerente, lo recorre con sus cuatro paradas humanas (Almacén valida el
conteo, el gerente decide sobre la trimoto, Finanzas aprueba la caja, el gerente elige B) y lo cierra.
La parte B se ejecuta dentro de una transacción que se revierte: no deja casos, excepciones ni correos.

Termina con código 1 si algo no coincide: en ese caso los datos no están listos para grabar.
"""
import json
import subprocess
import sys

from configurar import ROOT, leer_env

PRUEBAS = r"""
import json
from unittest import mock
from odoo.exceptions import AccessError, UserError
from odoo.addons.mail.models.mail_mail import MailMail

U = lambda login: env['res.users'].search([('login', '=', login)], limit=1)
gerente, almacen, contador, vendedor = U('gerente'), U('almacen01'), U('contador01'), U('vendedor01')
cifras = env['mys.ops.api'].with_user(gerente).agente_abastecimiento('')
print('CIFRAS>>' + json.dumps(cifras, ensure_ascii=False))

flujo = []
def hito(nombre, ok, detalle=''):
    flujo.append({'nombre': nombre, 'ok': bool(ok), 'detalle': str(detalle)})

def falla(clase, funcion):
    try:
        funcion()
    except clase:
        return True
    return False

with mock.patch.object(MailMail, 'send', lambda self, *a, **k: True):
    Caso = env['mys.caso']
    Caso.sudo().search([('tipo', '=', 'abastecimiento')]).unlink()          # se revierte al final
    hito('el vendedor no puede abrir la solicitud de abastecimiento',
         falla(AccessError, lambda: Caso.with_user(vendedor).action_solicitar_abastecimiento()))
    # El gerente plantea el problema al Agente CEO: el chat propone abrir el caso, pero no lo crea.
    from odoo.addons.mys_erp.models.centro import PROBLEMA_GERENTE as problema
    panel = env['mys.ia.hilo'].with_user(gerente)._panel('ceo', 30, None, None, problema)
    propuesta = panel.get('propuesta') or {}
    hito('el problema del gerente hace que el CEO proponga abrir el caso, sin crearlo',
         [m['codigo'] for m in propuesta.get('modelos_que_se_agotan_antes', [])] == ['MSCA1219', 'MSK0545', 'MST181']
         and not Caso.sudo().search_count([('tipo', '=', 'abastecimiento')]),
         [m['codigo'] for m in propuesta.get('modelos_que_se_agotan_antes', [])])
    hito('la sugerencia del CEO es el problema de negocio, sin códigos', panel['sugerencia'] == problema, panel['sugerencia'])
    caso = Caso.browse(Caso.with_user(gerente).action_solicitar_abastecimiento(problema)['res_id'])
    hito('el gerente confirma: la solicitud queda en el caso y en el primer paso de la bitácora',
         caso.solicitud == problema and problema in (caso.paso_ids.sorted('secuencia')[:1].entrada or ''), caso.codigo)
    panel = env['mys.ia.hilo'].with_user(gerente)._panel('ceo', 30, None, None, '¿Qué falta para decidir y quién debe actuar?')
    hito('el CEO responde sobre ese caso sin que el gerente escriba el código',
         (panel['caso'] or {}).get('id') == caso.id and not panel.get('propuesta'), (panel['caso'] or {}).get('codigo'))
    hito('1 · el evento abre el caso, W4 cumple y se detiene en Logística (W8) esperando a Almacén',
         caso.tipo == 'abastecimiento' and caso.etapa == 'a_logistica' and caso.estado == 'espera', (caso.etapa, caso.estado))
    hito('el vendedor no puede validar el conteo', falla(AccessError, lambda: caso.with_user(vendedor).action_validar_conteo()))
    hito('Finanzas no puede aprobar la caja antes de tiempo', falla(UserError, lambda: caso.with_user(contador).action_aprobar_caja()))
    caso.with_user(almacen).action_validar_conteo()
    hito('2 · Almacén valida el conteo: W8 cumple, W6 propone la compra y se detiene en la trimoto',
         caso.etapa == 'a_mantenimiento' and caso.estado == 'espera' and bool(caso.conteo_validado_por), (caso.etapa, caso.estado))
    exc = env['mys.excepcion.operativa'].sudo().search([('resumen', 'ilike', caso.codigo)])
    hito('la trimoto bloqueada abre una excepción escalada al gerente',
         len(exc) == 1 and exc.tipo == 'MANTENIMIENTO_VENCIDO' and exc.estado == 'escalada', exc.mapped('estado'))
    exc.sudo().write({'motivo': 'Prueba de verificación: preventivo y transporte externo'})
    exc.with_user(gerente).action_aprobar()
    hito('3 · el gerente aprueba la trimoto: W6 cumple y W9 se detiene esperando a Finanzas',
         caso.etapa == 'a_finanzas' and caso.estado == 'espera', (caso.etapa, caso.estado))
    caso.with_user(contador).action_aprobar_caja()
    hito('4 · Finanzas aprueba la corrección: W9 cumple y W7 espera al gerente',
         caso.etapa == 'a_ceo' and caso.estado == 'espera' and bool(caso.caja_aprobada_por), (caso.etapa, caso.estado))
    hito('Almacén no puede decidir la compra', falla(AccessError, lambda: caso.with_user(almacen).action_decidir_b()))
    hito('el gerente no decide sin motivo', falla(UserError, lambda: caso.with_user(gerente).action_decidir_b()))
    caso.with_user(gerente).decidir_compra('B', 'Prueba de verificación: protege S/ 41 055 con S/ 3 457 de sobrecosto')
    hito('5 · el gerente elige B: el caso se cierra', caso.etapa == 'cerrado' and caso.estado == 'cerrado'
         and caso.decision_compra == 'B', (caso.etapa, caso.estado, caso.decision_compra))
    hito('El resumen gerencial distingue B y C y deja las fechas de los pagos',
         all(v in caso.resumen_ceo for v in ('15/01/2027', '10/03/2027', '3,456.74', '3,553.16', '6,571.64')))
    agentes = {p.agente for p in caso.paso_ids if p.actor == 'agente'}
    hito('quedaron registrados W4, W8, W6, W9 y W7', len(agentes) == 6, sorted(agentes))
    hito('cada paso guarda entrada, regla, resultado y evidencia',
         all(p.entrada and p.regla and p.resultado and (p.evidencia or p.actor == 'orquestador') for p in caso.paso_ids))
    print('BITACORA>>' + json.dumps([[p.secuencia, p.actor, p.agente, p.estado, (p.resultado or '')[:110]] for p in caso.paso_ids], ensure_ascii=False))
    hito('el caso de venta CASO-2026-001 no se tocó', bool(Caso.sudo().search([('tipo', '=', 'venta')])))
print('FLUJO>>' + json.dumps(flujo, ensure_ascii=False))
env.cr.rollback()
"""

fallos = []


def comprobar(nombre, obtenido, esperado, tolerancia=0.005):
    if isinstance(esperado, float) or isinstance(obtenido, float):
        ok = obtenido is not None and abs(float(obtenido) - float(esperado)) <= tolerancia
    else:
        ok = obtenido == esperado
    print('  %s %-58s obtenido=%s esperado=%s' % ('✓' if ok else '✗', nombre, obtenido, esperado))
    if not ok:
        fallos.append(nombre)


def parte_a(c):
    com, log, ope, fin, ceo = (c[k] for k in ('comercial', 'logistica', 'operaciones', 'finanzas', 'ceo'))
    K = ('MSK0545', 'MSCA1219', 'MST181', 'MSHY099', 'MS-CA-26')
    print('\nA · Cifras de los agentes')
    print(' W4 · Comercial')
    por = {m['codigo']: m for m in com['modelos']}
    for cod, mes in zip(K, (15, 12, 9, 5, 2)):
        comprobar('demanda mensual %s' % por[cod]['modelo'], por[cod]['demanda_mensual'], float(mes))
    comprobar('Kia Rio, promedio de 3 meses', por['MSK0545']['demanda_3m'], 18.33, 0.01)
    comprobar('Kia Rio, promedio de 12 meses', por['MSK0545']['demanda_12m'], 10.83, 0.01)
    comprobar('Changan Star, promedio de 3 meses', por['MSCA1219']['demanda_3m'], 16.0, 0.01)
    comprobar('demanda en 90 días (Rio, Star, Yaris, Accent, CS35)', [por[k]['demanda_90d'] for k in K], [45.0, 36.0, 27.0, 15.0, 6.0])
    comprobar('consolas al mes (dos tiendas)', com['consolas_por_mes'], 75.0, 0.05)
    comprobar('los 5 modelos son el 57 %', round(com['participacion_5_criticos'] * 100), 57)
    comprobar('modelos en el catálogo', com['modelos_en_catalogo'], 179)
    comprobar('modelos sin ventas entre junio y noviembre', com['modelos_sin_venta_6_meses'], 120)
    comprobar('clase A (Rio, Star, Yaris, Accent) y B (CS35)', [por[k]['clase'] for k in K], ['A', 'A', 'A', 'A', 'B'])
    comprobar('ventas de noviembre', com['ventas_mensuales'][-1]['unidades'], 105)
    comprobar('dos tiendas con venta', sorted(t['tienda'] for t in com['por_tienda']), ['Carabayllo', 'La 50'])
    print(' W8 · Logística')
    comprobar('stock ERP / conteo / diferencia', (log['stock_erp'], log['conteo'], log['diferencia']), (57, 54, -3))
    esperado = {'MSCA1219': (7.5, '2026-12-23', 15939), 'MSK0545': (10.0, '2026-12-26', 19320), 'MST181': (50.0, '2027-02-04', 5796),
                'MSHY099': (90.0, '2027-03-16', 0), 'MS-CA-26': (240.0, None, 0)}
    lg = {m['codigo']: m for m in log['modelos']}
    for cod, (cob, agota, riesgo) in esperado.items():
        comprobar('%s · cobertura / se agota / venta en riesgo' % lg[cod]['modelo'],
                  (lg[cod]['cobertura_dias'], lg[cod]['se_agota'] or None, lg[cod]['venta_en_riesgo']), (cob, agota, riesgo), 0)
    comprobar('venta en riesgo total y faltantes', (log['venta_en_riesgo'], log['faltan']), (41055, 85), 0)
    comprobar('alertas de 14 días (Star, Rio): fecha y días vencida',
              [(lg[k]['alerta'], lg[k]['alerta_vencida_dias']) for k in ('MSCA1219', 'MSK0545')], [('2026-12-09', 7), ('2026-12-12', 4)])
    comprobar('Carabayllo sin Star ni Rio: transferir desde el almacén', [(lg[k]['conteo_carabayllo'], lg[k]['transferir']) for k in ('MSCA1219', 'MSK0545')], [(0, 1), (0, 1)])
    comprobar('stock que no rota es más del 70 %', log['sin_rotacion']['participacion'] >= 0.7, True)
    print(' W6 · Operaciones')
    op = {m['codigo']: m for m in ope['modelos']}
    comprobar('compra en Perú (Rio, Star, Yaris, Accent, CS35)', [op[k]['compra_local'] for k in K], [48, 39, 17, 3, 0])
    comprobar('compra en Perú: unidades y costo', (ope['compra_local_unidades'], ope['compra_local_costo']), (107, 4586.93), 0.005)
    comprobar('fecha límite para importar vencida (Star, Rio, Yaris)', [op[k]['limite_vencido'] for k in ('MSCA1219', 'MSK0545', 'MST181')], [True, True, True])
    lote = ope['lote']
    comprobar('lote de temporada: unidades, costo y temporada', (lote['unidades'], lote['costo'], lote['en_temporada']), (900, 8898.56, True), 0.005)
    comprobar('el lote solo lleva modelos que rotan (59)', lote['modelos_incluidos'], 59)
    comprobar('ahorro del lote frente a comprarlo en Perú', lote['ahorro_frente_a_peru'], 28337.46)
    comprobar('trimoto: días, km y estado', (ope['trimoto']['dias'], ope['trimoto']['km_recorridos'], ope['trimoto']['estado']), (380, 2960, 'bloqueada'))
    print(' W9 · Finanzas')
    comprobar('caja: sistema, conciliado y diferencia', (fin['total_sistema'], fin['total_conciliado'], fin['diferencia']), (60230, 60000, -230), 0)
    comprobar('disponible para comprar', fin['disponible'], 34000, 0)
    comprobar('sobrecosto de la alternativa B', fin['sobrecosto_compra_local'], 3456.74)
    comprobar('pago del 16/12', fin['pago_16_12'], 5741.22)
    comprobar('adelanto y saldo del lote', (fin['adelanto_importacion'], fin['saldo_importacion']), (1779.71, 7118.85), 0.005)
    er = fin['estado_resultados']
    comprobar('estado de resultados: ventas, consolas, pantallas', (er['ingresos'], round(er['costo_consolas_local']),
              round(er['costo_pantallas'])), (41055, 3659, 11990))
    comprobar('estado de resultados: margen bruto y utilidad operativa', (round(er['margen_bruto']), round(er['utilidad_operativa'])),
              (25407, 25202))
    comprobar('utilidad de los 4 principales (modelos)', [u['modelo'] for u in fin['utilidad_modelos']],
              ['Kia Rio 2017', 'Changan Star', 'Toyota Yaris 2018+', 'Hyundai Accent'])
    comprobar('calendario sin proyección: 6 hitos', len(fin['calendario']), 6)
    print(' W7 · CEO')
    alt = {a['opcion']: a for a in ceo['alternativas']}
    comprobar('Mismo plan en Operaciones, Finanzas y CEO', ope['plan'] == fin['plan'] == ceo, True)
    comprobar('Una única opción recomendada', [x['opcion'] for x in ceo['alternativas'] if x['recomendada']], ['B'])
    b, cc = alt['B'], alt['C']
    comprobar('B · compra inmediata (Star y Rio)', [(m['modelo'], m['unidades']) for m in b['compra_inicial']['modelos']],
              [('Changan Star', 39), ('Kia Rio 2017', 48)])
    diferida = b['compra_diferida']
    comprobar('B · solo Yaris en enero', (diferida['fecha'], diferida['modelos']),
              ('2027-01-15', [{'modelo': 'Toyota Yaris 2018+', 'unidades': 17, 'costo': 718.25}]))
    comprobar('B · cantidad, local, inicial y total', (b['unidades_locales'], b['compra_local'], b['pago_hoy'], b['total_plan']),
              (104, 4474.76, 5741.22, 13578.32))
    comprobar('C · cantidad, sobrecosto e inicial', (cc['unidades_locales'], cc['sobrecosto'], cc['pago_hoy']), (107, 3553.16, 6571.64))
    comprobar('W6 muestra el sobrecosto con reserva', ope['sobrecosto_compra_local'], cc['sobrecosto'])
    comprobar('Saldo y llegada', (ceo['fecha_saldo'], ceo['importacion_bc']['fecha']), ('2027-03-10', '2027-03-16'))
    for x in (b, cc):
        comprobar(x['opcion'] + ' · desembolso completo', x['total_plan'],
                  round(x['compra_local'] + ceo['servicios'] + ceo['importacion_bc']['costo'], 2))
    comprobar('A pone en riesgo', alt['A']['venta_en_riesgo'], 41055, 0)
    comprobar('B recomendada, con sobrecosto', (alt['B'].get('recomendada'), alt['B']['sobrecosto']), (True, 3456.74), 0.005)
    comprobar('C compra todo hoy', alt['C']['compra_local'], 4586.93)
    comprobar('la recomendación es B y no importa los modelos sin rotación', ('B:' in ceo['recomendacion'], 'sin rotación' in ceo['recomendacion']), (True, True))


def parte_b(flujo, bitacora):
    print('\nB · Orquestador (transacción revertida)')
    for h in flujo:
        print('  %s %s%s' % ('✓' if h['ok'] else '✗', h['nombre'], '' if h['ok'] else '  → ' + h['detalle']))
        if not h['ok']:
            fallos.append(h['nombre'])
    if bitacora:
        print('\n  Bitácora del caso:')
        for n, actor, agente, estado, resultado in bitacora:
            print('   %2s · %-11s · %-38s · %-9s · %s' % (n, actor, agente, estado, resultado))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    r = subprocess.run(['docker', 'compose', 'exec', '-T', 'odoo', '/entrypoint.sh', 'odoo', 'shell', '-d', leer_env()['ODOO_DB'],
                        '--no-http', '--log-level=error'], input=PRUEBAS, cwd=ROOT, encoding='utf-8', errors='replace', capture_output=True)
    marca = {l.split('>>', 1)[0]: l.split('>>', 1)[1] for l in r.stdout.splitlines() if '>>' in l and l.split('>>', 1)[0].isupper()}
    if 'CIFRAS' not in marca or 'FLUJO' not in marca:
        raise SystemExit('No se pudo ejecutar la verificación (¿está cargado el caso? py scripts/seed_caso_abastecimiento.py)\n'
                         + (r.stderr or r.stdout)[-2500:])
    print('Caso «La consola que bloquea la venta» · corte 15/12/2026 · decisión 16/12/2026')
    parte_a(json.loads(marca['CIFRAS']))
    parte_b(json.loads(marca['FLUJO']), json.loads(marca.get('BITACORA', '[]')))
    print()
    if fallos:
        raise SystemExit('FALLÓ %d comprobación(es):\n  - %s' % (len(fallos), '\n  - '.join(fallos)))
    print('CASO OK. Las cifras y el recorrido coinciden con el caso de abastecimiento.')


if __name__ == '__main__':
    main()
