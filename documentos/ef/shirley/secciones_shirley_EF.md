# Examen final · Aporte de Shirley Carrión · Operaciones (W6)

Caso: **«La consola que bloquea la venta»**, evento del 16/12/2026. Las cifras son las de la tabla «Cifras que nadie cambia» y no se modifican.

Contenido para el Word (sección 3: dos fichas; sección 4: fila de W6). Revisa: Benjamín.

---

## 3. Ficha de Abastecimiento

| Campo | Contenido |
|---|---|
| Proceso | Abastecimiento de consolas: decidir qué se compra hoy en Perú y qué va en el próximo lote de China |
| Qué recibe | De W4 (Comercial): demanda de 90 días (Rio 45, Star 36, Yaris 27, Accent 15, CS35 6); 75 consolas al mes; 4 modelos = 55 % de la venta. De W8 (Logística): conteo de 54 (el sistema decía 57; −3) y fechas de agotamiento: Star 23/12/2026, Rio 26/12/2026, Yaris 04/02/2027, Accent 16/03/2027 |
| Regla (base de conocimiento) | **Fecha límite para importar = agotamiento − 104 días** (90 de China + 14 de alerta). Si ya pasó, se compra en Perú (llega en 3 días). **Lote de temporada:** si llega entre enero y abril se importa sí o sí; mínimo **900 consolas**, con 12 meses de demanda, clase A primero y nada para los modelos sin ventas |
| Resultado | La fecha límite **ya venció** para Star (10/09/2026), Rio (13/09/2026) y Yaris (23/10/2026). **B:** hoy 48 Kia Rio + 39 Changan Star (S/ 3 756,51); el 15/01/2027, 17 Toyota Yaris (S/ 718,25): **104 consolas, S/ 4 474,76, sobrecosto S/ 3 456,74**. **C:** 107 consolas hoy (con 3 Accent), S/ 4 586,93, sobrecosto S/ 3 553,16. **Lote a China:** 900 consolas de 59 modelos que rotan, **S/ 8 898,56** (US$ 2 373 a S/ 3,75), llega el 16/03/2027 |
| Por qué conviene comprar en Perú aunque cueste 4 a 5 veces más | Una consola cuesta en promedio S/ 43,03 en Perú frente a S/ 9,89 desde China. Pero el 77 % de las consolas se vende con una pantalla (kit S/ 605) y cada consola que falta pierde S/ 483 de venta. Sin comprar, faltan 85 consolas = S/ 41 055 en riesgo |
| Por qué el lote ahorra | Las 900 consolas de China cuestan S/ 8 898,56; compradas en Perú costarían S/ 28 337,46 más |
| Por qué CS35 y los 120 modelos sin ventas no entran | CS35 tiene 240 días de stock. Los 120 modelos sin ventas ya ocupan 583 de 787 consolas (74 %); el CEO propone liquidarlas |
| Agente | W6 · Agente de Operaciones. Lee los datos calculados en Odoo y las reglas de la base de conocimiento, y propone. No genera la orden de compra |
| Persona responsable | **Compras** cotiza con el proveedor local y con China. **El gerente** aprueba |
| Pasa a | W6 trimoto y luego W9 (Finanzas), que revisa la caja (S/ 34 000 disponibles) |
| Evidencia | Tarjeta de W6 en el Centro de Agentes IA (comparación Perú/China), respuesta del chat W6 y paso 7 de la bitácora |

**Detalle por modelo (propuesta de W6)**

| Modelo | Se agota | Límite para importar | B: compra en Perú | Costo |
|---|---|---|---|---:|
| Changan Star | 23/12/2026 | 10/09/2026 (vencido) | 39 hoy | S/ 1 649,31 |
| Kia Rio 2017 | 26/12/2026 | 13/09/2026 (vencido) | 48 hoy | S/ 2 107,20 |
| Toyota Yaris 2018+ | 04/02/2027 | 23/10/2026 (vencido) | 17 el 15/01/2027 | S/ 718,25 |
| Hyundai Accent | 16/03/2027 | 02/12/2026 | 0 (C compra 3) | — |
| Changan CS35 | — (240 días) | — | 0 | — |
| **Total B** | | | **104** | **S/ 4 474,76** |

El 02/03/2027 se revisa Accent: si el lote de China se retrasa, se compra en Perú.

## 3. Ficha de Mantenimiento

| Campo | Contenido |
|---|---|
| Proceso | Disponibilidad del vehículo que recoge la compra en Perú: trimoto de reparto ACT-TRI-01 |
| Qué recibe | Del registro de activos de Odoo: último preventivo el 01/12/2025 con 1 900 km; hoy marca 4 860 km. Al 16/12/2026 lleva **380 días y 2 960 km**. El recojo está programado para el 19/12/2026 |
| Regla | El preventivo se hace **cada 180 días o cada 1 500 km**, lo que ocurra primero. Un activo con el preventivo vencido **no se usa** |
| Resultado | **Trimoto bloqueada.** Vencida por días (380 frente a 180) y por kilómetros (2 960 frente a 1 500). El agente abre una excepción y la escala al gerente |
| Alternativas que se presentan al gerente | (1) Preventivo (S/ 180) y recojo con transporte externo (S/ 25): S/ 205. (2) Usar la trimoto sin preventivo: no se gasta hoy, pero se arriesga una avería y una compra que no llega |
| Agente | W6 · Agente de Operaciones (herramienta `mantenimiento_equipos`). Bloquea y explica. No decide |
| Persona responsable | **El gerente** aprueba con su motivo («Aprobar preventivo y transporte externo») |
| Pasa a | W9 (Finanzas), que incluye los S/ 205 en el pago de hoy |
| Evidencia | Tarjeta de W6 (uso de la trimoto), excepción de mantenimiento en Odoo con la decisión y el motivo del gerente, pasos 9 y 10 de la bitácora |

## 4. Fila del agente W6

| Agente | Archivos | Qué lo activa | Qué recibe | Regla que aplica | Qué entrega y a quién | Parada humana |
|---|---|---|---|---|---|---|
| **W6 · Operaciones** (abastecimiento y mantenimiento) | `W6_agente_operaciones.json` (flujo n8n con 10 herramientas, entre ellas `caso_abastecimiento`, `base_conocimiento`, `mantenimiento_equipos` y `escalar_excepcion`) · `system_prompt_operaciones.md` | El orquestador le pasa el caso después de W8, o una persona le pregunta en el chat de Odoo | Demanda (W4), conteo y fechas de agotamiento (W8), precios Perú/China, estado de la trimoto | Límite para importar = agotamiento − 104 días; lote mínimo de 900 con 12 meses de demanda; preventivo cada 180 días o 1 500 km | B: 104 consolas en Perú (S/ 4 474,76); C: 107 (S/ 4 586,93); lote de 900 a China (S/ 8 898,56); trimoto bloqueada. Pasa a W9 | Compras cotiza y el gerente aprueba. El gerente aprueba preventivo y transporte (S/ 180 + S/ 25) |

**Límites del agente W6.** Solo usa cifras que entrega una herramienta: si un dato no está en Odoo, responde que no lo tiene. No aprueba compras, no mueve stock y no decide sobre la trimoto. Si Odoo no responde (error 503), no supone que no hay stock. Origen de los datos: ventas de las dos tiendas registradas en el ERP, precios del catálogo de la empresa y conteo del 15/12/2026.
