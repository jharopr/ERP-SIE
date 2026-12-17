# Agentes, arquitectura, rapidez y puntos débiles

Medido el 16/12/2026 en la PC de la demostración (7,7 GB de RAM, Docker con 3,5 GB). Para repetir las medidas: `python scripts/calentar.py`.

## 1. Chatbot o agente

| | Chatbot | Agente |
|---|---|---|
| Recibe | Una pregunta | Un objetivo |
| Hace | Una respuesta | Varios pasos, y cambia de plan según lo que encuentra |
| Termina con | Texto | Una conclusión, la evidencia y acciones listas para aprobar |

Nuestros tres chats ahora hacen las dos cosas. Ejemplo real: *«prepara la entrega de Ana Villanueva»*.

1. Identifica la venta por el nombre (S00344).
2. Revisa el stock: está reservado.
3. Calcula el recojo: C-10-3, segundo piso, 55,7 m de ida y vuelta.
4. Revisa el reparto: estaba en una hoja del 12/12 que nadie cerró. **Aquí cambia de plan**: ya no propone planificar, propone abrir esa hoja.

Si no hubiera hoja, seguiría con el peso, el volumen y el mantenimiento de la trimoto. Si faltara stock, buscaría compras en camino.

**¿Son independientes?** En parte. Cada agente tiene su área, sus herramientas y los permisos de la persona que lo usa. Comparten los datos de Odoo y la bitácora de encargos, así el agente CEO sabe lo que Operaciones preparó. No conversan libremente entre ellos. El **orquestador** pasa el caso de un área a otra en un orden fijo.

**Lo que no hacen:** escribir en Odoo. Proponen una acción, la persona la aprueba con un clic y Odoo la ejecuta con los permisos de esa persona. Tampoco actúan sin que alguien les hable; lo que despierta solo, con cada evento del negocio, es el orquestador.

### Encargos disponibles

| Encargo | Roles | Qué encadena |
|---|---|---|
| Preparar una entrega | Almacén, Gerencia | Venta, stock, recojo en el local, capacidad y estado de la trimoto, reparto |
| Reponer un producto | Compras, Gerencia | Demanda, stock, compras en camino, proveedor, caja |
| Cerrar una venta | Finanzas, Gerencia | Constancia de entrega, factura, cobro |
| Revisar el día | Todos menos Ventas | Excepciones, equipos, compras atrasadas, reparto, reposición |

## 2. Hablar sin códigos

La compuerta reconoce productos, clientes, ventas, equipos y compras por su nombre. Acepta errores de escritura («villanueba») y palabras de la calle («la moto», «radio»). Hay tres salidas:

- **Está claro:** sigue.
- **Hay varias posibles:** pregunta «¿cuál?» y Odoo muestra las opciones como botones.
- **No existe:** lo dice. No inventa.

Lo resuelve un cálculo de parecido de palabras, sin IA. Por eso tarda centésimas de segundo y da siempre el mismo resultado.

## 3. Arquitectura

```mermaid
flowchart LR
  U[Persona] --> O[Odoo · permisos y datos]
  O --> N[n8n · agentes]
  N --> G[Gemini]
  N --> C[Compuerta · nombres, reglas y encargos]
  C -->|solo lee| O
  O -.->|si falla la IA| C
  O --> T[Gemelo 3D]
  U -->|aprueba con un clic| O
```

Cada pieza tiene un trabajo. El modelo entiende la frase y redacta. Las reglas y los cálculos están en la compuerta y en Odoo. Por eso se puede cambiar de modelo sin tocar el negocio.

## 4. Rapidez

| Qué | Antes | Ahora | Causa y cambio |
|---|---|---|---|
| Abrir el sistema (sesión) | 5 a 7,5 s | 0,1 a 0,2 s | Odoo esperaba a Gemini para saber si la clave servía. Ahora lo verifica aparte, y una sola vez |
| «¿Qué tienen de subwoofer JBL?» | 33 s | 5 a 23 s | Cuatro vueltas al modelo. Ahora precio y stock llegan juntos |
| «¿La moto puede salir hoy?» | 19 s | 8 s | Sin cambio propio en esta consulta: la diferencia es lo que varía Gemini |
| Encargo completo, sin contar la IA | 2 a 15 s, con errores | 0,2 a 0,8 s seguidas; hasta 5 s tras un rato sin uso | Se conserva la sesión con Odoo y hay un reintento |
| Cargar la trazabilidad | 76 s | 4 s | Consultaba unas 300 cotizaciones una por una. Ahora trae el detalle de las 15 más recientes; al buscar se ve el de cualquiera |
| Abrir el gemelo 3D | — | 2 a 3,5 s | El modelo pesa 1 MB |

**Dónde está el tiempo hoy:** cada vuelta a Gemini cuesta de 1 a 9 s, y una consulta a Odoo, menos de 1 s. Son pocas mediciones por caso; sirven como orden de magnitud.

**El primer uso tras reiniciar sigue siendo lento:** de 13 a 74 s por agente, mientras Odoo y n8n cargan. Antes de exponer hay que ejecutar `python scripts/calentar.py`.

## 5. Puntos débiles

| Punto débil | Qué pasaba | Estado |
|---|---|---|
| Dependencia de Gemini | Sin cuota o sin internet, los agentes quedaban mudos | **Corregido:** responden por reglas y lo avisan |
| n8n caído o reiniciándose | El chat mostraba un error | **Corregido:** mismo respaldo. Probado deteniendo n8n |
| Sesión con Odoo | Un error de datos la cerraba y decía «Odoo no responde» | **Corregido** |
| Hojas de ruta vencidas | El agente decía «ya tiene ruta» aunque fuera de días atrás | **Corregido:** avisa y propone abrirla |
| Ubicación en el almacén | Se repartía por turnos, sin mirar si cabía | **Corregido:** respeta los m³ de cada pila |
| Pantalla Ventas | Aparecía vacía aunque había 20 ventas confirmadas | **Corregido:** el filtro dejaba fuera las que no venían del flujo comercial |
| Gerente en la página de inicio | Lo atendía el agente comercial, que no ve el resumen | **Corregido:** lo atiende el agente CEO |
| Volumen de productos | 38 productos no tienen volumen; se asume 0,002 m³ por unidad | **Pendiente:** medirlos |
| Memoria de esta PC | Quedan unos 0,5 GB libres, con otro proyecto corriendo a la vez | **Pendiente:** cerrar lo que no se use al exponer |
| Todo en una sola PC | Si se apaga, se detiene todo | **Pendiente:** servidor y respaldo diario fuera de la PC |
| Contraseñas de demostración | Son iguales al usuario | **Pendiente:** cambiarlas antes de un uso real |

## 6. Cuando la empresa crezca

| Señal | Qué cambiar | Qué no cambia |
|---|---|---|
| Más de 10 personas a la vez | Odoo con varios procesos (`workers`) y 8 GB o más para el servidor | Módulos y datos |
| Dos compuertas o muchos encargos | SQLite a PostgreSQL | Reglas y encargos |
| Chats lentos o cuota agotada | Plan de pago u otro modelo (`LLM_PROVIDER`) | Herramientas y permisos |
| Otro local | Otro plano y otro almacén en Odoo | El visor y los cálculos |
| Otra área, como postventa | Un agente nuevo con sus herramientas | Los agentes actuales |

El límite medido antes es de unas 9 consultas por segundo, y está en Odoo. Ver [ARQUITECTURA_AGENTE.md](ARQUITECTURA_AGENTE.md).

## 7. Cómo se probó

- 86 pruebas automáticas de la compuerta (6 más se omiten porque requieren otro entorno) y 7 de algoritmos.
- Conversaciones reales con Gemini desde el navegador, con vendedor, almacén, compras y gerente.
- Caída de n8n provocada a propósito.
- No se repitió la prueba de carga con muchos usuarios después de estos cambios.
