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
        stock = defaultdict(lambda: {'erp': 0, 'conteo': 0, 'tienda': 0, 'carabayllo': 0, 'almacen': 0, 'pendiente': False})
        for q in self.env['stock.quant'].sudo().search([('product_id', 'in', productos.ids),
                                                        ('location_id.usage', '=', 'internal')]):
            s = stock[q.product_id.id]
            contado = q.inventory_quantity if q.inventory_quantity_set else q.quantity
            s['erp'] += int(q.quantity)
            s['conteo'] += int(contado)
            s[{'TIENDA-01': 'tienda', 'TIENDA-02': 'carabayllo'}.get(q.location_id.mys_codigo, 'almacen')] += int(contado)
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
    def _abast_clase(mensual, P=None):
        """Clase por volumen (base de conocimiento): A desde 5 consolas al mes, B desde 2, C menos."""
        a, b = (P or {}).get('clase_a', 5), (P or {}).get('clase_b', 2)
        return 'A' if mensual >= a else 'B' if mensual >= b else 'C'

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

    def _abast_calendario(self, caso, b, lote, plan, filas):
        """Fechas fijas que resultan de la alternativa B: compras, pagos, llegada y revisiones (no es una proyección)."""
        f = caso['fechas']
        hitos = []
        ini = b.get('compra_inicial')
        if ini:
            hitos.append({'fecha': ini['fecha'], 'tipo': 'peru', 'accion': 'Comprar en Perú ' + _consolas(ini['modelos']), 'monto': ini['costo']})
        hitos.append({'fecha': f['decision'], 'tipo': 'china', 'accion': 'Pedir el lote de temporada a China: %s consolas '
                      '(20 %% de adelanto)' % lote['unidades'], 'monto': plan['adelanto_importacion']})
        dif = b.get('compra_diferida')
        if dif:
            hitos.append({'fecha': dif['fecha'], 'tipo': 'peru', 'accion': 'Comprar en Perú ' + _consolas(dif['modelos']), 'monto': dif['costo']})
        for m in filas:
            if m['estado'] == 'al límite' and m.get('alerta'):
                hitos.append({'fecha': m['alerta'], 'tipo': 'revision', 'accion': 'Revisar las consolas para %s: si el lote se retrasa, comprar en Perú'
                              % m['modelo'], 'monto': 0})
        hitos.append({'fecha': plan.get('fecha_saldo') or f.get('saldo_importacion'), 'tipo': 'pago',
                      'accion': 'Pagar el saldo del lote (80 %)', 'monto': plan['saldo_importacion']})
        hitos.append({'fecha': lote['fecha'], 'tipo': 'llegada', 'accion': 'Llega el lote de %s consolas' % lote['unidades'], 'monto': 0})
        return sorted(hitos, key=lambda h: (h['fecha'], h['tipo'] != 'peru'))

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

    def _abast_parametros(self, caso):
        """Parámetros del caso; la base de conocimiento (mys.conocimiento) manda si el gerente cambió un valor."""
        P = dict(caso['parametros'])
        if 'mys.conocimiento' in self.env:
            P.update(self.env['mys.conocimiento'].sudo()._parametros())
        return P

    def _abast_calcular(self):
        caso = self._caso_abast()
        criticos = caso['criticos']
        P = caso['parametros'] = self._abast_parametros(caso)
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
                'importacion': imp, 'costo_importacion': round(imp * costo, 2),
                'conteo_carabayllo': s['carabayllo'], 'clase': self._abast_clase(mes, P),
                'tendencia': self._abast_tendencia(mes, sum(serie[9:12]) / 3)}
            f = filas[p.default_code]
            agota = decision + timedelta(days=int(cobertura)) if cobertura and cobertura <= 180 else None
            alerta = agota - timedelta(days=P.get('dias_alerta', 14)) if agota else None
            limite = agota - timedelta(days=P['dias_importacion'] + P.get('dias_alerta', 14)) if agota else None
            f.update({'alerta': alerta.isoformat() if alerta else None,
                      'alerta_vencida_dias': (decision - alerta).days if alerta and alerta <= decision else 0,
                      'limite_importar': limite.isoformat() if limite else None,
                      'limite_vencido': bool(limite and limite <= decision),
                      'transferir': min(s['almacen'], 1) if (not s['carabayllo'] or not s['tienda']) and s['almacen'] and dia else 0})
        orden = sorted(filas.values(), key=lambda f: (f['cobertura_dias'] is None, f['cobertura_dias'] or 0))
        # Lote de temporada: 12 meses de demanda de los modelos que rotan, clase A primero; mínimo de la base de conocimiento.
        minimo, meses_lote = P.get('minimo_importacion', 900), P.get('meses_lote', 12)
        lote = {p: math.ceil(round(sum(ventas[p.id][ventana]) / 6 * meses_lote, 6)) for p in consolas if sum(ventas[p.id][ventana])}
        demanda_lote = sum(lote.values())
        while lote and sum(lote.values()) < minimo:
            for p in sorted(lote, key=lambda k: -lote[k]):
                lote[p] += 1
                if sum(lote.values()) >= minimo:
                    break
        precio = {p: self._abast_precios(p) for p in lote}
        costo_imp = round(sum(u * precio[p][1] for p, u in lote.items()), 2)
        ahorro_lote = round(sum(u * ((precio[p][0] or precio[p][1]) - precio[p][1]) for p, u in lote.items()), 2)
        for p, u in lote.items():
            if p.default_code in filas:
                filas[p.default_code].update({'importacion': u, 'costo_importacion': round(u * precio[p][1], 2)})
        llegada = date.fromisoformat(caso['fechas']['llegada_importacion'])
        en_temporada = P.get('temporada_desde', 1) <= llegada.month <= P.get('temporada_hasta', 4)
        por_clase = defaultdict(int)
        for p, u in lote.items():
            por_clase[self._abast_clase(sum(ventas[p.id][ventana]) / 6, P)] += u
        lote_info = {
            'fecha': caso['fechas']['llegada_importacion'], 'unidades': sum(lote.values()), 'costo': costo_imp,
            'usd': round(costo_imp / P.get('tipo_cambio', 3.75), 2), 'demanda_12_meses': demanda_lote, 'minimo': minimo,
            'en_temporada': en_temporada, 'modelos_incluidos': len(lote), 'por_clase': dict(por_clase),
            'ahorro_frente_a_peru': ahorro_lote,
            'modelos': [{'modelo': filas[p.default_code]['modelo'] if p.default_code in filas else p.name, 'codigo': p.default_code,
                         'unidades': u, 'costo': round(u * precio[p][1], 2)}
                        for p, u in sorted(lote.items(), key=lambda x: -x[1])[:8]],
            'regla': 'Lote = 12 meses de demanda de los modelos que rotan (clase A primero), mínimo %s consolas; llega el %s, '
                     'dentro de la temporada de enero a abril: el pedido se hace sí o sí.' % (minimo, llegada.strftime('%d/%m/%Y'))}
        riesgo = sum(f['venta_en_riesgo'] for f in orden)
        caja = caso['caja']
        sistema = sum(c['sistema'] for c in caja['saldos'])
        conciliado = sum(c['conciliado'] for c in caja['saldos'])
        disponible = conciliado - caja['obligaciones'] - caja['reserva_minima']
        plan = self._abast_alternativas(orden, caso, disponible, costo_imp)
        _espera, b, c = plan['alternativas']
        plan['importacion_bc'] = lote_info
        plan['calendario'] = self._abast_calendario(caso, b, lote_info, plan, orden)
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
        # Para los gráficos: ventas mensuales de todas las consolas, reparto por tienda, peso y utilidad de los 4 principales.
        ventas_mensuales = [{'periodo': per, 'unidades': sum(ventas[p.id][i] for p in consolas)}
                            for i, per in enumerate(caso['periodos'][:12])]
        tiendas = defaultdict(int)
        inicio6 = datetime.fromisoformat(caso['fechas']['inicio']).replace(month=6, year=2026)
        for l in self.env['sale.order.line'].sudo().search([('order_id.state', '=', 'sale'), ('product_id', 'in', consolas.ids),
                                                             ('order_id.date_order', '>=', inicio6)]):
            tiendas[(l.order_id.origin or 'Tienda La 50').replace('Tienda ', '')] += int(l.product_uom_qty)
        total_t = sum(tiendas.values()) or 1
        er = plan['estado_resultados']
        margen_unidad = lambda f: caso['valor_por_consola_faltante'] - er['porcentaje_con_pantalla'] * er['costo_promedio_pantalla'] \
            - f['costo_importado']
        principales = sorted(orden, key=lambda f: -f['demanda_mensual'])[:4]
        utilidad_modelos = [{'modelo': f['modelo'], 'codigo': f['codigo'], 'demanda_mensual': f['demanda_mensual'],
                             'participacion': round(f['demanda_mensual'] / (total6 / 6), 3) if total6 else 0,
                             'utilidad_mensual': round(f['demanda_mensual'] * margen_unidad(f), 2),
                             'utilidad_protegida': round(f['faltan_hasta_importacion'] * margen_unidad(f), 2)}
                            for f in principales]
        resto_mes = total6 / 6 - sum(f['demanda_mensual'] for f in principales)
        sv_unid = sum(stock[p.id]['conteo'] for p in sin_venta_p)
        sv_valor = round(sum(stock[p.id]['conteo'] * self._abast_precios(p)[1] for p in sin_venta_p), 2)
        stock_total = sum(stock[p.id]['conteo'] for p in consolas)
        clases = {'A': 0, 'B': 0, 'C': 0}
        for p in consolas:
            clases[self._abast_clase(sum(ventas[p.id][ventana]) / 6, P)] += 1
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
                'origen_datos': 'Ventas registradas en el ERP de las dos tiendas (La 50 y Carabayllo), precios del catálogo de la '
                                'empresa y el 77 % de consolas vendidas con pantalla (40 de 52 notas de venta).',
                'ventas_mensuales': ventas_mensuales,
                'por_tienda': [{'tienda': t, 'unidades': u, 'participacion': round(u / total_t, 3)}
                               for t, u in sorted(tiendas.items(), key=lambda x: -x[1])],
                'principales': [{'modelo': u['modelo'], 'demanda_mensual': u['demanda_mensual'], 'participacion': u['participacion']}
                                for u in utilidad_modelos] + [{'modelo': 'Otros 175 modelos', 'demanda_mensual': round(resto_mes, 2),
                                                               'participacion': round(resto_mes / (total6 / 6), 3) if total6 else 0}],
                'modelos': [dict({k: f[k] for k in ('codigo', 'modelo', 'ventas_por_mes', 'demanda_mensual', 'demanda_3m',
                                                    'demanda_12m', 'demanda_90d')}, clase=self._abast_clase(f['demanda_mensual'], P),
                                 tendencia=self._abast_tendencia(f['demanda_mensual'], f['demanda_3m']))
                            for f in sorted(orden, key=lambda f: (-f['demanda_mensual'], f['modelo']))]},
            'logistica': {
                'stock_erp': sum(f['stock_erp'] for f in orden), 'conteo': sum(f['conteo'] for f in orden),
                'diferencia': sum(f['diferencia'] for f in orden),
                'faltan': sum(f['faltan_hasta_importacion'] for f in orden),
                'stock_total_contado': stock_total, 'sin_rotacion': {'unidades': sv_unid, 'valor': sv_valor,
                                                                     'modelos': sin_venta,
                                                                     'participacion': round(sv_unid / stock_total, 3) if stock_total else 0},
                'alertas': [{'modelo': f['modelo'], 'fecha': f['alerta'], 'vencida_dias': f['alerta_vencida_dias'],
                             'limite_importar': f['limite_importar']} for f in orden if f.get('alerta')],
                'regla_alerta': 'Alerta de compra = fecha de agotamiento − %s días; primero la clase A.' % P.get('dias_alerta', 14),
                'regla': 'Cobertura = conteo ÷ venta diaria. <15 días crítico; <90 en riesgo; >180 sobrestock. '
                         'Venta en riesgo = consolas que faltan hasta la importación × S/ %s.' % format(caso['valor_por_consola_faltante'], ','),
                'venta_en_riesgo': riesgo,
                'modelos': [{k: f[k] for k in ('codigo', 'modelo', 'stock_erp', 'conteo', 'conteo_tienda', 'conteo_almacen',
                                               'diferencia', 'ajuste_pendiente', 'cobertura_dias', 'se_agota', 'estado',
                                               'faltan_hasta_importacion', 'venta_en_riesgo', 'conteo_carabayllo', 'alerta',
                                               'alerta_vencida_dias', 'limite_importar', 'transferir', 'clase')} for f in orden]},
            'operaciones': {
                'regla': 'Compra en Perú = demanda de 90 días + 15 días de reserva − conteo, solo si ya pasó la fecha límite para importar; el resto va en el lote de temporada (12 meses, mínimo 900 consolas).',
                'proveedores': caso['proveedores'], 'compra_local_unidades': sum(f['compra_local'] for f in orden),
                'compra_local_costo': round(sum(f['costo_compra_local'] for f in orden), 2),
                'importacion_unidades': lote_info['unidades'], 'importacion_costo': costo_imp,
                'sobrecosto_compra_local': c['sobrecosto'], 'plan': plan,
                'regla_sobrecosto': 'Sobrecosto = unidades compradas en Perú × (precio local − costo importado). La compra local '
                                    'cubre hasta que llegue la importación y la importación cubre el ciclo siguiente: no son '
                                    'alternativas por las mismas unidades, así que sus costos no se restan entre sí.',
                # Estado, cobertura y agotamiento (los mismos de Logística) para explicar por qué se compra en Perú.
                'modelos': [{k: f[k] for k in ('codigo', 'modelo', 'precio_venta', 'precio_local', 'costo_importado',
                                               'compra_local', 'costo_compra_local', 'importacion', 'costo_importacion',
                                               'estado', 'cobertura_dias', 'se_agota', 'limite_importar', 'limite_vencido')}
                            for f in orden],
                'trimoto': trimoto, 'lote': lote_info,
                'regla_limite': 'Fecha límite para importar = agotamiento − (%s + %s) días; si ya pasó, se compra en Perú solo lo '
                                'que falta hasta que llegue el lote.' % (P['dias_importacion'], P.get('dias_alerta', 14)),
                'persona': 'El gerente decide sobre la trimoto y aprueba la compra.'},
            'finanzas': {
                'saldos': caja['saldos'], 'total_sistema': sistema, 'total_conciliado': conciliado,
                'diferencia': conciliado - sistema, 'causas': caja['diferencias'],
                'obligaciones': caja['obligaciones'], 'reserva_minima': caja['reserva_minima'],
                'disponible': disponible,
                'regla': 'Cada cobro debe coincidir en importe, fecha y referencia.',
                'persona': 'Finanzas aprueba la corrección antes de usar el saldo.',
                'adelanto_importacion': plan['adelanto_importacion'], 'saldo_importacion': plan['saldo_importacion'],
                'sobrecosto_compra_local': b['sobrecosto'], 'pago_16_12': b['pago_hoy'],
                'estado_resultados': plan['estado_resultados'], 'plan': plan,
                'detalle_obligaciones': caja.get('detalle_obligaciones', []), 'calendario': plan['calendario'],
                'ahorro_lote': lote_info['ahorro_frente_a_peru'], 'utilidad_modelos': utilidad_modelos},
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


def _s(v, d=0):
    return 'S/ ' + ('{:,.%df}' % d).format(v)


def _consolas(modelos):
    """«48 consolas para Kia Rio 2017 y 39 para Changan Star»: el producto y el modelo de auto de cada compra."""
    partes = [('%s consolas para %s' if not k else '%s para %s') % (m['unidades'], m['modelo'])
              for k, m in enumerate(x for x in modelos if x['unidades'])]
    return partes[0] if len(partes) == 1 else ', '.join(partes[:-1]) + ' y ' + partes[-1] if partes else ''


def _f(iso):
    return '/'.join(reversed(str(iso)[:10].split('-'))) if iso else '—'


def _pct(v):
    return '%s %%' % round(100 * v)


class NarrativaCaso(models.AbstractModel):
    _inherit = 'mys.ops.api'

    def _abast_narrativa(self, r, etapa, estado, caso=None):
        """Lo que el gerente lee en cada tarjeta del recorrido: qué encontró el agente, por qué importa, cifras y gráfico."""
        com, log, ope, fin, plan = r['comercial'], r['logistica'], r['operaciones'], r['finanzas'], r['ceo']
        alt = {a['opcion']: a for a in plan['alternativas']}
        b = alt['B']
        modelos = {m['codigo']: m for m in log['modelos']}
        principales = com['principales'][:4]
        peso4 = sum(p['participacion'] for p in principales)
        ventas = [v['unidades'] for v in com['ventas_mensuales']]
        if etapa == 'a_comercial':
            return {
                'titulo': 'Qué se vende',
                'hallazgo': 'Las dos tiendas venden %s consolas al mes; en noviembre llegaron a %s, el triple que hace un año. '
                            'Kia Rio, Changan Star, Toyota Yaris y Hyundai Accent son el %s de esa venta.'
                            % (round(com['consolas_por_mes']), ventas[-1], _pct(peso4)),
                'importancia': 'Esos cuatro modelos son clase A y van en subida: si falta su consola se pierde el kit completo '
                               '(S/ 605 con pantalla). En cambio, %s de los %s modelos no vendieron nada en seis meses.'
                               % (com['modelos_sin_venta_6_meses'], com['modelos_en_catalogo']),
                'cifras': [{'etiqueta': 'Consolas al mes', 'valor': str(round(com['consolas_por_mes'])), 'tono': 'neutro'},
                           {'etiqueta': 'Noviembre', 'valor': '%s (×3 en un año)' % ventas[-1], 'tono': 'alerta'},
                           {'etiqueta': '4 principales', 'valor': _pct(peso4), 'tono': 'ok'},
                           {'etiqueta': 'Sin ventas en 6 meses', 'valor': '%s modelos' % com['modelos_sin_venta_6_meses'], 'tono': 'peligro'}],
                'graficos': [{'tipo': 'anillo', 'titulo': 'Peso de cada modelo en la venta (jun–nov)',
                              'datos': [{'etiqueta': p['modelo'], 'valor': p['participacion']} for p in com['principales']]},
                             {'tipo': 'linea', 'titulo': 'Consolas vendidas por mes (dos tiendas)',
                              'datos': [{'etiqueta': v['periodo'][2:].replace('-', '/'), 'valor': v['unidades']} for v in com['ventas_mensuales']]}]}
        if etapa == 'a_logistica':
            star, rio = modelos.get('MSCA1219'), modelos.get('MSK0545')
            vencidas = [m for m in log['modelos'] if m.get('alerta_vencida_dias')]
            transf = [m['modelo'] for m in log['modelos'] if m.get('transferir')]
            sr = log['sin_rotacion']
            faltantes = ' y '.join('%s %s' % (abs(m['diferencia']), m['modelo'])
                                   for m in log['modelos'] if m['diferencia'] < 0)
            texto = ('Alerta: en el kárdex hay un conteo físico de %s consolas que todavía no se aprueba, frente a %s en el sistema'
                     % (log['conteo'], log['stock_erp']))
            texto += (' (faltan %s).' % faltantes) if faltantes else '.'
            texto += (' Esta diferencia debió marcarse cuando se registró el conteo, antes de que el sistema siguiera '
                      'calculando compras con %s.' % log['stock_erp'])
            texto += (' Con lo contado, Changan Star se acaba el %s y Kia Rio el %s; sus alertas de compra debieron saltar el %s y el %s.'
                      % (_f(star['se_agota']), _f(rio['se_agota']), _f(star['alerta']), _f(rio['alerta'])))
            if transf:
                texto += ' Carabayllo ya no tiene %s: primero se transfiere desde el almacén central.' % ' ni '.join(transf)
            porque = ('Hasta que llegue el lote (%s) faltarían %s consolas: %s en ventas en riesgo. Además, %s de las %s consolas '
                      'en stock (%s) son de modelos que no se venden.' % (_f(r['llegada_importacion']), log['faltan'],
                                                                         _s(log['venta_en_riesgo']), sr['unidades'],
                                                                         log['stock_total_contado'], _pct(sr['participacion'])))
            porque += (' El agente sugiere que almacén valide si el conteo físico es correcto y apruebe el ajuste en el kárdex: '
                       'el agente no corrige el stock.')
            return {
                'titulo': 'Qué hay y cuándo se acaba',
                'hallazgo': texto, 'importancia': porque,
                'cifras': [{'etiqueta': 'Conteo físico sin aprobar', 'valor': '%s vs %s (−%s)' % (log['conteo'], log['stock_erp'], abs(log['diferencia'])), 'tono': 'peligro'},
                           {'etiqueta': 'Alertas vencidas', 'valor': str(len(vencidas)), 'tono': 'peligro'},
                           {'etiqueta': 'Venta en riesgo', 'valor': _s(log['venta_en_riesgo']), 'tono': 'peligro'},
                           {'etiqueta': 'Stock que no rota', 'valor': _pct(sr['participacion']), 'tono': 'alerta'}],
                'graficos': [{'tipo': 'barras_cobertura', 'titulo': 'Días de stock frente a la llegada del lote (90 días)',
                              'meta': 90, 'alerta': 14,
                              'datos': [{'etiqueta': m['modelo'], 'valor': m['cobertura_dias'] or 0, 'estado': m['estado'],
                                         'nota': ('se acaba el %s' % _f(m['se_agota'])) if m['se_agota'] else 'sobrestock'}
                                        for m in log['modelos']]}]}
        if etapa == 'a_compra':
            lote = ope['lote']
            vencidos = [m for m in ope['modelos'] if m.get('limite_vencido') and modelos.get(m['codigo'], {}).get('faltan_hasta_importacion')]
            hoy = b['compra_inicial']['modelos'] if b.get('compra_inicial') else []
            dif = b.get('compra_diferida')
            return {
                'titulo': 'Qué comprar y dónde',
                'hallazgo': 'Para %s ya pasó la fecha límite para importar (%s): solo llegan a tiempo si se compran en Perú. '
                            'Hoy: %s%s.' % (', '.join(m['modelo'] for m in vencidos), ', '.join(_f(m['limite_importar']) for m in vencidos),
                                            ' y '.join('%s %s' % (m['unidades'], m['modelo']) for m in hoy),
                                            ('; el %s: %s' % (_f(dif['fecha']), ', '.join('%s %s' % (m['unidades'], m['modelo']) for m in dif['modelos']))) if dif else ''),
                'importancia': 'Comprar en Perú cuesta %s más que importar, pero evita quedarse sin stock. Lo demás va en el lote de '
                               'temporada: %s consolas de %s modelos que sí se venden (US$ %s), que llega en temporada y ahorra %s '
                               'frente a comprarlas en Perú.' % (_s(b['sobrecosto']), lote['unidades'], lote['modelos_incluidos'],
                                                                '{:,.0f}'.format(lote['usd']), _s(lote['ahorro_frente_a_peru'])),
                'cifras': [{'etiqueta': 'En Perú (urgente)', 'valor': '%s consolas · %s' % (b['unidades_locales'], _s(b['compra_local'])), 'tono': 'alerta'},
                           {'etiqueta': 'Lote a China', 'valor': '%s consolas · US$ %s' % (lote['unidades'], '{:,.0f}'.format(lote['usd'])), 'tono': 'ok'},
                           {'etiqueta': 'Sobrecosto en Perú', 'valor': _s(b['sobrecosto']), 'tono': 'alerta'},
                           {'etiqueta': 'Ahorro del lote', 'valor': _s(lote['ahorro_frente_a_peru']), 'tono': 'ok'}],
                'graficos': [{'tipo': 'comparacion', 'titulo': 'Costo por consola: Perú frente a China',
                              'datos': [{'etiqueta': 'En Perú', 'unidades': b['unidades_locales'], 'valor': b['compra_local'],
                                         'unitario': round(b['compra_local'] / b['unidades_locales'], 2) if b['unidades_locales'] else 0},
                                        {'etiqueta': 'Lote a China', 'unidades': lote['unidades'], 'valor': lote['costo'],
                                         'unitario': round(lote['costo'] / lote['unidades'], 2) if lote['unidades'] else 0}],
                              'clases': lote['por_clase']}]}
        if etapa == 'a_mantenimiento':
            t = ope['trimoto']
            ok = estado == 'ok'
            return {
                'titulo': 'Quién recoge la compra',
                'hallazgo': 'La trimoto lleva %s días y %s km sin mantenimiento preventivo; el máximo es %s días o %s km.'
                            % (t['dias'], '{:,}'.format(t['km_recorridos']), t['intervalo_dias'], '{:,}'.format(t['intervalo_km'])),
                'importancia': ('El gerente aprobó el preventivo (S/ 180) y el recojo con transporte externo (S/ 25).' if ok else
                                'No puede recoger la compra del 19/12. Decide el gerente: preventivo (S/ 180) y transporte externo '
                                '(S/ 25), o arriesgar el vehículo.'),
                'cifras': [{'etiqueta': 'Días sin preventivo', 'valor': '%s de %s' % (t['dias'], t['intervalo_dias']), 'tono': 'peligro'},
                           {'etiqueta': 'Km sin preventivo', 'valor': '%s de %s' % ('{:,}'.format(t['km_recorridos']), '{:,}'.format(t['intervalo_km'])), 'tono': 'peligro'},
                           {'etiqueta': 'Solución', 'valor': 'S/ 205', 'tono': 'ok' if ok else 'alerta'}],
                'graficos': [{'tipo': 'estado', 'titulo': 'Uso desde el último preventivo',
                              'datos': [{'etiqueta': 'Días', 'valor': t['dias'], 'limite': t['intervalo_dias']},
                                        {'etiqueta': 'Kilómetros', 'valor': t['km_recorridos'], 'limite': t['intervalo_km']}]}]}
        if etapa == 'a_finanzas':
            er = fin['estado_resultados']
            porque = ('Con B se pagan hoy %s (compra en Perú, adelanto del lote y servicios): alcanza. Esa compra protege %s de '
                      'utilidad; Kia Rio y Changan Star aportan la mayor parte.' % (_s(fin['pago_16_12']), _s(er['utilidad_operativa'])))
            if estado != 'ok':
                porque += ' Finanzas debe aprobar la corrección de %s antes de usar el saldo.' % _s(abs(fin['diferencia']))
            return {
                'titulo': 'Si alcanza el dinero',
                'hallazgo': 'La caja del sistema dice %s y los bancos y arqueos %s: un Yape de S/ 150 registrado dos veces y una '
                            'comisión de Culqi de S/ 80 sin registrar. Después de la corrección quedan %s disponibles.'
                            % (_s(fin['total_sistema']), _s(fin['total_conciliado']), _s(fin['disponible'])),
                'importancia': porque,
                'cifras': [{'etiqueta': 'Diferencia de caja', 'valor': '−' + _s(abs(fin['diferencia'])), 'tono': 'alerta'},
                           {'etiqueta': 'Disponible', 'valor': _s(fin['disponible']), 'tono': 'ok'},
                           {'etiqueta': 'Pago de hoy (B)', 'valor': _s(fin['pago_16_12']), 'tono': 'neutro'},
                           {'etiqueta': 'Utilidad protegida', 'valor': _s(er['utilidad_operativa']), 'tono': 'ok'}],
                'graficos': [{'tipo': 'utilidad_modelos', 'titulo': 'Utilidad que aporta cada modelo principal',
                              'datos': [{'etiqueta': u['modelo'], 'valor': u['utilidad_protegida'], 'mensual': u['utilidad_mensual']}
                                        for u in fin['utilidad_modelos']]}]}
        if etapa == 'a_ceo':
            decidida = caso and caso.decision_compra
            return {
                'titulo': 'Qué conviene hacer',
                'hallazgo': ('El gerente eligió %s. Motivo: %s' % (caso.decision_compra, caso.motivo_decision or '—')) if decidida else
                            {'A': 'Recomiendo A: esperar el lote de temporada de China sin comprar en Perú.',
                             'B': 'Recomiendo B: comprar en Perú solo las consolas que ya no llegan a tiempo y pedir hoy el lote de temporada a China.',
                             'C': 'Recomiendo C: comprar hoy en Perú todas las consolas que faltan y pedir el lote de temporada a China.'}[plan['opcion_recomendada']],
                'importancia': 'Esperar (A) arriesga %s en ventas. B cuesta %s de sobrecosto y protege %s de utilidad; C compra más hoy '
                               '(%s) sin proteger más ventas. También conviene liquidar las %s consolas que no rotan y mantener la '
                               'alerta de 14 días para que no se repita.' % (_s(alt['A']['venta_en_riesgo']), _s(b['sobrecosto']),
                                                                             _s(fin['estado_resultados']['utilidad_operativa']),
                                                                             _s(alt['C']['pago_hoy']), log['sin_rotacion']['unidades']),
                'cifras': [{'etiqueta': 'Pago de hoy (B)', 'valor': _s(b['pago_hoy']), 'tono': 'neutro'},
                           {'etiqueta': 'Sobrecosto (B)', 'valor': _s(b['sobrecosto']), 'tono': 'alerta'},
                           {'etiqueta': 'Utilidad protegida', 'valor': _s(fin['estado_resultados']['utilidad_operativa']), 'tono': 'ok'},
                           {'etiqueta': 'Lote de temporada', 'valor': '%s consolas' % ope['lote']['unidades'], 'tono': 'ok'}],
                'graficos': [{'tipo': 'calendario', 'titulo': 'Calendario de compras y pagos (alternativa B)',
                              'datos': [{'fecha': _f(h['fecha']), 'tipo': h['tipo'], 'accion': h['accion'],
                                         'monto': _s(h['monto']) if h['monto'] else ''} for h in plan['calendario']]}]}
        return None

    def _abast_tarjetas_ceo(self, r):
        """Las tres alternativas como tarjetas para la parada final del gerente."""
        alt = {a['opcion']: a for a in r['ceo']['alternativas']}
        er = r['finanzas']['estado_resultados']
        lote = r['operaciones']['lote']

        def compras(a):
            lineas = []
            for c in (a.get('compra_inicial'), a.get('compra_diferida')):
                if c and c['unidades']:
                    lineas.append('%s · Perú: %s (%s)' % (_f(c['fecha']), _consolas(c['modelos']), _s(c['costo'])))
            return lineas

        china = 'Lote a China: %s consolas de %s modelos que se venden, llega el %s' % (
            lote['unidades'], lote['modelos_incluidos'], _f(lote['fecha']))
        sin_stock = ['%s · se acaban las consolas para %s (faltan %s)' % (_f(m['se_agota']), m['modelo'], m['faltan_hasta_importacion'])
                     for m in sorted(r['logistica']['modelos'], key=lambda m: m['se_agota'] or '9')
                     if m['faltan_hasta_importacion']]
        return [
            {'opcion': 'A', 'titulo': 'Esperar el lote de China', 'recomendada': alt['A']['recomendada'],
             'texto': 'No comprar consolas en Perú. Faltarían %s consolas hasta que llegue el lote el %s.' % (
                 alt['A']['faltan'], _f(lote['fecha'])),
             'lineas': sin_stock,
             'cifras': [['Pago de hoy', 'S/ 0'], ['Ventas en riesgo', _s(alt['A']['venta_en_riesgo'])]]},
            {'opcion': 'B', 'titulo': 'Comprar en Perú solo lo urgente', 'recomendada': alt['B']['recomendada'],
             'texto': 'Comprar en Perú solo las consolas que ya no llegan a tiempo desde China.',
             'lineas': compras(alt['B']) + [china],
             'cifras': [['Pago de hoy', _s(alt['B']['pago_hoy'])], ['Sobrecosto', _s(alt['B']['sobrecosto'])],
                        ['Utilidad protegida', _s(er['utilidad_operativa'])]]},
            {'opcion': 'C', 'titulo': 'Comprar todo hoy con reserva', 'recomendada': alt['C']['recomendada'],
             'texto': 'Comprar hoy en Perú todas las consolas que faltan, con 15 días de reserva.',
             'lineas': compras(alt['C']) + [china],
             'cifras': [['Pago de hoy', _s(alt['C']['pago_hoy'])], ['Sobrecosto', _s(alt['C']['sobrecosto'])]]}]
