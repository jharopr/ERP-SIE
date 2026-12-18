# Examen final · Aporte de Gabriel Chavez · Comercial (W4)

Caso: **«La consola que bloquea la venta»**, evento del 16/12/2026. Las cifras son las de la tabla «Cifras que nadie cambia» del `RESPONSABILIDADES_EF.pdf` y no se modifican.

Contenido para el Word (sección 3: ficha Comercial; sección 4: fila de W4; sección 8: fila de contribución). Revisa: Adrián.

> **Cifra corregida.** Los datos cargados dan **120 modelos sin ventas entre junio y noviembre** (y 54 modelos más con ventas ocasionales). Algunos `.md` de la carpeta todavía dicen 113 y 61: son de una versión anterior de los datos. El PDF vigente y el sistema dicen 120. Comprobado con `python documentos/ef/gabriel/verificar_w4.py`.

---

## 3. Ficha del proceso Comercial

| Campo de la ficha de proceso | Desarrollo del grupo |
|---|---|
| **Proceso y propósito** | Venta en tienda de pantallas con su consola e instalación (pedido a cobro). Para el caso, el resultado de negocio que debe producir es **una demanda por modelo de consola confiable**, que es la base de toda la compra |
| **Evento e información de entrada** | Cada venta registrada en el ERP: fecha, vendedor, productos (pantalla, consola, instalación), cantidad, precio y medio de pago. Para el caso, W4 lee **12 meses de ventas por modelo** (01/12/2025 al corte del 15/12/2026) de los **179 modelos de consola** del catálogo |
| **Secuencia y responsables** | 1) El **vendedor** atiende al cliente, identifica el vehículo y cotiza pantalla + consola del modelo exacto + instalación. 2) El vendedor registra la venta en el ERP **con la consola como producto** (no en un comentario). 3) Se cobra (60 % por Yape). 4) El 16/12 el gerente solicita el abastecimiento y el orquestador llama a **W4**, que calcula la demanda y la pasa a Logística |
| **Reglas y criterios de decisión** | **Demanda mensual = promedio de 6 meses (jun–nov)**, comparado con el de 3 meses y el de 12 meses para detectar tendencia («en subida» si el de 3 meses supera al de 6 en 0,5 o más; «en bajada» si queda 0,5 o más por debajo; si no, «estable»). **Demanda de 90 días = demanda mensual × 3** (plazo de la importación). **Clase por volumen:** A desde 2 consolas al mes, B desde 1, C menos de 1. Solo se usan ventas registradas hasta el corte del 15/12 |
| **Agente que interviene** | **W4 · Agente Comercial.** Calcula y explica la demanda, la tendencia y la clase de cada modelo. **No** confirma ventas, no cambia precios ni ajusta el pronóstico. **Persona:** el vendedor registra la venta y el modelo de consola; el gerente puede corregir el pronóstico si conoce un hecho que los datos no muestran (campaña, cliente mayorista) |
| **Resultado y continuidad** | Demanda de 90 días: **Kia Rio 18 · Changan Star 12 · Toyota Yaris 9 · Hyundai Accent 6 · Changan CS35 3**. Total de consolas: **30 al mes**; los 5 modelos suman 16 (**53 %**); **120 de 179 modelos no vendieron nada** entre junio y noviembre. El **77 %** de las consolas se vende con una pantalla. Pasa a **Logística (W8)**, que con esta demanda calcula la cobertura y la fecha de agotamiento |
| **Comprobación del resultado** | Paso 2 de la bitácora del caso (evidencia `SIM-ABAST-0001…`), respuesta del chat W4 (prompt p-1.17, probada el 17/12/2026: mismas cifras y la fila «Total 5 modelos» = 16 al mes y 48 en 90 días) y `documentos/ef/gabriel/verificar_w4.py`, que recalcula las cifras desde los CSV y da «OK». Suma de control: 6 + 4 + 3 + 2 + 1 = 16 de 30 consolas al mes |

**Detalle por modelo (salida de W4)**

| Modelo | Código | Prom. 12 m | Prom. 6 m | Prom. 3 m | Tendencia | Clase | Demanda 90 días |
|---|---|---:|---:|---:|---|---|---:|
| Kia Rio 2017 | MSK0545 | 4,4 | **6** | 7,3 | en subida | A | **18** |
| Changan Star | MSCA1219 | 2,8 | **4** | 5,3 | en subida | A | **12** |
| Toyota Yaris 2018+ | MST181 | 2,3 | **3** | 3,7 | en subida | A | **9** |
| Hyundai Accent | MSHY099 | 1,5 | **2** | 2,3 | estable | A | **6** |
| Changan CS35 | MS-CA-26 | 0,7 | **1** | 1,3 | estable | B | **3** |
| **5 modelos** | | | **16** | | | | **48** |

**Por qué el promedio de 6 meses y no el de 12 ni el de 3.**
- El de **12 meses subestima** un producto que crece: Kia Rio daría 4,4 al mes (13 en 90 días) cuando hoy vende 8 al mes.
- El de **3 meses** sigue la tendencia, pero con pocos datos un mes atípico lo mueve mucho.
- El de **6 meses** es el punto medio. La comparación con el de 3 meses marca «en subida» los modelos que crecen, para que Operaciones y el gerente sepan que la cifra puede quedarse corta. Esa diferencia la cubre en parte la reserva de 15 días que aplica W6.

**Problema del proceso comercial que el caso deja expuesto.** Hoy el vendedor anota el modelo de consola en un **comentario libre**: en el reporte real, el 45 % de las notas no tiene comentario. Por eso las ventas por modelo del caso son **sintéticas**, calibradas con los totales reales. La mejora que se propone es que la consola se registre **como producto, con su código**, en cada venta. Así W4 podría trabajar con datos reales.

---

## 4. Fila del agente W4

| Agente | Proceso y función | Entrada y salida | Archivo o evidencia |
|---|---|---|---|
| **W4 · Comercial** | Proceso comercial. Convierte el historial de ventas en la **demanda de 90 días por modelo de consola**, con su tendencia y su clase. Es el primer agente del recorrido: todo lo que sigue depende de esta cifra | **Recibe:** ventas de 12 meses por modelo (179 modelos) hasta el corte del 15/12/2026. **Entrega a W8 (Logística):** demanda de 90 días (Rio 18, Star 12, Yaris 9, Accent 6, CS35 3), 30 consolas al mes, 53 % en 5 modelos, 120 modelos sin ventas y el 77 % consola + pantalla | `app/agente-sie/n8n/workflows/W4_odoo_integrado.json` (herramienta `caso_abastecimiento`) · `app/agente-sie/n8n/prompts/system_prompt_agente.md` · `orquestador.py` (`_agente_a_comercial`) · paso 2 de la bitácora · `documentos/ef/gabriel/verificar_w4.py` |

**Límites del agente W4.** Solo usa cifras que entrega la herramienta `caso_abastecimiento`. No registra ni confirma ventas, no fija precios y no cambia el pronóstico: eso lo hacen el vendedor y el gerente. Las ventas por modelo son **sintéticas** (calibradas con el reporte real de ventas). El precio de venta y la relación 77 % consola + pantalla son **reales**.

---

## 8. Fila de contribución

| Integrante | Contribución concreta | Evidencia o ubicación |
|---|---|---|
| Gabriel Omar Chavez Mendoza | Proceso comercial y regla de demanda (promedio de 6 meses frente a 3 y 12, clase por volumen); fila del agente W4; verificación de las cifras de demanda; tramo 1:20–1:50 del video | Sección 3 (ficha Comercial), sección 4 (W4), `documentos/ef/gabriel/` |
