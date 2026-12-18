# Responsabilidades y acciones del examen final

**Informe en Word y video de cinco minutos · Grupo 7 · Importaciones MYS Hermanos S.A.C.**

Este documento asigna a cada integrante lo que redacta en el informe, lo que graba para el video y lo que debe dominar en su turno individual. Todo gira alrededor de **un solo caso**: *la consola que bloquea la venta*, decidido el 16/12/2026 y descrito en `PROBLEMA_DE_NEGOCIO.pdf`. Informe, video y agentes deben usar **las mismas cifras**.

| Entregable | Nombre del archivo | Responsable final |
|---|---|---|
| Video, máximo 5:00 | `GE703_EF_Video_G7_MYS.mp4` | Benjamín (edición) |
| Informe PDF, desde el Word | `GE703_EF_Informe_G7_MYS.pdf` | Adrián (integración) |
| Carpeta de agentes | `GE703_EF_Agentes_G7_MYS.zip` | Jharo |

> **Fecha límite:** viernes 18/12/2026 a las **17:00** en Uni Virtual. Meta interna: todo subido a las **15:00**.

### Cifras que nadie cambia

| Dato | Valor |
|---|---|
| Consolas que se venden con pantalla | 77 % · venta promedio S/ 605 · S/ 483 en riesgo por consola que falta |
| Demanda de consolas | 30 al mes · 5 modelos = 53 % · 120 modelos sin ventas |
| Stock ERP frente a conteo | 25 frente a 22 · **−3** (Kia Rio −2, Changan Star −1) |
| Se agotan | Changan Star el **23/12** · Kia Rio el **26/12** |
| Compra | B, 38 en Perú (S/ 1 637,37) · C, 39 (S/ 1 674,76) · 45 importadas (S/ 406,59) |
| Caja | **−S/ 230** (Yape duplicado + comisión Culqi) · S/ 17 000 disponibles |
| Trimoto | 380 días y 2 960 km → **bloqueada** |
| Recomendación | **B:** S/ 1 267,10 de sobrecosto protegen **S/ 14 973** de venta |

### Resumen por integrante

| Integrante | A cargo | Secciones del informe | Video |
|---|---|---|---|
| **Adrián** | Problema, datos reales, integración del Word y CEO (W7) | Encabezado, 1, 2, 4 (W7), 6, 7 y 8 | 0:00–1:00 y 3:45–5:00 |
| **Jharo** | **Orquestador y datos simulados**; ZIP | 4 (orquestador), 5 y 9 | 1:00–1:20 y 3:25–3:45 |
| **Gabriel** | Comercial · W4 | 3 (ficha Comercial) y 4 (W4) | 1:20–1:50 |
| **Benjamín** | Logística · W8 y **edición del video** | 3 (ficha Logística) y 4 (W8) | 1:50–2:20 |
| **Shirley** | **Operaciones · W6** (abastecimiento y mantenimiento) | 3 (fichas Abastecimiento y Mantenimiento) y 4 (W6) | 2:20–2:55 |
| **Ballack** | Finanzas · W9 | 3 (ficha Finanzas), 4 (W9) y 6 (efecto financiero) | 2:55–3:25 |

---

## Adrián · Problema, datos reales e integración del Word

**Responsabilidad.** Que el problema sea correcto frente a la realidad de la tienda y que el Word llegue completo.

**Informe**
- **Encabezado:** grupo, empresa, integrantes **con códigos**, caso «La consola que bloquea la venta», archivos y versión.
- **Sección 1:** problema, evento inicial (16/12), resultado esperado y alcance. Tomarlo de las páginas 1 y 2 del PDF del problema.
- **Sección 2:** el caso de inicio a fin, con datos iniciales e indicación de que el recorrido empieza en el minuto **1:00** del video.
- **Sección 7:** fuentes reales (reporte de ventas y catálogo) y sintéticas (ventas por modelo, stock, cajas, km). Declarar el uso de IA y la revisión humana.
- **Integración:** unir las secciones en la **plantilla oficial** sin cambiar títulos, unificar términos y exportar el PDF.

**Video (0:00–1:00):** narra sobre las páginas 1 y 2 del PDF del problema. Frase clave: *"Sin la consola exacta no se instala la pantalla: el 77 % de las consolas se vende con una."*

**Domina:** por qué la consola es crítica aunque solo sea el 6 % del ingreso; qué es real y qué es simulado.

**Entrega:** secciones 1, 2 y 7 · **jue 17/12, 22:00**. PDF final · **vie 18/12, 14:00**.

---

## Jharo · Orquestador y datos simulados

**Responsabilidad.** Que el caso exista en el sistema con los datos correctos y que el orquestador lo recorra de principio a fin.

**Sistema**
- Implementar los datos según `DATA_A_IMPLEMENTAR.md` y verificar que reproduzcan **exactamente** las cifras de la tabla de arriba.
- Evento **«solicitud de abastecimiento»** en el orquestador, con la ruta W4 → W8 → W6 → W9 → W7 y las cuatro paradas humanas.
- Generar el ZIP con `scripts/empaquetar_ef.py`, sin contraseñas ni `.env`.

**Informe**
- **Sección 4, orquestador:** qué lo activa, cómo elige al agente, qué guarda y cuándo se detiene.
- **Sección 5:** la tabla del recorrido (7 pasos) y los registros que lo comprueban.
- **Sección 9:** guía de la carpeta, con el índice de W1–W9, prompts, scripts de datos y pasos para revisar el caso.

**Video:** apertura del caso (1:00–1:20) y bitácora con las paradas humanas (3:25–3:45).

**Domina:** qué decide el orquestador y qué **no**; cómo pasa la salida de un agente al siguiente.

**Entrega:** datos cargados y caso recorrido · **jue 17/12, 23:59**. Secciones 4, 5, 9 y ZIP · **vie 18/12, 12:00**.

---

## Gabriel · Comercial (W4)

**Responsabilidad.** De dónde sale la demanda que alimenta todo el caso.

**Informe:** ficha Comercial. Entrada: ventas de 12 meses por modelo. Regla: promedio de 6 meses, comparado con los de 3 y 12, y clasificación ABC. Salida: demanda de 90 días. **Persona:** el vendedor registra la venta y el modelo.

**Video (1:20–1:50):** W4 muestra la demanda de los 5 modelos y la comparación de promedios de Kia Rio (3 meses 7,3 · 6 meses 6).

**Domina:** por qué el promedio anual subestima un producto en crecimiento; por qué 5 modelos son el 53 %.

**Entrega:** ficha, fila W4 y clip · **jue 17/12, 22:00**.

---

## Benjamín · Logística (W8) y edición del video

**Responsabilidad.** Saber cuánto hay de verdad, cuándo se acaba y cuánto se arriesga.

**Informe:** ficha de Logística. Regla: conteo frente al ERP; cobertura = conteo ÷ venta diaria. Resultado: −3 unidades, Star se agota el 23/12 y Rio el 26/12, con S/ 14 973 en riesgo. **Persona:** Almacén valida el ajuste. Explicar en un párrafo que **producción no aplica**: MYS importa y vende, no fabrica.

**Video (1:50–2:20):** W8 con el conteo, la cobertura y la venta en riesgo.

**Edición:** unir los clips en orden, cortar tiempos muertos, ocultar usuarios y URLs, y **comprobar 5:00 o menos**.

**Domina:** por qué Star se prioriza aunque Rio venda más; por qué el sobrestock de CS35 no cubre otros modelos.

**Entrega:** ficha, fila W8 y clip · **jue 17/12, 22:00**. Video final · **vie 18/12, 14:30**.

---

## Shirley · Operaciones (W6)

**Responsabilidad.** La decisión física: qué comprar en Perú, qué importar y si el vehículo puede ir a recoger.

**Informe**
- **Ficha de Abastecimiento.** Regla: compra local = demanda de 90 días + 15 días de reserva − conteo; importación = siguiente ciclo de 90 días. Resultado: 39 locales con reserva (C, S/ 1 674,76) y 45 importadas (S/ 406,59). **Persona:** Compras cotiza y el gerente aprueba.
- **Ficha de Mantenimiento.** Regla: preventivo cada 180 días o 1 500 km; la trimoto lleva 380 días y 2 960 km. **Persona:** el gerente decide entre preventivo con transporte externo (S/ 180 + S/ 25) o arriesgar el vehículo.
- **Sección 4:** fila de W6 con `W6_agente_operaciones.json` y `system_prompt_operaciones.md`.

**Video (2:20–2:55):** pregunta al chat W6 *"¿Qué consolas compro en Perú y cuáles importo?"* y *"¿La trimoto puede recoger la compra?"*.

**Domina:** por qué la consola local cuesta 4 a 5 veces más y aun así conviene; qué propone el agente y qué decide el gerente.

**Entrega:** dos fichas, fila W6 y clip · **jue 17/12, 22:00**.

---

## Ballack · Finanzas (W9)

**Responsabilidad.** Cuánto dinero hay y cuánto cuesta proteger la venta.

**Informe:** ficha de Finanzas. Regla: cada cobro coincide en importe, fecha y referencia. Resultado: −S/ 230 (Yape duplicado S/ 150 + comisión Culqi S/ 80), S/ 17 000 disponibles. **Persona:** Finanzas aprueba la corrección. **Sección 6:** efecto financiero de A, B y C (pago del 16/12, pago del 15/01 y saldo de la importación).

**Video (2:55–3:25):** W9 con la conciliación y el mensaje *"la caja alcanza; el límite es el margen"*.

**Domina:** por qué el 60 % de Yape complica el cierre; qué es el sobrecosto de S/ 1 267.

**Entrega:** ficha, fila W9, texto de la sección 6 y clip · **jue 17/12, 22:00**.

---

## Adrián · CEO (W7), decisión humana y cierre del video

**Responsabilidad.** Convertir todo el recorrido en **una decisión clara para el gerente** y cerrar el video, que es lo último que verá el jurado.

**Informe**
- **Sección 4:** fila de W7 con `W7_agente_ceo.json` y `system_prompt_ceo.md`. El CEO **propone**; el gerente **decide**.
- **Sección 6:** tabla de resultado esperado frente a obtenido, y la decisión humana: quién decide, con qué información, con qué criterio y qué pasa en Compras, Almacén y Finanzas.
- **Sección 8:** conclusiones (qué se resolvió, qué lo demuestra, qué sigue limitado y qué mejora se propone) y la tabla de contribuciones.

**Video (3:45–5:00):**
1. W7 presenta las alternativas A, B y C (3:45–4:15).
2. El gerente registra la decisión B en el sistema (4:15–4:35).
3. Cierre (4:35–5:00): *"S/ 1 267,10 de sobrecosto protegen S/ 14 973 de venta. El agente recomienda, el gerente decide. Las ventas por modelo, el stock, los saldos y los precios locales son simulados. El catálogo y el reporte agregado son reales."*

**Domina:** por qué B y no C; qué evidencia sostiene la recomendación; los límites del caso.

**Entrega:** secciones 4 (W7), 6 y 8, y clip · **vie 18/12, 11:00**.

---

## Guion del video (5:00)

| Tiempo | Quién | Pantalla | Qué debe verse |
|---|---|---|---|
| 0:00–1:00 | Adrián | PDF del problema, páginas 1 y 2 | Empresa, problema, 77 %, evento del 16/12, resultado esperado |
| 1:00–1:20 | Jharo | Caso integrado | El orquestador abre el caso y llama a W4 |
| 1:20–1:50 | Gabriel | Chat W4 | Demanda de 90 días, promedios, 53 % |
| 1:50–2:20 | Benjamín | Chat W8 | −3 unidades, 23/12 y 26/12, venta en riesgo |
| 2:20–2:55 | Shirley | Chat W6 | 39 locales con reserva (C), 38 por urgencia (B) y 45 importadas; trimoto bloqueada |
| 2:55–3:25 | Ballack | Chat W9 | −S/ 230 y S/ 17 000 |
| 3:25–3:45 | Jharo | Bitácora del caso | Paradas humanas: Almacén, gerente, Finanzas |
| 3:45–5:00 | Adrián | Chat W7 y decisión | Alternativas, decisión B registrada, cierre |

**Cómo grabar.**
- Cada uno graba **su tramo** en el sistema, con el mismo caso, en 1920 × 1080 y con el zoom al 100 %.
- En cada tramo deben verse cuatro cosas, en este orden: **qué recibe** el agente, **qué regla** aplica, **qué entrega** y **a quién pasa**.
- Voz clara, sin leer párrafos: una idea por frase y la cifra en pantalla.
- Si sobra tiempo, se corta; nadie pasa de su tramo.
- Entregar el clip sin editar a Benjamín.

---

## Correspondencia con la plantilla del informe

| Sección | Redacta | Revisa |
|---|---|---|
| Encabezado, 1 y 2 | Adrián | Jharo |
| 3. Ficha Comercial | Gabriel | Adrián |
| 3. Ficha de Logística | Benjamín | Shirley |
| 3. Fichas de Abastecimiento y Mantenimiento | Shirley | Benjamín |
| 3. Ficha de Finanzas | Ballack | Adrián |
| 4. Agentes | Cada uno su fila | Jharo |
| 4. Orquestador | Jharo | Adrián |
| 5. Recorrido integrado | Jharo | Todos |
| 6. Resultados y decisión humana | Adrián y Ballack | Jharo |
| 7. Fuentes, datos y límites | Adrián | Jharo |
| 8. Contribuciones y conclusiones | Cada uno su fila; Adrián redacta las conclusiones | Adrián |
| 9. Guía de la carpeta | Jharo | Adrián |

---

## Cronograma

| Momento | Hito | Responsable |
|---|---|---|
| Jue 17/12, 22:00 | Secciones y clips de Gabriel, Benjamín, Shirley y Ballack; secciones de Adrián | Cada uno |
| Jue 17/12, 23:59 | Datos cargados y caso recorrido completo en el sistema | Jharo |
| Vie 18/12, 09:00–11:00 | Grabación de los tramos con el caso ya cargado | Todos |
| Vie 18/12, 11:00 | Secciones de Adrián | Adrián |
| Vie 18/12, 12:00 | Secciones 4, 5, 9 y ZIP | Jharo |
| Vie 18/12, 14:00 | Word integrado y PDF | Adrián |
| Vie 18/12, 14:30 | Video final de 5:00 o menos | Benjamín |
| Vie 18/12, 15:00 | **Subir los tres archivos** y comprobar que se descargan | Adrián |
| Sáb 19/12 | Examen: video y 2 minutos de preguntas por integrante | Todos |

Si los datos no están en el sistema a las 09:00 del viernes, se graba con el caso disponible y se declara en el informe qué parte es resultado esperado y cuál es ejecución real. **Nunca se presenta una simulación como si fuera ejecución real.**

---

## Verificación antes de entregar

| ✓ | Punto | Corrige |
|---|---|---|
| ☐ | Informe, video y agentes muestran **las mismas cifras** (tabla de la página 1) | Jharo |
| ☐ | El video dura **5:00 o menos**: 1 minuto de contexto, 3 de recorrido y 1 de resultado | Benjamín |
| ☐ | Aparecen W4, W8, W6, W9, W7 y **el orquestador** | Jharo |
| ☐ | Cada ficha indica regla, agente, persona responsable y evidencia | Gabriel, Benjamín, Shirley y Ballack |
| ☐ | Datos reales, sintéticos y simulados identificados; uso de IA declarado | Adrián |
| ☐ | El ZIP trae W1–W9, prompts, datos, evidencias y guía, **sin contraseñas** | Jharo |
| ☐ | Nombres de archivo `GE703_EF_…_G7_MYS` | Adrián |
| ☐ | Cada integrante puede explicar el caso completo y la decisión humana | Todos |

> **Turno individual de 2 minutos.** Se evalúa el proceso y el caso (8 puntos), cómo actúan y se coordinan los agentes (5) y el resultado con la decisión humana (3). Cada uno debe poder contar **todo el recorrido** en 75 segundos: evento → regla de cada agente → qué decide una persona → qué datos son simulados.
