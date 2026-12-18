# Prompt · Datos simulados del caso «La consola que bloquea la venta»

> Copia este documento completo como instrucción para quien implemente los datos (persona o IA). Responsable: **Jharo**. Fecha límite: **jueves 17/12/2026, 23:59**.

> **Estado: implementado y cargado.** Los datos se cargan solos con `python scripts/iniciar.py`.
>
> | Pieza | Dónde está |
> |---|---|
> | Generador y datos | `app/datos/caso_abastecimiento/` (`generar_datos.py`, 6 CSV y `caso.json`) |
> | Carga en Odoo | `app/odoo/seed_caso_abastecimiento.py`, lanzada por `app/scripts/seed_caso_abastecimiento.py` |
> | Lectura de los agentes | `mys.ops.api.agente_abastecimiento` (`models/caso_abastecimiento.py`) |
> | Endpoint | `GET /ops/abastecimiento` de la compuerta |
> | Herramienta de chat | `caso_abastecimiento`, en W4, W6, W7, W8 y W9 |
>
> Al cargar, la app comprueba los resultados contra los esperados. Para volver al 15/12: `python scripts/seed_caso_abastecimiento.py --reiniciar`.

## 1. Objetivo

Cargar en el sistema (Odoo `mys_erp` y los agentes W4, W6, W7, W8 y W9) un escenario **reproducible** que, al ejecutar el orquestador el 16/12/2026, produzca **exactamente** los resultados esperados de `PROBLEMA_DE_NEGOCIO.pdf`. Los datos deben combinar lo **real** (catálogo y reporte de ventas) con lo **sintético** (ventas por modelo, stock, conteo, saldos), y cada registro sintético debe estar marcado.

## 2. Reglas generales

- **Semilla fija `2026`** en todo lo aleatorio: dos ejecuciones dan los mismos datos.
- **Idempotente:** volver a correr no duplica registros. Debe existir `--reiniciar` para volver el caso al inicio.
- **Fechas fijas en constantes**, nunca la fecha del sistema: inicio `2025-12-01`, corte `2026-12-15`, decisión `2026-12-16`, llegada de la importación `2027-03-16`.
- **Los agentes solo leen datos hasta el corte.** Lo posterior (compra local, saldo de la importación) se guarda como **proyección**.
- **Marcar lo sintético:** campo o etiqueta `origen = 'sintetico' | 'real'`, y una nota en cada documento.
- No incluir datos personales reales: los clientes son ficticios. El reporte real solo se usa en totales.
- No tocar el caso CASO-2026-001 existente.

## 3. Archivos que se crean

| Archivo | Qué hace |
|---|---|
| `app/datos/caso_abastecimiento/generar_datos.py` | Lee los dos Excel, aplica las reglas de abajo y escribe los CSV. Se corre en el equipo con Python 3.12 y `openpyxl`. |
| `app/datos/caso_abastecimiento/*.csv` | Productos, ventas, entradas, conteo, cobros, saldos y resultados esperados. Van en el ZIP. |
| `app/odoo/seed_caso_abastecimiento.py` | Carga los CSV en Odoo con `odoo shell`, igual que `seed_caso_final.py`. |
| `app/scripts/seed_caso_abastecimiento.py` | Lanzador: `python scripts/seed_caso_abastecimiento.py [--reiniciar]`. |
| `app/scripts/verificar_caso_abastecimiento.py` | Compara lo que entregan los agentes con `resultados_esperados.csv` y falla si algo no coincide. |

**Entradas reales:** `app/docs/final/Datos/LISTA_PRODUCTOS_EMPRESA_18717.xls` (en realidad es `.xlsx`: se abre con `openpyxl`) y `app/docs/final/Datos/REPORTE_GENERAL_DE_VENTAS_20261217_001343.xlsx`.

## 4. Productos (`productos.csv`)

- Tomar del catálogo **solo las filas con la columna «Consolas» llena**: son **179** «Marcos de plástico».
- Campos: `codigo` (columna C. INTERNO), `nombre`, `marca` (del nombre), `precio_venta` (real), `costo_importado` (columna PRECIO DE COSTO, real) y `precio_local`.
- `precio_local = round(precio_venta × (1 − U(0,26 ; 0,33)), 2)`, con `random.seed(2026)` y en el **orden del catálogo**. Comprobar que salga:

| Código | Modelo | Venta | Local | Importado |
|---|---|---:|---:|---:|
| MSK0545 | Kia Rio 2017 | 60 | 43,90 | 9,38 |
| MSCA1219 | Changan Star | 60 | 42,29 | 10,91 |
| MST181 | Toyota Yaris 2018+ | 60 | 42,25 | 8,37 |
| MSHY099 | Hyundai Accent | 55 | 37,39 | 5,25 |
| MS-CA-26 | Changan CS35 | 60 | 43,97 | 25,83 |

Si el orden aleatorio da otros precios para estos cinco, **fijarlos** con los valores de la tabla: los resultados esperados dependen de ellos.

- Cargar también las pantallas reales del catálogo (columna «Radios y Pantallas»), en especial MS100.1-9, MS100.1-10, MS200.1-9 y MS200.1-10, para armar las ventas con pantalla.

## 5. Ventas (`ventas.csv`): una fila por línea de venta

**Total mensual de consolas (179 modelos):**

| Dic-25 | Ene | Feb | Mar | Abr | May | Jun | Jul | Ago | Sep | Oct | Nov | Dic 1–15 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 14 | 14 | 16 | 17 | 18 | 19 | 20 | 24 | 26 | 30 | 38 | 42 | 20 |

**Cinco modelos con cifras fijas** (no aleatorias):

| Modelo | Dic-25 → Nov-26 | Dic 1–15 | Total |
|---|---|---:|---:|
| MSK0545 Kia Rio | 2·2·3·3·3·4·4·5·5·6·8·8 | 4 | 57 |
| MSCA1219 Changan Star | 1·1·1·2·2·2·2·3·3·4·6·6 | 3 | 36 |
| MST181 Toyota Yaris | 1·1·2·2·2·2·2·2·3·3·4·4 | 2 | 30 |
| MSHY099 Hyundai Accent | 1·1·1·1·1·1·1·2·2·2·3·2 | 1 | 19 |
| MS-CA-26 Changan CS35 | 0·0·1·0·1·0·0·1·1·1·1·2 | 1 | 9 |

**Los otros 174 modelos** se reparten el resto de cada mes con `random.choices` ponderado: peso por marca (Toyota 3; Kia y Hyundai 2,5; Universal 2; Nissan y Chevrolet 1,5; Suzuki y Changan 1,2; otras 0,8) × `lognormvariate(0, 0,8)`. Con la semilla 2026 quedan **120 modelos sin ventas entre junio y noviembre**.

**Cómo armar cada venta:**
- Fecha y hora al azar dentro del mes, en horario de tienda (10:00–19:00). Vendedores: los tres del reporte real.
- **El 77 % de las líneas de consola van en la misma venta que una pantalla** (MS100.1 o MS200.1, de 9" o 10"). Agregar también ventas de pantalla sin consola, de modo que haya unas **1,17 pantallas por consola**.
- Precio de cada línea = precio del catálogo.
- **Medios de pago por venta:** Yape 60 %, efectivo 30 %, Culqi 3 %, transferencia 3 %, Plin 2 %, otros 2 %. Es la mezcla real.
- Clientes ficticios con DNI de 8 dígitos sintético. Marcar las ventas como `origen = 'sintetico'`.

## 6. Entradas, stock y conteo

**Stock inicial al 01/12/2025 e importaciones recibidas (`entradas.csv`):**

| Modelo | Stock inicial | Importaciones (fecha de recepción) |
|---|---:|---|
| Kia Rio | 16 | 20 (15/03/2026) · 25 (15/09/2026) |
| Changan Star | 11 | 12 (15/03/2026) · 15 (15/09/2026) |
| Toyota Yaris | 11 | 12 (15/03/2026) · 12 (15/09/2026) |
| Hyundai Accent | 15 | 10 (15/03/2026) |
| Changan CS35 | 11 | 6 (15/03/2026) |
| Otros 174 | 2 a 6 al azar | Las que hagan falta para que **ninguna venta deje stock negativo** |

**Regla obligatoria:** stock final = stock inicial + entradas − ventas. Al 15/12/2026 el **ERP** debe mostrar Rio 4, Star 2, Yaris 5, Accent 6, CS35 8 (**total 25**).

**Conteo físico del 15/12/2026 (`conteo.csv`), por ubicación:**

| Modelo | ERP | Conteo tienda | Conteo almacén | Total contado | Diferencia | Causa (sintética) |
|---|---:|---:|---:|---:|---:|---|
| Kia Rio | 4 | 1 | 1 | 2 | −2 | Dos consolas instaladas sin registrar la salida |
| Changan Star | 2 | 0 | 1 | 1 | −1 | Una consola dañada al manipularla |
| Toyota Yaris | 5 | 2 | 3 | 5 | 0 | — |
| Hyundai Accent | 6 | 2 | 4 | 6 | 0 | — |
| Changan CS35 | 8 | 2 | 6 | 8 | 0 | — |

El conteo se registra como **ajuste pendiente**: no se aplica hasta que Almacén lo valide (parada humana del orquestador).

## 7. Caja y bancos (`cobros.csv`, `saldos.csv`)

- Cobros diarios del 01/12 al 15/12 con la mezcla de la sección 5 (60 % Yape).
- **Saldos al cierre del 15/12:**

| Cuenta | Sistema | Conciliado |
|---|---:|---:|
| Caja 1 + Caja 2 (efectivo) | S/ 6 000 | S/ 6 000 |
| Yape | S/ 4 150 | S/ 4 000 |
| Plin | S/ 2 000 | S/ 2 000 |
| Bancos y Culqi | S/ 18 080 | S/ 18 000 |
| **Total** | **S/ 30 230** | **S/ 30 000** |

- Sembrar **dos causas** de la diferencia: un **abono Yape de S/ 150 registrado dos veces** (misma referencia, fecha e importe) y una **comisión Culqi de S/ 80** que figura en el extracto pero no en el sistema.
- Obligaciones comprometidas: S/ 8 000. Reserva mínima: S/ 5 000. Disponible: **S/ 17 000**.

## 8. Trimoto

Usar la existente **ACT-TRI-01** (de `seed_caso_final.py`): último preventivo el 01/12/2025 con 1 900 km; hoy 4 860 km; intervalo de 180 días o 1 500 km. No crear otro vehículo. El recojo de la compra local se programa para el **19/12/2026**.

## 9. Orquestador

- `mys.caso` hoy exige `sale_id`. Agregar `tipo = 'venta' | 'abastecimiento'` y volver `sale_id` obligatorio **solo** para `tipo = 'venta'`.
- Evento **«solicitud de abastecimiento»** (16/12/2026, usuario gerente) que abre el caso con la ruta **Comercial W4 → Logística W8 → Operaciones W6 → Finanzas W9 → CEO W7**.
- **Paradas humanas:** validar el conteo (Almacén), decidir sobre la trimoto (gerente), aprobar la corrección de caja (Finanzas) y elegir A, B o C (gerente).
- Cada paso guarda: entrada, regla, resultado, siguiente responsable y evidencia (código del documento).

## 10. Resultados esperados (`resultados_esperados.csv`) · criterios de aceptación

`verificar_caso_abastecimiento.py` debe comprobar **todos** estos valores. Si uno falla, los datos no están listos para grabar.

| Agente | Valor esperado |
|---|---|
| W4 | Demanda mensual (promedio de 6 meses): Rio 6, Star 4, Yaris 3, Accent 2, CS35 1 · total de consolas 30 · 5 modelos = 53 % · 120 modelos sin ventas Jun–Nov |
| W8 | Diferencia −3 · cobertura: Star 7,5 días (23/12), Rio 10 (26/12), Yaris 50 (04/02), Accent 90 (16/03), CS35 240 · venta en riesgo: Rio S/ 7 728, Star S/ 5 313, Yaris S/ 1 932 (S/ 483 por consola) |
| W6 | Compra local con reserva (C): 19 · 13 · 6 · 1 · 0 = **39 (S/ 1 674,76)** · importación: 18 · 12 · 9 · 6 · 0 = **45 (S/ 406,59)** · trimoto bloqueada (380 días, 2 960 km) |
| W9 | Diferencia −S/ 230 · disponible S/ 17 000 · sobrecosto de B S/ 1 267,10 · pago del 16/12 S/ 1 670,19 |
| W7 | A arriesga S/ 14 973. B compra 32 hoy y 6 Yaris el 15/01. C añade un Accent local y suma S/ 1 299,24 de sobrecosto. Recomienda **B**. |

**Fórmulas que usan los agentes:**
- Demanda diaria = promedio de 6 meses ÷ 30.
- Cobertura = conteo ÷ demanda diaria.
- Compra local = `ceil(demanda de 90 días + demanda de 15 días − conteo)`.
- Importación = `ceil(demanda de 90 días + demanda de 15 días − stock al llegar)`.
- Venta en riesgo = unidades faltantes hasta el 16/03 × S/ 483.

## 11. Entrega

1. `python app/datos/caso_abastecimiento/generar_datos.py` genera los CSV.
2. `python scripts/seed_caso_abastecimiento.py` carga los datos.
3. `python scripts/verificar_caso_abastecimiento.py` debe terminar con todos los valores en verde.
4. Recorrer el caso una vez en el sistema como gerente y guardar la bitácora en `documentos/ef/evidencias/recorrido_caso_abastecimiento.txt`.
5. Avisar al grupo con una captura de cada agente. Desde ese momento se puede grabar.
