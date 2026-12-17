# Responsabilidades y acciones del examen final

**Informe en Word y video de cinco minutos · Grupo 7 · Importaciones MYS Hermanos S.A.C.**

Este documento asigna a cada integrante lo que debe redactar en el informe, lo que aporta al video y lo que debe dominar para su turno individual. Todo gira alrededor de **un solo caso**: la planificación de compras de consolas al 15/12/2026, descrita en `PROBLEMA_DE_NEGOCIO.pdf`. Informe, video y agentes deben usar **las mismas cifras**.

| Entregable | Nombre del archivo | Responsable final |
|---|---|---|
| Video, máximo 5:00 | `GE703_EF_Video_G7_MYS.mp4` | Shirley |
| Informe PDF, desde el Word | `GE703_EF_Informe_G7_MYS.pdf` | Shirley |
| Carpeta de agentes | `GE703_EF_Agentes_G7_MYS.zip` | Jharo, con revisión de Shirley |

> **Fecha límite:** viernes 18/12/2026 a las **17:00** en Uni Virtual. Meta interna: todo subido a las **15:00**, con dos horas de margen.

### Resumen por integrante

| Integrante | Proceso a cargo | Secciones del informe | Tramo del video |
|---|---|---|---|
| **Adrián** | Problema de negocio y validación del caso | 1, 2, 6 (comparación) y 7 | 0:00–1:00 (guion) y 4:00–5:00 (cifras) |
| **Benjamín** | Logística, abastecimiento y mantenimiento | 3 (fichas Logística y Operaciones) y 4 (W6, W8) | 1:55–2:35 y 3:15–3:40 |
| **Gabriel** | Comercial | 3 (ficha Comercial) y 4 (W4) | 1:20–1:55 |
| **Ballack** | Finanzas | 3 (ficha Finanzas), 4 (W9) y 6 (efecto financiero) | 2:35–3:15 |
| **Jharo** | Orquestador y agente CEO | 4 (orquestador, W7), 5, 6 (decisión) y 9 | 1:00–1:20 y 3:40–5:00 |
| **Shirley** | Integración de entregables | Encabezado, formato, 8 y verificación final | Presentación HTML, edición y tiempos |

---

## Adrián · Problema definido y validación del caso

**Responsabilidad.** Que el problema y las cifras del caso sean correctas, coherentes con los datos reales y que el sistema produzca exactamente los resultados esperados.

### Acciones para el informe

- **Sección 1.** Redactar problema, evento inicial, resultado esperado y alcance usando `PROBLEMA_DE_NEGOCIO.md`. Evento: la cobertura de Kia Rio y Changan Van cae por debajo del plazo de importación de 90 días.
- **Sección 2.** Narrar el caso de inicio a fin con su identificador y datos iniciales: cinco modelos, stock ERP de 97, conteo de 91 y fecha de corte del 15/12/2026.
- **Datos.** Reemplazar los costos inventados por los reales del catálogo. El costo local se calcula entre **26 % y 33 % por debajo del precio de venta**; el costo importado es el del catálogo. Después, recalcular las tablas de compra y las alternativas A y B.
- **Sección 6.** Llenar la columna «Resultado obtenido» con lo que entregó cada agente y marcar si coincide con el valor esperado.
- **Sección 7.** Tabla de fuentes: catálogo y reporte de ventas (reales), historial Dic-25–Ago-26, stock, cajas y kilometraje (sintéticos). Indicar cómo se validó cada uno.

### Acciones para el video

- Escribir el guion del minuto 0:00–1:00 y entregárselo a Shirley para la presentación HTML.
- Ejecutar el caso completo en el sistema **antes de grabar** y confirmar las cifras clave: −6 unidades, −S/ 230, trimoto vencida y alternativas A/B.

### Qué debe dominar en su turno

Por qué un promedio de 6 meses y no de 12. Qué datos son reales y cuáles sintéticos. Cómo se comprueba que el resultado cuadra: entradas − ventas ± ajustes = stock.

**Entrega a Shirley:** secciones 1, 2, 6 y 7 en Word y la tabla final de cifras validadas · **jueves 17/12, 22:00**.

---

## Benjamín · Agentes de Logística (W8) y Operaciones (W6)

**Responsabilidad.** El tramo físico del caso: existencias por ubicación, ajuste por conteo, decisión entre compra local e importación, y el estado de la trimoto.

### Acciones para el informe

- **Ficha de Logística.** Evento: solicitud de abastecimiento. Regla: comparar saldo ERP y conteo por tienda y almacén, y calcular la cobertura como unidades verificadas ÷ ventas diarias. Resultado: diferencia de −6 unidades (Kia Rio −3, Changan Van −3) y faltante a 90 días. **Persona:** Almacén valida el ajuste.
- **Ficha de Operaciones y Mantenimiento.** Regla de compra: demanda de 90 días + 15 días de seguridad − conteo. Regla de la trimoto ACT-TRI-01: preventivo cada 180 días o 1 500 km; hoy lleva 380 días y 2 960 km. **Persona:** gerencia decide entre preventivo con transporte externo o arriesgar el vehículo.
- **Producción.** Explicar en un párrafo que no aplica: MYS importa y comercializa, no fabrica.
- **Sección 4.** Filas de W8 y W6 con entrada, salida y archivo (`W8_agente_logistica.json`, `W6_agente_operaciones.json` y sus prompts).

### Acciones para el video

- Grabar las capturas de W8 (1:55–2:35): saldo frente a conteo, ajuste y cobertura de Changan Van (10,5 días) y Kia Rio (12 días).
- Grabar las capturas de W6 (3:15–3:40): cantidades de compra local frente a importación y alerta de la trimoto.

### Qué debe dominar en su turno

Por qué Changan Van se prioriza aunque Kia Rio venda más. Por qué las 8 unidades sobrantes de CS35 no cubren otros modelos. Qué hace el agente y qué valida Almacén.

**Entrega a Shirley:** dos fichas, filas de la sección 4 y clips de video · **jueves 17/12, 22:00**.

---

## Gabriel · Agente Comercial (W4)

**Responsabilidad.** La demanda: de dónde sale el pronóstico que alimenta todo el caso.

### Acciones para el informe

- **Ficha Comercial.** Entrada: ventas por código, modelo y año. Regla: promedio de los últimos 6 meses (Jun–Nov), con los de 3 y 12 meses como comparación. Salida: demanda mensual y a 90 días por modelo, que pasa a Logística.
- **Evidencia real.** Citar el reporte de ventas: 321 notas válidas por S/ 124 768, crecimiento de 37 a 125 notas al mes y la consola vendida casi siempre con la pantalla.
- **Sección 4.** Fila de W4 con `W4_odoo_integrado.json`. Indicar que **el vendedor confirma** la venta y la persona decide si una solicitud no atendida se registra como demanda.

### Acciones para el video

- Grabar las capturas de W4 (1:20–1:55): tabla de ventas por modelo y comparación de promedios de 3, 6 y 12 meses para Kia Rio (33,3 · 30 · 24,8).

### Qué debe dominar en su turno

Por qué el promedio anual subestima un producto en crecimiento. Qué entrega W4 y qué agente lo usa después. Límite: el reporte real no trae detalle por producto y por eso la distribución por modelo es simulada.

**Entrega a Shirley:** ficha Comercial, fila W4 y clip de video · **jueves 17/12, 22:00**.

---

## Ballack · Agente de Finanzas (W9)

**Responsabilidad.** Cuánto dinero puede comprometerse: el cierre de las dos cajas y el presupuesto de compra.

### Acciones para el informe

- **Ficha de Finanzas.** Entrada: efectivo de las dos cajas, Yape, Plin y bancos. Regla: identificar cada cobro por importe, fecha y referencia, y excluir duplicados. Resultado: S/ 30 000 conciliados − S/ 8 000 de obligaciones − S/ 5 000 de reserva = **presupuesto de S/ 17 000**.
- **Diferencia de S/ 230.** Explicar sus dos causas: un Yape de S/ 150 registrado dos veces y una comisión POS de S/ 80 sin registrar. **Persona:** Finanzas aprueba la corrección.
- **Sección 6.** Efecto financiero de A y B: pago del 16/12, pago del 15/01, saldo libre y adelanto del 20 % de la importación.
- **Evidencia real.** El 60 % de las ventas se cobra por Yape, lo que sostiene el problema de conciliación.

### Acciones para el video

- Grabar las capturas de W9 (2:35–3:15): conciliación con la diferencia de −S/ 230 y el presupuesto disponible.

### Qué debe dominar en su turno

Por qué no se suman los Yape dos veces (están dentro del banco). Qué pasa si las cotizaciones superan el presupuesto. Por qué B deja más margen en diciembre.

**Entrega a Shirley:** ficha de Finanzas, fila W9, texto de efecto financiero y clip · **jueves 17/12, 22:00**.

---

## Jharo · Orquestador y agente CEO (W7)

**Responsabilidad.** La coordinación del caso de principio a fin y la recomendación final a gerencia. También arma el ZIP.

### Acciones para el informe

- **Sección 4, orquestador.** Qué lo activa (evento «solicitud de abastecimiento» del 16/12), cómo decide a qué agente llamar, qué conserva (el identificador del caso) y **cuándo se detiene** para esperar a una persona: conteo distinto, abono sin identificar o cotización mayor que el presupuesto.
- **Sección 4, CEO.** Fila de W7 con `W7_agente_ceo.json` y `system_prompt_ceo.md`. El CEO **propone**; el gerente **decide**.
- **Sección 5.** Consolidar la tabla del recorrido con un paso por agente, a partir de las filas que envíen Gabriel, Benjamín y Ballack.
- **Sección 6.** Decisión humana: el gerente aprueba A o B y decide sobre la trimoto. Indicar la información que usa y las consecuencias para Compras, Almacén y Finanzas.
- **Sección 9.** Guía de la carpeta: índice de W1–W9, prompts, scripts de datos (`seed_caso_final.py`), evidencias y pasos para revisar el caso.
- **ZIP.** Generarlo con `scripts/empaquetar_ef.py`, sin contraseñas ni archivos `.env`.

### Acciones para el video

- Grabar la apertura del caso por el orquestador (1:00–1:20) y la recomendación del CEO con las alternativas A y B (3:40–4:00).
- Narrar el cierre (4:00–5:00): resultado, evidencia y decisión del gerente.

### Qué debe dominar en su turno

Qué decide el orquestador y qué **no** decide. Cómo pasan los datos de un agente al siguiente. Por qué se recomienda B.

**Entrega a Shirley:** secciones 4, 5, 6 (decisión) y 9, ZIP y clips · **viernes 18/12, 10:00**.

---

## Shirley · Integración, presentación y entrega

**Responsabilidad.** Que los tres entregables lleguen completos, coherentes y a tiempo.

### Acciones para el informe (Word)

- Armar el DOCX con la **plantilla oficial**, sin cambiar los títulos. Completar el encabezado: grupo, empresa, integrantes con códigos, nombre del caso, archivos y versión.
- Integrar las secciones recibidas y unificar el estilo, los términos y los nombres de los modelos.
- **Sección 2:** anotar el minuto del video en que empieza el recorrido (1:00).
- **Sección 8:** pedir a cada integrante su fila de contribución y redactar las conclusiones junto con Jharo y Adrián.
- Declarar el uso de IA y la revisión humana en la sección 7.
- Exportar a PDF con el nombre oficial.

### Acciones para el video

- Construir la **presentación HTML del problema** para el minuto 0:00–1:00: empresa, problema, evento inicial y resultado esperado, con el guion de Adrián.
- Unir los clips en el orden del guion, cortar los tiempos muertos y **ocultar usuarios, contraseñas y URLs privadas**.
- Comprobar que dura **5:00 o menos**, que se vean todos los agentes y el orquestador, y que el audio se entienda.

### Verificación final

Revisar la lista de la última página. Subir los tres archivos y confirmar que se descargan desde Uni Virtual.

---

## Guion del video

| Tiempo | Contenido | Pantalla | Responsable |
|---|---|---|---|
| 0:00–1:00 | Empresa, problema, evento inicial y resultado esperado | Presentación HTML | Shirley · guion de Adrián |
| 1:00–1:20 | El orquestador abre el caso y llama al primer agente | Centro de agentes | Jharo |
| 1:20–1:55 | **Comercial W4:** ventas por modelo y demanda a 90 días | Agente Comercial | Gabriel |
| 1:55–2:35 | **Logística W8:** saldo frente a conteo, −6 unidades y cobertura | Agente de Logística | Benjamín |
| 2:35–3:15 | **Finanzas W9:** cierre de cajas, −S/ 230 y presupuesto de S/ 17 000 | Agente de Finanzas | Ballack |
| 3:15–3:40 | **Operaciones W6:** compra local frente a importación y trimoto vencida | Agente de Operaciones | Benjamín |
| 3:40–4:00 | **CEO W7:** alternativas A y B con su costo | Agente CEO | Jharo |
| 4:00–5:00 | Resultado, evidencia y decisión del gerente | Resumen del caso | Jharo · cifras de Adrián |

**Reglas para grabar.** Cada uno graba su tramo en el sistema con **el mismo caso y los mismos datos**. En cada tramo se debe ver la información que recibe el agente, la regla que aplica, el resultado y a qué agente pasa. Graba en 1920 × 1080, con el zoom del navegador al 100 %, y entrega el clip sin editar a Shirley.

---

## Correspondencia con la plantilla del informe

| Sección de la plantilla | Redacta | Revisa |
|---|---|---|
| Encabezado | Shirley | Jharo |
| 1. Problema y resultado esperado | Adrián | Jharo |
| 2. Caso que se mostrará en el video | Adrián | Shirley |
| 3. Ficha Comercial | Gabriel | Adrián |
| 3. Fichas de Logística, Abastecimiento y Mantenimiento | Benjamín | Adrián |
| 3. Ficha de Finanzas | Ballack | Adrián |
| 4. Agentes | Cada uno su fila | Jharo |
| 4. Orquestador y CEO | Jharo | Adrián |
| 5. Recorrido integrado | Jharo | Todos |
| 6. Resultados y decisión humana | Adrián, Ballack y Jharo | Shirley |
| 7. Fuentes, datos y límites | Adrián | Ballack |
| 8. Contribuciones y conclusiones | Cada uno su fila · Shirley integra | Jharo |
| 9. Guía de la carpeta | Jharo | Shirley |

---

## Cronograma de entrega

| Momento | Hito |
|---|---|
| Jue 17/12, 18:00 | Adrián confirma las cifras finales del caso con datos reales |
| Jue 17/12, 22:00 | Secciones y clips de Adrián, Gabriel, Benjamín y Ballack enviados a Shirley |
| Vie 18/12, 10:00 | Jharo entrega orquestador, CEO, sección 9 y ZIP |
| Vie 18/12, 13:00 | Primer corte del video y del PDF; revisión de todo el grupo |
| Vie 18/12, 15:00 | Shirley sube los tres entregables |
| Vie 18/12, 17:00 | Cierre de Uni Virtual |
| Sáb 19/12 | Examen: video y dos minutos de preguntas por integrante |

---

## Verificación antes de entregar

Shirley marca cada punto; el responsable indicado corrige lo que falle.

| ✓ | Punto por verificar | Responsable de corregir |
|---|---|---|
| ☐ | Informe, video y agentes muestran **las mismas cifras**: −6 unidades, −S/ 230, S/ 17 000 y las alternativas A y B | Adrián |
| ☐ | El video dura **5:00 o menos**: 1 minuto de contexto, 3 de recorrido y 1 de resultado | Shirley |
| ☐ | En el video aparecen W4, W8, W9, W6, W7 y **el orquestador** | Jharo |
| ☐ | Cada ficha indica regla, agente, persona responsable y evidencia | Benjamín, Gabriel y Ballack |
| ☐ | Los datos reales, sintéticos y simulados están identificados, y el uso de IA está declarado | Adrián |
| ☐ | El ZIP contiene W1–W9, prompts, datos de prueba, evidencias y la guía, **sin contraseñas** | Jharo |
| ☐ | Los nombres de los archivos siguen el formato `GE703_EF_…_G7_MYS` | Shirley |
| ☐ | Los tres archivos se descargan bien desde Uni Virtual | Shirley |
| ☐ | Cada integrante puede explicar el caso completo, su proceso y la decisión humana | Todos |

> **Para el turno individual (2 minutos).** Las preguntas evalúan el proceso y el caso (8 puntos), cómo actúan y se coordinan los agentes (5) y el resultado con la decisión humana (3). Cada uno debe poder explicar **todo el recorrido**, no solo su parte: el evento, la regla de cada agente, qué decide una persona y qué datos son simulados.
