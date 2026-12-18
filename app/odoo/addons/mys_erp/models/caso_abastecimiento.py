"""Caso del examen final «La consola que bloquea la venta»: lectura para los agentes W4, W8, W6, W9 y W7.

Los datos los carga scripts/seed_caso_abastecimiento.py desde app/datos/caso_abastecimiento (calibrados con el
catálogo y el reporte de ventas). Cada cifra se calcula con los registros de Odoo:
ventas confirmadas, stock y conteo pendiente, y precios de los dos proveedores. El cierre de cajas y los
parámetros del caso vienen del parámetro del sistema que deja la carga. Solo lectura.
"""
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta

from odoo import api, models, _
from odoo.exceptions import UserError

from .ops_api import _salida

PARAMETRO = 'mys_erp.caso_abastecimiento'
CATEGORIA = 'Marcos de plástico'


class CasoAbastecimiento(models.AbstractModel):
    _inherit = 'mys.ops.api'

    def _caso_abast(self):
        crudo = self.env['ir.config_parameter'].sudo().get_param(PARAMETRO)
        if not crudo:
            raise UserError(_('El caso de abastecimiento no está cargado: ejecute scripts/seed_caso_abastecimiento.py.'))
        return json.loads(crudo)

    def _abast_demanda(self, caso, productos):
        """Unidades vendidas por producto y mes (ventas confirmadas hasta la fecha de corte)."""
        inicio = datetime.fromisoformat(caso['fechas']['inicio'])
        corte = datetime.fromisoformat(caso['fechas']['corte']) + timedelta(days=1)
        meses = caso['periodos']
        por_mes = defaultdict(lambda: [0] * len(meses))
        for l in self.env['sale.order.line'].sudo().search(
                [('order_id.state', '=', 'sale'), ('product_id', 'in', productos.ids),
                 ('order_id.date_order', '>=', inicio), ('order_id.date_order', '<', corte)]):
            clave = l.order_id.date_order.strftime('%Y-%m')
            if clave in meses:
                por_mes[l.product_id.id][meses.index(clave)] += int(l.product_uom_qty)
        return por_mes

    def _abast_stock(self, productos):
        """Stock del ERP y conteo físico (ajuste pendiente de validar) por producto, en tienda y almacén."""
        stock = defaultdict(lambda: {'erp': 0, 'conteo': 0, 'tienda': 0, 'almacen': 0, 'pendiente': False})
        for q in self.env['stock.quant'].sudo().search([('product_id', 'in', productos.ids),
                                                        ('location_id.usage', '=', 'internal')]):
            s = stock[q.product_id.id]
            contado = q.inventory_quantity if q.inventory_quantity_set else q.quantity
            s['erp'] += int(q.quantity)
            s['conteo'] += int(contado)
            s['tienda' if q.location_id.mys_codigo == 'TIENDA-01' else 'almacen'] += int(contado)
            s['pendiente'] = s['pendiente'] or (q.inventory_quantity_set and q.inventory_quantity != q.quantity)
        return stock

    def _abast_precios(self, producto):
        local = importado = None
        for s in producto.product_tmpl_id.seller_ids:
            if s.delay <= 7:
                local = s.price
            elif s.delay >= 60:
                importado = s.price
        return local, importado if importado is not None else producto.standard_price

    @staticmethod
    def _abast_clase(mensual):
        return 'A' if mensual >= 2 else 'B' if mensual >= 1 else 'C'

    @staticmethod
    def _abast_tendencia(mes6, mes3):
        """Una sola regla para W4 y el orquestador: el promedio de 3 meses frente al de 6, con 0,5 consolas de umbral."""
        d = mes3 - mes6
        return 'en subida' if d >= 0.5 else 'en bajada' if d <= -0.5 else 'estable'

    @staticmethod
    def _abast_alternativas(filas, caso, disponible, costo_imp):
        """Un único plan para Compras, Finanzas, Gerencia y la bitácora del caso."""
        parametros, fechas = caso['parametros'], caso['fechas']
        hoy = date.fromisoformat(fechas['decision'])
        diferida = date.fromisoformat(fechas.get('compra_diferida', '2027-01-15'))
        adelanto = round(costo_imp * parametros['adelanto_importacion'], 2)
        servicios = parametros['preventivo'] + parametros['transporte_externo']
        riesgo = sum(f['venta_en_riesgo'] for f in filas)
        faltan = sum(f['faltan_hasta_importacion'] for f in filas)
        con_reserva = [f for f in filas if f['compra_local']]
        # B cubre faltantes. Si el pedido de enero llegaría tarde, se compra hoy.
        plazo = parametros['dias_compra_local']
        faltantes = [f for f in con_reserva if f['faltan_hasta_importacion']]
        urgentes = [f for f in faltantes if f['estado'] == 'crítico' or
                    f['cobertura_dias'] <= (diferida - hoy).days + plazo]
        posteriores = [f for f in faltantes if f not in urgentes]

        def lote(items, fecha, campo='compra_local'):
            return {'fecha': fecha, 'unidades': sum(f[campo] for f in items),
                    'costo': round(sum(f['costo_' + campo] for f in items), 2),
                    'modelos': [{'modelo': f['modelo'], 'unidades': f[campo],
                                 'costo': f['costo_' + campo]} for f in items]}

        def compra(opcion, descripcion, ahora, despues):
            local = ahora + despues
            inicial = lote(ahora, fechas['decision'])
            siguiente = lote(despues, diferida.isoformat()) if despues else None
            costo = round(sum(f['costo_compra_local'] for f in local), 2)
            extra = round(sum(f['compra_local'] * (f['precio_local'] - f['costo_importado'])
                              for f in local), 2)
            pago = round(inicial['costo'] + adelanto + servicios, 2)
            total = round(costo + costo_imp + servicios, 2)
            return {'opcion': opcion, 'descripcion': descripcion, 'compra_inicial': inicial,
                    'compra_diferida': siguiente, 'unidades_locales': sum(f['compra_local'] for f in local),
                    'compra_local': costo, 'pago_hoy': pago, 'total_plan': total, 'sobrecosto': extra,
                    'venta_protegida': riesgo, 'recomendada': False}

        a = {'opcion': 'A', 'descripcion': 'Esperar sin compra local', 'pago_hoy': 0,
             'unidades_locales': 0, 'compra_local': 0, 'sobrecosto': 0, 'faltan': faltan,
             'venta_en_riesgo': riesgo, 'recomendada': False}
        b = compra('B', 'Comprar por urgencia', urgentes, posteriores)
        c = compra('C', 'Comprar todo con reserva', con_reserva, [])
        # Entre los planes financiables que cubren el faltante, minimizar el
        # sobrecosto y después el pago inicial. Las ventas expuestas no son utilidad.
        viables = [x for x in (b, c) if x['total_plan'] <= disponible and
                   x['sobrecosto'] < riesgo and all(f['precio_local'] is not None and
                   f['cobertura_dias'] >= plazo for f in faltantes)]
        elegida = min(viables, key=lambda x: (x['sobrecosto'], x['pago_hoy'])) if viables else a
        elegida['recomendada'] = True
        if elegida is a:
            mensaje = ('A: sin faltantes previstos.' if not faltan else
                       'A: escalar a Gerencia. Revisar caja, costos y plazos antes de comprometer fondos.')
        else:
            mensaje = ('{}: S/ {:,.2f} de sobrecosto protegen S/ {:,} de venta estimada. '
                       'Excluir de la importación los modelos sin rotación o con sobrestock.').format(
                           elegida['opcion'], elegida['sobrecosto'], riesgo)
        return {'alternativas': [a, b, c], 'opcion_recomendada': elegida['opcion'],
                'recomendacion': mensaje, 'persona': 'El gerente decide A, B o C y registra el motivo.',
                'importacion_bc': lote([f for f in filas if f['importacion']], fechas['llegada_importacion'], 'importacion'),
                'adelanto_importacion': adelanto, 'saldo_importacion': round(costo_imp - adelanto, 2),
                'fecha_saldo': fechas.get('saldo_importacion', '2027-03-10'), 'servicios': servicios,
                'regla_pago': 'En B y C el pago inicial suma la compra local inmediata, el adelanto y los servicios.'}

    def _abast_resultados(self, filas, caso, sobrecosto):
        """Estado de resultados estimado de comprar en Perú (B) frente a esperar (A), solo por las consolas que faltarían.

        Ingresos = venta en riesgo. Del total, la parte que se vende con pantalla sale del valor por consola faltante:
        (valor − consola sola) ÷ (kit − consola sola) = 77 %. Costo = consolas al precio local + pantallas a su costo importado.
        Gastos = preventivo y transporte externo. No incluye instalación (sin dato de costo) ni IGV.
        """
        P = caso['parametros']
        kit, sola, valor = P['venta_kit'], P['venta_consola_sola'], caso['valor_por_consola_faltante']
        con_pantalla = (valor - sola) / (kit - sola)
        faltan = sum(f['faltan_hasta_importacion'] for f in filas)
        kits = faltan * con_pantalla
        cat = self.env['product.category'].sudo().search([('name', '=', 'Pantallas Android')], limit=1)
        # Solo las pantallas del caso (las que compra el importador del caso), no las de otros escenarios de prueba.
        pantallas = self.env['product.product'].sudo().with_context(active_test=False).search(
            [('categ_id', '=', cat.id), ('seller_ids.partner_id.name', '=', caso['proveedores']['importador'])])
        costo_pantalla = round(sum(pantallas.mapped('standard_price')) / len(pantallas), 2) if pantallas else 0
        ingresos = sum(f['venta_en_riesgo'] for f in filas)
        costo_consolas = round(sum(f['faltan_hasta_importacion'] * (f['precio_local'] or 0) for f in filas), 2)
        costo_pantallas = round(kits * costo_pantalla, 2)
        margen = round(ingresos - costo_consolas - costo_pantallas, 2)
        gastos = P['preventivo'] + P['transporte_externo']
        utilidad = round(margen - gastos, 2)
        return {
            'alcance': 'Estimación de B frente a A, solo por las %s consolas que faltarían hasta la importación. '
                       'Con A esas ventas se pierden: su utilidad es 0.' % faltan,
            'consolas': faltan, 'kits_con_pantalla': round(kits, 2), 'porcentaje_con_pantalla': round(con_pantalla, 4),
            'ingresos': ingresos, 'costo_consolas_local': costo_consolas,
            'costo_pantallas': costo_pantallas, 'costo_promedio_pantalla': costo_pantalla,
            'margen_bruto': margen, 'margen_bruto_pct': round(margen / ingresos, 4) if ingresos else 0,
            'gastos_operativos': gastos, 'utilidad_operativa': utilidad,
            'sobrecosto_b': sobrecosto, 'utilidad_por_sol_de_sobrecosto': round(utilidad / sobrecosto, 2) if sobrecosto else None,
            'no_incluye': 'Costo de instalación (sin dato), IGV y las consolas que sobran en B (quedan como inventario, no son gasto). '
                          'Los S/ 150 del Yape duplicado corrigen un cobro, no son gasto; la comisión de S/ 80 sí es gasto financiero.',
            'regla': 'Utilidad operativa = ventas protegidas − costo de consolas locales − costo de pantallas − preventivo y transporte.'}

    def _abast_calcular(self):
        caso = self._caso_abast()
        P, criticos = caso['parametros'], caso['criticos']
        # Nombre corto del modelo (Kia Rio, Changan Star…); el del catálogo es el título largo de la ficha del proveedor.
        nombres = {c: v['modelo'] for c, v in caso['resultados_esperados']['criticos'].items()}
        decision = date.fromisoformat(caso['fechas']['decision'])
        categoria = self.env['product.category'].sudo().search([('name', '=', CATEGORIA)], limit=1)
        consolas = self.env['product.product'].sudo().with_context(active_test=False).search([('categ_id', '=', categoria.id)])
        ventas = self._abast_demanda(caso, consolas)
        stock = self._abast_stock(consolas)
        ventana = slice(6, 12)
        total6 = sum(sum(ventas[p.id][ventana]) for p in consolas)
        filas = {}
        for p in consolas.filtered(lambda x: x.default_code in criticos):
            serie = ventas[p.id]
            mes = sum(serie[ventana]) / 6
            dia = mes / 30
            s = stock[p.id]
            cobertura = round(s['conteo'] * 30 / mes, 6) if mes else None
            local = max(0, math.ceil(round(mes * 3 + dia * P['dias_reserva'] - s['conteo'], 6)))
            al_llegar = s['conteo'] + local - mes * 3
            imp = max(0, math.ceil(round(mes * 3 + dia * P['dias_reserva'] - al_llegar, 6)))
            faltan = max(0, math.ceil(round(mes * 3 - s['conteo'], 6))) if dia else 0
            precio_local, costo = self._abast_precios(p)
            if cobertura is None:
                estado = 'sin rotación'
            elif cobertura < P['cobertura_critica']:
                estado = 'crítico'
            elif cobertura < P['cobertura_riesgo']:
                estado = 'en riesgo'
            elif cobertura == P['cobertura_riesgo']:
                estado = 'al límite'
            elif cobertura > P['cobertura_sobrestock']:
                estado = 'sobrestock'
            else:
                estado = 'normal'
            filas[p.default_code] = {
                'codigo': p.default_code, 'modelo': nombres.get(p.default_code, p.name), 'nombre_catalogo': p.name,
                'ventas_por_mes': dict(zip(caso['periodos'], serie)),
                'demanda_mensual': round(mes, 2), 'demanda_3m': round(sum(serie[9:12]) / 3, 2),
                'demanda_12m': round(sum(serie[:12]) / 12, 2), 'demanda_90d': round(mes * 3, 2),
                'stock_erp': s['erp'], 'conteo': s['conteo'], 'conteo_tienda': s['tienda'], 'conteo_almacen': s['almacen'],
                'diferencia': s['conteo'] - s['erp'], 'ajuste_pendiente': s['pendiente'],
                'cobertura_dias': round(cobertura, 1) if cobertura is not None else None,
                'se_agota': (decision + timedelta(days=int(cobertura))).isoformat() if cobertura and cobertura <= 180 else None,
                'estado': estado, 'faltan_hasta_importacion': faltan,
                'venta_en_riesgo': faltan * caso['valor_por_consola_faltante'],
                'precio_venta': p.list_price, 'precio_local': precio_local, 'costo_importado': costo,
                'compra_local': local, 'costo_compra_local': round(local * (precio_local or 0), 2),
                'importacion': imp, 'costo_importacion': round(imp * costo, 2)}
        orden = sorted(filas.values(), key=lambda f: (f['cobertura_dias'] is None, f['cobertura_dias'] or 0))
        costo_imp = round(sum(f['costo_importacion'] for f in orden), 2)
        riesgo = sum(f['venta_en_riesgo'] for f in orden)
        caja = caso['caja']
        sistema = sum(c['sistema'] for c in caja['saldos'])
        conciliado = sum(c['conciliado'] for c in caja['saldos'])
        disponible = conciliado - caja['obligaciones'] - caja['reserva_minima']
        plan = self._abast_alternativas(orden, caso, disponible, costo_imp)
        _espera, b, c = plan['alternativas']
        plan['estado_resultados'] = self._abast_resultados(orden, caso, b['sobrecosto'])
        equipo = self.env['maintenance.equipment'].sudo().search([('mys_codigo', '=', caso['trimoto']['codigo'])], limit=1)
        trimoto = dict(caso['trimoto'])
        # Cifras al 16/12/2026 (fecha de la decisión); las alternativas que propone W6 y decide el gerente.
        trimoto['fecha_evaluacion'] = caso['fechas']['decision']
        trimoto['regla'] = 'Preventivo cada %s días o %s km; con el preventivo vencido el vehículo no se usa.' % (
            trimoto['intervalo_dias'], trimoto['intervalo_km'])
        trimoto['alternativas'] = [
            {'opcion': 'Hacer el preventivo y recoger con transporte externo', 'preventivo': P['preventivo'],
             'transporte_externo': P['transporte_externo'], 'total': P['preventivo'] + P['transporte_externo']},
            {'opcion': 'Usar la trimoto sin preventivo', 'total': 0,
             'riesgo': 'Avería en temporada alta y compra local sin recoger.'}]
        trimoto['decide'] = 'Gerente'
        if equipo and hasattr(equipo, '_mys_evaluar'):
            trimoto['evaluacion_sistema'] = equipo._mys_evaluar().get('motivo')
        sin_venta_p = consolas.filtered(lambda p: not sum(ventas[p.id][ventana]))
        sin_venta = len(sin_venta_p)
        ocasionales = sum(1 for p in consolas if sum(ventas[p.id][ventana]) and p.default_code not in criticos)
        # Ejemplos de consolas sin ventas en 6 meses: las de más unidades contadas (capital inmovilizado).
        sin_venta_ejemplos = [{'codigo': p.default_code, 'modelo': p.name, 'unidades': stock[p.id]['conteo']}
                              for p in sorted(sin_venta_p, key=lambda p: (-stock[p.id]['conteo'], p.default_code or ''))[:5]]
        demanda_mes_5 = sum(f['demanda_mensual'] for f in orden)
        clases = {'A': 0, 'B': 0, 'C': 0}
        for p in consolas:
            clases[self._abast_clase(sum(ventas[p.id][ventana]) / 6)] += 1
        return {
            'caso': caso['nombre'], 'fecha_corte': caso['fechas']['corte'], 'fecha_decision': caso['fechas']['decision'],
            'llegada_importacion': caso['fechas']['llegada_importacion'],
            'comercial': {
                'consolas_por_mes': round(total6 / 6, 1), 'modelos_en_catalogo': len(consolas),
                'modelos_sin_venta_6_meses': sin_venta,
                'modelos_con_venta_ocasional': ocasionales,
                'modelos_sin_venta_ejemplos': sin_venta_ejemplos,
                'demanda_mensual_5_modelos': round(demanda_mes_5, 2),
                'demanda_90d_5_modelos': round(demanda_mes_5 * 3, 2),
                'demanda_90d_todas_las_consolas': round(total6 / 6 * 3, 2),
                'participacion_5_criticos': round(demanda_mes_5 / (total6 / 6), 3) if total6 else 0,
                'clases': clases,
                'periodo': 'Promedio de 6 meses completos: junio a noviembre de 2026. Diciembre (1 al 15) es un mes parcial: '
                           'aparece en ventas_por_mes, pero no entra en ningún promedio.',
                'regla': 'Demanda = promedio de 6 meses (jun–nov); se compara con 3 y 12 meses. Demanda de 90 días = promedio '
                         'mensual × 3 (plazo de la importación). Clase por volumen: A desde 2 consolas al mes, B desde 1, C menos de 1.',
                'regla_tendencia': 'Tendencia = promedio de 3 meses menos el de 6: «en subida» si es 0,5 o más; «en bajada» si es '
                                   '−0,5 o menos; si no, «estable».',
                'kit_consola_pantalla': '77 % de las consolas se vende con una pantalla; venta promedio del kit S/ 605.',
                'origen_datos': 'Ventas por modelo, stock y conteo: datos sintéticos, calibrados con el reporte real de ventas '
                                '(25/08 al 13/12/2026). Reales: precio de venta del catálogo y el 77 % de consolas vendidas con '
                                'pantalla (40 de 52 notas de venta).',
                'modelos': [dict({k: f[k] for k in ('codigo', 'modelo', 'ventas_por_mes', 'demanda_mensual', 'demanda_3m',
                                                    'demanda_12m', 'demanda_90d')}, clase=self._abast_clase(f['demanda_mensual']),
                                 tendencia=self._abast_tendencia(f['demanda_mensual'], f['demanda_3m']))
                            for f in sorted(orden, key=lambda f: (-f['demanda_mensual'], f['modelo']))]},
            'logistica': {
                'stock_erp': sum(f['stock_erp'] for f in orden), 'conteo': sum(f['conteo'] for f in orden),
                'diferencia': sum(f['diferencia'] for f in orden),
                'regla': 'Cobertura = conteo ÷ venta diaria. <15 días crítico; <90 en riesgo; >180 sobrestock. '
                         'Venta en riesgo = consolas que faltan hasta la importación × S/ %s.' % format(caso['valor_por_consola_faltante'], ','),
                'venta_en_riesgo': riesgo,
                'modelos': [{k: f[k] for k in ('codigo', 'modelo', 'stock_erp', 'conteo', 'conteo_tienda', 'conteo_almacen',
                                               'diferencia', 'ajuste_pendiente', 'cobertura_dias', 'se_agota', 'estado',
                                               'faltan_hasta_importacion', 'venta_en_riesgo')} for f in orden]},
            'operaciones': {
                'regla': 'Compra local = demanda 90 días + 15 días de reserva − conteo; importación = siguiente ciclo de 90 días.',
                'proveedores': caso['proveedores'], 'compra_local_unidades': sum(f['compra_local'] for f in orden),
                'compra_local_costo': round(sum(f['costo_compra_local'] for f in orden), 2),
                'importacion_unidades': sum(f['importacion'] for f in orden), 'importacion_costo': costo_imp,
                'sobrecosto_compra_local': c['sobrecosto'], 'plan': plan,
                'regla_sobrecosto': 'Sobrecosto = unidades compradas en Perú × (precio local − costo importado). La compra local '
                                    'cubre hasta que llegue la importación y la importación cubre el ciclo siguiente: no son '
                                    'alternativas por las mismas unidades, así que sus costos no se restan entre sí.',
                # Estado, cobertura y agotamiento (los mismos de Logística) para explicar por qué se compra en Perú.
                'modelos': [{k: f[k] for k in ('codigo', 'modelo', 'precio_venta', 'precio_local', 'costo_importado',
                                               'compra_local', 'costo_compra_local', 'importacion', 'costo_importacion',
                                               'estado', 'cobertura_dias', 'se_agota')}
                            for f in orden],
                'trimoto': trimoto, 'persona': 'El gerente decide sobre la trimoto y aprueba la compra.'},
            'finanzas': {
                'saldos': caja['saldos'], 'total_sistema': sistema, 'total_conciliado': conciliado,
                'diferencia': conciliado - sistema, 'causas': caja['diferencias'],
                'obligaciones': caja['obligaciones'], 'reserva_minima': caja['reserva_minima'],
                'disponible': disponible,
                'regla': 'Cada cobro debe coincidir en importe, fecha y referencia.',
                'persona': 'Finanzas aprueba la corrección antes de usar el saldo.',
                'adelanto_importacion': plan['adelanto_importacion'], 'saldo_importacion': plan['saldo_importacion'],
                'sobrecosto_compra_local': b['sobrecosto'], 'pago_16_12': b['pago_hoy'],
                'estado_resultados': plan['estado_resultados'], 'plan': plan},
            'ceo': plan,
        }

    @api.model
    @_salida
    def agente_abastecimiento(self, agente=''):
        """Resultado del caso para un agente (comercial, logistica, operaciones, finanzas, ceo) o para todos."""
        self._permitir()
        r = self._abast_calcular()
        if agente in ('comercial', 'logistica', 'operaciones', 'finanzas', 'ceo'):
            return {k: r[k] for k in ('caso', 'fecha_corte', 'fecha_decision', 'llegada_importacion', agente)}
        return r
