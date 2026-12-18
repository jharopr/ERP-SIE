# La consola que bloquea la venta

**Caso integrado de Importaciones MYS Hermanos S.A.C. · GE703 · Examen final · Grupo 7**

MYS gana su dinero sobre todo con la **venta de pantallas instaladas**. Para instalar una pantalla hace falta la **consola del modelo exacto del vehículo**. Una consola importada cuesta unos S/ 9, pero si falta, **se pierde una venta de unos S/ 605**.

### El problema

MYS tiene **179 modelos de consola** y ninguno sirve para otro vehículo: la de un Kia Rio no entra en un Yaris. La importación desde China tarda unos **90 días**. Si un modelo se agota antes de que llegue, Compras debe comprarlo en Perú a un precio **4 a 5 veces mayor**, o la empresa pierde la venta de la pantalla.

| Área | Qué falla hoy | Efecto en la compra |
|---|---|---|
| Comercial | Las ventas no registran qué consola se vendió: el detalle va en un comentario libre. | No se sabe qué modelos rotan, así que se pide tarde el que más se vende. |
| Logística | El stock del sistema no coincide con el conteo de tienda y almacén. | Se compra de más o de menos. |
| Finanzas | El 60 % se cobra por Yape y cerrar las dos cajas toma cerca de una hora. | No se sabe con certeza cuánto dinero puede usarse para comprar. |

**Evento inicial.** El **16/12/2026**, el gerente prepara la próxima importación y pide al sistema qué comprar.

> **Decisión central**  
> ¿Qué consolas comprar hoy en Perú, aunque cuesten más, para no perder ventas de pantalla mientras llega la importación, y cuáles incluir en la importación?

---

## Lo que muestran los datos reales

**Fuentes:** reporte de ventas de la empresa del 25/08 al 13/12/2026, con 321 notas de venta válidas por **S/ 124 768**, y catálogo de 403 productos, de los cuales 179 son consolas.

### Las pantallas generan el ingreso; las consolas lo hacen posible

| Categoría (107 notas con detalle de montos) | Ingreso | % del ingreso | Precio promedio |
|---|---:|---:|---:|
| **Pantallas y radios** | S/ 22 369 | **51,6 %** | S/ 361 |
| Instalación | S/ 5 048 | 11,7 % | S/ 64 |
| Parlantes y componentes | S/ 4 435 | 10,2 % | S/ 233 |
| **Consolas** | S/ 2 480 | **5,7 %** | S/ 73 |
| Otros (arnés, mica, subwoofer) | S/ 9 027 | 20,8 % | — |

| Dato real | Valor |
|---|---|
| Notas de venta que incluyen consola | 52 |
| … de ellas, con pantalla en la misma venta | **40 (77 %)** |
| Venta promedio con pantalla y consola | **S/ 605** |
| Venta promedio general | S/ 389 |
| Cobros por Yape | **60 %** (S/ 74 637) |
| Notas de venta por mes | Sep 37 · Oct 111 · Nov 125 |

> **Por qué la consola es crítica.** No es por lo que vende (6 %), sino por lo que bloquea: 77 de cada 100 consolas se venden con una pantalla. Cada consola que falta pone en riesgo en promedio **S/ 483 de venta** (77 % × S/ 605 + 23 % × S/ 73).

---

## Horizonte y demanda

| Periodo | Fechas | Uso |
|---|---|---|
| Histórico | 01/12/2025 – 30/11/2026 | 12 meses de ventas, compras y cobros |
| Ventana de pronóstico | 01/06/2026 – 30/11/2026 | Promedio de 6 meses |
| Situación actual | 01/12/2026 – 15/12/2026 | Ventas recientes, conteo y cierre de cajas |
| **Corte / decisión** | **15/12/2026 / 16/12/2026** | Los agentes solo leen datos hasta el corte |
| Espera de la importación | 16/12/2026 – 15/03/2027 | 90 días |
| Llegada | 16/03/2027 | Recepción de la importación |

### Demanda de todas las consolas

| | Jun | Jul | Ago | Sep | Oct | Nov | **Promedio** |
|---|---:|---:|---:|---:|---:|---:|---:|
| **179 modelos** | 20 | 24 | 26 | 30 | 38 | 42 | **30** |
| 5 modelos críticos | 9 | 13 | 14 | 16 | 22 | 22 | **16 (53 %)** |
| Otros 174 | 11 | 11 | 12 | 14 | 16 | 20 | **14** |

De septiembre a noviembre, la cifra coincide con lo que se observa en las ventas reales (30 a 50 consolas al mes). **5 modelos son la mitad de la demanda**, 54 venden de vez en cuando y **120 no vendieron nada en 6 meses**.

---

## Precios y modelos críticos

### Tres precios por consola

| Precio | Regla | Kia Rio 2017 (MSK0545) |
|---|---|---:|
| Venta al público | Catálogo real | S/ 60,00 |
| **Compra a proveedor local** | Venta × (1 − 26 % a 33 %), al azar con semilla fija | S/ 43,90 |
| **Costo importado** (puesto en Perú) | Catálogo real ("precio de costo") | S/ 9,38 |

### Los cinco modelos críticos (precios en S/)

| Modelo | Código | Ventas Jun–Nov | Al mes | Venta | Local | Importado |
|---|---|---|---:|---:|---:|---:|
| Kia Rio 2017 | MSK0545 | 4·5·5·6·8·8 | 6 | 60 | 43,90 | 9,38 |
| Changan Star (van) | MSCA1219 | 2·3·3·4·6·6 | 4 | 60 | 42,29 | 10,91 |
| Toyota Yaris 2018+ | MST181 | 2·2·3·3·4·4 | 3 | 60 | 42,25 | 8,37 |
| Hyundai Accent | MSHY099 | 1·2·2·2·3·2 | 2 | 55 | 37,39 | 5,25 |
| Changan CS35 | MS-CA-26 | 0·1·1·1·1·2 | 1 | 60 | 43,97 | 25,83 |

---

## Situación al 15 de diciembre

### Cómo se llegó a este stock

Toda la historia cumple **stock final = stock inicial + entradas − ventas ± ajustes**.

| Modelo | Stock 01/12/2025 | Importaciones | Ventas | Stock ERP | Conteo | Diferencia |
|---|---:|---|---:|---:|---:|---:|
| Kia Rio | 16 | Mar 20 · Sep 25 | 57 | 4 | 2 | −2 |
| Changan Star | 11 | Mar 12 · Sep 15 | 36 | 2 | 1 | −1 |
| Toyota Yaris | 11 | Mar 12 · Sep 12 | 30 | 5 | 5 | 0 |
| Hyundai Accent | 15 | Mar 10 | 19 | 6 | 6 | 0 |
| Changan CS35 | 11 | Mar 6 | 9 | 8 | 8 | 0 |
| **Total** | **64** | **112** | **151** | **25** | **22** | **−3** |

**Origen del problema:** el lote de septiembre se pidió con la demanda antigua. Kia Rio pasó de 4 a 8 consolas al mes, **no se pidió otra importación** y ahora tiene 2 unidades.

### Cierre de cajas

| Concepto | Sistema | Conciliado | Causa |
|---|---:|---:|---|
| Efectivo de cajas 1 y 2 | S/ 6 000 | S/ 6 000 | Coincide con el arqueo |
| Yape | S/ 4 150 | S/ 4 000 | Abono de S/ 150 registrado dos veces |
| Plin | S/ 2 000 | S/ 2 000 | Coincide |
| Bancos y Culqi | S/ 18 080 | S/ 18 000 | Comisión Culqi de S/ 80 sin registrar |
| **Total** | **S/ 30 230** | **S/ 30 000** | **Diferencia −S/ 230** |

Disponible para comprar: S/ 30 000 − S/ 8 000 de obligaciones − S/ 5 000 de reserva = **S/ 17 000**.

### Vehículo para el recojo

La trimoto **ACT-TRI-01** tuvo su último preventivo el 01/12/2025, con 1 900 km. Hoy marca 4 860 km. La regla es un preventivo cada **180 días o 1 500 km**: lleva **380 días y 2 960 km**, así que está **bloqueada** para recoger la compra local.

---

## Resultado esperado por agente (1/3)

### 🔵 Comercial · W4

**Recibe** las ventas de 12 meses por modelo. **Aplica** el promedio de 6 meses, lo compara con los de 3 y 12 meses y clasifica los modelos por volumen (ABC). **Pasa a** Logística.

| Modelo | Demanda en 90 días | Tendencia | Clase |
|---|---:|---|---|
| Kia Rio | 18 | ↑ (3 meses: 7,3 al mes) | A |
| Changan Star | 12 | ↑ (3 meses: 5,3 al mes) | A |
| Toyota Yaris | 9 | ↑ | A |
| Hyundai Accent | 6 | estable | A |
| Changan CS35 | 3 | estable | B |

**Entrega:** "5 modelos son el 53 % de la demanda y 120 no rotan. El 77 % de las consolas se vende con pantalla."

### 🟢 Logística · W8

**Recibe** el stock del ERP, el conteo del 15/12 y la demanda. **Aplica:** cobertura = conteo ÷ venta diaria. Por debajo de 15 días es crítico, por debajo de 90 está en riesgo y por encima de 180 hay sobrestock. **Se detiene:** la diferencia de −3 unidades debe validarla **Almacén**. **Pasa a** Operaciones.

| Modelo | Conteo | Cobertura | Se agota | Estado | Venta en riesgo |
|---|---:|---:|---|---|---:|
| Changan Star | 1 | 7,5 días | **23/12/2026** | 🔴 Crítico | S/ 5 313 |
| Kia Rio | 2 | 10 días | **26/12/2026** | 🔴 Crítico | S/ 7 728 |
| Toyota Yaris | 5 | 50 días | 04/02/2027 | 🟠 Riesgo | S/ 1 932 |
| Hyundai Accent | 6 | 90 días | 16/03/2027 | 🟠 Al límite | S/ 0 |
| Changan CS35 | 8 | 240 días | — | 🔵 Sobrestock | — |

Venta en riesgo = consolas que faltarían hasta el 16/03 × S/ 483.

---

## Resultado esperado por agente (2/3)

### 🟠 Operaciones · W6 (abastecimiento y mantenimiento)

**Recibe** la cobertura, los tres precios y los plazos (compra local en 3 días, importación en 90). **Aplica:** compra local = demanda de 90 días + 15 días de reserva − conteo; importación = siguiente ciclo de 90 días + reserva.

| Modelo | Compra local | Costo local | Importación | Costo importado |
|---|---:|---:|---:|---:|
| Kia Rio | 19 | S/ 834,10 | 18 | S/ 168,84 |
| Changan Star | 13 | S/ 549,77 | 12 | S/ 130,92 |
| Toyota Yaris | 6 | S/ 253,50 | 9 | S/ 75,33 |
| Hyundai Accent | 1 | S/ 37,39 | 6 | S/ 31,50 |
| Changan CS35 | 0 | — | 0 | — |
| **Total** | **39** | **S/ 1 674,76** | **45** | **S/ 406,59** |

**Mantenimiento:** la trimoto está **bloqueada** para el recojo del 19/12. Propone hacer el preventivo (S/ 180) y recoger con transporte externo (S/ 25). **Se detiene:** decide el **gerente**. **Pasa a** Finanzas.

### Cómo se comprueba

- La compra local llega el 19/12, antes del primer agotamiento (23/12).
- Al llegar la importación, Kia Rio conserva su reserva: 2 + 19 − 18 = **3 unidades**, medio mes de venta.
- Stock inicial + entradas − ventas reproduce los **25** del ERP. El conteo da **22**.

---

## Resultado esperado por agente (3/3)

### 🟣 Finanzas · W9

**Recibe** los cobros de diciembre (60 % por Yape) y los saldos. **Aplica:** cada cobro debe coincidir en importe, fecha y referencia. **Se detiene:** **Finanzas** aprueba la corrección de −S/ 230. **Pasa a** CEO.

| Concepto | Monto |
|---|---:|
| Disponible para comprar | S/ 17 000 |
| Sobrecosto de comprar en Perú y no importar (Rio, Star y Yaris) | S/ 1 267,10 |
| Venta que se protege | **S/ 14 973** |
| Pago del 16/12 (Rio y Star, adelanto del 20 % de la importación, preventivo y transporte) | S/ 1 670,19 |
| Saldo de la importación al 10/03/2027 | S/ 325,27 |

**Conclusión:** la caja alcanza de sobra. **El límite es el margen**, no el dinero.

### 👑 CEO · W7

| Alternativa | Qué implica | Consecuencia |
|---|---|---|
| A. Esperar la importación | No gastar nada hoy | Faltan 31 consolas y se ponen en riesgo **S/ 14 973** |
| **B. Comprar por urgencia** | 32 Rio y Star el 16/12 y 6 Yaris el 15/01. Total local S/ 1 637,37 | Pago inicial S/ 1 670,19. Sobrecosto **S/ 1 267,10** |
| C. Comprar todo hoy | 39 locales por S/ 1 674,76, incluido un Accent de reserva | Pago inicial S/ 1 961,08. Sobrecosto S/ 1 299,24 |

**Recomienda B.** El pago inicial de B y C incluye S/ 81,32 de adelanto y S/ 205 de servicios. Se excluyen CS35 y los 120 modelos sin ventas de la importación.

> **Decisiones humanas**  
> El **gerente** aprueba A, B o C y decide sobre la trimoto. **Almacén** valida las −3 unidades. **Finanzas** aprueba la corrección de S/ 230.

---

## Cómo coordina el orquestador

| Pregunta | Respuesta |
|---|---|
| ¿Qué lo activa? | El evento **«solicitud de abastecimiento»** del gerente (16/12). Después, cada decisión humana lo reactiva. |
| ¿Cómo decide a quién llamar? | Con una ruta fija: Comercial W4 → Logística W8 → Operaciones W6 → Finanzas W9 → CEO W7. |
| ¿Cuándo se detiene? | Cuando una regla exige a una persona: el conteo (Almacén), la trimoto (gerente), la caja (Finanzas) y la compra (gerente). |
| ¿Qué guarda? | En cada paso: lo que recibió el agente, la regla aplicada, el resultado, el siguiente responsable y el documento de evidencia. |
| ¿Cómo enlaza? | La salida de un agente es la entrada del siguiente: demanda → cobertura → compra → caja → decisión. |
| ¿Qué no hace? | No aprueba, no compra, no ajusta el stock ni concilia. Eso lo hacen las personas con su rol. |

### Recorrido del caso

| Paso | Agente o persona | Regla | Resultado y siguiente |
|---|---|---|---|
| 1 | Orquestador | Toda solicitud de abastecimiento abre un caso | Caso abierto → Comercial |
| 2 | Comercial W4 | Promedio de 6 meses y ABC | Demanda de 90 días → Logística |
| 3 | Logística W8 | Conteo frente al ERP; cobertura | 2 modelos críticos, −3 unidades → **Almacén valida** |
| 4 | Operaciones W6 | Compra local frente a importación | 39 locales con reserva (C), 38 por urgencia (B) y 45 importadas |
| 5 | Operaciones W6 | 180 días o 1 500 km | Trimoto bloqueada → **gerente decide** |
| 6 | Finanzas W9 | Conciliar importe, fecha y referencia | −S/ 230 → **Finanzas aprueba**; S/ 17 000 disponibles |
| 7 | CEO W7 | Sobrecosto frente a venta en riesgo | Recomienda B → **gerente decide**; caso cerrado |

---

## Fuentes, datos y límites

| Dato | Tipo | Uso | Limitación |
|---|---|---|---|
| Reporte de ventas 25/08–13/12/2026 | **Real** | Total, cobros por medio de pago, relación consola–pantalla | Sin detalle por producto; el 45 % de las notas no tiene comentario |
| Catálogo de 403 productos | **Real** | Precio de venta y costo importado | Se asume que el costo es el precio puesto en Perú |
| Precio del proveedor local | **Sintético** | Comparar compra local con importación | Precio de venta −26 % a −33 %, al azar con semilla fija |
| Ventas por modelo, stock, conteo y saldos | **Sintético** | Demanda, cobertura y caja | Calibrados con los totales reales |
| Trimoto ACT-TRI-01 | Real declarado; km sintéticos | Regla de disponibilidad | La regla ya está programada en el sistema |

**Ejecución real, simulación y resultados esperados.** Las reglas, el orquestador y los agentes se ejecutan en Odoo y n8n. Las ventas por modelo, el stock y los saldos son simulados. Las cifras son resultados esperados que se contrastan con la bitácora del ensayo.

**Uso de IA.** Se usó IA (Claude y Codex) para programar, generar los datos y redactar borradores. El grupo debe validar las cifras y la decisión antes de la entrega.

**Documentos relacionados:** `RESPONSABILIDADES_EF.pdf` (quién hace qué y guion del video) y `DATA_A_IMPLEMENTAR.md` (especificación de los datos simulados).
