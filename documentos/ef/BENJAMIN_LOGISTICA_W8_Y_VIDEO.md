# Benjamín · Logística (W8) y edición del video

Material listo para pegar en el informe (secciones 3 y 4) y guía del clip y de la edición.
Las cifras salen de `PROBLEMA_DE_NEGOCIO.pdf` y se comprueban contra el sistema con
`py -X utf8 scripts/verificar_logistica_w8.py` (desde `app/`, en la rama `pc4`). Formato de cifras del
sistema: punto decimal y coma de millar (S/ 14,973 · 7.5 días).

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
| **Pregunta que responde** | ¿Cuántas consolas hay de verdad, cuándo se agota cada modelo y cuánta venta se arriesga? |
| **Recibe** | Stock del ERP al 15/12/2026, conteo físico del 15/12 (tienda y almacén) y la demanda de 90 días que entrega Comercial (W4) |
| **Regla** | Cobertura = conteo ÷ venta diaria (venta diaria = promedio de 6 meses ÷ 30). Menos de 15 días: **crítico**. Menos de 90: **en riesgo**. Más de 180: **sobrestock**. Venta en riesgo = consolas que faltarían hasta la llegada de la importación (16/03/2027) × S/ 483 |
| **Entrega** | Diferencia conteo − ERP, cobertura, fecha de agotamiento, estado y venta en riesgo por modelo |
| **Pasa a** | Operaciones (W6), que decide qué comprar en Perú y qué importar |
| **Persona responsable** | **Almacén** (`almacen01`) pulsa **Validar conteo** en el caso y aplica el ajuste de −3 unidades en Inventario. El agente no lo aplica: queda como ajuste pendiente |
| **Evidencia** | Respuesta del chat W8, pestaña de inventario con el ajuste pendiente, paso de Logística en la bitácora del caso, y `verificar_logistica_w8.py` en verde |

**Resultado**

| Modelo | ERP | Conteo | Diferencia | Cobertura | Se agota | Estado | Venta en riesgo |
|---|---:|---:|---:|---:|---|---|---:|
| Changan Star | 2 | 1 | −1 | 7.5 días | 23/12/2026 | 🔴 Crítico | S/ 5,313 |
| Kia Rio | 4 | 2 | −2 | 10 días | 26/12/2026 | 🔴 Crítico | S/ 7,728 |
| Toyota Yaris | 5 | 5 | 0 | 50 días | 04/02/2027 | 🟠 Riesgo | S/ 1,932 |
| Hyundai Accent | 6 | 6 | 0 | 90 días | 16/03/2027 | 🟠 Al límite | S/ 0 |
| Changan CS35 | 8 | 8 | 0 | 240 días | — | 🔵 Sobrestock | — |
| **Total** | **25** | **22** | **−3** | | | | **S/ 14,973** |

**Lectura.** El sistema cree que hay 25 consolas y en la tienda hay 22. Las 3 que faltan son de los dos
modelos que más urgen: dos consolas del Kia Rio se instalaron sin registrar la salida y una del Changan Star
se dañó al manipularla. Con el conteo real, el Star se agota el 23/12 y el Rio
el 26/12, antes de que llegue cualquier importación, y entre los tres modelos en riesgo se ponen en juego
S/ 14,973 de venta.

**Dónde interviene una persona.** El conteo no corrige el stock solo: Almacén revisa las diferencias y valida
el ajuste. Hasta entonces el ERP sigue mostrando 25 y el agente trabaja con las 22 contadas.

### Producción no aplica (un párrafo para la ficha)

MYS importa y vende; no fabrica. Por eso no hay órdenes de producción, listas de materiales ni planificación
de capacidad: el riesgo es de **abastecimiento**, no de producción. La consola es una pieza específica de cada
vehículo que llega de China en unos 90 días, y el trabajo de Logística es saber cuánto hay físicamente y
cuándo se acaba, no fabricar más.

---

## 2. Sección 4 · Fila del agente W8

| Agente | Archivos | Qué recibe | Regla | Qué entrega | A quién pasa | Persona |
|---|---|---|---|---|---|---|
| **W8 · Logística** | `W8_agente_logistica.json` · `system_prompt_logistica.md` | Stock ERP, conteo del 15/12 y demanda de 90 días de W4 | Cobertura = conteo ÷ venta diaria; crítico < 15 días, en riesgo < 90, sobrestock > 180 | Diferencia −3, Star se agota el 23/12 y Rio el 26/12, venta en riesgo S/ 14,973 | Operaciones (W6) | Almacén valida el ajuste |

Herramientas del chat (todas de solo lectura por la compuerta; el agente nunca escribe en Odoo):

| Herramienta | Para qué |
|---|---|
| `caso_abastecimiento` (`agente=logistica`) | Cifras oficiales del caso: ERP frente a conteo, cobertura, agotamiento, venta en riesgo |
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
- Para que se vea la parada humana, el gerente debe haber pulsado **Solicitar abastecimiento** antes: el caso
  queda esperando a Almacén y en el clip pulsas **Validar conteo**.
- Chat con IA activo: **hace falta `GEMINI_API_KEY` (o `ANTHROPIC_API_KEY`) en `app/.env`**. Sin clave el chat no responde.
- Abre un chat nuevo para que no salgan mensajes de pruebas anteriores.

**Guion**

| Seg. | En pantalla | Qué dices |
|---|---|---|
| 0–5 | Botón **Stock real de consolas y venta en riesgo** del panel derecho (escribe la pregunta en el chat) | «Logística recibe el stock del sistema, el conteo del 15 de diciembre y la demanda de Comercial.» |
| 5–15 | Tabla con ERP 25, conteo 22, diferencia −3 | «La regla: cobertura es el conteo dividido entre la venta diaria. El sistema dice 25, el conteo 22: faltan tres, dos del Rio y una del Star.» |
| 15–25 | La misma respuesta: Star 23/12, Rio 26/12, total **S/ 14,973** | «El Star se agota el 23 de diciembre y el Rio el 26, antes de que llegue la importación. Hay 14,973 soles de venta en riesgo.» |
| 25–30 | Pulsas **Validar conteo** en el caso | «El agente no corrige el stock: Almacén valida las tres unidades y el caso pasa a Operaciones.» |

En el clip se tienen que ver, en este orden: **qué recibe, qué regla aplica, qué entrega y a quién pasa**.
Una idea por frase y la cifra en pantalla. No pases de 2:20.

---

## 4. Edición del video final (vie 18/12, 14:30)

Orden de los clips, cada uno sin editar:

| Tramo | Quién | Pantalla |
|---|---|---|
| 0:00–1:00 | Adrián | PDF del problema, páginas 1 y 2 |
| 1:00–1:20 | Jharo | Caso integrado, el orquestador abre el caso y llama a W4 |
| 1:20–1:50 | Gabriel | Chat W4 |
| 1:50–2:20 | **Benjamín** | Chat W8 |
| 2:20–2:55 | Shirley | Chat W6 |
| 2:55–3:25 | Ballack | Chat W9 |
| 3:25–3:45 | Jharo | Bitácora del caso, paradas humanas |
| 3:45–5:00 | Darina | Chat W7, decisión B y cierre |

**Checklist**
1. Importar los 8 clips y colocarlos en ese orden. Recortar silencios y tiempos de carga, sin cambiar la voz.
2. **Ocultar usuarios y URLs**: difuminar o cubrir la barra de direcciones, el nombre del usuario (arriba a la derecha) y cualquier contraseña o token. Revisar sobre todo el chat y el menú lateral.
3. Comprobar que las cifras coinciden con la tabla de la página 1 de `RESPONSABILIDADES_EF.pdf` (25 frente a 22, −S/ 230, 39 y 45, S/ 1,267.10, S/ 14,973). Todo el video con el mismo formato: punto decimal y coma de millar.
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

**¿Por qué el Star se prioriza aunque el Rio venda más?** Porque se agota primero: 7.5 días de cobertura
frente a 10, el 23/12 frente al 26/12. El Rio tiene más venta en riesgo (S/ 7,728 frente a S/ 5,313), pero la
compra local llega el 19/12 y el primero que se queda sin stock es el Star. Los dos son críticos y los dos se
compran en Perú.

**¿Por qué el sobrestock del CS35 no cubre otros modelos?** Una consola solo sirve para el modelo exacto de
vehículo: la de un Kia Rio no entra en un Yaris. El CS35 tiene 8 consolas y vende 1 al mes (240 días de
cobertura), así que sobran, pero ninguna ayuda a un cliente de otro auto. Por eso el CEO propone no importar
más CS35.

**Cifras que tienes que saber de memoria:** 25 en el ERP, 22 en el conteo, −3 (Rio −2, Star −1); Star 7.5
días y 23/12; Rio 10 días y 26/12; Yaris 50 días y 04/02; Accent 90 días; CS35 240 días; S/ 483 de venta en
riesgo por consola que falta; S/ 14,973 en total.

**¿Cómo decide el sistema cuándo reponer? (si te preguntan por tiempos)**
- Ventas por día = unidades vendidas en 90 días ÷ 91, más las cotizaciones abiertas ponderadas por su
  probabilidad de venta.
- Stock de seguridad según la clase ABC (A 97.5 %, B 95 %, C 90 % de nivel de servicio); mínimo = demanda
  durante el plazo + seguridad; se pide cuando lo libre más lo que está en camino cae bajo el mínimo.
- **Plazo realista:** si el proveedor tarda más de lo que promete, el sistema usa lo que tarda de verdad
  (Electro Import Andina promete 15 días y tarda 17.2: se planifica con 18).
- **Pedir a más tardar** = fecha de agotamiento − plazo realista. Para el Star: comprar en Perú a más tardar el
  20/12/2026; importar ya es tarde (llegaría con 84 días sin stock). Por eso la alternativa B compra en Perú lo
  urgente e importa lo del ciclo siguiente.

**¿En qué se diferencian Logística y Operaciones?** Operaciones (W6) planifica y compra: qué, cuánto, a quién y
cuándo llega. Logística (W8) custodia y mueve: cuánto hay de verdad, dónde está, qué entra, qué sale y cómo
llega al cliente. No se dividió más para no multiplicar agentes ni consumo de tokens.

**Recorrido en 75 segundos:** el gerente pide el 16/12 qué comprar → Comercial calcula la demanda de 90 días →
Logística compara el conteo con el ERP y calcula la cobertura (aquí se detiene Almacén por las −3 unidades) →
Operaciones decide 39 locales y 45 importadas y revisa la trimoto → Finanzas concilia −S/ 230 y confirma
S/ 17,000 → el CEO recomienda B y el gerente decide. Ventas por modelo, stock y saldos son simulados; precios
y cobros son reales.
