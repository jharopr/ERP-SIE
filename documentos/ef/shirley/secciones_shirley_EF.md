# Examen final · Aporte de Shirley Carrión · Operaciones (W6)

Caso: **«La consola que bloquea la venta»**, evento del 16/12/2026. Las cifras son las de la tabla «Cifras que nadie cambia» y no se modifican.

Contenido para el Word (sección 3: dos fichas; sección 4: fila de W6). Revisa: Benjamín.

---

## 3. Ficha de Abastecimiento

| Campo | Contenido |
|---|---|
| Proceso | Abastecimiento de consolas: decidir qué se compra en Perú y qué se importa |
| Qué recibe | De W4 (Comercial): demanda de 90 días de los 5 modelos que concentran el 53 % de la venta de consolas (30 consolas al mes). De W8 (Logística): conteo físico de 22 unidades (el ERP decía 25; −3: Kia Rio −2, Changan Star −1) y fechas de agotamiento: Changan Star el 23/12 y Kia Rio el 26/12 |
| Regla | **Compra local** = demanda de 90 días + 15 días de reserva − conteo físico (se redondea hacia arriba). **Importación** = siguiente ciclo de 90 días + 15 de reserva − stock al llegar. Plazos: la compra local llega en 3 días y la importación en 90 (16/03/2027). Lo local cubre lo que se agota antes de la importación, y la importación repone el ciclo siguiente a menor costo |
| Resultado | **39 consolas en Perú por S/ 1 674,76** y **45 consolas importadas por S/ 406,59**. El detalle por modelo está en la tabla de abajo |
| Por qué conviene la compra local aunque cueste 4 a 5 veces más | Kia Rio cuesta S/ 43,90 local frente a S/ 9,38 importada (4,7 veces). Pero el 77 % de las consolas se vende junto con una pantalla (venta promedio S/ 605), y cada consola que falta pone en riesgo S/ 483 de venta. La importación llega el 16/03/2027, mucho después de que Star se agote (23/12) y Rio también (26/12) |
| Por qué CS35 queda en cero | Tiene sobrestock: 240 días de cobertura. Ese stock no reemplaza a otros modelos, porque la consola debe ser la del modelo exacto del auto |
| Agente | W6 · Agente de Operaciones. Lee los datos calculados en Odoo y propone las cantidades. No genera la orden de compra |
| Persona responsable | **Compras** cotiza con los proveedores locales. **El gerente** aprueba la compra local y la importación |
| Pasa a | W9 (Finanzas), que revisa si la caja alcanza para pagar la compra (S/ 17 000 disponibles) |
| Evidencia | Respuesta del chat W6 a «¿Qué consolas compro en Perú y cuáles importo?» (herramienta `caso_abastecimiento`) y paso 4 de la bitácora del caso |

**Detalle por modelo (propuesta de W6)**

| Modelo | Compra local | Costo local | Importación | Costo importado |
|---|---|---|---|---|
| Kia Rio 2017 | 19 | S/ 834,10 | 18 | S/ 168,84 |
| Changan Star | 13 | S/ 549,77 | 12 | S/ 130,92 |
| Toyota Yaris 2018+ | 6 | S/ 253,50 | 9 | S/ 75,33 |
| Hyundai Accent | 1 | S/ 37,39 | 6 | S/ 31,50 |
| Changan CS35 | 0 | — | 0 | — |
| **Total C** | **39** | **S/ 1 674,76** | **45** | **S/ 406,59** |

En B se compran 32 unidades locales el 16/12 y 6 Yaris el 15/01. El Accent queda fuera de la compra local. El sobrecosto es S/ 1 267,10 en B y S/ 1 299,24 en C.

## 3. Ficha de Mantenimiento

| Campo | Contenido |
|---|---|
| Proceso | Disponibilidad del vehículo que recoge la compra local: trimoto de reparto ACT-TRI-01 |
| Qué recibe | Del registro de activos de Odoo: último preventivo el 01/12/2025 con 1 900 km; hoy marca 4 860 km. Al 16/12/2026 lleva **380 días y 2 960 km**. El recojo de la compra local está programado para el 19/12/2026 |
| Regla | El preventivo se hace **cada 180 días o cada 1 500 km**, lo que ocurra primero. Un activo con el preventivo vencido, o con una orden correctiva abierta, **no se usa** |
| Resultado | **Trimoto bloqueada.** Vencida por días (380 frente a 180) y también por kilómetros (2 960 frente a 1 500). El agente abre una excepción y la escala al gerente |
| Alternativas que se presentan al gerente | (1) Hacer el preventivo (S/ 180) y recoger la compra con transporte externo (S/ 25): S/ 205 en total. (2) Usar la trimoto sin el preventivo: no se gasta hoy, pero se arriesga una avería en plena temporada y una compra que no llega |
| Agente | W6 · Agente de Operaciones (herramienta `mantenimiento_equipos`). Bloquea y explica. No decide |
| Persona responsable | **El gerente** elige entre las dos alternativas y registra su motivo en Odoo (menú Excepciones) |
| Pasa a | Con la decisión del gerente, el caso sigue: Compras recoge la mercadería y W9 incluye los S/ 205 en el costo de proteger la venta |
| Evidencia | Respuesta del chat W6 a «¿La trimoto puede recoger la compra?», excepción de mantenimiento en Odoo con la decisión y el motivo del gerente |

## 4. Fila del agente W6

| Agente | Archivos | Qué lo activa | Qué recibe | Regla que aplica | Qué entrega y a quién | Parada humana |
|---|---|---|---|---|---|---|
| **W6 · Operaciones** (abastecimiento y mantenimiento) | `W6_agente_operaciones.json` (flujo n8n con 9 herramientas: `caso_abastecimiento`, `reposicion_sugerida`, `plazo_reposicion`, `ordenes_compra`, `comprobantes_proveedor`, `movimientos_almacen`, `mantenimiento_equipos`, `excepciones_abiertas`, `escalar_excepcion`) · `system_prompt_operaciones.md` | El orquestador le pasa el caso después de W8, o una persona le pregunta en el chat de Odoo | Demanda de 90 días (W4), conteo físico y fechas de agotamiento (W8), estado de la trimoto | Compra local = 90 días + 15 de reserva − conteo; importación = siguiente ciclo de 90 días. Preventivo cada 180 días o 1 500 km | Calcula con reserva (C) 39 consolas locales (S/ 1 674,76) y 45 importadas (S/ 406,59), y la trimoto bloqueada. Pasa el caso a W9 (Finanzas) | Compras cotiza y el gerente aprueba la compra. El gerente decide entre el preventivo con transporte externo (S/ 180 + S/ 25) o arriesgar el vehículo |

**Límites del agente W6.** Solo usa cifras que entrega una herramienta: si un dato no está en Odoo, responde que no lo tiene. No aprueba compras, no mueve stock y no decide sobre la trimoto. Si Odoo no responde (error 503), no supone que no hay stock. Las ventas por modelo, el stock y los kilómetros son datos simulados. Los precios son reales.
