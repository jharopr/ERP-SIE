# Gabriel · Tramo del video (1:20–1:50) y preparación del turno individual

## Antes de grabar
- Grabar en 1920 × 1080, con el zoom al 100 % y el caso ya cargado por Jharo. Probar antes con `python documentos/ef/gabriel/verificar_w4.py`: debe decir «OK».
- Entrar como **vendedor** (`vendedor01`) → **Centro de Agentes IA** → **Comercial**. También sirve el gerente, abriendo el agente Comercial.
- Hacer la pregunta **una vez antes de grabar**. Si el chat no da **30 / 53 % / 120 / Rio 18**, avisar a Jharo antes de las 09:00. No grabar cifras distintas.
- La respuesta de Gemini tarda unos segundos. Avisar a Benjamín para que corte la espera en la edición.
- Ocultar los usuarios y las URL, o avisar a Benjamín para que los recorte. Entregar el clip sin editar.

## Lo que debe responder el chat W4

Pregunta: **«¿Cuál es la demanda de consolas para los próximos 90 días?»**

El chat responde con una tabla (Modelo | Clase | Prom. 6 m | Prom. 3 m | Tendencia | 90 días) y escribe los decimales con punto (7.3). Las cifras deben ser estas (prompt p-1.16, corregido el 17/12):

| Modelo | Clase | Prom. 6 m | Prom. 3 m | Tendencia | 90 días |
|---|---|---:|---:|---|---:|
| Kia Rio | A | 6 | 7.3 | en subida | 18 |
| Changan Star | A | 4 | 5.3 | en subida | 12 |
| Toyota Yaris | A | 3 | 3.7 | en subida | 9 |
| Hyundai Accent | A | 2 | 2.3 | estable | 6 |
| Changan CS35 | B | 1 | 1.3 | estable | 3 |
| **Total 5 modelos** | | **16** | | | **48** |

Además: 30 consolas al mes en total (90 en 90 días), 5 modelos = 53 %, **120** de 179 modelos sin ventas en 6 meses y el 77 % de las consolas se vende con pantalla.

**Señales de error** (si aparecen, no grabes y avísame):
- dice 90 para los 5 modelos (son 48);
- Yaris sale «estable»;
- inventa una tendencia como «emergente»;
- dice 132 o 113 modelos sin ventas.

Si te preguntan si los datos son reales, el agente ahora responde qué es sintético y qué es real. Igual **dilo tú en voz** al final del tramo: así nadie puede decir que se presentó una simulación como real, que es lo que la rúbrica I3 castiga con 0.

## Guion de 30 segundos (qué recibe → regla → qué entrega → a quién pasa)

| Tiempo | En pantalla | Qué decir |
|---|---|---|
| 1:20–1:27 | Chat W4 con la pregunta ya escrita | «El orquestador llama primero a Comercial. W4 recibe doce meses de ventas de los 179 modelos de consola.» |
| 1:27–1:39 | Respuesta: tabla de los 5 modelos | «La regla: promedio de seis meses, comparado con el de tres para ver la tendencia. Kia Rio vende 6 al mes, pero 7,3 en los últimos tres: va en subida. En 90 días necesita 18.» |
| 1:39–1:46 | Fila Total y línea de los 120 | «Los cinco modelos suman 48 consolas en 90 días, el 53 % de la demanda. Y 120 modelos no vendieron nada en seis meses.» |
| 1:46–1:50 | Línea final en negrita | «Esa demanda pasa a Logística. Las ventas por modelo son simuladas.» |

Una idea por frase y la cifra a la vista: todo lo que dices está en la tabla. Si te pasas de 30 segundos, corta «En 90 días necesita 18». El promedio de 12 meses (4,4) no aparece en esta respuesta: guárdalo para la defensa.

---

## Tu turno individual (2 minutos: 75 segundos de respuesta + 30 de repregunta)

Te pueden preguntar por **cualquier parte del caso**, no solo por W4. El criterio I1 (8 puntos) pide **conectar las consecuencias con otros procesos sin ayuda**.

### El caso completo en 75 segundos (apréndelo así)
«MYS vende pantallas para autos, y para instalarlas necesita la consola del modelo exacto. El 77 % de las consolas se vende con una pantalla, así que cada consola que falta arriesga S/ 483. El 16/12 el gerente pide qué comprar y el orquestador abre el caso.
**W4 Comercial** calcula la demanda con el promedio de 6 meses: 30 consolas al mes, 5 modelos son el 53 %.
**W8 Logística** compara el conteo con el ERP: hay 22 y no 25. Star se agota el 23/12 y Rio el 26/12. **Almacén valida** el ajuste.
**W6 Operaciones** propone comprar 39 en Perú y 45 importadas, y bloquea la trimoto por mantenimiento vencido. **El gerente decide** el preventivo.
**W9 Finanzas** concilia la caja: −S/ 230 por un Yape duplicado y una comisión de Culqi. **Finanzas aprueba**. Hay S/ 17 000 disponibles.
**W7 CEO** recomienda la alternativa B: S/ 1 267 de sobrecosto protegen S/ 14 973 de venta. **El gerente decide.**
El orquestador no aprueba nada: sigue la ruta y se detiene en cada decisión humana. Las ventas por modelo, el stock y la caja son simulados; los precios y la relación consola–pantalla son reales.»

### Preguntas probables sobre tu parte

**¿Por qué el promedio anual subestima un producto que crece?**
Porque mezcla meses viejos de baja venta con los actuales. Kia Rio vendía 2 al mes en diciembre de 2025 y hoy vende 8. El promedio de 12 meses da 4,4 al mes, 13 en 90 días. Con eso pediríamos 5 menos y se agotaría antes. El de 6 meses da 18, y el de 3 meses (7,3) avisa que la tendencia sigue subiendo.

**Entonces, ¿por qué no usan el de 3 meses?**
Con tres datos, un mes atípico mueve mucho la cifra y se puede comprar de más. El de 6 meses es más estable. El riesgo de quedarse corto se cubre de dos formas: la tendencia ↑ queda visible para el gerente y W6 agrega 15 días de reserva. **Límite honesto:** con 7,3 al mes, Rio necesitaría unas 22 consolas en 90 días, cuatro más que las 18.

**¿Por qué 5 modelos son el 53 %?**
Porque la demanda se concentra en los autos más comunes en Lima: Kia Rio, Changan Star, Yaris y Accent. Como la consola no sirve para otro auto, cada modelo es un producto aparte (179 SKU). Concentrarse en los 5 que hacen la mitad de la venta es lo que permite decidir rápido. Los 120 que no rotan no deben importarse.

**¿De dónde sale la demanda por modelo si el vendedor anota la consola en un comentario?**
Esa es la limitación principal. Del reporte real sí sabemos el total de ventas, el 60 % de cobros por Yape y que 40 de 52 notas con consola llevaban pantalla. La venta **por modelo** es **sintética**, calibrada con esos totales. La mejora del proceso comercial es registrar la consola como producto con su código en cada venta.

**Su clasificación ABC no es la clásica de Pareto. ¿Por qué?**
Es una clasificación **por volumen**: A desde 2 consolas al mes, B desde 1, C menos de 1. Con Pareto, la clase A llegaría hasta cerca del 80 % de la venta acumulada e incluiría más modelos. Para esta decisión no cambia el resultado: la urgencia la define la **cobertura** que calcula W8, no la clase.

**¿Es un pronóstico o un pedido?** (Semana 10)
Es un **pronóstico**: una estimación revisable. No hay pedidos firmes de consolas, porque el cliente compra en el momento. Por eso no se cuenta dos veces: la demanda es solo el promedio, no se suman pedidos encima.

**¿La venta registrada es toda la demanda?** (Semana 11)
No necesariamente. Si una consola se agotó y el cliente se fue, esa venta perdida no queda registrada, y la demanda real sería mayor. Hoy MYS no registra las ventas perdidas. Proponerlo es una mejora.

**¿Qué pasa si W4 se equivoca?**
El error se arrastra por todo el caso:
- W8 calcula mal cuándo se agota el stock.
- W6 compra de más o de menos.
- W9 reserva un pago equivocado.
- W7 recomienda con cifras falsas.

Por eso W4 va primero, sus cifras se verifican con `verificar_w4.py` y la tendencia queda visible para el gerente.

**¿Qué hace el agente y qué hace una persona?**
- El agente calcula y explica la demanda.
- El vendedor registra la venta y el modelo.
- El gerente puede corregir el pronóstico si sabe algo que los datos no muestran (una campaña, un cliente grande).
- El agente no confirma ventas, no cambia precios ni compra.

**¿Qué relación tiene con lo que hiciste antes?** (continuidad)
En el parcial trabajé las decisiones comerciales: descuento, promesa de disponibilidad y condición para facturar. Este caso protege justamente la **promesa**: si falta la consola, el vendedor no puede prometer la instalación de la pantalla.

**Diciembre, ¿no cambia algo?**
Del 1 al 15 de diciembre se vendieron 20 consolas, un ritmo de 40 al mes, y Kia Rio 4, un ritmo de 8. Confirma la tendencia al alza y que el promedio de 6 meses es prudente, no exagerado.
