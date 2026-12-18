# Centro de Agentes IA y chat por módulo

**Estado** · Centro integrado en Odoo 18 y cinco flujos publicados en n8n. Las tablas de capacidades distinguen la base funcional y las ampliaciones que aún requieren validación específica.

## Acceso y funcionamiento

En el menú lateral, **Centro de Agentes IA** ocupa el lugar de Caso integrado. En **Actividad y trazabilidad de agentes**, el gerente puede seleccionar un caso, consultar al especialista de la etapa actual o abrir **Ver orquestador**. Las acciones operativas y las aprobaciones siguen en sus pantallas de Odoo.

El centro obtiene datos de la sesión, del documento abierto y de los registros accesibles del periodo. Al pulsar la sugerencia se copia una pregunta editable al cuadro de texto. Se envía únicamente al pulsar Enviar o Intro. Cambiar el caso inicia una consulta con su propia referencia. Si no hay registros, el centro indica la ausencia de datos.

El selector cubre 7, 30 o 90 días, con 30 como valor inicial. Las cifras representan documentos del periodo según su fecha de venta, compra, creación, emisión o movimiento. El saldo por cobrar corresponde a las facturas de ese periodo que aún tienen saldo. La etapa y los documentos del caso se consultan independientemente de la ventana de los indicadores. Un clic en un indicador con registros abre la lista que lo sustenta.

- [Interfaz OWL](../../odoo/addons/mys_erp/static/src/centro.js) y [vista](../../odoo/addons/mys_erp/static/src/centro.xml).
- [Permisos, indicadores e historial](../../odoo/addons/mys_erp/models/centro.py). Los hilos y turnos se consultan desde métodos privados con filtros por compañía, usuario y agente. Los mensajes se guardan después de una respuesta correcta.
- [Controlador de Odoo](../../odoo/addons/mys_erp/controllers/sistema.py) y [generador de flujos](../../agente-sie/scripts/generar_workflows.py). El CEO consolida registros de las cuatro áreas y usa herramientas especializadas. La actividad operativa proviene de los pasos del orquestador. Las conversaciones privadas permanecen separadas.
- [Prototipo HTML](../prototipo-agentes.html) conservado como referencia visual.

## Comprobaciones reproducibles

Con la demo iniciada, desde la carpeta `app`, ejecutar `python scripts/verificar_centro.py` para revisar permisos, historial, sugerencias y selección de caso. La prueba revierte sus registros al terminar. `node scripts/verificar_plantillas.cjs` comprueba el funcionamiento de las vistas con Owl y requiere la instalación local de jsdom descrita en el script.

## Dos formas de consultar al mismo agente

1. **Chat contextual.** La burbuja abre el asistente correspondiente al módulo y a los permisos del usuario. Permite consultar el pedido o documento abierto sin salir de la pantalla.
2. **Centro de Agentes IA.** Una entrada del menú abre el chat ampliado, los indicadores del área, las capacidades del agente, sus módulos, preguntas sugeridas, historial de conversaciones y trazabilidad de operaciones. Al abrir el chat ampliado desde la burbuja se conserva la conversación y se oculta la burbuja duplicada.

## Agente inicial y acceso por rol

| Usuario | Vista inicial del centro | Módulos y consultas |
|---|---|---|
| Vendedor | Comercial | CRM, clientes, cotizaciones, descuentos y ventas |
| Comprador | Operaciones | Compras, proveedores, reposición y mantenimiento |
| Almacenero | Logística | Recepción, inventario, almacén, lotes, despacho, rutas y entregas |
| Contador | Finanzas | Facturación, cobros, pagos, tesorería, conciliación y contabilidad peruana |
| Gerente | CEO | Indicadores consolidados, excepciones y acceso a los cuatro agentes funcionales |

El centro solo muestra los agentes autorizados. Odoo debe validar el acceso a cada consulta, documento e historial. El acceso gerencial a los agentes no habilita la lectura de conversaciones privadas de otros usuarios.

## Módulos y capacidades de los cinco agentes

El color identifica al agente. Las tablas conservan el inventario original de capacidades como guía para las pruebas funcionales.

- 🟢 **Base existente** en el ERP. Falta verificar qué consultas puede responder el chat de cada rol.
- 🟡 **Integración pendiente**. Requiere configurar, ampliar o conectar la función con el agente.
- 🔴 **Fuera de alcance**. Se detalla al final del documento.

Las tablas describen el alcance de las consultas por área. Odoo calcula y registra las operaciones. Los agentes explican los resultados, recomiendan acciones y derivan las excepciones al gerente.

### 🔵 Comercial · W4

| Estado | Módulo | Capacidad del agente |
|---|---|---|
| 🟢 | CRM | Identificar oportunidades por etapa y cotizaciones sin respuesta. |
| 🟢 | Clientes | Resumir compras anteriores, productos adquiridos y frecuencia de compra. |
| 🟢 | Cotizaciones | Revisar cantidades, precios y condiciones antes de confirmar el pedido. |
| 🟢 | Ventas | Explicar qué pedidos se confirmaron y cuáles siguen pendientes de atención. |
| 🟢 | Productos y precios | Consultar el catálogo y contrastar la cantidad solicitada con la disponible. |
| 🟢 | Descuentos | Comparar el descuento solicitado con la política vigente e indicar si requiere aprobación. |
| 🟡 | Posventa | Consultar incidencias comerciales y el estado de pedidos anteriores. |
| 🟡 | Inteligencia comercial | Identificar productos que el cliente suele comprar juntos y sugerir oportunidades de venta. |
| 🟡 | Fidelización | Detectar clientes sin compras durante el periodo consultado y sugerir a quién contactar. |

**Consulta a otras áreas.** Logística informa disponibilidad y entregas, Operaciones aporta fechas previstas de reposición y Finanzas confirma el estado de pago autorizado para el vendedor.

### 🟠 Operaciones · W6

| Estado | Módulo | Capacidad del agente |
|---|---|---|
| 🟢 | Compras | Detallar órdenes abiertas, cantidades pendientes, costos y fechas previstas de recepción. |
| 🟢 | Proveedores | Consultar precios y plazos registrados para un producto. |
| 🟢 | Reposición | Explicar qué comprar y cuánto, considerando demanda, existencias y compras pendientes. |
| 🟡 | Planificación de demanda | Interpretar el historial de ventas para anticipar necesidades de abastecimiento. |
| 🟢 | Mantenimiento | Identificar equipos y vehículos fuera de servicio y trabajos pendientes. |
| 🟢 | Comprobantes de proveedores | Comparar orden de compra, recepción y comprobante para explicar diferencias de cantidad o precio. |

**Consulta a otras áreas.** Comercial aporta los pedidos comprometidos, Logística confirma existencias y recepciones, y Finanzas informa el estado de pago al proveedor. Operaciones recomienda la compra y Logística valida el ingreso físico.

### 🟢 Logística · W8

| Estado | Módulo | Capacidad del agente |
|---|---|---|
| 🟢 | Inventario | Distinguir existencias físicas, cantidades reservadas y unidades disponibles para un pedido. |
| 🟢 | Recepción | Identificar entregas parciales del proveedor y cantidades que faltan por recibir. |
| 🟢 | Almacén | Ubicar productos y explicar su clasificación ABC. |
| 🟢 | Despacho | Separar pedidos listos para preparar de los bloqueados por falta de stock. |
| 🟢 | Distribución | Explicar las rutas calculadas por Odoo, el orden de paradas, los límites de carga y los viajes necesarios. |
| 🟢 | Entregas | Consultar entregas realizadas, pendientes o fallidas y sus incidencias registradas. |
| 🟡 | Lotes y trazabilidad | Vincular un lote con su entrada, movimientos y entregas cuando exista identificación por lote. |

**Consulta a otras áreas.** Comercial confirma los pedidos y Operaciones informa las compras en tránsito registradas y la disponibilidad de vehículos. La planificación de rutas usa datos registrados, sin rastreo en vivo.

### 🟣 Finanzas · W9

| Estado | Módulo | Capacidad del agente |
|---|---|---|
| 🟢 | Facturación | Identificar entregas pendientes de facturar y relacionar cada factura con su pedido. |
| 🟢 | Cuentas por cobrar | Detallar por cliente las facturas vencidas, los saldos y las fechas de vencimiento. |
| 🟢 | Cuentas por pagar | Consultar obligaciones por proveedor y explicar bloqueos documentados. |
| 🟢 | Tesorería | Resumir ingresos, egresos y movimientos registrados durante el periodo consultado. |
| 🟢 | Conciliación bancaria | Identificar movimientos del extracto pendientes de asociar con un cobro o pago. |
| 🟢 | Contabilidad | Localizar el asiento de una operación y explicar las cuentas y libros afectados. |
| 🟢 | Localización peruana | Desglosar base imponible, IGV y total según el comprobante registrado. |

**Consulta a otras áreas.** Comercial aporta las condiciones pactadas, Operaciones facilita las órdenes y los comprobantes, y Logística confirma las cantidades recibidas o entregadas.

### 👑 CEO transversal · W7

El CEO reutiliza el orquestador, la trazabilidad y las excepciones existentes. Las cinco ampliaciones previstas se marcan en amarillo.

| Estado | Módulo | Capacidad del agente |
|---|---|---|
| 🟢 | Orquestador de procesos | Ubicar la etapa actual de un pedido, el próximo paso y el área responsable. |
| 🟢 | Trazabilidad integral | Enlazar cotización, pedido, entrega, factura y cobro mediante sus referencias. |
| 🟢 | Gestión de excepciones | Explicar qué bloquea una operación y qué decisión corresponde al gerente. |
| 🟡 | Indicadores empresariales | Consolidar ventas, compras pendientes, entregas, facturación y cobros del mismo periodo. |
| 🟡 | Tablero gerencial BI | Mostrar indicadores por área y permitir consultar los documentos que sustentan cada cifra. |
| 🟡 | Historial de actividad | Ordenar por fecha las intervenciones registradas de cada agente en un caso. |
| 🟡 | Coordinación multiagente | Explicar el reparto de responsabilidades y reunir las respuestas de las cuatro áreas en una sola consulta. |
| 🟡 | Auditoría de IA | Distinguir la recomendación de la IA, la evidencia utilizada, la decisión humana y la acción registrada en Odoo. |

#### Ejemplo de consulta transversal

El gerente podrá preguntar cómo se distribuyen las responsabilidades y qué hizo cada área en un pedido. El CEO reunirá los indicadores de las cuatro áreas y mostrará las intervenciones registradas, su fecha, la evidencia, las recomendaciones y las decisiones humanas. Si faltan registros, lo indicará. Las excepciones seguirán bajo decisión del gerente.

Por ejemplo, ante «¿Por qué está pendiente SO001?», el CEO relacionará las 100 unidades solicitadas por Comercial con las 60 disponibles en Logística, la propuesta de reposición de 40 de Operaciones y el estado de facturación en Finanzas. Identificará el siguiente paso y su responsable.

## Criterios de aceptación

- [x] Cada rol abre el centro con el agente indicado y solo puede consultar los datos autorizados.
- [x] Al cambiar de módulo, la burbuja ofrece el agente correspondiente. Logística y Finanzas tienen chats independientes de Operaciones.
- [x] Al ampliar el chat se conserva el hilo, sin mezclar conversaciones entre usuarios o agentes.
- [x] El gerente entra por el CEO y puede cambiar a cualquiera de los cuatro especialistas.
- [x] El CEO consulta el pedido, los documentos relacionados, las intervenciones y el responsable de la etapa.
- [ ] Validar el recorrido completo con decisiones humanas, factura, cobro y conciliación en un caso cerrado. Las pruebas del centro preservan el estado de los casos abiertos.
- [x] Los indicadores e historiales usan registros reales y muestran cuándo no hay información disponible.

## 🔴 Fuera de alcance

Se excluyen la gestión y los costos de importación, la evaluación avanzada de proveedores, el seguimiento de transporte en tiempo real, la logística inversa, las mermas y pérdidas, la rentabilidad por cliente y el riesgo crediticio. El Agente de Finanzas sí cubre, en lectura, la proyección de caja semanal con simulación de fechas, el presupuesto maestro mensual frente a lo real (estado de resultados presupuestado, presupuesto de compras y presupuesto de caja) y el margen por línea de producto; las metas las cargan Gerencia o Finanzas. El CEO tampoco incluirá simulaciones, gestión predictiva de riesgos ni monitoreo técnico en vivo de los agentes.
