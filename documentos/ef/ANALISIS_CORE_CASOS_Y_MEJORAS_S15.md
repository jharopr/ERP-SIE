# MYS: capacidades, casos de uso y mejoras para la demostración de agentes S15

**Curso:** UNI / FIIS · GE703 · Sistemas Integrados Empresariales · 2026-2.  
**Fecha de revisión:** 9 de diciembre de 2026, Lima.  
**Base revisada:** rama `pc4`, commit `4287098`; addon `mys_erp` versión `18.0.5.0.0`.  
**Alcance del documento:** diagnóstico y propuesta; no modifica procesos ni implementa las mejoras descritas.

## 1. Qué debería poder hacer el sistema

El sistema debe ayudar a MYS a **vender mercadería que pueda atender, comprar lo necesario, preparar y entregar el pedido, facturar con sustento y reconocer el cobro o pago correcto**. El agente debe convertir los registros de esas operaciones en una recomendación verificable, indicando qué puede hacerse, qué lo impide, quién debe actuar y qué efecto tendría en el servicio, el costo o la caja.

El core de esta revisión es la comercialización de productos de audio y accesorios de MYS. Las instalaciones y los activos que permiten vender o repartir son procesos de apoyo. Producción industrial y MRP no son la prioridad sin una necesidad de fabricación demostrada.

Hay dos recorridos que deben poder explicarse:

```text
Cliente → oportunidad → cotización aceptada → venta y reserva
        → preparación → despacho → recepción aceptada por el cliente
        → factura / cuenta por cobrar → cobro aplicado → conciliación

Necesidad de stock → solicitud / orden de compra → recepción aceptada
                  → cotejo OC–recepción–comprobante
                  → factura / cuenta por pagar → pago → conciliación
```

Los tres flujos del negocio deben permanecer relacionados: **producto**, **información** y **efectivo**. Un pedido confirmado no prueba la entrega; una salida de almacén no prueba por sí sola la aceptación del cliente; una factura no prueba el cobro; un depósito no prueba que se haya identificado y aplicado a la factura correcta.

### Qué exige demostrar S15

La consigna pide una decisión de proceso con evidencia. No exige mostrar todos los módulos en ocho minutos ni crear un chat distinto para cada área.

| Criterio de la rúbrica | Lo que debe verse en pantalla |
|---|---|
| Proceso y decisión | Pregunta concreta, decisión apoyada, responsable y efecto operativo o financiero. |
| Datos y trazabilidad | ID del pedido o caso, documento fuente, condición evaluada, regla y salida. |
| Caso normal | Entrada válida, resultado esperado definido antes de ejecutar y comparación con lo observado. |
| Excepción y control | Una condición distinta, bloqueo o alerta, responsable y acción humana requerida. |
| Evidencia verificable | Capturas o bitácora, versión del agente, datos y pasos que permitan repetir la revisión. |

**Prioridad recomendada:** cerrar y demostrar esos cinco puntos en un caso acotado antes de ampliar funciones.

## 2. Qué existe y qué significa “implementado”

En este documento:

- **Implementado en código:** existe una función, modelo, vista o herramienta para atenderlo. No certifica que la instalación actual lo ejecute correctamente.
- **Brecha detectada:** el código revisado muestra una limitación o una diferencia respecto de la regla que se desea demostrar.
- **Propuesto:** comportamiento o dato de prueba que debe prepararse o desarrollarse; no es evidencia de ejecución.

### Agentes y áreas

| Área | Implementación actual | Pantallas / usuario de demostración |
|---|---|---|
| Comercial | CRM, cotizaciones versionadas, aceptación, evaluación, decisiones de descuento y confirmación. Chat **W4 Comercial**. | Contactos, Leads, CRM / Oportunidades, Cotizaciones, Ventas, Evaluación comercial y Trazabilidad. `vendedor01`. |
| Compras y abastecimiento | Órdenes, recepciones, comprobantes, cotejo de tres vías y reposición probabilística. Chat **W6 Operaciones**. | Compras y comprobantes, Reposición inteligente y Panel de operaciones. `compras01`. |
| Almacén / WMS básico | Existencias, reservas, ubicaciones ABC y movimientos internos. Consulta por W6. | Inventario, Almacén y ubicaciones y vistas nativas de recepciones / despachos. `almacen01`. |
| Logística / TMS básico | Selección de carga por peso y volumen, rutas por distritos, paradas y registro de incidencias. Consulta por W6. | Rutas de reparto y Caso integrado. `almacen01`. |
| Mantenimiento | Activos, preventivos, correctivos y evaluación de disponibilidad del vehículo. Consulta por W6. | Equipos y mantenimiento, Excepciones. Almacén y gerencia. |
| Finanzas operativas | Facturación, cobros, pagos, extractos CSV, conciliación, libros e indicadores. Consulta por W6. | Facturas, cobros y pagos; Conciliación bancaria; Libros contables. `contador01`. |
| Gerencia | Recorrido del caso, excepciones, indicadores y resumen. Chat **W7 CEO**. | Caso integrado, Panel de operaciones y Excepciones. `gerente`. |

Los siete pasos del orquestador —Comercial, Abastecimiento, Mantenimiento, Logística, Facturación, Cobro y CEO— son **funciones de proceso basadas en reglas**. Los tres chats con IA consultan y explican información; no son siete modelos de IA independientes.

W4 puede solicitar evaluaciones y escalamientos comerciales que dejan registros. W6 puede solicitar el escalamiento de una excepción. Esto no equivale a aprobar descuentos, confirmar ventas, recibir mercadería, entregar, emitir facturas o pagar desde el chat. Las acciones de negocio tienen responsables y controles humanos.

### Las cuatro capas de arquitectura en MYS

| Capa | Qué debe quedar demostrado |
|---|---|
| Procesos | El resultado de una etapa habilita o bloquea la siguiente, con intervención humana cuando corresponde. |
| Datos | Pedido, reserva, movimiento, ruta, aceptación, factura y aplicación bancaria pueden relacionarse sin depender de buscar texto libre. |
| Aplicaciones | Odoo soporta la operación; n8n y la compuerta exponen herramientas a W4/W6/W7. WMS/TMS son capacidades dentro del ERP. |
| Infraestructura | Servicios disponibles, permisos, eventos y bitácora permiten consultar y reconstruir el caso. Una falla de conexión se informa como falla, no como ausencia de deuda o stock. |

## 3. Cómo debería responder un agente

Una respuesta útil debe contener conclusión, evidencia, regla, efecto y responsable. Una explicación general de conceptos o un “todo está correcto” no alcanza.

```text
Resultado: LISTO / BLOQUEADO / REQUIERE REVISIÓN / SIN DATOS SUFICIENTES.
Referencia: pedido, caso o documento consultado.
Evidencia: 3 a 6 datos relevantes, con documento fuente y fecha de corte.
Regla: condición aplicada y diferencia encontrada, si existe.
Efecto: cantidad atendible, retraso, importe retenido, saldo o exposición.
Siguiente paso: acción concreta, pantalla y responsable.
Límite: qué dato falta o qué es estimado, sintético o pendiente de autorización.
```

Requisitos de la respuesta:

1. Los importes y cantidades proceden de herramientas; el modelo no los inventa.
2. Si hay varias cotizaciones, productos o casos posibles, identifica la ambigüedad antes de concluir.
3. Distingue disponible, reservado, preparado, despachado y recibido por el cliente.
4. Distingue recomendación, aprobación, ejecución y conciliación.
5. Señala la fecha de corte y el periodo de los indicadores. “Hoy” depende de la fecha real de la consulta.
6. Si no existe una herramienta con el detalle pedido, reconoce el límite. No rellena la respuesta con datos supuestos.
7. Las recomendaciones financieras muestran si el importe incluye IGV. Margen, ingreso y caja no son equivalentes.
8. La bitácora debe permitir contrastar la respuesta con la herramienta y con la actuación humana.

## 4. Datos de partida y límites de los ejemplos

### A. Escenarios previstos en el repositorio

| Referencia | Qué contiene la carga / documentación | Precaución al usarlo |
|---|---|---|
| `CASO-2026-001` / `S00002` | Pedido de 7 `RAD-10X`, total documentado de S/ 3 640,00 con IGV, domicilio en Los Olivos y plazo de pago de 30 días. | El caso empieza antes de completar entrega y factura. No estará listo para facturar hasta cumplir los pasos previos. |
| `CASO-2026-002` / `S00001` | Pedido con recojo en tienda, usado como contraste sin constancia de entrega. | Confirmar que nadie haya validado la salida ni emitido factura en esa base. |
| `ACT-TRI-01` | Trimoto con fecha de último preventivo 01/12/2025 y umbrales sintéticos. La carga final configura 300 kg y 1,00 m³. | La guía PC4 anterior menciona 180 kg y 0,40 m³. Consultar el registro vigente del vehículo. Los días vencidos cambian con la fecha. |
| `F002-00001877` | Comprobante de proveedor observado con tres diferencias: 50 cables frente a 40 recibidos, 24 portafusibles frente a 20 y precio del kit de 138 frente a 120 según el escenario. | No resumir la excepción como si fuera únicamente la diferencia de diez cables. Verificar todos los importes en las líneas actuales. |
| Extracto de demostración | Incluye un depósito de S/ 1 250,00 sin referencia. | Su presencia permite una prueba; no garantiza por sí sola que el motor no lo empareje indebidamente. |

Las cargas usan fechas fijas distintas: `seed_operaciones.py` toma 26/11/2026 y `seed_caso_final.py`, 06/12/2026. Los cálculos operativos usan también la fecha actual. Por eso cambian atrasos, ventanas de 90 días, antigüedad y semanas de caja. Debe registrarse la fecha efectiva de cada prueba.

Los identificadores anteriores son referencias de la demostración prevista. Una base ya utilizada puede tener otros estados, numeraciones y documentos. Leer antes de ejecutar y registrar los IDs realmente observados.

### B. Escenarios controlados propuestos

Los casos con prefijo `PR-S15` en las siguientes secciones son **fixtures propuestas**. Sus números sirven para fijar expectativas comprobables; no se afirma que esos registros existan hoy. Para que el agente los use, deben cargarse y ser devueltos por sus herramientas. Pegar los números en el chat no los convierte en evidencia del ERP.

## 5. Casos de uso: qué preguntar y qué salida esperar

Cada caso identifica la decisión y un contraste normal / excepción. Los textos son ejemplos de calidad esperada, no transcripciones de respuestas ejecutadas. El agente puede redactar distinto si conserva las condiciones y la evidencia.

### CU01. Comercial: prometer únicamente una cantidad atendible

**Decisión:** confirmar una oferta o renegociar cantidad y fecha. Decide Ventas con el cliente; una excepción comercial puede requerir gerencia.  
**Agente / pantalla:** W4; Cotizaciones, Inventario y Evaluación comercial. Herramientas de búsqueda de productos, stock, cotizaciones y validación.  
**Datos propuestos `PR-S15-STOCK`:** un producto almacenable tiene 10 unidades físicas, 3 reservadas para otros pedidos y 7 disponibles. Cotización vigente y aceptada, descuento válido y sin otras restricciones. Normal: solicita 7. Excepción: solicita 8.

**Pregunta:** “¿Puedo confirmar esta cotización? Revisa su versión, aceptación y stock; dime cuánto puedo atender y qué falta”.

**Salida esperada en la excepción, si la herramienta devuelve esos datos:**

```text
No se puede confirmar la entrega completa de 8 unidades con el stock actual.
- Inventario PR-S15-STOCK: 10 físicas − 3 reservadas = 7 disponibles.
- Cotización vigente: solicita 8; falta 1 unidad.
- La evaluación debe tratar el faltante como promesa condicionada.
Ventas debe acordar con el cliente una cantidad parcial o una nueva fecha,
y registrar las condiciones en una nueva versión si cambian las aceptadas.
Compras revisa la reposición. No he confirmado la venta ni reservado stock.
```

**Normal:** evaluación válida para las 7 unidades; la confirmación humana vuelve a comprobar y reservar. **Evidencia:** versión aceptada, resultado de evaluación y cantidades antes/después de confirmar. Si el agente solo obtiene el disponible, debe informar ese dato y reconocer que no tiene el desglose físico/reservado.

### CU02. Comercial: descuento con autorización válida

**Decisión:** mantener el precio o solicitar una excepción. Aprueba gerencia; Ventas no se autoautoriza.  
**Datos propuestos `PR-S15-DESC`:** cotización con stock y aceptación válidos. Normal: descuento 4 %. Excepción: 8 % sin autorización. Para ejecutar la aprobación, verificar además la elegibilidad y evidencia de las políticas comerciales existentes.

**Pregunta a W4:** “Analiza el descuento de esta cotización. ¿Puede continuar o qué autorización falta? No lo apruebes”.

```text
La cotización no puede continuar con 8 % sin autorización vigente del gerente.
- El límite ordinario del sistema es 5 %.
- La versión consultada solicita 8 % y no tiene aprobación válida.
- Resultado de la evaluación: DESCUENTO_SIN_APROBACION.
Ventas puede solicitar revisión si cumple los criterios excepcionales, o
preparar una nueva versión con descuento permitido.
Si el gerente aprueba, debe verificarse la nueva versión autorizada,
registrar su aceptación y evaluarla antes de confirmar.
```

**Evidencia:** resultado real, solicitud, decisión con motivo y versión a la que aplica. La aprobación de una versión anterior o el historial favorable de un cliente no sustituyen la autorización actual.

### CU03. Compras: evitar registrar y pagar una factura de proveedor sin sustento

**Decisión:** declarar conforme el comprobante o retenerlo para revisión. Compras/Almacén verifican; gerencia resuelve la excepción; Finanzas registra y paga según sus permisos.  
**Agente / herramientas:** W6, `ordenes_compra`, `comprobantes_proveedor`, `excepciones_abiertas`. Pantalla Compras y comprobantes.

**Pregunta con datos de la carga:** “Revisa F002-00001877 contra su orden y recepciones. ¿Qué diferencias tiene y qué debe resolverse antes de registrar la factura?”.

```text
El comprobante F002-00001877 está observado; requiere revisión.
- 16GA: se facturaron 50 y se recibieron 40; diferencia de 10 unidades.
- BH-FS2: se facturaron 24 y se recibieron 20; diferencia de 4 unidades.
- SSK4ANL: el precio facturado es S/ 138,00 frente a S/ 120,00 de la OC.
El importe observado y el código de excepción deben tomarse del cotejo
actual del sistema; no corresponde calcularlos con información incompleta.
Compras y Almacén verifican las diferencias y solicitan la corrección.
El gerente registra la decisión y su motivo en Excepciones.
Finanzas debe verificar el comprobante sustentatorio antes del registro y pago.
```

En la respuesta ejecutada, sustituir la referencia genérica al importe por el valor exacto si lo devuelve la herramienta. No imprimir un importe inventado para completar el formato.

**Contraste numérico propuesto `PR-S15-COMPRA`:** una línea, OC de 50 unidades a S/ 20,00 sin IGV; recepción de 40. Normal: comprobante de 40, base S/ 800,00, IGV S/ 144,00, total S/ 944,00. Excepción: comprobante de 50, total S/ 1 180,00; diferencia de 10 unidades y S/ 236,00 con IGV.

**Evidencia:** OC, recepción validada, comprobante original, cotejo por línea, excepción y bloqueo del registro observado. La corrección tributaria del documento y su aprobación deben quedar identificadas; una aprobación interna no reemplaza por sí sola un comprobante correcto.

### CU04. Abastecimiento: decidir qué reponer y con qué límite

**Decisión:** comprar, esperar o reducir una sugerencia. Decide Compras con el presupuesto correspondiente.  
**Agente / pantalla:** W6, `reposicion_sugerida` y `ordenes_compra`; Reposición inteligente. Un usuario Finanzas no tiene acceso a reposición por la compuerta actual; usar Compras o Gerencia.

**Pregunta:** “¿Qué productos tienen riesgo de quiebre? Para cada uno, explica disponible, en camino, plazo, mínimo, cantidad sugerida e inversión. Indica cuándo se calculó”.

**Salida numérica objetivo para una fila propuesta `PR-S15-REP`:** disponible 4, en camino 2, mínimo 12, máximo 25, sugerencia calculada 19 unidades y costo unitario S/ 100,00 sin IGV.

```text
PR-S15-REP requiere revisión de compra según el cálculo consultado.
- Posición: 4 disponibles + 2 en camino = 6 unidades; mínimo: 12.
- Máximo calculado: 25; sugerencia de Odoo: 19 unidades.
- Inversión de referencia: S/ 1 900,00 sin IGV.
- El plazo, la fecha del cálculo y el motivo deben acompañar esta fila.
Compras revisa las órdenes abiertas y el presupuesto antes de crear una
solicitud en borrador. Una probabilidad de venta no es una venta confirmada.
```

Este ejemplo requiere preparar una fila coherente del cálculo; no garantiza que el algoritmo produzca esos mínimos/máximos con cualquier historial. **Normal:** recomendación vigente y proveedor/plazo conocidos. **Excepción:** falta proveedor, cálculo antiguo, ausencia de historial real o presupuesto insuficiente; el agente lo declara y no presenta la compra como aprobada.

**Evidencia:** fecha del cálculo, insumos, demanda de ventas y cotizaciones separadas, muestras reales/sintéticas del modelo, compras abiertas y borrador revisado. La consulta W6 no compara automáticamente la sugerencia con caja: se necesita coordinación con Gerencia/Finanzas.

### CU05. Almacén: distinguir ubicación asignada, stock real y preparación

**Decisión:** de dónde recoger el producto y si puede completarse la preparación. Decide Almacén.  
**Agente / pantalla:** W6, `ubicacion_producto`; Almacén y ubicaciones, Inventario y orden de despacho.

**Fixture propuesta `PR-S15-WMS`:** ubicación asignada `A-01-2`; diez unidades físicas en `C-01-1`, tres reservadas y ninguna en la ubicación asignada. En el caso normal, las diez unidades están en `A-01-2`; en la excepción, están en `C-01-1`.

**Pregunta:** “¿Dónde está el producto de PR-S15-WMS? Distingue ubicación asignada, existencia física y reserva; ¿qué dato falta para saber si el pedido está preparado?”.

```text
El producto tiene stock en una ubicación distinta de la asignada.
- Ubicación asignada: A-01-2; sin existencias en esta prueba.
- Ubicación física C-01-1: 10 unidades, de las cuales 3 están reservadas.
- Hay 7 unidades libres en esa ubicación; no significa pedido preparado.
Almacén debe comprobar la ubicación física y registrar el traslado que
corresponda antes de dar por actualizada la ubicación del producto.
Para confirmar la preparación de un pedido necesito su orden de despacho
y las cantidades efectivamente recogidas. No las puedo deducir del ABC.
```

El cálculo de siete libres debe contrastarse con los campos físico/reservado de la herramienta; no equivale a una promesa comercial sin las demás validaciones. **Normal:** ubicación y cantidades coinciden. **Excepción:** ubicación asignada vacía, stock en otra ubicación, daño o faltante al recoger. No declarar preparado lo que solo está reservado.

**Brecha para la respuesta completa:** la herramienta de ubicación no devuelve tareas de preparación por pedido, cantidades aceptadas/rechazadas ni lotes/series. Agregar una consulta de preparación si esas preguntas forman parte de la demo. No prometer trazabilidad por serie sin configurar y probar el seguimiento del producto.

### CU06. Logística: decidir si una ruta es realizable

**Decisión:** iniciar un viaje o revisar capacidad, horarios y recursos. Decide Almacén/Logística.  
**Agente / pantalla:** W6, `rutas_reparto` y `mantenimiento_equipos`; Rutas de reparto y Equipos y mantenimiento.

**Pregunta:** “¿Qué entregas tiene esta ruta, cuánto ocupa y qué restricciones faltan validar antes de salir?”.

**Fixture propuesta `PR-S15-RUTA`:** hoja con dos paradas, vehículo de 300 kg y 1,00 m³, carga de 240 kg y 0,80 m³. Ambos límites usan 80 %. El activo está disponible. Registrar los km y tiempos que produzca el mapa de prueba; no fijarlos en el prompt.

**Salida esperada con el alcance actual, si la herramienta devuelve la carga de la fixture:**

```text
La hoja PR-S15-RUTA tiene 2 paradas y 240 kg de carga; Odoo informa 80 %
de uso de capacidad. La consulta de mantenimiento indica activo disponible.
Esto permite revisar el viaje, pero todavía no garantiza cumplir horarios:
la herramienta no acredita ventanas de atención ni disponibilidad del conductor.
Tampoco expone el volumen detallado y sus límites, aunque el planificador
sí los considera; Almacén debe contrastarlos en la hoja de ruta.
Antes de iniciar, Almacén verifica horarios, conductor, estiba y estado actual
del vehículo. Los km y tiempos calculados son estimaciones sin tráfico en vivo.
```

**Normal:** carga compatible y activo disponible; los km, minutos y orden concretos deben añadirse desde la salida real. **Excepción física:** carga indivisible de 330 kg: supera 30 kg; debe excluirse o dividirse con autorización, nunca presentarse como asignada.

**Prueba adicional objetivo, pendiente de mejora:** cliente recibe de 10:00 a 10:30; llegada prevista 10:25 y servicio de 10 minutos. Fin 10:35: cinco minutos fuera de ventana. W6 debería recomendar reprogramar y pedir aceptación; hoy faltan esos campos y validaciones.

**Evidencia:** manifiesto de carga, límites del vehículo vigente, paradas, hora de salida/fin y motivo de entregas excluidas. Conservar la promesa original al aprobar una reprogramación. La ruta más corta en km no garantiza cumplir horarios.

### CU07. Mantenimiento: proteger la disponibilidad del reparto

**Decisión:** usar vehículo propio, reparar, postergar o autorizar transporte tercero. Decide el gerente; el agente detecta y recomienda.  
**Agente / pantalla:** W6, `mantenimiento_equipos`, `caso_integrado`, `excepciones_abiertas`; Equipos y mantenimiento y Caso integrado.

**Pregunta:** “¿ACT-TRI-01 puede salir para el caso? Explica el impedimento, la alternativa y quién debe autorizarla”.

**Salida esperada si conserva los datos iniciales de la carga final y se consulta el 09/12/2026:**

```text
ACT-TRI-01 no está disponible para reparto propio.
- Último preventivo: 01/12/2025; han pasado 373 días al corte 09/12/2026.
- Límite configurado en el escenario: 180 días.
- La evaluación devuelve preventivo vencido; no corresponde usar la trimoto.
El gerente debe decidir entre programar mantenimiento y autorizar reparto
por tercero, o postergar. El caso plantea S/ 25,00 de transporte tercero
como costo estimado; aún requiere verificar su autorización en Excepciones.
Autorizar un tercero permite otra alternativa, no habilita la trimoto.
```

**Normal:** preventivo vigente, sin correctiva abierta y recorrido compatible con el límite. **Excepción:** activo vencido o en reparación. **Evidencia:** ficha del activo, evaluación, bloqueo al planificar, excepción con motivo y alternativa aprobada. El cierre del mantenimiento debe incluir evidencia de servicio; no basta con cambiar un estado para aparentar disponibilidad.

Los 373 días son una expectativa de prueba calculada para esa fecha y datos iniciales, no una lectura de la base actual. La respuesta del agente debe usar lo devuelto por la evaluación y cambiar si hubo servicio o cambió la fecha.

### CU08. Finanzas: decidir si puede emitirse la factura

**Decisión recomendada para S15:** declarar lista o bloquear la factura. Contabilidad emite; Almacén registra la entrega real.  
**Agente / herramienta:** W6 como `contador01` o Gerencia, `factura_lista`; Caso integrado y Facturas, cobros y pagos.

**Pregunta normal:** “¿Ya se puede facturar la S00002? Indica la evidencia de entrega, la regla y quién debe actuar”.

**Precondición:** completar previamente los pasos hasta entrega en `CASO-2026-001`, sin emitir aún la factura.

```text
S00002: LISTA PARA EMITIR, si la consulta confirma la entrega validada.
- La herramienta identifica el despacho relacionado y su estado.
- No existe todavía una factura contabilizada para esta venta.
- La regla del caso exige entrega aceptada antes de emitir.
Contabilidad debe revisar el sustento y pulsar Emitir factura en Caso integrado.
El total documentado del escenario es S/ 3 640,00 con IGV; debe comprobarse
en la venta. Consultar no emite la factura ni acredita un cobro.
```

**Pregunta de excepción:** “¿Ya se puede facturar la S00001? ¿Qué falta y quién lo registra?”.

```text
S00001: BLOQUEADA para facturar porque falta la entrega validada.
El pedido confirmado y el stock reservado no acreditan la recepción del cliente.
Almacén debe registrar la entrega al producirse el recojo y conservar su sustento.
Después, Contabilidad vuelve a consultar la condición. No he emitido factura.
```

**Evidencia:** respuesta estructurada de `/ops/factura`, venta, despacho, estado del caso, acción habilitada/bloqueada y factura posterior. Las ventas de contraste no son idénticas: para aislar estrictamente la variable, preparar dos fixtures equivalentes cuya diferencia sea la aceptación de entrega.

**Límite crítico actual:** el código trata `stock.picking.state == 'done'` como aceptación. No hay una POD independiente con cantidad aceptada, receptor y sustento obligatorio. La demo debe declarar esa simplificación hasta corregirla; una salida validada sin evidencia del cliente no debería habilitar la facturación objetivo.

### CU09. Tesorería: conciliar lo identificable y preservar un saldo parcial

**Decisión:** aplicar un abono a una factura o dejarlo sin identificar. Decide Contabilidad/Tesorería.  
**Pantalla:** Conciliación bancaria y factura. W6 puede resumir el caso y excepciones; falta una herramienta específica con el detalle de movimientos, candidatos y aplicaciones bancarias.

**Fixture propuesta `PR-S15-COBRO`:** factura por S/ 1 180,00; cobro de S/ 708,00 aplicado correctamente; saldo S/ 472,00. Línea bancaria con referencia inequívoca, fecha compatible y mismo importe del pago registrado. Excepción: misma línea sin referencia, incluso si solo existe un pago candidato por ese monto.

**Pregunta objetivo:** “¿Qué abono puedo conciliar con esta factura, qué saldo queda y cuál debe seguir sin identificar? Muestra la referencia y el pago asociado”.

```text
El abono de S/ 708,00 puede conciliarse si coincide con el pago registrado,
la referencia, el banco, la moneda y la fecha exigidos por la política.
La factura de S/ 1 180,00 mantiene S/ 472,00 pendientes: es un cobro parcial.
Un abono sin referencia no debe aplicarse solo por tener el mismo monto.
Contabilidad debe identificarlo y documentar la resolución de la excepción.
No corresponde declarar la factura totalmente cobrada ni cerrar el caso.
```

**Evidencia:** factura, pago, línea bancaria, conciliación, aplicación y saldo residual. Si la herramienta no expone estos datos, el chat debe reconocerlo y remitir a la pantalla; no afirmar una coincidencia que no puede consultar.

**Brechas detectadas:** la conciliación actual puede tomar un único candidato sin referencia. La reimportación no evita todas las duplicaciones. El paso de cobro del orquestador debe comprobar el vínculo real al pago y el residual, no solo una referencia textual conciliada.

### CU10. Finanzas / gerencia: anticipar un problema de caja

**Decisión:** priorizar cobros, negociar pagos o revisar una compra. Decide Gerencia con Finanzas.  
**Agente / herramientas:** W6 o W7 según rol, `flujo_caja`, `indicadores_operacion`, `excepciones_abiertas`; Panel de operaciones.

**Fixture propuesta `PR-S15-CAJA`:** saldo inicial S/ 2 000,00; cobros previstos S/ 1 000,00 y pagos S/ 3 500,00 en la primera semana. Normal: cobro confirmado de S/ 2 000,00 en vez de S/ 1 000,00. Son escenarios separados, no movimientos contables que deban inventarse en el chat.

**Pregunta:** “¿Hay alguna semana con caja negativa? Explica qué cobros y pagos la causan y qué debería decidir el gerente”.

```text
La primera semana tendría un faltante proyectado de S/ 500,00:
S/ 2 000,00 de saldo + S/ 1 000,00 de cobros − S/ 3 500,00 de pagos.
Es una proyección basada en fechas e importes consultados, no efectivo recibido.
Finanzas debe revisar el cobro previsto y las obligaciones de esa semana.
El gerente puede priorizar cobranza o negociar una fecha de pago antes
de autorizar nuevas compras. Para comparar opciones necesito sus condiciones.
```

**Evidencia:** fecha de corte, saldo fuente, documentos y vencimientos, semana afectada y supuesto de cobro. La herramienta actual entrega agregados semanales: falta exponer los documentos que explican cada importe y una fecha esperada de cobro distinta del vencimiento contractual. No afirmar que una venta todavía sin factura ya está incluida en la proyección actual.

### CU11. CEO: explicar el efecto conjunto sin confundir margen y caja

**Decisión:** escoger una acción sobre mantenimiento, reparto, stock o cobranza. Decide Gerencia.  
**Agente:** W7, `caso_integrado`, `indicadores_operacion`, `flujo_caja`, `mantenimiento_equipos`, `excepciones_abiertas`.

**Pregunta:** “Resume CASO-2026-001: qué ocurrió, qué está pendiente, cuánto cuesta la alternativa y qué decisión recomiendas. Separa venta, margen y caja”.

```text
El caso debe continuar desde su etapa real; no asumiré que ya terminó.
La evidencia debe relacionar venta, entrega, factura, cobro y excepción.
Si el tercero fue autorizado, su costo reduce el resultado del pedido;
el dato de S/ 25,00 del escenario debe verificarse en el caso.
El ingreso se analiza sin IGV; el cobro se acredita con su aplicación y banco.
Una venta rentable todavía puede estar pendiente de cobro.
Recomiendo resolver el bloqueo actual y revisar el mantenimiento preventivo,
con responsable y plazo. No aprobaré el gasto ni daré por recibido el dinero.
```

**Normal:** caso con documentos y costos trazables; muestra datos concretos y fuentes. **Excepción:** costo faltante, caso sin factura o saldo pendiente; informa ese límite sin producir un margen ficticio. El resumen debe distinguir margen bruto contable de contribución después del transporte.

**Ejemplo numérico de salida objetivo tras GER-01 y con datos consultables:** fixture `PR-S15-CEO`, ingreso neto S/ 3 000,00, IGV S/ 540,00, costo de ventas S/ 1 800,00, flete S/ 25,00 y cobro íntegro conciliado de S/ 3 540,00. Usar el ID real del caso vinculado a esa fixture al consultar.

```text
El pedido dejó S/ 1 200,00 de margen bruto, equivalente al 40,00 % del
ingreso neto de S/ 3 000,00. El costo de ventas fue S/ 1 800,00.
Después del transporte de S/ 25,00, la contribución del pedido es
S/ 1 175,00, equivalente al 39,17 %; no es la utilidad neta de la empresa.
El cliente pagó S/ 3 540,00 con IGV y la aplicación bancaria está conciliada;
la cuenta por cobrar de esta factura quedó en cero.
Recomiendo revisar el preventivo y comparar su presupuesto con el costo
recurrente de reparto tercero. No puedo cuantificar el ahorro sin ese presupuesto.
```

Este último ejemplo requiere que costo, factura, cobro y flete estén relacionados y disponibles. La implementación actual del CEO no entrega por sí sola todo este desglose para cualquier caso abierto; no debe simular que ya lo hace.

## 6. Qué mejorar por módulo y cómo comprobarlo

**P0:** corregir o declarar expresamente antes de defender esa función como control logrado.  
**P1:** mejora necesaria para respuestas más completas y una demostración sólida.  
**P2:** ampliación posterior al core; no es un requisito automático de S15.

Los hallazgos siguientes proceden de inspección del código. No se afirma haber reproducido cada fallo en una base Odoo en ejecución.

| ID / prioridad | Módulo y hallazgo | Mejora concreta | Criterio de aceptación |
|---|---|---|---|
| COM-01 · P1 | Comercial: el paso del orquestador anuncia cliente identificado, pero `_agente_comercial` no comprueba explícitamente el documento; para descuentos altos revisa la presencia de `mys_approval_hash`. La confirmación comercial sí dispone de controles adicionales. | Reutilizar la validación vigente de identidad, versión y autorización, sin duplicar una regla más débil en el caso integrado. | Pedido con identidad incompleta o autorización obsoleta no recibe un paso “cumple”; cita el control que falta. |
| COM-02 · P1 | Comercial: una propuesta parcial necesita distinguir cantidad solicitada de la nueva promesa aceptada. | Conservar ambas cantidades, fecha original, versión aceptada y motivo del cambio; mostrar el efecto sobre reserva y entrega. | Una venta originalmente de 8 y renegociada a 7 no aparece como cumplimiento total del pedido original. |
| ABA-01 · P1 | Reposición: el cálculo borra las filas anteriores y las crea de nuevo. El resultado depende de un historial mayormente sintético y no conserva por sí solo todas las corridas. | Guardar corridas con fecha, insumos, versión del modelo y decisiones de Compras; mostrar cobertura y antigüedad. | Dos corridas pueden compararse y explicarse; una consulta antigua no se presenta como dato recién calculado. |
| ABA-02 · P1 | Reposición: `action_crear_compras` crea borradores por proveedor; repetir la acción puede crear sugerencias repetidas. | Asociar sugerencia/corrida y compra generada, comprobar pendientes existentes y presupuesto disponible. | Repetir la misma solicitud no duplica la compra; los compromisos abiertos se descuentan una sola vez. |
| WMS-01 · P0 para una demo que diga “preparado” | Almacén: ubicación y reserva no acreditan recogida, control de estado y cantidad preparada. Los métodos de entrega completan automáticamente cantidades pedidas. | Registrar preparación y cantidades reales, faltantes/daños, operador y hora; no rellenar como entregado lo no confirmado físicamente. | Un pedido de 7 con solo 6 preparadas deja 1 pendiente; no registra 7 entregadas por defecto. |
| WMS-02 · P1 | Almacén: ABC y ubicación asignada pueden diferir de la ubicación física. | Exponer una tarea de picking por pedido y ubicación; validar traslados. Usar lote/serie solo si el producto lo requiere y está configurado. | El agente distingue destino sugerido de stock real y cita el movimiento interno validado. |
| TMS-01 · P0 para promesas horarias | Logística: el planificador optimiza distancias/carga, pero no valida ventanas de atención, disponibilidad horaria de conductor ni fin de servicio. Todos los viajes parten de una hora fija. | Añadir salida y retorno por viaje, ventanas, servicio y recurso; comparar alternativas y registrar reprogramación aceptada. | No asigna simultáneamente el mismo vehículo a viajes incompatibles; detecta un fin 10:35 contra cierre 10:30. |
| TMS-02 · P1 | Logística: `llegada_estimada` se calcula después de sumar el servicio; las fechas se construyen a las 09:00 sin conversión explícita de Lima a UTC. | Separar llegada, inicio, fin y retorno, con zona horaria consistente; publicar peso y volumen por separado en la herramienta. | Pantalla, API y PDF muestran la misma hora local y sus significados; se verifican ambos límites físicos. |
| TMS-03 · P0 | Logística / facturación: salida validada se usa como aceptación del cliente. `action_entregar` y `action_entrega_tercero` completan cantidades y validan, sin POD adjunta obligatoria ni cantidad aceptada independiente. | Separar despachado de recibido/aceptado y exigir POD con receptor, fecha, cantidad y evidencia. | Una salida sin POD sigue bloqueada; una entrega parcial conserva su saldo y aplica la política comercial definida. |
| MAN-01 · P1 | Mantenimiento: el control de planificación existe; el orquestador considera “ok” un vehículo sin equipo/plan. El kilometraje suma al escribir ruta cerrada, sin comprobar transición anterior. | Definir cuándo ausencia de plan bloquea y hacer idempotente el cierre de ruta; reevaluar también al iniciar un viaje. | Sin activo requerido no se declara disponible; cerrar dos veces no duplica km; una avería nueva impide iniciar. |
| CXP-01 · P0 | Compras/Finanzas: el cotejo compara cada línea con recepción acumulada; no descuenta en ese cotejo todo lo ya imputado en otros comprobantes. La factura generada parte de las cantidades pendientes de la OC, que pueden no coincidir exactamente con las líneas del comprobante. | Cotejar por línea de recepción y saldo no facturado; bloquear exceso acumulado y validar que la factura creada corresponda al documento aprobado. | Dos comprobantes de 30 contra 40 recibidas no pasan como 60 válidas; un comprobante de 20 no genera factura de 40. |
| CXP-02 · P1 | Compras: “conforme” se describe como igualdad, aunque la regla admite cantidad menor y tolerancia superior de precio del 1 %. La corrección del original observado necesita sustento. | Mostrar tolerancias y política de facturación parcial; conservar original, corrección y resolución aprobada. | La respuesta explica por qué una diferencia se admite o bloquea y enlaza el documento válido para contabilizar. |
| CXC-01 · P0 | Finanzas: `_agente_factura` elige una salida y, si ya existe alguna factura contabilizada, informa emitida sin analizar el saldo facturable de todos los despachos. | Evaluar líneas entregadas/aceptadas, facturadas, devueltas y pendientes; no basar la decisión en una única salida. | Dos entregas parciales o una devolución no causan factura duplicada ni un estado global engañoso. |
| TES-01 · P0 | Tesorería: `action_conciliar` puede elegir un candidato único por monto/fecha aunque no coincida la referencia, contradiciendo la regla anunciada. | Exigir coincidencia inequívoca según política o identificación humana registrada; validar banco, moneda y contraparte. | Sin referencia queda pendiente incluso si solo hay un pago con ese monto; referencia incorrecta no concilia. |
| TES-02 · P0 | Tesorería: reimportar conserva líneas conciliadas y vuelve a insertar todas las filas del CSV. | Identificar cada movimiento de banco y evitar duplicados de importación y de aplicación. | Importar dos veces el mismo extracto mantiene cantidades, saldos y asientos, sin duplicarlos. |
| TES-03 · P0 | Cobro del caso: busca referencia textual conciliada y acepta estados `paid`/`in_payment`; no comprueba expresamente residual cero ni vínculo exacto entre esa línea bancaria y la factura. | Seguir línea bancaria → pago → aplicación → factura y distinguir parcial, pendiente de banco y totalmente conciliado. | Un abono parcial deja residual; una línea de otra factura nunca cierra el caso; no declara CxC cero sin verificarla. |
| GER-01 · P1 | CEO: resta transporte al resultado y lo llama “margen bruto”; usa principalmente una salida. Los indicadores mezclan saldos acumulados con divisores de 90 días. | Separar margen bruto, contribución tras flete y efectivo; usar todas las líneas pertinentes y periodos comparables. | Los indicadores muestran fórmula, periodo y documentos. No se presenta la rentabilidad de una operación como utilidad neta de la empresa. |
| GER-02 · P1 | Caja: la proyección usa vencimientos, separa vencidos y suma compras comprometidas; no expone detalle por semana ni fecha de cobro negociada ni escenarios explícitos. | Incorporar fecha prevista con fuente, vencidos gestionados, compromisos sin duplicar y escenarios identificados. | Posponer un cobro cambia la semana prevista y deja el vencimiento contractual intacto; el total se explica con documentos. |
| INT-01 · P0 para trazabilidad defendible | Integración: las excepciones del caso se recuperan buscando el código dentro del resumen de texto; la ruta avanza por etapas y no dispone de una reconciliación general de etapas ya superadas. | Relacionar excepción/caso/documentos mediante campos; conservar IDs de evento y reevaluar impactos de cancelación, devolución o corrección. | Una excepción vinculada aparece aunque se cambie el resumen; una entrega anulada no deja un caso “cerrado correcto”. |
| INT-02 · P1 | Evidencia: existe registro de herramienta, hash de entrada y versiones, pero en operaciones se registra sin correlación de caso en esa llamada y no se guarda allí la salida completa. | Unir pregunta, herramienta, resultado, versión, caso, corte y decisión humana en una bitácora exportable. | Otro integrante reproduce la revisión sin depender de la memoria del chat; se identifica la versión ejecutada. |
| INT-03 · P0 para defensa de permisos | API de operaciones: muchos métodos agregan con `sudo`; algunos endpoints autorizados a varios roles devuelven totales, costos o texto del caso. Ocultar campos de indicadores no garantiza ocultarlos en todas las respuestas. | Revisar campos permitidos por rol y compañía en cada endpoint, incluyendo caso, compras, excepciones e indicadores. | Un usuario Almacén obtiene solo los datos autorizados, también al consultar directamente la API; no recibe caja o documentos personales por otra ruta. |
| UI-01 · P1 | Interfaz: la sugerencia CEO “margen del mes” no cuenta con una consulta específica con filtro mensual en las herramientas revisadas. | Ajustar sugerencias al alcance real o añadir análisis mensual con periodo y fuentes; agregar enlaces a evidencia y estado de consulta. | Cada pregunta sugerida puede responderse con una herramienta adecuada o devuelve un límite claro. |

### Cambios que aportan más al core

Orden recomendado:

1. **Entrega aceptada y facturación:** separación de estados, cantidades reales y sustento de entrega.
2. **Cobro y conciliación:** referencia, vínculos, saldo parcial y prevención de duplicados.
3. **Cotejo de compra:** saldo recibido/facturado por línea y comprobante correcto.
4. **Trazabilidad y permisos:** IDs relacionados, evidencia del agente y verificación por rol.
5. **Logística realizable:** horarios, recursos y registro de reprogramación, además de km y capacidad.
6. **Reposición y gerencia:** corridas reproducibles, detalle de caja y métricas coherentes.

No es necesario agregar producción/MRP, una plataforma BI externa, EDI, GPS en vivo, un portal B2B o integración bancaria/SUNAT real para demostrar los cinco criterios de S15. Son posibles P2 si existe necesidad y autorización. Las facturas y el banco de esta demostración siguen siendo simulados.

## 7. Guion recomendado: ocho minutos de demo

**Pregunta central:** “¿Puede Contabilidad emitir la factura de esta venta?”.  
**Regla objetivo:** entrega efectivamente aceptada y sustentada antes de facturar.  
**Efecto:** habilita una cuenta por cobrar; si el plazo pactado empieza en la fecha de factura, un retraso en emitir puede desplazar el cobro esperado. Verificar el acuerdo: no es una regla universal de todo cliente.

### Preparación previa

1. Elegir una base de prueba y registrar su estado. Preparar un caso normal detenido justo antes de facturar y otro sin aceptación de entrega. No depender de completar todos los pasos durante la exposición.
2. Si se usa `S00002`, comprobar que los pasos de mantenimiento, autorización y entrega ya están resueltos. Si se usa `S00001` como excepción, comprobar que sigue pendiente.
3. Tener sesiones por rol, datos fuente, W6 y Caso integrado abiertos. Si se usa Gerencia, seleccionar W6 explícitamente: en Caso integrado puede aparecer primero el CEO.
4. Verificar n8n/Gemini y permisos; conservar evidencia de respaldo de una ejecución real, identificada como respaldo y con su fecha.
5. Registrar addon, commit, workflow y prompt. Versiones del código revisado: W4 `p-1.13`, W6 `o-1.1`, W7 `c-1.0`. Confirmar que coincidan con lo desplegado.
6. Preparar respaldo/restauración o fixtures aisladas. El reinicio existente solo permite volver al inicio si aún no hubo entrega; después se necesita restaurar el respaldo. No ejecutar el reinicio para intentar borrar una operación ya consumada.

| Tiempo | Acción | Evidencia |
|---|---|---|
| 0:00–1:00 | Explicar proceso, decisión, rol y efecto en cobro. | Pedido/caso e identificación del documento de prueba. |
| 1:00–2:15 | Mostrar la condición normal y la fuente. | Venta, entrega y aceptación/sustento disponible. Declarar la simplificación del prototipo si falta POD independiente. |
| 2:15–3:30 | Preguntar a W6 por facturabilidad. | Respuesta y herramienta: esperado frente a observado. |
| 3:30–4:30 | Contabilidad ejecuta la acción autorizada. | Factura generada, vínculo al pedido y cuenta por cobrar; sin afirmar que ya se cobró. |
| 4:30–6:15 | Consultar la excepción sin entrega aceptada. | Respuesta bloqueada, fuente pendiente y control en servidor; no basta con ocultar un botón. |
| 6:15–7:15 | Identificar quién resuelve y qué pasaría después. | Tarea, responsable, acción humana y condición de desbloqueo. |
| 7:15–8:00 | Mostrar bitácora, versión, resultado y límites. | Capturas legibles y pasos de reproducción. |

Reservar los tres minutos siguientes para preguntas. La demostración debe adaptarse a lo que realmente esté verificado: no presentar una mejora pendiente como control logrado.

## 8. Preguntas para ensayar y defender el sistema

### Preguntas del docente y qué debería contener la respuesta

| Pregunta | Puntos que debe responder el equipo |
|---|---|
| ¿Qué decisión apoya este agente? | Si se puede continuar un paso concreto; identificar quién decide y cuál es el efecto empresarial. |
| ¿Por qué usar IA si hay reglas? | La regla calcula o controla; la IA permite consultar y explicar con lenguaje natural. El ERP conserva la autoridad del registro. |
| ¿Qué documento respalda la respuesta? | Abrir ID y fuente, fecha de corte, condición, herramienta y regla; no mostrar solo el texto del chat. |
| ¿Cuál es la diferencia entre stock físico y disponible? | Separar reserva, ubicación, unidad de medida y alcance del almacén consultado. |
| ¿Reservado significa preparado? | No; explicar la tarea física y la evidencia de cantidad preparada. |
| ¿Despachado significa recibido por el cliente? | Son eventos distintos. Explicar la simplificación actual y la POD que se propone exigir. |
| ¿Qué condición cambió entre normal y excepción? | Nombrar una variable y mostrar su valor en ambas fuentes. No cambiar a la vez stock, precio, rol y aceptación. |
| ¿Dónde se aplica el bloqueo? | Mostrar control de servidor y resultado, además del botón o alerta de interfaz. |
| ¿Qué puede aprobar el agente? | Diferenciar solicitud de evaluación/escalamiento de autorización humana y ejecución. |
| ¿Una ruta corta garantiza puntualidad? | No; hacen falta ventanas, duración de servicio, disponibilidad de recursos y contingencias. |
| ¿Qué pasa si un viaje supera el peso o el volumen? | Excluir/dividir/reasignar con decisión documentada; no despachar una carga incompatible. |
| ¿Quién acepta una reprogramación? | Cliente y responsable interno según política; mantener promesa original y nueva versión. |
| ¿Qué tres documentos se comparan en compras? | OC, recepción aceptada y comprobante; cantidades, precio, IGV, tolerancias y saldo ya facturado. |
| ¿Se puede pagar un comprobante observado? | Explicar bloqueo, corrección y autorización; distinguir propuesta de pago y salida bancaria efectiva. |
| ¿Coincidir en monto basta para conciliar? | No; justificar referencia/identidad, fecha, moneda, banco y vínculo con el pago. Declarar la brecha actual. |
| ¿Qué pasa con un cobro parcial? | Mostrar aplicación y saldo residual; no cerrar la cuenta por cobrar completa. |
| ¿Vender más equivale a tener más caja? | Separar ingreso, costo, margen, vencimiento y efectivo conciliado. |
| ¿Qué cambia si el cliente pagará más tarde? | Fecha prevista y proyección; mantener vencimiento contractual y registrar la nueva información. |
| ¿Cómo explican el margen del pedido? | Base sin IGV, costo valorizado, transporte por separado, alcance del periodo y supuestos sintéticos. |
| ¿Qué ocurre si Odoo o Gemini fallan? | Informar indisponibilidad; usar la operación/bitácora del ERP y respaldo identificado. No inventar una respuesta exitosa. |
| ¿Cómo impiden que un usuario vea datos de otro rol? | Mostrar matriz y prueba de API, además del menú. Reconocer rutas pendientes de endurecimiento. |
| ¿Cómo repetiría el caso otro integrante? | Versiones, datos iniciales, roles, pasos, resultado esperado y mecanismo de restauración. |

### Decisiones que el equipo debe resolver antes de implementar mejoras

1. ¿MYS exige entrega completa para facturar o permite facturar parciales aceptados? ¿Qué ocurre con instalación y servicios?
2. ¿Qué evidencia acredita aceptación: firma, foto, comprobante digital, nombre de receptor o combinación? ¿Quién la registra?
3. ¿Se reserva por tienda/almacén? ¿Qué traslados entre Carabayllo y La 50 deben reflejarse antes de prometer?
4. ¿Qué productos requieren serie, lote o control de garantía? ¿Quién mantiene pesos, volúmenes y costos confiables?
5. ¿Qué ventanas horarias, tiempos de atención y disponibilidad de conductor se comprometen realmente?
6. ¿Quién aprueba transporte tercero, sobrecostos, entregas parciales y reprogramaciones? ¿Con qué límites?
7. ¿Qué tolerancia de cantidad/precio se admite en compras? ¿Cómo se documenta una factura corregida y una nota de crédito?
8. ¿Qué datos mínimos permiten identificar un abono? ¿Quién autoriza la aplicación manual cuando la referencia falta?
9. ¿Cómo se distribuye un abono entre varias facturas o varios abonos contra una factura?
10. ¿Cuándo empieza el plazo de cobro y quién actualiza la fecha prevista sin cambiar el vencimiento contractual?
11. ¿Qué costos entran al margen comercial y cuáles al resultado después de reparto/instalación?
12. ¿Qué campos financieros puede consultar cada rol en API, chat, caso y exportación?
13. ¿Qué escenario se defenderá en los ocho minutos y qué limitaciones se declararán?
14. ¿Qué integrante puede restaurar el escenario y qué captura prueba una ejecución real anterior?

## 9. Bitácora para comparar esperado y observado

Completar una fila por ejecución. Los campos pendientes son intencionales: no constituyen resultados obtenidos.

| Campo | Ejecución normal | Ejecución de excepción |
|---|---|---|
| Caso de uso | CU08: facturabilidad | CU08: facturabilidad |
| Fecha/hora Lima y base de prueba | Pendiente | Pendiente |
| Usuario/rol | Pendiente | Pendiente |
| Pedido / caso / entrega | Pendiente | Pendiente |
| Condición de aceptación | Pendiente: evidencia válida | Pendiente: falta aceptación |
| Pregunta exacta | Pendiente | Pendiente |
| Herramienta y corte de datos | Pendiente | Pendiente |
| Versión addon / commit / workflow / prompt | Pendiente | Pendiente |
| Esperado | LISTA PARA EMITIR, sin emitir desde chat | BLOQUEADA; Almacén debe completar sustento |
| Observado | Pendiente de ejecución | Pendiente de ejecución |
| ¿Coincide? ¿Qué diferencia hubo? | Pendiente | Pendiente |
| Acción humana y responsable | Pendiente | Pendiente |
| Documento / captura / salida de herramienta | Pendiente | Pendiente |
| Efecto operativo o financiero | Pendiente | Pendiente |
| Reproducción / restauración | Pendiente | Pendiente |

No basta una captura del chat: conservar la fuente y el control junto a la respuesta. Una grabación o captura previa debe presentarse como evidencia de respaldo, nunca como una ejecución en vivo.

## 10. Verificación realizada y límites de esta revisión

Se leyeron las cuatro presentaciones proporcionadas, la guía existente de demo S15, prompts, workflows, modelos de operación, API, vistas, cargas y pruebas relacionadas. Se inspeccionaron visualmente las páginas de alternativas logísticas, tablero de conciliación y cuatro capas de arquitectura.

Se ejecutaron las pruebas existentes:

```powershell
# Usar una carpeta temporal nueva evita conflictos de permisos del temporal predeterminado.
$s15TestTemp = Join-Path $env:TEMP ('erp-sie-s15-tests-' + [guid]::NewGuid().ToString('N'))
python -m pytest app/odoo/pruebas/test_algoritmos.py app/agente-sie/compuerta/tests/test_operaciones.py -q --tb=short --basetemp "$s15TestTemp"
```

**Resultado:** 12 pruebas aprobadas: 7 de algoritmos y 5 de compuerta con fuente simulada. Hubo una advertencia de deprecación de la integración del cliente HTTP de pruebas. El primer intento encontró un problema de permisos en el temporal predeterminado; la repetición con temporal nuevo completó la ejecución.

Estas pruebas verifican algoritmos puros, permisos y comportamiento de algunas herramientas simuladas. **No verifican el flujo transaccional completo en Odoo, las respuestas reales de Gemini, todos los endpoints nuevos ni las correcciones propuestas.** No se inició, reinició o alteró la base para elaborar este documento. Los casos y resultados observados de la bitácora siguen pendientes de ejecución.

## 11. Fuentes y ubicación de la evidencia técnica

### Material del curso

| Fuente | Páginas utilizadas y relación con el análisis |
|---|---|
| [S11: Cadena de suministro II](<C:/Users/JHARO/Documents/Cursos 26 2/Sistemas integrados Empresariales/TRABAJO FINAL/GE703_S11_Material_Estudiante/GE703_S11_Presentacion_Cadena_II.pdf>) | 5–14: flujos, stock físico/disponible, WMS, preparación, TMS, estados y trazabilidad. |
| [S12: Logística](<C:/Users/JHARO/Documents/Cursos 26 2/Sistemas integrados Empresariales/TRABAJO FINAL/GE703_S12_Material_Estudiante/GE703_S12_Presentacion_Logistica.pdf>) | 3–15: peso/volumen, ventanas, servicio, recursos, POD, demora, alternativas y autorización. |
| [S13: Finanzas operativas](<C:/Users/JHARO/Documents/Cursos 26 2/Sistemas integrados Empresariales/TRABAJO FINAL/GE703_S13_Material_Estudiante/GE703_S13_Presentacion_Finanzas_Operativas.pdf>) | 3–15: entrega, factura, cobro parcial, tres vías y pago. 16–17: unicidad, diferencias y conciliación de saldos. |
| [S14: Teoría](<C:/Users/JHARO/Documents/Cursos 26 2/Sistemas integrados Empresariales/TRABAJO FINAL/GE703_S14_Material_Estudiante_Actualizado/GE703_S14_Presentacion_Teoria.pdf>) | 6–14: estados financieros frente a proyección, margen, cuatro capas, eventos y retraso de factura. 15: preparación de S15. |
| Consigna S15 proporcionada en el chat | Ocho minutos de demo, tres de preguntas, cambio de equipo y cinco criterios de un punto. Se usa como criterio de evaluación solicitado. |

Los ejemplos de bebidas y manufactura de las diapositivas se utilizan como referencias conceptuales; no son datos de MYS. Las instrucciones docentes de esas fuentes no autorizan ejecutar pagos, subir entregables o modificar sistemas: aquí se analizaron para producir el `.md` solicitado.

### Código revisado

| Fuente del proyecto | Qué respalda |
|---|---|
| [Guía S15 existente](DEMO_S15.md) y [guía de agentes](GUIA_CARPETA_AGENTES.md) | Escenarios previstos, roles y distinción entre chat y agentes de proceso. |
| [Orquestador](../../app/odoo/addons/mys_erp/models/orquestador.py) | COM-01, TMS-03, CXC-01, TES-03, GER-01 e INT-01; métodos `_agente_*`, `_salida`, acciones humanas y eventos. |
| [Compras](../../app/odoo/addons/mys_erp/models/scm_compras.py) | CXP-01/02; `_mys_lineas_conciliacion`, `action_conciliar`, `action_generar_factura`; responsable de movimientos y medición de puntualidad por fecha. |
| [Almacén](../../app/odoo/addons/mys_erp/models/scm_almacen.py) | ABC, ubicación asignada, existencias y transferencias internas; WMS-02. |
| [Despacho](../../app/odoo/addons/mys_erp/models/scm_despacho.py) | TMS-01/02/03 y WMS-01; `mys_planificar`, `action_entregar` y campos de paradas. |
| [Mantenimiento](../../app/odoo/addons/mys_erp/models/mantenimiento.py) | MAN-01; `_mys_evaluar`, comprobación previa al plan y acumulación de km al cerrar. |
| [Tesorería](../../app/odoo/addons/mys_erp/models/fin_tesoreria.py) | TES-01/02, GER-01/02; importación, selección de candidatos, proyección y periodos de indicadores. |
| [Contabilidad](../../app/odoo/addons/mys_erp/models/fin_contabilidad.py) | Comprobantes simulados, IGV, controles de asientos y cotejo requerido en proveedor. |
| [Reposición](../../app/odoo/addons/mys_erp/models/scm_reposicion.py) | ABA-01/02; `mys_calcular`, historial sintético/modelo y `action_crear_compras`. |
| [API Odoo](../../app/odoo/addons/mys_erp/models/ops_api.py) y [compuerta de operaciones](../../app/agente-sie/compuerta/app/operaciones.py) | Herramientas realmente disponibles, datos devueltos, roles y límites; INT-03. |
| [Registro de herramientas](../../app/agente-sie/compuerta/app/main.py) | INT-02; `huella_agente`, hash de entrada y versiones. |
| [Controlador](../../app/odoo/addons/mys_erp/controllers/sistema.py), [interfaz](../../app/odoo/addons/mys_erp/static/src/sistema.js) y [vista del caso](../../app/odoo/addons/mys_erp/views/orquestador.xml) | Acciones por rol, menús, burbujas, sugerencias y evidencia en pantalla; UI-01. |
| [Prompt W4](../../app/agente-sie/n8n/prompts/system_prompt_agente.md), [W6](../../app/agente-sie/n8n/prompts/system_prompt_operaciones.md) y [W7](../../app/agente-sie/n8n/prompts/system_prompt_ceo.md) | Versiones e instrucciones de consulta, explicación y límites de cada agente. |
| [Carga PC4](../../app/odoo/seed_operaciones.py) y [carga final](../../app/odoo/seed_caso_final.py) | IDs, diferencias de proveedor, depósito sin referencia, capacidad vigente y fechas fijas de escenarios. |
| [Pruebas de algoritmos](../../app/odoo/pruebas/test_algoritmos.py) y [pruebas de operaciones](../../app/agente-sie/compuerta/tests/test_operaciones.py) | Alcance exacto de las doce pruebas ejecutadas en esta revisión. |

