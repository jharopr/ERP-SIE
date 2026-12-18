# Benjamín · Logística (W8) y edición del video

Material listo para pegar en el informe (secciones 3 y 4) y guía del clip y de la edición.
Las cifras salen de `PROBLEMA_DE_NEGOCIO.pdf` y se comprueban contra el sistema con
`py -X utf8 scripts/verificar_logistica_w8.py` (desde `app/`, en la rama `pc4`). Formato de cifras del
sistema: punto decimal y coma de millar (S/ 41,055 · 7.5 días).

| Entrega | Archivo / dónde | Fecha límite |
|---|---|---|
| Ficha de Logística + fila W8 | secciones 3 y 4 del informe (texto de abajo) | jue 17/12, 22:00 |
| Clip de W8, 0:30 | tramo 1:50–2:20 del video | jue 17/12, 22:00 |
| Video final ≤ 5:00 | `GE703_EF_Video_G7_MYS.mp4` | vie 18/12, 14:30 |

---

## 1. Sección 3 · Ficha de Logística

| Campo | Contenido |
|---|---|
| **Agente** | Logística · W8 (`W8_agente_logistica.json`, prompt `system_prompt_logistica.md`) |
| **Pregunta que responde** | ¿Cuántas consolas hay de verdad, dónde están, cuándo se agota cada modelo y cuánta venta se arriesga? |
| **Recibe** | Stock del ERP al 15/12/2026, conteo físico del 15/12 (La 50, Carabayllo y almacén central) y la demanda que entrega Comercial (W4) |
| **Regla (base de conocimiento)** | Días de stock = conteo ÷ venta diaria (venta diaria = promedio de 6 meses ÷ 30). Menos de 15 días: **crítico**. Menos de 90: **en riesgo**. Más de 180: **sobrestock**. **Alerta de compra 14 días antes** de agotarse. **Transferir entre tiendas antes de comprar.** Venta en riesgo = consolas que faltarían hasta que llegue un lote de China (16/03/2027) × S/ 483 |
| **Entrega** | Diferencia conteo − ERP, días de stock, fecha de agotamiento, alerta, estado, transferencias y venta en riesgo por modelo |
| **Pasa a** | Operaciones (W6), que decide qué comprar en Perú y qué pedir a China |
| **Persona responsable** | **Almacén** (`almacen01`) pulsa **Validar conteo** en el caso y aplica el ajuste de −3 unidades en Inventario. El agente no lo aplica: queda como ajuste pendiente |
| **Evidencia** | Tarjeta de W8 en el Centro de Agentes IA (barras de días de stock), respuesta del chat W8, ajuste pendiente en Inventario, pasos 4 y 5 de la bitácora, y `verificar_logistica_w8.py` en verde |

**Resultado**

| Modelo | ERP | Conteo | Dif. | Días | Se agota | Alerta (14 días antes) | Estado | Venta en riesgo |
|---|---:|---:|---:|---:|---|---|---|---:|
| Changan Star | 4 | 3 | −1 | 7.5 | 23/12/2026 | 09/12 · vencida 7 días | 🔴 Crítico | S/ 15,939 |
| Kia Rio | 7 | 5 | −2 | 10 | 26/12/2026 | 12/12 · vencida 4 días | 🔴 Crítico | S/ 19,320 |
| Toyota Yaris | 15 | 15 | 0 | 50 | 04/02/2027 | 21/01/2027 | 🟠 Riesgo | S/ 5,796 |
| Hyundai Accent | 15 | 15 | 0 | 90 | 16/03/2027 | 02/03/2027 | 🟠 Al límite | S/ 0 |
| Changan CS35 | 16 | 16 | 0 | 240 | — | — | 🔵 Sobrestock | — |
| **Total** | **57** | **54** | **−3** | | | | | **S/ 41,055** |

Faltan **85 consolas** hasta el 16/03/2027: Rio 40, Star 33, Yaris 12.

**Lectura.** El sistema cree que hay 57 consolas de estos cinco modelos y se contaron 54. Las 3 que faltan son
de los dos modelos que más urgen: dos Kia Rio se instalaron sin registrar la salida (una en cada tienda) y una
Changan Star se dañó en Carabayllo. Con el conteo real, Star se agota el 23/12 y Rio el 26/12; sus alertas
debieron saltar el 09/12 y el 12/12, y nadie avisó porque no existía la alerta. Además, **Carabayllo no tiene
ni una Rio ni una Star**: primero se transfiere desde el almacén central. Hasta que llegue un lote de China
faltan 85 consolas, S/ 41,055 de venta en riesgo.

**Stock que no rota.** De las 787 consolas contadas, **583 (74 %, S/ 6,521)** son de los 120 modelos sin
ventas en 6 meses: el lote de marzo se repartió casi por igual entre modelos.

**Dónde interviene una persona.** El conteo no corrige el stock solo: Almacén revisa las diferencias y valida
el ajuste. Hasta entonces el ERP sigue mostrando 57 y el agente trabaja con las 54 contadas.

### Producción no aplica (un párrafo para la ficha)

MYS importa y vende; no fabrica. Por eso no hay órdenes de producción, listas de materiales ni planificación
de capacidad: el riesgo es de **abastecimiento**, no de producción. La consola es una pieza específica de cada
vehículo que llega de China en unos 90 días, y el trabajo de Logística es saber cuánto hay físicamente, dónde
está y cuándo se acaba, no fabricar más.

---

## 2. Sección 4 · Fila del agente W8

| Agente | Archivos | Qué recibe | Regla | Qué entrega | A quién pasa | Persona |
|---|---|---|---|---|---|---|
| **W8 · Logística** | `W8_agente_logistica.json` · `system_prompt_logistica.md` | Stock ERP, conteo del 15/12 por ubicación y demanda de W4 | Días de stock = conteo ÷ venta diaria; crítico < 15 días, en riesgo < 90, sobrestock > 180; alerta 14 días antes; transferir antes de comprar | 57 frente a 54 (−3); Star se agota el 23/12 y Rio el 26/12 con alertas vencidas; transferir a Carabayllo; 85 faltantes, S/ 41,055 | Operaciones (W6) | Almacén valida el ajuste |

Herramientas del chat (todas de solo lectura por la compuerta; el agente nunca escribe en Odoo):

| Herramienta | Para qué |
|---|---|
| `caso_abastecimiento` (`agente=logistica`) | Cifras oficiales del caso: ERP frente a conteo, días de stock, agotamiento, alertas, venta en riesgo |
| `base_conocimiento` | Reglas del negocio: alerta de 14 días, transferir antes de comprar, plazos |
| `movimientos_almacen` | Almacén al día: recepciones atrasadas, despachos listos o esperando stock, conteos por validar |
| `ubicacion_producto` | Dónde está un producto (ZONA-RACK-NIVEL), clase ABC y antigüedad |
| `rutas_reparto` y `mantenimiento_equipos` | Ruta de la trimoto y si puede salir (hoy no: preventivo vencido) |

**Lo innovador del agente (para mencionarlo en la defensa)**
1. **Entiende cómo se habla en el mostrador.** La búsqueda es semántica: sinónimos del rubro («bocina» → parlante,
   «ampli» → amplificador, «marco» → consola) y corrección de faltas («blak hauk» → Black Hawk, «instalacion» →
   instalación). El agente dice cómo entendió la consulta («Entendí «bocina black hawk 604» como parlante Black
   Hawk BH-604») para que el usuario lo corrija si se equivocó.
2. **Regla de oro.** Cada cifra sale de una herramienta. Si le preguntan algo de otra área (por ejemplo, costos
   de compra), no inventa: deriva a Operaciones.
3. **Proceso e incidencias visibles.** En el Centro de Agentes, el panel derecho muestra el proceso de Logística
   (recepción → ubicación → conteo → preparación → ruta → entrega) y botones de casos e incidencias.
4. **Probado contra intentos de forzarlo.** `py -X utf8 scripts/probar_agentes_ops.py` hace 19 preguntas (casos,
   incidencias, pedidos de ejecutar, de revelar el prompt y de otra área) y comprueba cifras y reglas.

---

## 3. Clip de W8 · tramo 1:50–2:20 (30 s)

**Prepárate antes de grabar**
- Rama `pc4` (`git branch --show-current`) y Docker Desktop encendido.
- Sesión `almacen01` → **Centro de Agentes IA** → Logística. Navegador a 1920 × 1080 y zoom 100 %.
- Caso cargado con `py -X utf8 scripts/seed_caso_abastecimiento.py` (o `--reiniciar` para volver al inicio).
- Para que se vea la parada humana, el gerente debe haber abierto el caso desde el Agente CEO («Abrir caso»)
  antes: el caso queda esperando a Almacén y en el clip pulsas **Validar conteo**.
- Chat con IA activo: **hace falta `GEMINI_API_KEY` (o `ANTHROPIC_API_KEY`) en `app/.env`**. Sin clave el chat no responde.
- Abre un chat nuevo para que no salgan mensajes de pruebas anteriores.

**Guion**

| Seg. | En pantalla | Qué dices |
|---|---|---|
| 0–5 | Tarjeta de W8: «Qué encontró» | «Logística recibe el stock del sistema, el conteo del 15 de diciembre y la demanda de Comercial.» |
| 5–15 | Sistema 57, conteo 54, diferencia −3 | «El sistema dice 57 y contamos 54: dos Rio se instalaron sin registrar y una Star se dañó.» |
| 15–25 | Barras de días de stock: Star 23/12, Rio 26/12, total **S/ 41,055** | «Star se agota el 23 de diciembre y Rio el 26; sus alertas debieron saltar hace 7 y 4 días. Carabayllo no tiene ninguna: primero transferimos. Faltan 85 consolas, 41,055 soles en riesgo.» |
| 25–30 | Pulsas **Validar conteo** en el caso | «El agente no corrige el stock: Almacén valida y el caso pasa a Operaciones.» |

En el clip se tienen que ver, en este orden: **qué recibe, qué regla aplica, qué entrega y a quién pasa**.
Una idea por frase y la cifra en pantalla. No pases de 2:20.

---

## 4. Edición del video final (vie 18/12, 14:30)

Orden de los clips, cada uno sin editar:

| Tramo | Quién | Pantalla |
|---|---|---|
| 0:00–1:00 | Adrián | Presentación del problema (3 láminas) |
| 1:00–1:20 | Jharo | Pregunta al Agente CEO, «Abrir caso» y orquestador en vivo |
| 1:20–1:50 | Gabriel | Tarjeta W4 |
| 1:50–2:20 | **Benjamín** | Tarjeta W8 y «Validar conteo» |
| 2:20–2:55 | Shirley | Tarjeta W6 y aprobación de la trimoto |
| 2:55–3:25 | Ballack | Tarjeta W9 y corrección de caja |
| 3:25–3:45 | Jharo | Bitácora del caso, paradas humanas |
| 3:45–4:00 | Adrián | Tarjetas A, B y C |
| 4:00–5:00 | Adrián | Tarjeta W7, decisión B con motivo y cierre |

**Checklist**
1. Importar los 9 clips y colocarlos en ese orden. Recortar silencios y tiempos de carga, sin cambiar la voz.
2. **Ocultar usuarios y URLs**: difuminar o cubrir la barra de direcciones, el nombre del usuario (arriba a la derecha) y cualquier contraseña o token. Revisar sobre todo el chat y el menú lateral.
3. Comprobar que las cifras coinciden con la tabla de la página 1 de `RESPONSABILIDADES_EF.pdf` (57 frente a 54, 85 consolas, S/ 41,055, −S/ 230, S/ 34,000, S/ 5,741.22, S/ 3,456.74, S/ 25,202). Todo el video con el mismo formato: punto decimal y coma de millar.
4. Duración **5:00 o menos**: 1 minuto de contexto, 3 de recorrido y 1 de resultado. Si sobra, se corta del final de cada tramo, nunca del tramo de otra persona.
5. Exportar en 1920 × 1080, MP4 (H.264 + AAC) como `GE703_EF_Video_G7_MYS.mp4`. Abrirlo después y comprobar que se escucha, que dura ≤ 5:00 y que pesa lo que acepta Uni Virtual.
6. Entregar a Adrián para subir el viernes a las 15:00.

**Herramienta.** En esta PC no está instalado ffmpeg. El editor de video de Windows 11 (Clipchamp) alcanza para
unir, recortar y difuminar. Con ffmpeg instalado (`winget install Gyan.FFmpeg`) los clips ya con el mismo
formato se unen así:

```powershell
# lista.txt:  file 'clip_adrian.mp4'  /  file 'clip_jharo_1.mp4'  /  ...  en el orden de la tabla
ffmpeg -f concat -safe 0 -i lista.txt -c:v libx264 -crf 20 -c:a aac -s 1920x1080 GE703_EF_Video_G7_MYS.mp4
ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 GE703_EF_Video_G7_MYS.mp4   # segundos, debe ser <= 300
```

---

## 5. Lo que debes dominar (turno individual de 2 minutos)

**¿Por qué el Star se prioriza aunque el Rio venda más?** Porque se agota primero: 7.5 días frente a 10, el
23/12 frente al 26/12, y su alerta lleva más días vencida (7 frente a 4). El Rio tiene más venta en riesgo
(S/ 19,320 frente a S/ 15,939), pero la compra en Perú llega el 19/12 y el primero que se queda sin stock es el
Star. Los dos son críticos y los dos se compran hoy en Perú.

**¿Por qué transferir antes de comprar?** Porque Carabayllo no tiene ni una Rio ni una Star, pero el almacén
central sí. Mover consolas entre tiendas no cuesta como una compra urgente; se compra solo lo que falta en todas.

**¿Por qué el sobrestock del CS35 no cubre otros modelos?** Una consola solo sirve para el modelo exacto de
vehículo: la de un Kia Rio no entra en un Yaris. El CS35 tiene 16 consolas y vende 2 al mes (240 días), así
que sobran, pero ninguna ayuda a un cliente de otro auto. Lo mismo pasa con las 583 consolas de modelos sin
ventas: por eso el CEO propone liquidarlas y no incluirlas en el lote.

**Cifras que tienes que saber de memoria:** 57 en el ERP, 54 en el conteo, −3 (Rio −2, Star −1); Star 7.5
días y 23/12 (alerta 09/12); Rio 10 días y 26/12 (alerta 12/12); Yaris 50 días y 04/02; Accent 90 días y
16/03; CS35 240 días; S/ 483 por consola que falta; 85 consolas y S/ 41,055 en total; 74 % del stock no rota.

**¿Cómo decide el sistema cuándo comprar?**
- **Alerta** = fecha de agotamiento − 14 días (base de conocimiento).
- **Fecha límite para importar** = fecha de agotamiento − 104 días (90 de China + 14 de alerta). Para el Star
  fue el 10/09/2026: ya pasó, así que hoy solo queda comprar en Perú (llega en 3 días).
- **Plazo realista:** si el proveedor tarda más de lo que promete, el sistema usa lo que tarda de verdad.

**¿En qué se diferencian Logística y Operaciones?** Operaciones (W6) planifica y compra: qué, cuánto, a quién y
cuándo llega. Logística (W8) custodia y mueve: cuánto hay de verdad, dónde está, qué entra, qué sale y cómo
llega al cliente.

**Recorrido en 75 segundos:** el gerente pregunta al CEO «¿me conviene importar o comprar en Perú, y cuándo?»
y abre el caso → Comercial calcula 75 consolas al mes y la demanda por modelo → Logística compara el conteo con
el ERP, calcula días de stock y alertas (aquí se detiene Almacén por las −3) → Operaciones propone comprar en
Perú Rio y Star hoy y Yaris el 15/01, y un lote de 900 a China; la trimoto está bloqueada y el gerente aprueba
el preventivo → Finanzas concilia −S/ 230, confirma S/ 34,000 y calcula S/ 25,202 de utilidad protegida → el
CEO recomienda B y el gerente decide con su motivo.
