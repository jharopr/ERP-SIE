# Examen final · Aporte de Jharo Paucarcaja · Orquestador y datos simulados

Caso: **«La consola que bloquea la venta»**, evento del 16/12/2026. Las cifras son las de la tabla «Cifras que nadie cambia» del `RESPONSABILIDADES_EF.pdf` y no se modifican.

Contenido para el Word: sección 4 (orquestador), sección 5 (recorrido integrado) y sección 9 (guía de la carpeta). Revisa: Adrián.

> **Comprobado el 17/12/2026** con `python scripts/verificar_caso_abastecimiento.py`: 60 comprobaciones ✓, 0 ✗, «CASO OK». La salida completa está en `documentos/ef/evidencias/verificacion_caso_abastecimiento.txt`.

---

## 4. Agentes y orquestador

### Tabla de agentes (cada integrante completa su fila; esta es la versión unificada)

| Agente | Proceso y función | Entrada y salida | Archivo o evidencia |
|---|---|---|---|
| **W4 · Comercial** (Gabriel) | Demanda por modelo de consola | Recibe 12 meses de ventas de 179 modelos. Entrega la demanda de 90 días (Rio 18, Star 12, Yaris 9, Accent 6, CS35 3) y la clase ABC | `W4_odoo_integrado.json`, `system_prompt_agente.md`, paso 2 de la bitácora |
| **W8 · Logística** (Benjamín) | Stock real, cobertura y venta en riesgo | Recibe el stock del ERP, el conteo del 15/12 y la demanda de W4. Entrega: diferencia −3, Star se agota el 23/12, Rio el 26/12, Yaris el 04/02, venta en riesgo S/ 14 973 | `W8_agente_logistica.json`, `system_prompt_logistica.md`, pasos 4–5 |
| **W6 · Operaciones** (Shirley) | Compra local frente a importación y estado de la trimoto | Recibe la cobertura de W8, los tres precios y los plazos (3 y 90 días). Entrega 39 locales (S/ 1 674,76), 45 importadas (S/ 406,59) y la trimoto bloqueada (380 días, 2 960 km) | `W6_agente_operaciones.json`, `system_prompt_operaciones.md`, pasos 7–10 |
| **W9 · Finanzas** (Ballack) | Cierre de cajas y dinero disponible | Recibe los cobros (60 % Yape) y el pago que propone W6. Entrega la diferencia −S/ 230, S/ 17 000 disponibles, el pago del 16/12 (S/ 1 670,19) y el saldo de la importación | `W9_agente_finanzas.json`, `system_prompt_finanzas.md`, pasos 12–13 |
| **W7 · CEO** (Adrián) | Alternativas A, B y C con su recomendación | Recibe las salidas de W4, W8, W6 y W9. Entrega A (riesgo S/ 14 973), B (recomendada, sobrecosto S/ 1 267,10) y C. **Propone; decide el gerente** | `W7_agente_ceo.json`, `system_prompt_ceo.md`, pasos 15–16 |
| **Orquestador** (Jharo) | Coordina el caso de principio a fin | Recibe el evento «solicitud de abastecimiento». Entrega la bitácora del caso y las tareas a cada persona | `orquestador.py`, pasos 1, 3, 6, 8, 11, 14 y 17 |

### Orquestador

**Qué lo activa.** El gerente pulsa **Solicitar abastecimiento** en el sistema el 16/12/2026. Ese evento abre un caso nuevo (por ejemplo, CASO-2026-006) y lo envía a Comercial. Solo el gerente puede registrar el evento: si lo intenta un vendedor, el sistema lo rechaza.

**Cómo decide a qué agente llamar.** No elige libremente: sigue una **tabla de ruta fija**, W4 → W8 → W6 (compra) → W6 (trimoto) → W9 → W7. Después de cada agente revisa el resultado:
- si el agente **cumple**, pasa el caso al siguiente y lo anota en la bitácora;
- si una regla **exige a una persona**, detiene el caso, le crea una tarea a esa persona y espera.

**Qué información conserva.** Cada paso queda en la bitácora del caso con cinco datos: qué recibió el agente, qué regla aplicó, qué entregó, a quién pasa y la evidencia (venta, conteo, excepción o referencia de pago). También guarda quién validó, aprobó o decidió, y cuándo.

**Cómo enlaza los resultados.** La salida de un agente es la entrada del siguiente: la demanda de W4 sirve para que W8 calcule la cobertura; la cobertura de W8 sirve para que W6 calcule cuánto comprar; el pago de W6 sirve para que W9 revise si alcanza el dinero; y W7 junta todo en tres alternativas. Todos leen los **mismos datos**, así que las cifras coinciden en el sistema, en los chats y en el informe.

**Las cuatro paradas humanas** (lo que el orquestador **no** decide):

| Parada | Quién decide | Por qué se detiene | Qué pasa después |
|---|---|---|---|
| 1 | **Almacén** | El conteo físico difiere del ERP en −3 unidades. El agente no corrige el stock | Almacén pulsa «Validar conteo»; sigue W6 |
| 2 | **Gerente** | La trimoto superó el preventivo (180 días o 1 500 km). Se abre la excepción MANTENIMIENTO_VENCIDO | El gerente aprueba preventivo (S/ 180) + transporte externo (S/ 25), o arriesga el vehículo |
| 3 | **Finanzas** | La caja del sistema difiere en −S/ 230 del extracto | Finanzas aprueba la corrección; sigue W7 |
| 4 | **Gerente** | Comprar en Perú cuesta 4 a 5 veces más: es una decisión de negocio | Elige A, B o C **con su motivo** (sin motivo, el sistema no acepta la decisión). El caso se cierra |

**Lo que coordina el orquestador:** el orden de los agentes, el paso de datos entre ellos, las tareas a cada persona y el cierre del caso. **Lo que no hace:** no compra, no ajusta el stock, no corrige la caja ni elige la alternativa. Eso lo hacen las personas con su rol.

---

## 5. Recorrido integrado del caso

El recorrido empieza en el **minuto 1:00** del video. Los números entre paréntesis son los pasos de la bitácora del caso.

| Paso | Proceso y agente | Regla o decisión aplicada | Resultado y siguiente paso |
|---|---|---|---|
| 1 | **Evento.** El gerente solicita el abastecimiento el 16/12. Orquestador (1) | Toda solicitud abre un caso y sigue la ruta fija. Solo el gerente puede pedirlo | Caso abierto. Lo recibe Comercial (W4) |
| 2 | **Comercial · W4** (2–3). Entrada: 12 meses de ventas, 179 modelos | Demanda = promedio de 6 meses; 90 días = demanda × 3; se compara con 3 y 12 meses para ver la tendencia | Demanda de 90 días: Rio 18, Star 12, Yaris 9, Accent 6, CS35 3. 5 modelos = 53 % de la demanda; 120 sin ventas. Pasa a W8 |
| 3 | **Logística · W8** (4–5). Entrada: stock del ERP, conteo del 15/12 y demanda | Cobertura = conteo ÷ demanda diaria. Crítico si se agota antes de los 90 días de la importación. Venta en riesgo = faltante × S/ 483 | ERP 25, conteo 22 (−3). Star se agota el 23/12, Rio el 26/12. Riesgo S/ 14 973. **Parada 1: Almacén valida el conteo.** Pasa a W6 |
| 4 | **Operaciones · W6, compra** (6–7). Entrada: cobertura y tres precios | Comprar en Perú solo lo que falta hasta que llegue la importación (16/03/2027) más la reserva; importar la demanda de 90 días; no importar lo que no rota | 39 locales por S/ 1 674,76; 45 importadas por S/ 406,59. Por urgencia (B): 38 locales y sobrecosto S/ 1 267,10. Sigue W6 trimoto |
| 5 | **Operaciones · W6, trimoto** (8–10). Entrada: km y fecha del último preventivo | Un vehículo no se usa si el preventivo venció (180 días o 1 500 km) | Trimoto bloqueada: 380 días y 2 960 km. **Parada 2: el gerente aprueba preventivo (S/ 180) y transporte externo (S/ 25).** Pasa a W9 |
| 6 | **Finanzas · W9** (11–13). Entrada: cobros, saldos y el pago de W6 | Cada cobro debe coincidir en importe, fecha y referencia | Diferencia −S/ 230 (Yape YP-88412 duplicado S/ 150 + comisión Culqi S/ 80). Disponible S/ 17 000; pago del 16/12 S/ 1 670,19. **Parada 3: Finanzas aprueba la corrección.** Pasa a W7 |
| 7 | **CEO · W7** (14–17). Entrada: las salidas de W4, W8, W6 y W9 | Sobrecosto de comprar en Perú frente a la venta en riesgo. El CEO recomienda; el gerente decide | A: riesgo S/ 14 973. **B (recomendada):** Rio y Star hoy, Yaris el 15/01, sobrecosto S/ 1 267,10. C: todo hoy, S/ 1 674,76. **Parada 4: el gerente elige con su motivo.** Caso cerrado |

**Cómo se mantiene la coherencia.**
- Los cinco agentes leen los **mismos datos cargados** (`app/datos/caso_abastecimiento/`), y el chat de cada agente consulta las mismas cifras que usa el orquestador (herramienta `caso_abastecimiento`).
- Si el generador produce una cifra distinta de la esperada, se detiene y no carga nada.
- El verificador comprueba que Operaciones, Finanzas y CEO muestran **el mismo plan** y una sola recomendación (B).

**Registros que permiten comprobar el recorrido.**
- La **bitácora del caso** en el sistema (menú Caso integrado), con los 17 pasos.
- Las ventas sintéticas `SIM-ABAST-0001…0418`, el conteo pendiente del 15/12, la excepción MANTENIMIENTO_VENCIDO y la referencia de pago YP-88412.
- `documentos/ef/evidencias/verificacion_caso_abastecimiento.txt`: salida del verificador con las cifras de cada agente y el recorrido completo.

---

## 9. Guía breve de la carpeta de agentes

| Elemento | Indicación del grupo |
|---|---|
| **Índice de archivos** | **Orquestador:** `app/odoo/addons/mys_erp/models/orquestador.py`. **Cálculos del caso:** `app/odoo/addons/mys_erp/models/caso_abastecimiento.py`. **Agentes de chat (n8n):** `app/agente-sie/n8n/workflows/` (W4 Comercial, W6 Operaciones, W7 CEO, W8 Logística, W9 Finanzas; W1 entrada, W2 escalamiento, W3 respaldo sin IA, W5 estado del proveedor). **Prompts:** `app/agente-sie/n8n/prompts/`. **Compuerta de solo lectura:** `app/agente-sie/compuerta/app/operaciones.py` (`/ops/abastecimiento`). **Video:** `GE703_EF_Video_G7_MYS.mp4` |
| **Caso y datos de prueba** | `app/datos/caso_abastecimiento/`: `generar_datos.py` (lee el catálogo y el reporte reales y genera con semilla fija), `productos.csv` (179 consolas con los tres precios), `ventas.csv`, `stock.csv`, `kardex.csv`, `cobros.csv` y `caso.json` (resultados esperados). Carga en el sistema: `app/scripts/seed_caso_abastecimiento.py`. Fuentes reales: `app/docs/final/Datos/`. Son los mismos datos del video |
| **Cómo revisar el caso** | 1) `python scripts/iniciar.py` (carga todo, incluido el caso) y abrir http://localhost:8088. 2) Entrar como `gerente` y pulsar **Solicitar abastecimiento**. 3) Como `almacen01`: **Validar conteo**. 4) Como `gerente`: aprobar la excepción de la trimoto. 5) Como `contador01`: **Aprobar corrección de caja**. 6) Como `gerente`: elegir **B** con un motivo. 7) Revisar la bitácora del caso. Sin abrir el sistema: `python scripts/verificar_caso_abastecimiento.py` recorre el caso y lo deshace al terminar |
| **Requisitos y acceso** | Docker Desktop y Python 3.10 o superior. Odoo 18, n8n, compuerta FastAPI y PostgreSQL corren en Docker. **Sin contraseñas privadas:** `scripts/configurar.py` crea un `.env` local nuevo; los usuarios de demostración tienen la contraseña igual al usuario. La clave de Gemini solo hace falta para los chats; **el orquestador y los cálculos funcionan sin IA** |
| **Limitaciones de revisión** | **Se ejecuta de verdad:** el orquestador, las reglas, las paradas humanas, la excepción y la bitácora. **Es sintético:** las ventas por modelo, el stock, el conteo, los saldos de caja y el kilometraje (calibrados con el reporte real). **Es proyección:** la llegada de la importación (16/03/2027) y la compra del 15/01. **No se ejecuta:** la orden de compra real ni el pago; el caso termina en la decisión del gerente. Los chats dependen de la cuota de Gemini. Para repetir: `python scripts/seed_caso_abastecimiento.py --reiniciar` |

---

## Video (1:00–1:20 y 3:25–3:45)

**1:00–1:20 · Apertura del caso.** Pantalla: menú Caso integrado, como gerente.
> «El 16 de diciembre el gerente pide qué consolas comprar. Pulsa Solicitar abastecimiento y el orquestador abre el caso. No decide nada: sigue una ruta fija, Comercial, Logística, Operaciones, Finanzas y CEO, y en cada paso anota qué recibió el agente, qué regla aplicó y qué entregó. Empieza Comercial.»

**3:25–3:45 · Bitácora y paradas humanas.** Pantalla: la bitácora del caso con los 17 pasos.
> «Aquí está el recorrido completo. El orquestador se detuvo cuatro veces, porque esas decisiones son de personas: Almacén validó el conteo de −3, el gerente aprobó el mantenimiento de la trimoto, Finanzas aprobó la corrección de −230 soles, y ahora falta la última: la compra. Eso lo explica Adrián.»

## Preguntas probables y respuesta corta

- **¿El orquestador decide la compra?** No. Ordena los agentes, pasa los datos y se detiene cuando una regla exige a una persona. La compra la elige el gerente con su motivo.
- **¿Cómo sabe a quién llamar?** Por una tabla de ruta fija. No usa IA para elegir: así el recorrido es siempre el mismo y se puede comprobar.
- **¿Qué pasa si el gerente rechaza el mantenimiento?** El caso queda bloqueado: el recojo espera a que Mantenimiento cierre el preventivo.
- **¿Los datos son reales?** Los precios, el catálogo, el total de ventas, los medios de pago y la relación consola–pantalla (77 %) son reales. Las ventas por modelo, el stock, la caja y el kilometraje son sintéticos y están declarados.
- **¿Cómo comprobaron que las cifras son correctas?** El generador se detiene si una cifra no coincide, y el verificador recorre el caso completo y compara 60 resultados con los esperados.
