# La consola que bloquea la venta

**Caso integrado de Importaciones MYS Hermanos S.A.C. · GE703 · Examen final · Grupo 7**

MYS tiene **dos tiendas al por menor**: **La 50** (Independencia, cerca del 63 % de la venta, con el almacén central) y **Carabayllo** (cerca del 37 %). Vende **pantallas Android de 9" y 10"**, que sirven para cualquier vehículo, junto con la **consola del modelo exacto del vehículo**, que no sirve para ningún otro. Sin la consola no se instala la pantalla.

| Dato del negocio | Valor |
|---|---|
| Consolas que se venden junto con una pantalla | **77 %** |
| Venta promedio del kit (pantalla + consola) | **S/ 605** |
| Venta perdida por cada consola que falta | **S/ 483** (77 % × S/ 605 + 23 % × S/ 73) |

### Los síntomas

| Síntoma | Lo que se ve |
|---|---|
| La venta se triplicó | De **35 consolas al mes** (dic-2025) a **105** (nov-2026). Promedio jun–nov: **75 al mes**. |
| Stock lleno del modelo equivocado | El lote de marzo (1 000 consolas) se repartió casi por igual entre los 179 modelos. Hoy **583 de 787 consolas (74 %, S/ 6 521)** son de los **120 modelos sin ventas en 6 meses**. |
| Compras de emergencia | En septiembre se compró de urgencia en Perú, a un precio 4 a 5 veces mayor. |
| Nadie avisa | No existía alerta de compra. |
| El stock no cuadra | Conteo **54** frente a **57** en el sistema (**−3**). |
| La caja no cuadra | Sistema S/ 60 230, conciliado S/ 60 000 (**−S/ 230**). |
| El vehículo no está listo | La trimoto lleva 380 días y 2 960 km sin preventivo. |

**Evento inicial.** El **16/12/2026** el gerente pregunta al **Agente CEO**: *«¿Me conviene importar o comprar en Perú, y cuándo?»*, y confirma **«Abrir caso»**.

> **Decisión central**  
> ¿Qué consolas comprar hoy en Perú, aunque cuesten más, para no perder ventas de pantalla, y qué incluir en el próximo lote de China?

---

## Los datos del caso

**Origen:** ventas de las dos tiendas registradas en el ERP, precios del catálogo de la empresa y conteo del 15/12/2026. La relación consola–pantalla (77 %) y el kit de S/ 605 salen del reporte de ventas de la empresa (321 notas, S/ 124 768, del 25/08 al 13/12/2026).

### Ventas de consolas por mes

| Dic-25 | Ene | Feb | Mar | Abr | May | Jun | Jul | Ago | Sep | Oct | Nov |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **35** | 35 | 40 | 43 | 45 | 48 | 50 | 60 | 65 | 75 | 95 | **105** |

### Los cinco modelos que más importan

| Modelo | Código | Ventas jun–nov | Al mes | Venta | Perú | China |
|---|---|---|---:|---:|---:|---:|
| Kia Rio 2017 | MSK0545 | 10·12·13·15·20·20 | **15** | S/ 60 | S/ 43,90 | S/ 9,38 |
| Changan Star | MSCA1219 | 7·8·9·12·18·18 | **12** | S/ 60 | S/ 42,29 | S/ 10,91 |
| Toyota Yaris 2018+ | MST181 | 5·6·7·9·13·14 | **9** | S/ 60 | S/ 42,25 | S/ 8,37 |
| Hyundai Accent | MSHY099 | 3·4·5·5·7·6 | **5** | S/ 55 | S/ 37,39 | S/ 5,25 |
| Changan CS35 | MS-CA-26 | 1·2·2·2·2·3 | **2** | S/ 60 | S/ 43,97 | S/ 25,83 |
| **Total 5 modelos** | | | **43 (57 %)** | | | |

En promedio, una consola cuesta **S/ 43,03 en Perú** y **S/ 9,89 desde China**.

### Stock al 15/12/2026

| Modelo | Sistema | Conteo | Diferencia | Causa |
|---|---:|---:|---:|---|
| Kia Rio | 7 | 5 | **−2** | Dos consolas instaladas sin registrar la salida |
| Changan Star | 4 | 3 | **−1** | Una consola dañada en Carabayllo |
| Toyota Yaris | 15 | 15 | 0 | — |
| Hyundai Accent | 15 | 15 | 0 | — |
| Changan CS35 | 16 | 16 | 0 | — |
| **Total** | **57** | **54** | **−3** | |

Carabayllo no tiene ni una Kia Rio ni una Changan Star: las que quedan están en La 50 y en el almacén central.

---

## Caja y vehículo

### Cierre de caja al 15/12/2026

| Cuenta | Sistema | Conciliado | Causa |
|---|---:|---:|---|
| Efectivo · caja La 50 | S/ 8 000 | S/ 8 000 | Coincide con el arqueo |
| Efectivo · caja Carabayllo | S/ 4 000 | S/ 4 000 | Coincide con el arqueo |
| BCP · Yape y Plin | S/ 28 150 | S/ 28 000 | Yape **YP-88412** de S/ 150 registrado dos veces |
| Culqi · tarjetas | S/ 6 080 | S/ 6 000 | Comisión de Culqi de S/ 80 sin registrar |
| Interbank · transferencias | S/ 14 000 | S/ 14 000 | Coincide con el extracto |
| **Total** | **S/ 60 230** | **S/ 60 000** | **−S/ 230** |

**Disponible para comprar:** S/ 60 000 − S/ 16 000 de obligaciones a 30 días − S/ 10 000 de reserva = **S/ 34 000**.

### Trimoto ACT-TRI-01

Último preventivo el 01/12/2025 con 1 900 km; hoy marca 4 860 km. La regla es un preventivo cada **180 días o 1 500 km**: lleva **380 días y 2 960 km**, así que está **bloqueada** para recoger la compra. Propuesta: preventivo (S/ 180) y recojo con transporte externo (S/ 25).

---

## Base de conocimiento y orquestador

Las reglas del negocio están escritas en un menú nuevo de Odoo, **Base de conocimiento**. Los agentes las leen de ahí; nadie las inventa en el momento.

| Regla | Valor |
|---|---|
| Alerta de compra | **14 días antes** de que el modelo se agote |
| Clases de consola | **A**: 5 o más al mes · **B**: 2 o más · **C**: menos de 2 |
| Antes de comprar | Transferir entre tiendas si una tiene y la otra no |
| Pedido mínimo a China | **900 consolas** |
| Temporada | Si el lote llega entre enero y abril, se importa sí o sí |
| Plazos | China **90 días** · Perú **3 días** |
| Fecha límite para importar | Fecha de agotamiento − **104 días** (90 + 14) |
| Caja | Reserva mínima S/ 10 000; cada cobro cuadra en importe, fecha y referencia |
| Vehículo | Preventivo cada **180 días o 1 500 km** |

### Cómo coordina el orquestador

| Pregunta | Respuesta |
|---|---|
| ¿Qué lo activa? | La pregunta del gerente al Agente CEO y su confirmación «Abrir caso». Después, cada decisión humana lo reactiva. |
| ¿A quién llama? | Ruta fija: W4 → W8 → W6 (compra) → W6 (trimoto) → W9 → W7. |
| ¿Cuándo se detiene? | 4 paradas: Almacén valida el conteo; el gerente aprueba la trimoto; Finanzas aprueba la corrección de caja; el gerente elige A, B o C con su motivo. |
| ¿Qué guarda? | En cada paso: lo que recibió, la regla, el resultado, el siguiente responsable y la evidencia. |
| ¿Qué no hace? | No aprueba, no compra, no ajusta stock ni concilia. Eso lo hacen las personas. |

---

## Resultado por agente (1/3)

### Comercial · W4

**Recibe** las ventas de 12 meses por modelo. **Aplica** el promedio de 6 meses, lo compara con el de 3 meses y clasifica (A, B, C). **Pasa a** Logística.

| Modelo | Al mes | Demanda en 90 días | Parte de la venta | Clase |
|---|---:|---:|---:|---|
| Kia Rio | 15 | 45 | 20 % | A |
| Changan Star | 12 | 36 | 16 % | A |
| Toyota Yaris | 9 | 27 | 12 % | A |
| Hyundai Accent | 5 | 15 | 7 % | A |
| Changan CS35 | 2 | 6 | 3 % | B |

**Entrega:** los 4 principales son el **55 %** de la venta (los 5, el 57 %). Kia Rio está en subida: **18,33 al mes** en los últimos 3 meses frente a 15 en 6 meses. 120 modelos no vendieron nada en 6 meses.

### Logística · W8

**Recibe** el stock, el conteo y la demanda. **Aplica:** días de stock = conteo ÷ venta diaria; alerta 14 días antes de agotarse. **Se detiene:** **Almacén** valida la diferencia de −3. **Pasa a** Operaciones.

| Modelo | Conteo | Días | Se agota | Alerta | Estado |
|---|---:|---:|---|---|---|
| Changan Star | 3 | 7,5 | **23/12/2026** | 09/12 · vencida 7 días | Crítico |
| Kia Rio | 5 | 10 | **26/12/2026** | 12/12 · vencida 4 días | Crítico |
| Toyota Yaris | 15 | 50 | 04/02/2027 | 21/01/2027 | En riesgo |
| Hyundai Accent | 15 | 90 | 16/03/2027 | 02/03/2027 | Al límite |
| Changan CS35 | 16 | 240 | — | — | Sobrestock |

**Entrega:** Carabayllo no tiene Rio ni Star → **transferir desde el almacén central**. Hasta que llegue un lote de China (16/03/2027) faltan **85 consolas** (Rio 40, Star 33, Yaris 12) = **S/ 41 055 en ventas en riesgo**.

---

## Resultado por agente (2/3)

### Operaciones · W6 (compra)

**Recibe** los días de stock, los precios y los plazos. **Aplica** la fecha límite para importar (agotamiento − 104 días). Para Star (10/09/2026), Rio (13/09/2026) y Yaris (23/10/2026) **ya venció**: hay que comprar en Perú.

| Opción | Qué compra en Perú | Consolas | Costo | Sobrecosto frente a China |
|---|---|---:|---:|---:|
| **B** | Hoy: 48 Kia Rio + 39 Changan Star (S/ 3 756,51). 15/01/2027: 17 Toyota Yaris (S/ 718,25) | 104 | S/ 4 474,76 | **S/ 3 456,74** |
| C | Todo hoy, incluidos 3 Accent | 107 | S/ 4 586,93 | S/ 3 553,16 |

**Lote de temporada a China:** **900 consolas de 59 modelos que sí rotan** (12 meses de demanda, clase A primero, nada para los 120 sin ventas). Cuesta **S/ 8 898,56 (US$ 2 373 a S/ 3,75)**, llega el **16/03/2027** y ahorra **S/ 28 337,46** frente a comprar esas consolas en Perú.

### Operaciones · W6 (trimoto)

**Aplica** la regla de 180 días o 1 500 km: la trimoto lleva 380 días y 2 960 km → **bloqueada**. Propone preventivo (S/ 180) y transporte externo (S/ 25). **Se detiene:** decide el **gerente**. **Pasa a** Finanzas.

### Cómo se comprueba

- La compra de hoy llega en 3 días (19/12), antes del primer agotamiento (23/12).
- Los 17 Yaris del 15/01 llegan antes de que Yaris se agote (04/02).
- Stock inicial + entradas − ventas reproduce los **57** del sistema; el conteo da **54**.

---

## Resultado por agente (3/3)

### Finanzas · W9

**Aplica:** cada cobro cuadra en importe, fecha y referencia. **Se detiene:** **Finanzas** aprueba la corrección de −S/ 230. **Pasa a** CEO.

| Concepto | Monto |
|---|---:|
| Disponible para comprar | S/ 34 000 |
| Pago de hoy en B: Perú S/ 3 756,51 + adelanto del 20 % del lote S/ 1 779,71 + servicios S/ 205 | **S/ 5 741,22** |
| Saldo del lote, 10/03/2027 | S/ 7 118,85 |

| Estado de resultados de la compra urgente (85 consolas) | Monto |
|---|---:|
| Ventas protegidas | S/ 41 055 |
| − Consolas compradas en Perú | S/ 3 659 |
| − Pantallas | S/ 11 990 |
| **= Margen bruto** | **S/ 25 407** |
| − Preventivo y transporte | S/ 205 |
| **= Utilidad protegida** | **S/ 25 202** |

Sin instalación ni IGV. Utilidad al mes por modelo: Rio S/ 4 988 · Star S/ 3 972 · Yaris S/ 3 002 · Accent S/ 1 683.

### CEO · W7

| Alternativa | Qué implica | Consecuencia |
|---|---|---|
| A. Esperar | No comprar en Perú | Faltan 85 consolas: **S/ 41 055 en riesgo** |
| **B. Comprar por partes** | Rio y Star hoy, Yaris el 15/01, lote a China | Pago hoy **S/ 5 741,22** · sobrecosto S/ 3 456,74 · protege **S/ 25 202** de utilidad |
| C. Comprar todo hoy | Igual que B, con Yaris y 3 Accent hoy | Pago hoy S/ 6 571,64 · sobrecosto S/ 3 553,16 |

**Recomienda B.** Además: liquidar las 583 consolas que no rotan y mantener la alerta de 14 días. **Decide el gerente**, con su motivo.

---

## Calendario de la opción B y recorrido

| Fecha | Acción | Monto |
|---|---|---:|
| 16/12/2026 | Comprar en Perú 39 Star + 48 Rio · pedir el lote a China (adelanto) | S/ 3 757 + S/ 1 780 |
| 15/01/2027 | Comprar 17 Yaris en Perú | S/ 718 |
| 02/03/2027 | Revisar Accent: si el lote se retrasa, comprar en Perú | — |
| 10/03/2027 | Pagar el saldo del lote | S/ 7 119 |
| 16/03/2027 | Llega el lote de 900 consolas | — |

### Recorrido del caso

| Paso | Quién | Resultado y siguiente |
|---|---|---|
| 1 | Orquestador | Caso abierto → Comercial |
| 2 | Comercial W4 | 75 al mes; 4 modelos = 55 % → Logística |
| 3 | Logística W8 | Star y Rio críticos; −3 → **Almacén valida** |
| 4 | Operaciones W6 | Comprar en Perú (B o C) + lote de 900 a China |
| 5 | Operaciones W6 | Trimoto bloqueada → **gerente aprueba** |
| 6 | Finanzas W9 | −S/ 230 → **Finanzas aprueba**; S/ 34 000 disponibles |
| 7 | CEO W7 | Recomienda B → **gerente decide**; caso cerrado |

---

## Valor, fuentes y límites

### Qué gana el gerente

- **Protege S/ 25 202 de utilidad** con S/ 3 456,74 de sobrecosto.
- Pasa de comprar a ciegas a un **lote de China armado con lo que se vende**: S/ 9,89 por consola frente a S/ 43,03 en Perú.
- Una **alerta 14 días antes** evita repetir la compra de emergencia de septiembre.
- Caja y stock **cuadrados** antes de gastar.

### En el sistema

El Centro de Agentes IA muestra una tarjeta por agente con **«Qué encontró»**, **«Por qué importa»**, sus cifras y un gráfico animado: anillo de los 4 modelos, línea de ventas, barras de días de stock, comparación Perú/China, uso de la trimoto, utilidad por modelo y calendario. Al final, tarjetas A, B y C con **B recomendada**.

**Verificación:** `py -X utf8 app/scripts/verificar_caso_abastecimiento.py` → **75 comprobaciones ✓ y «CASO OK»**.

### Fuentes

| Dato | Origen | Uso |
|---|---|---|
| Ventas por modelo y por tienda | Ventas de las dos tiendas registradas en el ERP | Demanda, clases, días de stock |
| Precios de venta y de China | Catálogo de la empresa | Kit, utilidad, lote |
| Precio de compra en Perú | 26 % a 33 % debajo del precio de venta del catálogo | Comparar Perú con China |
| Stock | Conteo del 15/12/2026 en La 50, Carabayllo y almacén central | Diferencia de −3 |
| Caja | Saldos y extractos al 15/12/2026 | −S/ 230 y disponible |
| Relación consola–pantalla | Reporte de ventas de la empresa (25/08–13/12/2026) | 77 % y S/ 605 |

**Límites.** Las ventas protegidas son ventas posibles, no garantizadas. La utilidad no incluye instalación ni IGV. Si el lote de China se retrasa, Accent queda al límite.

**Uso de IA.** Se usó IA (Claude y Codex) para programar y redactar borradores; el grupo valida cifras y decisión. Ver también `RESPONSABILIDADES_EF.pdf` y `DATA_A_IMPLEMENTAR.pdf`.
