# PC4 · Cadena de suministro, logística y finanzas operativas

Complementa [ARQUITECTURA_AGENTE.md](ARQUITECTURA_AGENTE.md) y [ANALISIS_COMERCIAL.md](ANALISIS_COMERCIAL.md). Todo corre en el mismo Odoo, en el addon `mys_erp` 18.0.4. El escenario se carga con `scripts/seed_operaciones.py`, al que llama `iniciar.py`. **Todos los datos de la PC4 son sintéticos** y están identificados como tales en la tabla del final.

## 1. Usuarios y roles

| Usuario (contraseña = usuario) | Rol | Qué ve y qué hace |
|---|---|---|
| `vendedor01` | Ventas | Lo comercial de la PC3. No ve compras, contabilidad ni el agente de operaciones |
| `almacen01` | Almacén y despacho | Recepciones, ubicaciones y ABC, despachos y rutas. Excepciones de stock y entregas |
| `compras01` | Compras | Órdenes de compra, comprobantes de proveedor, reposición. Excepciones de abastecimiento |
| `contador01` | Contabilidad y finanzas | Facturas, cobros y pagos, conciliación bancaria, asientos y libros. Excepciones financieras |
| `gerente` | Dueño / gerencia | Todo en consulta. **Es el único que decide excepciones**, siempre con un motivo |

El menú lateral y las reglas de registro filtran por rol. Los libros (que muestran RUC y DNI de terceros) solo los ven Finanzas y la gerencia.

## 2. Flujo de abastecimiento (procure-to-pay)

1. **Orden de compra** (`Compras y comprobantes`). Cada producto tiene proveedor, precio de costo y *lead time* (días de entrega).
2. **Recepción.** Almacén valida la entrada. Odoo registra **quién recibió y cuándo** (`mys_responsable_id`, `mys_validado_en`) y la ubica según la zona ABC del producto. Si llega menos, queda una entrega pendiente.
3. **Comprobante del proveedor.** Hay dos caminos:
   - El proveedor lo **sube con foto o PDF** por un enlace privado. El botón «Enlace para el proveedor» lo genera; vence en 14 días, no requiere cuenta en Odoo y acepta PNG, JPG, WEBP o PDF de hasta 5 MB.
   - Compras lo **digita** con el botón «Digitar comprobante».
4. **Conciliación de 3 vías.** Odoo compara, línea por línea, la **orden de compra**, la **recepción** y el **comprobante**: cantidad, precio (tolerancia de 1 %), base, IGV de 18 % y total.
   - Si todo coincide, el comprobante queda **Conforme**.
   - Si no, queda **Observado** y nace la excepción **DIFERENCIA_FACTURA_PROVEEDOR**, de prioridad alta. Se escala sola al gerente con una tarea en Odoo y un correo, e indica cuánto se pagaría de más.
5. **Factura de proveedor** (cuenta por pagar 4212). Solo se puede contabilizar si el comprobante está Conforme o si el gerente aprobó la diferencia. En ese caso se registra **solo lo recibido y al precio de la OC**.
6. **Pago** (banco 104) y **conciliación bancaria**: el movimiento del extracto se empareja con el pago.

## 3. Almacén

- **Ubicaciones codificadas** con el formato ZONA-RACK-NIVEL (por ejemplo `A-01-2`). El código de barras es `MYS-A-01-2`.
  - Zona **A**, junto a despacho: lo que más se vende.
  - Zona **B**: rotación media.
  - Zona **C**, al fondo: lo que casi no rota.
- **Clasificación ABC** (Pareto sobre el valor vendido en 90 días): A hasta el 80 % acumulado, B hasta el 95 % y C el resto, incluidos los productos sin ventas. El botón «Recalcular ABC y ubicaciones» crea las reglas de guardado (*putaway*). Además genera una transferencia interna para reubicar lo que está en otra zona; Almacén la valida al moverlo.
- **Antigüedad del stock**: días desde el último ingreso.
- **Tiempo estimado de salida**: el disponible dividido entre las ventas diarias de los últimos 90 días.

## 4. Despacho a domicilio en cuatrimoto

- **Dónde se registra el lugar de entrega:** en la **cotización**, porque ahí el cliente acepta las condiciones. Se elige «Recojo en tienda» o «Envío a domicilio». Si es envío, se completan la dirección, el distrito, una referencia y la entrega prometida. El distrito se propone desde la ficha del cliente.
  - No se puede presentar la cotización (botón 1) sin dirección y distrito si es envío a domicilio.
  - El lead puede traer la dirección, pero **la confirmación es en la cotización**.
- **Planificar rutas de hoy** (`Rutas de reparto`) hace tres cosas:
  1. **Qué entra en la cuatrimoto**: una mochila 0/1 por programación dinámica, con 180 kg y 0,40 m³ de capacidad. Prioriza lo comprometido para hoy y lo atrasado, y si sobran entregas arma otro viaje.
  2. **Camino más corto**: **Dijkstra** sobre el grafo de distritos de Lima (23 zonas y 49 tramos).
  3. **Orden de visita**: vecino más cercano y mejora **2-opt**. Sale de la tienda y vuelve a la tienda.
- **Hoja de ruta en PDF.** En cada parada el repartidor marca «Entregado», lo que valida la salida y registra quién y cuándo. Si marca «No entregado», nace la excepción ENTREGA_NO_REALIZADA.

## 5. Reposición inteligente (demanda probabilística)

La demanda que se espera durante el lead time más el periodo de revisión es:

> ventas confirmadas (ritmo de 90 días) + Σ cantidad × **P(la cotización abierta se concreta)**

- **P(concreción)** sale de una **regresión logística** (Python puro, con regularización L2) entrenada con cotizaciones cerradas, ganadas o perdidas. Usa estas variables:
  - cantidad;
  - descuento;
  - precio frente a la lista;
  - nivel del cliente (ocasional, frecuente, mayorista);
  - compras previas;
  - si tuvo que **esperar stock** antes;
  - si llegó por una **campaña**.
- El modelo se reentrena cada semana y muestra qué variable influye y cuánto.
- **Stock de seguridad** = z × σ. El nivel de servicio depende de la clase: A 97,5 %, B 95 %, C 90 %. Lo más vendido se cuida más.
- **Punto de pedido (mínimo)** = demanda esperada + stock de seguridad.
- **Lote económico (EOQ)** = √(2·D·S / H):
  - S es el costo de emitir un pedido (S/ 60).
  - H es el costo de **mantener** stock: 25 % anual del costo, que suma financiamiento, almacén, seguros, mermas e impuestos.
- **Máximo** = mínimo + EOQ. En los productos C el máximo se **limita a 60 días de venta**, para no saturarse de stock que no rota. Sin ventas ni cotizaciones no se repone: se sugiere liquidar.
- Si la posición (disponible + en camino) queda por debajo de la demanda esperada en el lead time de un producto A o B, nace la excepción **QUIEBRE_STOCK**.
- Compras decide con dos botones: **Aplicar como reglas mín./máx.** o **Crear solicitudes de compra** (borradores por proveedor).

## 6. Finanzas operativas

### Plan de cuentas y comprobantes

- **Plan de cuentas**: PCGE peruano (localización `l10n_pe`, 1 237 cuentas) con IGV de 18 %. Cuentas que se usan:

| Cuenta | Uso |
|---|---|
| 10 (1041001 Banco) | Caja y bancos |
| 12 (1213000) | Facturas por cobrar |
| 20 (2011100) | Mercaderías |
| 40 (4011100) | IGV |
| 42 (4212000) | Facturas por pagar |
| 50 (5011000) | Capital |
| 60 (6011000) / 61 (6111000) | Compras y variación de existencias |
| 63 | Servicios (alquiler) |
| 69 (6911100) | Costo de ventas |
| 70 (7012100) | Ventas |

- **Comprobantes de venta:**
  - **Factura F001-00000001** si el cliente tiene RUC de 11 dígitos; si no, **boleta B001-00000001**. Cada serie tiene su propia numeración.
  - Los precios de MYS **incluyen IGV**: la factura separa la operación gravada del IGV sin cambiar el total cotizado.
- **Diseño de la factura MYS:**
  - cabecera con RUC, tipo y serie-número;
  - cliente con su DNI o RUC;
  - detalle de productos;
  - operación gravada, IGV y total, con el importe en letras;
  - forma de pago y QR con el orden de la representación impresa SUNAT;
  - leyenda «comprobante SIMULADO, sin validez tributaria».

  Es el mismo diseño para Imprimir, para Enviar por correo (llega a Mailpit, http://localhost:8025) y para descargarlo desde la venta.

### Asientos automáticos

El inventario es permanente y valorizado a costo promedio:

| Operación | Asiento |
|---|---|
| Compra | 60 Compras + 40 IGV / 42 Proveedores |
| Ingreso al almacén | 20 Mercaderías / 61 Variación de existencias |
| Venta | 12 Clientes / 70 Ventas + 40 IGV |
| Salida del almacén | 69 Costo de ventas / 20 Mercaderías |
| Cobro | 104 / 12, al conciliar el banco |
| Pago | 42 / 104, al conciliar el banco |

### Reglas de los asientos

Además de las que trae Odoo (partida doble, periodos cerrados, cuentas activas):

1. **Asientos manuales:** solo Contabilidad los registra, y necesitan **glosa** y **documento sustentatorio adjunto**.
2. **Asiento manual de más de S/ 10 000:** pide la aprobación del gerente (excepción ASIENTO_MANUAL_ALTO).
3. **Factura de proveedor ligada a una OC:** solo se contabiliza con la conciliación de 3 vías al día.
4. **Facturar solo lo despachado:** no se factura lo que no salió del almacén (política «lo entregado»).

### Libros

Son de solo lectura y se toman de lo contabilizado (formatos PLE de SUNAT como referencia):

- Libro Diario (5.1)
- Libro Mayor (6.1)
- Caja y Bancos (1.1 y 1.2)
- Registro de Ventas (14.1)
- Registro de Compras (8.1)
- Kardex valorizado (13.1)
- Balance de comprobación, agrupado por elemento del PCGE (1 al 9)

### Tesorería

- **Conciliación bancaria:**
  1. Se importa el extracto (CSV con fecha;descripcion;referencia;monto).
  2. Se empareja por monto, sentido, referencia y fecha (±5 días).
  3. Se registra 104 contra la cuenta transitoria y se concilia.
  4. Lo que no se identifica se escala como **BANCO_SIN_IDENTIFICAR**.
- **Flujo de caja proyectado:** saldo en bancos más cobros esperados menos pagos esperados (incluye las compras comprometidas), por semana, con alerta si la caja quedaría negativa.

### Indicadores

| Indicador | Cómo se calcula |
|---|---|
| Tiempo medio de reposición | Se muestra **de dos formas**: solo las órdenes recibidas y contando las pendientes con los días que ya llevan. El promedio de solo las recibidas baja aunque haya órdenes aprobadas sin llegar |
| Entregas a tiempo | Entregas hechas a tiempo en los últimos 90 días |
| Inventario contable vs kardex | Debe dar diferencia 0 |
| Días de inventario, cobro y pago, y ciclo de caja | Días de inventario + días de cobro − días de pago |

## 7. Agente de Operaciones (n8n · W6)

Es un **segundo agente especializado**: el comercial W4 sigue igual.

**Por qué dos agentes y no uno solo:** con un único agente serían 26 herramientas y un prompt el doble de largo. Eso significa más tokens en cada mensaje, más lentitud y más errores al elegir herramienta. Cada rol habla con el agente de su proceso.

**Recorrido de un mensaje:**

```
Odoo (chat «Agente de operaciones») ─► webhook n8n /mys-agente-operaciones (cabecera secreta)
   └─ Contexto Odoo (rol firmado ALM/COM/FIN/GER, 10 min) ─► AI Agent (prompt o-1.0, Gemini, memoria 10 mensajes)
        └─ 9 herramientas HTTP ─► compuerta /ops/* ─► Odoo mys.ops.api (usuario sie-lectura, cálculo con sudo)
```

| Herramienta | Endpoint | Roles |
|---|---|---|
| reposicion_sugerida | GET /ops/reposicion | Almacén, Compras, Gerencia |
| ordenes_compra | GET /ops/compras | Todos los de operaciones |
| comprobantes_proveedor | GET /ops/comprobantes | Compras, Finanzas, Gerencia |
| ubicacion_producto | GET /ops/ubicacion | Almacén, Compras, Gerencia |
| rutas_reparto | GET /ops/rutas | Almacén, Gerencia |
| flujo_caja | GET /ops/caja | Finanzas, Gerencia |
| indicadores_operacion | GET /ops/indicadores | Todos (lo financiero solo Finanzas y Gerencia) |
| excepciones_abiertas | GET /ops/excepciones | Todos los de operaciones |
| escalar_excepcion | POST /ops/escalamientos | Almacén, Compras, Finanzas |

**El agente no escribe en Odoo.**
- Escalar solo **registra una solicitud** en la compuerta. Al terminar la respuesta, Odoo crea la tarea y el correo al gerente.
- Aprobar, pagar, recibir y registrar son botones humanos.
- Las rutas muestran distritos, nunca direcciones ni documentos.

## 8. Demostración sugerida (10 minutos)

| Paso | Usuario | Qué mostrar |
|---|---|---|
| 1 | `compras01` | En el panel de operaciones: compras abiertas, comprobante observado y tiempo medio de reposición en sus dos lecturas |
| 2 | `compras01` | Caso **normal**: en el agente de operaciones, «¿Qué debo reponer y por qué?» y luego «¿Cuándo llega lo que falta de la P00002?» |
| 3 | `compras01` | Excepción **prioritaria**: «¿Cuadra la factura F002-00001877 del proveedor de cables?». El agente explica 50 facturados contra 40 recibidos. Se abre el comprobante con la foto y el resultado de 3 vías |
| 4 | `gerente` | En Excepciones: EXC-…-0001, escribe el motivo y **Aprueba** («registrar solo lo recibido»). Se muestra el correo en Mailpit |
| 5 | `contador01` | Registra la factura de proveedor (por 40) y muestra el Libro Diario, el Mayor de la 42 y el Registro de Compras |
| 6 | `almacen01` | Muestra la ruta de hoy (km, orden, camino Dijkstra), imprime la hoja y marca una entrega |
| 7 | `contador01` | Muestra el flujo de caja y la conciliación bancaria con el depósito sin identificar |

## 9. Datos, fuentes y supuestos

| Dato | Tipo | Supuestos, unidad y rango |
|---|---|---|
| Catálogo (167 productos), precios y stock | Proporcionado por la empresa (Excel) en la PC2 y la PC3 | S/; stock en unidades |
| Proveedores, RUC, plazos (7 a 20 días) y condiciones (15 o 30 días) | **Sintético** | RUC con dígito verificador válido pero ficticio |
| Costos | Costo registrado en Odoo, o 60 % del precio de lista si falta | S/ por unidad |
| Pesos y volúmenes por categoría | **Sintético** | 0,3 a 13 kg; 0,001 a 0,06 m³ |
| 5 órdenes de compra, comprobantes, imagen de factura y extracto bancario | **Sintético** | Octubre y noviembre de 2026 |
| Historial para aprender (360 cotizaciones) | **Sintético**, semilla 2026, efectos documentados en `scm_reposicion.py` | Tasa de concreción de aproximadamente 40 % |
| Cotizaciones reales cerradas (15) | Odoo (demo) | Se suman al historial |
| Coordenadas de distritos de Lima | **Aproximadas**, de referencia pública general | Km = distancia en línea recta × 1,3 |
| Cuatrimoto | **Sintético** | 180 kg; 0,40 m³; 22 km/h; S/ 0,45 por km |
| Costo de pedido S/ 60 y costo de mantener 25 % anual | **Supuesto** configurable en la compañía | — |
| Plan de cuentas PCGE, IGV 18 % y tipos de comprobante | Localización oficial `l10n_pe` de Odoo | — |

## 10. Pruebas

```bash
py -3.11 -m pytest app/odoo/pruebas                 # 7 pruebas de algoritmos: Dijkstra, 2-opt contra fuerza bruta, mochila, regresión, reposición, ABC, letras
py -3.11 -m pytest app/agente-sie/compuerta/tests   # 73 pruebas (5 nuevas: roles firmados, permisos por rol, escalamiento, 503)
```

Además se verificó en una copia de la base que:
- el debe es igual al haber;
- el inventario contable es igual al kardex (diferencia 0);
- las facturas usan F001 y las boletas B001;
- el PDF de la factura se genera.
