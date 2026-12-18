# Módulos, agentes y herramientas · MYS Hermanos · G7

Complementa la imagen `arquitectura_sistema.png`. Las pestañas son las del menú lateral de Odoo; las herramientas son las que tiene cada agente en n8n (`app/agente-sie/n8n/workflows/W*.json`). Toda herramienta pasa por la compuerta, que revisa el rol del usuario y **solo lee** de Odoo: ningún agente aprueba, compra, ajusta stock ni concilia.

## 1. Módulos (pestañas del menú) y agentes que los usan

| Sección | Pestaña | Qué se registra o se ve | Roles que la ven | Agentes que leen sus datos |
|---|---|---|---|---|
| Inicio | Vista general | Indicadores estratégicos por área y alertas internas | Todos | Todos (cada uno emite las alertas de su rol) |
| Gestión comercial | Contactos | Clientes y su perfil | Ventas, Gerencia | W4 |
| | Leads | Interesados nuevos | Ventas, Gerencia | W4 |
| | CRM / Oportunidades | Oportunidades por etapa | Ventas, Gerencia | W4 |
| | Inventario | Stock por producto | Todos | W4, W6, W8, W7 |
| | Cotizaciones | Versiones, aceptación y vigencia | Ventas, Gerencia | W4 |
| | Ventas | Pedidos confirmados | Ventas, Gerencia | W4, W8 (despachos), W9 (facturación) |
| | Catálogo | 403 productos y precios | Todos | W4 |
| | Evaluación comercial | Evaluación I03 de la cotización | Ventas, Gerencia | W4 |
| | Decisiones del dueño | Descuentos y excepciones comerciales | Ventas, Gerencia | W4 |
| | Trazabilidad | Bitácora de cada solicitud | Ventas, Gerencia | W4 |
| Inteligencia artificial | Centro de Agentes IA | Chat por rol, orquestador y caso integrado | Todos | Todos; W7 lee la bitácora del caso |
| Operaciones y finanzas | Panel de operaciones | Indicadores de operación | Almacén, Compras, Finanzas, Gerencia | W9, W7 |
| | Excepciones | Casos que esperan una decisión humana | Almacén, Compras, Finanzas, Gerencia | W6, W8, W9, W7 |
| | Compras y comprobantes | Órdenes de compra y cotejo de 3 vías | Compras, Finanzas, Gerencia | W6, W9, W7 |
| | Reposición inteligente | Punto de pedido y cantidad sugerida | Compras, Gerencia | W6, W7 |
| | Almacén y ubicaciones | Ubicación ZONA-RACK-NIVEL y clase ABC | Almacén, Compras, Gerencia | W8, W7 |
| | Rutas de reparto | Hojas de ruta de la cuatrimoto | Almacén, Gerencia | W8, W7 |
| | Equipos y mantenimiento | Preventivos (trimoto: 180 días o 1,500 km) | Almacén, Compras, Gerencia | W6, W8, W7 |
| | Facturas, cobros y pagos | Facturas, boletas, cobros y pagos | Finanzas, Gerencia | W9, W7 |
| | Conciliación bancaria | Extractos y movimientos del banco | Finanzas, Gerencia | W9 |
| | Libros contables | Asientos y libros del PCGE | Finanzas, Gerencia | W9 |
| | Presupuesto | Metas del mes frente a lo real | Finanzas, Gerencia | W9 |

**En el caso del examen,** cada agente toma sus datos de estos módulos:
- **W4:** Ventas y Catálogo.
- **W8:** Inventario y Almacén (stock frente al conteo).
- **W6:** Compras, Reposición y Equipos (trimoto).
- **W9:** Facturas, cobros y pagos, y Conciliación bancaria (cierre de cajas).
- **W7:** recibe todo a través del orquestador.

## 2. Herramientas de cada agente

### W4 · Agente Comercial (19 herramientas) · rol Ventas y Gerencia
- **buscar_productos:** busca en el catálogo por nombre, SKU o categoría, con precios verificados en Odoo.
- **consultar_disponibilidad:** stock físico, reservado y disponible de un SKU.
- **consultar_cliente:** estado del cliente (activo, identidad revisada, segmento), sin datos personales.
- **perfil_cliente:** nivel del cliente (nuevo, ocasional, frecuente, mayorista), compras de 6 meses, ticket promedio y descuento que le corresponde.
- **segmentar_clientes:** cartera por capacidad de compra y clientes afines a una categoría.
- **rotacion_productos:** unidades vendidas, días sin venderse y cobertura del stock.
- **buscar_cotizaciones:** encuentra cotizaciones por número, cliente o código, con versiones e historial.
- **consultar_cotizacion:** líneas, total, vigencia, estado y aceptaciones de una versión.
- **validar_cotizacion:** identifica la versión aceptada y arma la solicitud I03.
- **enviar_solicitud_i03:** envía la evaluación a la compuerta CRM–ERP y devuelve la respuesta tipificada. No crea pedidos.
- **consultar_solicitud:** respuesta guardada de una solicitud SOL-….
- **reanudar_solicitud:** reanuda una solicitud pendiente cuando Odoo vuelve.
- **ver_bitacora:** eventos de una correlación COR-… en orden.
- **proponer_cambio_cotizacion:** propone cambios de cantidad, descuento o productos con vista previa. No modifica nada.
- **consultar_precedentes:** decisiones anteriores del gerente en casos parecidos. Es contexto, no autoriza.
- **escalar_al_dueno:** pide una decisión humana; el dueño la atiende en «Decisiones del dueño».
- **consultar_escalamiento:** estado de un escalamiento ESC-…; es la única prueba de lo que decidió el dueño.
- **caso_abastecimiento** (bloque comercial): demanda por modelo de consola, tendencia, clase y participación.
- **base_conocimiento:** reglas del negocio del menú Base de conocimiento (alerta de 14 días, clases A/B/C, plazos, mínimo de 900, reserva, preventivo).

### W8 · Agente de Logística (8 herramientas) · rol Almacén y Gerencia
- **ubicacion_producto:** dónde está un producto (ZONA-RACK-NIVEL), su clase ABC, stock por ubicación y antigüedad. Entiende sinónimos y faltas de ortografía.
- **movimientos_almacen:** recepciones por recibir, despachos por preparar o entregar, con atrasos.
- **rutas_reparto:** hoja de ruta de la cuatrimoto de un día (paradas, km, minutos, carga y entregas sin ruta).
- **mantenimiento_equipos:** estado de los preventivos y si el equipo está disponible.
- **excepciones_abiertas:** excepciones que esperan una decisión humana.
- **escalar_excepcion:** escala una excepción al gerente (tarea y correo). No aprueba.
- **caso_abastecimiento** (bloque logística): stock del ERP frente al conteo, días de stock, fecha de agotamiento, alertas, transferencias y venta en riesgo.
- **base_conocimiento:** reglas del negocio del menú Base de conocimiento (alerta de 14 días, clases A/B/C, plazos, mínimo de 900, reserva, preventivo).

### W6 · Agente de Operaciones (10 herramientas) · rol Compras y Gerencia
- **reposicion_sugerida:** ventas por día, plazo del proveedor, stock de seguridad, punto de pedido y cuánto pedir.
- **plazo_reposicion:** cuánto demora reponer un producto y cuándo llegaría por cada proveedor (nacional o extranjero).
- **ordenes_compra:** órdenes con fechas, atrasos y lo recibido frente a lo pedido y facturado.
- **comprobantes_proveedor:** cotejo de 3 vías (orden = recepción = comprobante) y lo facturado de más.
- **movimientos_almacen:** recepciones pendientes y su atraso.
- **mantenimiento_equipos:** días y km desde el último preventivo y si el equipo está bloqueado.
- **excepciones_abiertas:** excepciones abiertas.
- **escalar_excepcion:** escala una excepción al gerente.
- **caso_abastecimiento** (bloque operaciones): fecha límite para importar, compra en Perú (B y C), lote de temporada a China y estado de la trimoto.
- **base_conocimiento:** reglas del negocio del menú Base de conocimiento (alerta de 14 días, clases A/B/C, plazos, mínimo de 900, reserva, preventivo).

### W9 · Agente de Finanzas (14 herramientas) · rol Finanzas y Gerencia
- **situacion_financiera:** cuentas por cobrar y por pagar con antigüedad, ventas por facturar y bancos.
- **resultados_gerenciales:** ventas, margen y flujo de efectivo del mes frente al anterior, con sus puentes.
- **trazabilidad_financiera:** rastro de un documento con el asiento PCGE de cada paso (venta → entrega → factura → cobro → banco).
- **control_entrega_factura:** entregas frente a facturas, mediana de días y pendientes de más de 24 h por cada 100 entregas.
- **factura_lista:** si una venta está lista para facturar, bloqueada o ya emitida.
- **flujo_caja:** caja proyectada por semana y alerta si quedaría negativa.
- **simular_caja:** cómo cambia la caja si un cobro o un pago se mueve de fecha. No registra nada.
- **presupuesto_vs_real:** metas del mes frente a lo real (resultados, compras y caja), con desviaciones.
- **indicadores_operacion:** días de inventario, de cobro y de pago, y ciclo de caja.
- **comprobantes_proveedor:** cotejo de 3 vías antes de pagar.
- **excepciones_abiertas:** excepciones abiertas.
- **escalar_excepcion:** escala una excepción al gerente.
- **caso_abastecimiento** (bloque finanzas): cierre de cajas, diferencia, disponible, pago del 16/12, saldo del lote y estado de resultados de la compra urgente.
- **base_conocimiento:** reglas del negocio del menú Base de conocimiento (alerta de 14 días, clases A/B/C, plazos, mínimo de 900, reserva, preventivo).

### W7 · Agente CEO (12 herramientas) · rol Gerencia
- **caso_integrado:** bitácora del caso que coordina el orquestador: etapa, a quién espera y, en cada paso, qué recibió el agente, la regla, el resultado y el siguiente.
- **caso_abastecimiento** (bloque ceo): alternativas A, B y C con costo, sobrecosto, pago de hoy, venta en riesgo y calendario.
- **base_conocimiento:** reglas del negocio del menú Base de conocimiento (alerta de 14 días, clases A/B/C, plazos, mínimo de 900, reserva, preventivo).
- **indicadores_operacion:** indicadores de todas las áreas.
- **excepciones_abiertas:** lo que espera una decisión humana.
- **reposicion_sugerida:** qué falta pedir.
- **plazo_reposicion:** cuándo llegaría lo que se pide hoy.
- **ordenes_compra:** compras atrasadas o recibidas a medias.
- **ubicacion_producto:** dónde está un producto.
- **rutas_reparto:** entregas del día.
- **mantenimiento_equipos:** equipos bloqueados.
- **factura_lista:** si una venta se puede facturar.

## 3. Cómo usa el CEO a los demás agentes

El CEO **no llama a los otros agentes ni les da órdenes**. Trabaja sobre lo que ellos ya entregaron:

1. **En el caso (orquestador):** el orquestador sigue la ruta fija W4 → W8 → W6 (compra) → W6 (trimoto) → W9 → W7 y le pasa al CEO lo que dejó cada paso:
   - **W4:** la demanda por modelo (75 consolas al mes; 4 modelos = 55 %).
   - **W8:** los días de stock, las alertas vencidas y la venta en riesgo (85 consolas, S/ 41,055).
   - **W6:** la compra en Perú, el lote de 900 a China y la trimoto.
   - **W9:** el dinero disponible (S/ 34,000), el pago de hoy y la utilidad protegida (S/ 25,202).

   El CEO aplica una regla: comparar el sobrecosto de comprar en Perú con la utilidad que se protege. Con eso arma las alternativas:
   - **A. Esperar:** faltan 85 consolas y hay S/ 41,055 en riesgo.
   - **B. Comprar por partes:** Rio y Star hoy, Yaris el 15/01 y lote a China; pago hoy S/ 5,741.22, sobrecosto S/ 3,456.74, protege S/ 25,202 de utilidad.
   - **C. Comprar todo hoy:** pago hoy S/ 6,571.64, sobrecosto S/ 3,553.16.

   Recomienda B con su calendario (16/12, 15/01, 02/03, 10/03, 16/03), deja su resumen en el caso y **se detiene: el gerente elige A, B o C y escribe el motivo**.
2. **En el chat (W7):** cuando el gerente pregunta, el CEO lee la bitácora del caso (`caso_integrado`) y las cifras del bloque ceo (`caso_abastecimiento`). Si le falta un dato, usa herramientas de lectura de cada área: reposición y compras (como W6), ubicación y rutas (como W8), facturación (como W9) e indicadores generales. Ordena la información por fecha, señala bloqueos, el siguiente paso y quién es responsable. Separa siempre la evidencia, la recomendación de la IA y la decisión humana.
3. **Lo que no hace:** no aprueba, no compra y no cambia documentos. Tampoco usa las herramientas propias de cada área: el presupuesto y la simulación de caja son de W9, y la evaluación de cotizaciones es de W4.

**Frase para la defensa:** «Los agentes de área calculan y entregan su parte con reglas fijas, el orquestador los enlaza en orden y espera a las personas, y el CEO integra esos resultados en tres alternativas comparables; la decisión la toma el gerente».
