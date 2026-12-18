# Examen final · Aporte de Gabriel Chavez · Comercial (W4)

Caso: **«La consola que bloquea la venta»**, evento del 16/12/2026. Las cifras son las de la tabla «Cifras que nadie cambia» del `RESPONSABILIDADES_EF.pdf` y no se modifican.

Contenido para el Word (sección 3: ficha Comercial; sección 4: fila de W4; sección 8: fila de contribución). Revisa: Adrián.

> **Comprobado** con `python documentos/ef/gabriel/verificar_w4.py`: 75 consolas al mes, 5 modelos = 43 (57 %), 120 modelos sin ventas entre junio y noviembre → «OK».

---

## 3. Ficha del proceso Comercial

| Campo de la ficha de proceso | Desarrollo del grupo |
|---|---|
| **Proceso y propósito** | Venta en las dos tiendas (La 50 ~63 % y Carabayllo ~37 %) de pantallas Android de 9" y 10" con la consola del modelo exacto, de pedido a cobro. Para el caso, el resultado que debe producir es **una demanda por modelo de consola confiable**, base de toda la compra |
| **Evento e información de entrada** | Cada venta registrada en el ERP: fecha, tienda, vendedor, productos (pantalla, consola), cantidad, precio y medio de pago. W4 lee **12 meses de ventas por modelo** (01/12/2025 al corte del 15/12/2026) de los **179 modelos de consola** del catálogo |
| **Secuencia y responsables** | 1) El **vendedor** identifica el vehículo y cotiza pantalla + consola del modelo exacto. 2) Registra la venta en el ERP **con la consola como producto**. 3) Se cobra (Yape, Plin, efectivo, Culqi o transferencia). 4) El 16/12 el gerente pregunta al Agente CEO, abre el caso y el orquestador llama a **W4**, que calcula la demanda y la pasa a Logística |
| **Reglas y criterios de decisión** | **Demanda mensual = promedio de 6 meses (jun–nov)**, comparado con el de 3 meses para ver la tendencia («en subida» si el de 3 meses supera al de 6 en 0,5 o más; «en bajada» si queda 0,5 o más por debajo; si no, «estable»). **Demanda de 90 días = mensual × 3** (plazo de China). **Clases (base de conocimiento):** A desde 5 consolas al mes, B desde 2, C menos de 2. Solo se usan ventas hasta el corte del 15/12 |
| **Agente que interviene** | **W4 · Agente Comercial.** Calcula y explica la demanda, la tendencia y la clase. **No** confirma ventas, no cambia precios ni ajusta el pronóstico. **Persona:** el vendedor registra la venta con el modelo; el gerente puede corregir el pronóstico si conoce un hecho que los datos no muestran |
| **Resultado y continuidad** | Las ventas pasaron de **35 consolas al mes** (dic-2025) a **105** (nov-2026); promedio jun–nov **75**. Demanda mensual: **Rio 15 · Star 12 · Yaris 9 · Accent 5 · CS35 2**; en 90 días: 45 · 36 · 27 · 15 · 6. Los **4 principales** (Rio 20 %, Star 16 %, Yaris 12 %, Accent 7 %) son el **55 %** de la venta; los 5, el 57 %. **120 de 179 modelos no vendieron nada** en 6 meses. Pasa a **Logística (W8)** |
| **Comprobación del resultado** | Paso 2 de la bitácora del caso, tarjeta de W4 en el Centro de Agentes IA (anillo de los 4 modelos y línea de ventas) y `documentos/ef/gabriel/verificar_w4.py`, que recalcula las cifras desde los datos y da «OK». Suma de control: 15 + 12 + 9 + 5 + 2 = 43 de 75 consolas al mes |

**Detalle por modelo (salida de W4)**

| Modelo | Código | Prom. 12 m | Prom. 6 m | Prom. 3 m | Tendencia | Clase | Demanda 90 días |
|---|---|---:|---:|---:|---|---|---:|
| Kia Rio 2017 | MSK0545 | 10,83 | **15** | 18,33 | en subida | A | **45** |
| Changan Star | MSCA1219 | 7,83 | **12** | 16 | en subida | A | **36** |
| Toyota Yaris 2018+ | MST181 | 6,42 | **9** | 12 | en subida | A | **27** |
| Hyundai Accent | MSHY099 | 3,83 | **5** | 6 | en subida | A | **15** |
| Changan CS35 | MS-CA-26 | 1,5 | **2** | 2,33 | estable | B | **6** |
| **5 modelos** | | | **43** | | | | **129** |

**Por qué el promedio de 6 meses y no el de 12 ni el de 3.**
- El de **12 meses subestima** un producto que crece: Kia Rio daría 10,83 al mes cuando en octubre y noviembre vendió 20.
- El de **3 meses** sigue la tendencia, pero con pocos datos un mes atípico lo mueve mucho.
- El de **6 meses** es el punto medio. La comparación con el de 3 meses marca «en subida» a Rio (18,33), Star, Yaris y Accent, para que Operaciones y el gerente sepan que la cifra puede quedarse corta.

**Problema del proceso comercial que el caso deja expuesto.** El lote de marzo se repartió casi por igual entre los 179 modelos porque nadie miraba la venta por modelo: hoy **583 de 787 consolas (74 %)** son de modelos sin ventas. La mejora es que la consola se registre **como producto, con su código**, en cada venta, y que W4 entregue cada mes la clase de cada modelo para armar el próximo lote.

---

## 4. Fila del agente W4

| Agente | Proceso y función | Entrada y salida | Archivo o evidencia |
|---|---|---|---|
| **W4 · Comercial** | Proceso comercial. Convierte el historial de ventas en la **demanda por modelo de consola**, con su tendencia y su clase. Es el primer agente del recorrido: todo lo que sigue depende de esta cifra | **Recibe:** ventas de 12 meses por modelo (179 modelos, dos tiendas) hasta el corte del 15/12/2026. **Entrega a W8 (Logística):** demanda mensual (15/12/9/5/2) y de 90 días (45/36/27/15/6), 75 consolas al mes, 55 % en 4 modelos, 120 modelos sin ventas y el 77 % consola + pantalla | `app/agente-sie/n8n/workflows/W4_odoo_integrado.json` (herramienta `caso_abastecimiento`) · `app/agente-sie/n8n/prompts/system_prompt_agente.md` · `orquestador.py` · paso 2 de la bitácora · `documentos/ef/gabriel/verificar_w4.py` |

**Límites del agente W4.** Solo usa cifras que entrega la herramienta `caso_abastecimiento`. No registra ni confirma ventas, no fija precios y no cambia el pronóstico: eso lo hacen el vendedor y el gerente. Origen de los datos: ventas de las dos tiendas registradas en el ERP y precios del catálogo de la empresa; la relación 77 % consola + pantalla sale del reporte de ventas de la empresa.

---

## 8. Fila de contribución

| Integrante | Contribución concreta | Evidencia o ubicación |
|---|---|---|
| Gabriel Omar Chavez Mendoza | Proceso comercial y regla de demanda (promedio de 6 meses frente a 3 y 12, clases A/B/C); fila del agente W4; verificación de las cifras de demanda; tramo 1:20–1:50 del video | Sección 3 (ficha Comercial), sección 4 (W4), `documentos/ef/gabriel/` |
