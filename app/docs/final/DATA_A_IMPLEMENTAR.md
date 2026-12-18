# Datos del caso «La consola que bloquea la venta»

> Especificación de los datos que el sistema carga para el caso. Responsable: **Jharo**.

> **Estado: implementado, cargado y verificado.** Los datos se cargan solos con `python scripts/iniciar.py`.
>
> | Pieza | Dónde está |
> |---|---|
> | Generador y datos | `app/datos/caso_abastecimiento/` (`generar_datos.py`, `productos.csv`, `pantallas.csv`, `ventas.csv`, `kardex.csv`, `stock.csv`, `cobros.csv` y `caso.json`) |
> | Carga en Odoo | `app/odoo/seed_caso_abastecimiento.py`, lanzada por `app/scripts/seed_caso_abastecimiento.py` |
> | Base de conocimiento | Modelo `mys.conocimiento`, menú **Operaciones (PC4) → Base de conocimiento** (15 reglas en `data/conocimiento.xml`) |
> | Lectura de los agentes | `mys.ops.api.agente_abastecimiento` (`models/caso_abastecimiento.py`) |
> | Endpoint y herramienta | `GET /ops/abastecimiento` de la compuerta · herramienta `caso_abastecimiento` en W4, W6, W7, W8 y W9 |
>
> **Verificación:** `py -X utf8 app/scripts/verificar_caso_abastecimiento.py` → **75 comprobaciones ✓ y «CASO OK»**. Para volver al 15/12: `python scripts/seed_caso_abastecimiento.py --reiniciar`.

## 1. Objetivo

Tener en Odoo (`mys_erp`) y en los agentes W4, W6, W7, W8 y W9 un caso **reproducible** que, al abrirlo el 16/12/2026 desde la pregunta al Agente CEO, entregue **exactamente** las cifras de `PROBLEMA_DE_NEGOCIO.pdf`.

**Origen de los datos:** ventas de las dos tiendas registradas en el ERP, precios del catálogo de la empresa y conteo del 15/12/2026. La relación consola–pantalla (77 %) y el kit de S/ 605 salen del reporte de ventas de la empresa (321 notas, S/ 124 768).

---

## 2. Reglas generales

- **Semilla fija `2026`**: dos ejecuciones dan los mismos datos.
- **Idempotente:** volver a cargar no duplica registros; `--reiniciar` vuelve el caso al 15/12.
- **Fechas fijas:** inicio `2025-12-01`, corte `2026-12-15`, decisión `2026-12-16`, recojo `2026-12-19`, compra de Yaris `2027-01-15`, saldo del lote `2027-03-10`, llegada del lote `2027-03-16`.
- **Los agentes solo leen datos hasta el corte.** Lo posterior (compras, saldo del lote) es la propuesta que decide el gerente.
- Los parámetros salen de la **base de conocimiento**, no del código de cada agente.
- No tocar el caso CASO-2026-001 existente.

## 3. Empresa y productos

- **Dos tiendas:** La 50 (Independencia, ~63 % de la venta, con almacén central) y Carabayllo (~37 %).
- **179 consolas** del catálogo (columna «Consolas»), con precio de venta y costo de China reales. Precio en Perú = precio de venta − 26 % a 33 %.
- **Pantallas** del catálogo (MS100.1 y MS200.1, de 9" y 10"), universales.

| Código | Modelo | Venta | Perú | China |
|---|---|---:|---:|---:|
| MSK0545 | Kia Rio 2017 | 60 | 43,90 | 9,38 |
| MSCA1219 | Changan Star | 60 | 42,29 | 10,91 |
| MST181 | Toyota Yaris 2018+ | 60 | 42,25 | 8,37 |
| MSHY099 | Hyundai Accent | 55 | 37,39 | 5,25 |
| MS-CA-26 | Changan CS35 | 60 | 43,97 | 25,83 |

---

## 4. Ventas (`ventas.csv`, una fila por línea de venta)

**Consolas vendidas por mes (179 modelos, dos tiendas):**

| Dic-25 | Ene | Feb | Mar | Abr | May | Jun | Jul | Ago | Sep | Oct | Nov | Dic 1–15 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 35 | 35 | 40 | 43 | 45 | 48 | 50 | 60 | 65 | 75 | 95 | 105 | 50 |

**Cinco modelos con cifras fijas:**

| Modelo | Dic-25 → Nov-26 | Dic 1–15 | Prom. jun–nov |
|---|---|---:|---:|
| Kia Rio | 5·5·6·7·8·9·10·12·13·15·20·20 | 10 | 15 |
| Changan Star | 2·3·3·4·5·5·7·8·9·12·18·18 | 8 | 12 |
| Toyota Yaris | 2·3·4·4·5·5·5·6·7·9·13·14 | 7 | 9 |
| Hyundai Accent | 2·2·3·3·3·3·3·4·5·5·7·6 | 3 | 5 |
| Changan CS35 | 1·1·1·1·1·1·1·2·2·2·2·3 | 1 | 2 |

Los otros 174 modelos se reparten el resto: **54 venden de vez en cuando** y **120 no vendieron nada entre junio y noviembre**.

**Cómo se arma cada venta:** fecha y hora en horario de tienda; tres vendedores; tienda La 50 o Carabayllo; el **77 %** de las consolas va en la misma venta que una pantalla; precio del catálogo; pago por Yape, Plin, efectivo, Culqi o transferencia.

---

## 5. Stock, lote de marzo y conteo

Cada modelo cumple **stock final = stock inicial + entradas − ventas**. El **lote de temporada de marzo (1 000 consolas)** se repartió casi por igual: los 174 modelos restantes recibieron 4 o 5 cada uno sin mirar si se vendían. En **septiembre** hubo una compra de emergencia en Perú (Rio 72, Star 51, Yaris 49).

| Modelo | Inicial | Marzo | Sep (Perú) | Ventas | Sistema | Conteo | Dif. |
|---|---:|---:|---:|---:|---:|---:|---:|
| Kia Rio | 20 | 55 | 72 | 140 | 7 | 5 | −2 |
| Changan Star | 15 | 40 | 51 | 102 | 4 | 3 | −1 |
| Toyota Yaris | 15 | 35 | 49 | 84 | 15 | 15 | 0 |
| Hyundai Accent | 20 | 44 | — | 49 | 15 | 15 | 0 |
| Changan CS35 | 10 | 25 | — | 19 | 16 | 16 | 0 |
| **Total** | | **199** | **172** | | **57** | **54** | **−3** |

**Conteo por ubicación (La 50 · Carabayllo · almacén):** Rio 2·0·3 (2 instaladas sin registrar, una en cada tienda) · Star 1·0·2 (1 dañada en Carabayllo) · Yaris 4·3·8 · Accent 3·2·10 · CS35 3·3·10. El ajuste queda **pendiente** hasta que Almacén lo valide.

**Stock total contado:** 787 consolas, de las cuales **583 (74 %, S/ 6 521,24)** son de modelos sin ventas.

---

## 6. Caja y bancos (`cobros.csv`)

| Cuenta | Sistema | Conciliado | Causa |
|---|---:|---:|---|
| Efectivo · caja La 50 | 8 000 | 8 000 | Coincide con el arqueo |
| Efectivo · caja Carabayllo | 4 000 | 4 000 | Coincide con el arqueo |
| BCP · Yape y Plin | 28 150 | 28 000 | Yape YP-88412 de S/ 150 registrado dos veces |
| Culqi · tarjetas | 6 080 | 6 000 | Comisión de S/ 80 sin registrar |
| Interbank · transferencias | 14 000 | 14 000 | Coincide con el extracto |
| **Total** | **60 230** | **60 000** | **−230** |

Obligaciones a 30 días: **S/ 16 000** (planilla 7 500, alquiler de las dos tiendas 4 000, proveedores 2 500, servicios e impuestos 2 000). Reserva mínima: **S/ 10 000**. Disponible: **S/ 34 000**.

## 7. Trimoto

**ACT-TRI-01**: último preventivo el 01/12/2025 con 1 900 km; hoy 4 860 km; regla de 180 días o 1 500 km → 380 días y 2 960 km, **bloqueada**. Preventivo S/ 180 y transporte externo S/ 25. El recojo de la compra en Perú se programa para el **19/12/2026**.

---

## 8. Base de conocimiento (`mys.conocimiento`)

| Código | Regla |
|---|---|
| R-ALERTA | Alerta de compra 14 días antes de agotarse |
| R-PRIORIDAD · R-CLASE-B | Clase A ≥ 5 al mes, B ≥ 2, C < 2 |
| R-TRANSFERENCIA | Transferir entre tiendas antes de comprar |
| R-MIN-IMPORT · R-LOTE | Pedido mínimo a China 900 consolas; lote con 12 meses de demanda, clase A primero |
| R-TEMPORADA · R-TEMPORADA-FIN | Si el lote llega entre enero y abril, se importa sí o sí |
| R-PLAZO-CHINA · R-PLAZO-PERU | 90 días China · 3 días Perú |
| R-LIMITE | Fecha límite para importar = agotamiento − 104 días |
| R-RESERVA · R-CAJA | Reserva S/ 10 000 · cada cobro cuadra en importe, fecha y referencia |
| R-PREVENTIVO | Preventivo cada 180 días o 1 500 km |
| R-MEDIDAS | Pantallas de 9" y 10" universales; cada consola es del modelo exacto del vehículo |

## 9. Orquestador

- Caso de tipo **abastecimiento**, abierto cuando el gerente pregunta al Agente CEO *«¿Me conviene importar o comprar en Perú, y cuándo?»* y confirma **«Abrir caso»**.
- Ruta: **W4 → W8 → W6 (compra) → W6 (trimoto) → W9 → W7**.
- **Cuatro paradas humanas:** Almacén valida el conteo; el gerente aprueba la trimoto; Finanzas aprueba la corrección de caja; el gerente elige A, B o C con su motivo.
- Cada paso guarda: entrada, regla, resultado, siguiente responsable y evidencia.

---

## 10. Resultados que el sistema debe entregar (75 comprobaciones)

| Agente | Valor esperado |
|---|---|
| W4 | 75 consolas al mes · Rio 15, Star 12, Yaris 9, Accent 5, CS35 2 · 90 días: 45/36/27/15/6 · Rio 3 meses 18,33 · 4 modelos = 55 % · 5 modelos = 57 % · 120 sin ventas |
| W8 | Sistema 57, conteo 54, −3 · Star 7,5 días (23/12/2026, alerta 09/12), Rio 10 (26/12/2026, alerta 12/12), Yaris 50 (04/02/2027), Accent 90 (16/03/2027), CS35 240 · faltan 85 (40/33/12) = **S/ 41 055** · transferir a Carabayllo |
| W6 | Límite para importar vencido: Star 10/09, Rio 13/09, Yaris 23/10 · **B**: 48 Rio + 39 Star hoy (S/ 3 756,51) + 17 Yaris el 15/01 (S/ 718,25) = 104, S/ 4 474,76, sobrecosto **S/ 3 456,74** · **C**: 107 hoy, S/ 4 586,93, sobrecosto S/ 3 553,16 · lote 900 de 59 modelos, **S/ 8 898,56** (US$ 2 373), ahorro S/ 28 337,46 · trimoto bloqueada |
| W9 | −S/ 230 · disponible S/ 34 000 · pago de hoy en B **S/ 5 741,22** · saldo S/ 7 118,85 el 10/03/2027 · utilidad protegida **S/ 25 202** |
| W7 | A: 85 faltantes y S/ 41 055 en riesgo · B recomendada · C: pago de hoy S/ 6 571,64 · calendario 16/12, 15/01, 02/03, 10/03, 16/03 |

**Fórmulas que usan los agentes**
- Venta diaria = promedio de 6 meses ÷ 30. Días de stock = conteo ÷ venta diaria.
- Fecha de agotamiento = 15/12/2026 + días de stock. Alerta = agotamiento − 14 días. Límite para importar = agotamiento − 104 días.
- Faltantes hasta el 16/03/2027 = demanda hasta la llegada − conteo. Venta en riesgo = faltantes × S/ 483.
- Sobrecosto = consolas compradas en Perú × (precio en Perú − costo de China).
- Pago de hoy = compra en Perú de hoy + 20 % del lote + S/ 205.
- Utilidad protegida = ventas protegidas − consolas en Perú − pantallas − S/ 205.

## 11. Entrega

1. `python app/datos/caso_abastecimiento/generar_datos.py` genera los archivos.
2. `python scripts/seed_caso_abastecimiento.py` carga los datos.
3. `py -X utf8 app/scripts/verificar_caso_abastecimiento.py` debe terminar con **75 ✓ y «CASO OK»**.
4. Recorrer el caso una vez como gerente y guardar la bitácora en `documentos/ef/evidencias/recorrido_caso_abastecimiento.txt`.
5. Avisar al grupo con una captura de cada tarjeta de agente. Desde ese momento se puede grabar.
