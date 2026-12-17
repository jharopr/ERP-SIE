# Guía de estudio por agente · G7 Importaciones MYS Hermanos

Para preparar los 2 minutos de defensa individual. La rúbrica pide explicar, sin ayuda:
- **I1 · el proceso:** evento → secuencia → datos → regla → responsable → resultado → consecuencia en otro proceso.
- **I2 · los agentes:** qué recibe cada agente, qué regla aplica y qué entrega. Por qué interviene el orquestador. Qué hace el agente y qué hace una persona.
- **I3 · el resultado:** con qué evidencia se sostiene, qué debe decidir una persona y qué datos son reales, sintéticos o simulados.

El profesor no evalúa programación ni cálculos complejos. Los algoritmos se mencionan solo para explicar **qué decisión del negocio apoyan**.

---

## 1. Qué aplicamos y por qué

MYS importa y vende audio para autos. Tiene dos tiendas en La 50 (Independencia), un almacén en Carabayllo y reparte con **una trimoto carguera propia (ACT-TRI-01)**. Sobre esa realidad armamos el ciclo completo:

| Pieza | Qué problema del negocio resuelve | Dónde se ve |
|---|---|---|
| **Entrega a domicilio** (modalidad, distrito y referencia en la venta) | Saber desde la venta si se entrega o el cliente recoge, y adónde va | Venta → pestaña de entrega |
| **Capacidad de la trimoto** (300 kg y 1 m³) | No cargar más de lo que el vehículo soporta | Hoja de ruta: carga y % de uso |
| **Qué entra en cada viaje** (mochila 0/1) | Elegir primero lo prometido para hoy y lo atrasado; lo que no cabe va a otro viaje o al día siguiente | Hoja de ruta: viaje 1, viaje 2 y nota |
| **Camino más corto** (Dijkstra sobre 52 tramos entre distritos, orden por vecino más cercano + 2-opt) | Menos km, menos tiempo, menos costo (S/ 0,45 por km) | Hoja de ruta: recorrido, km y minutos |
| **Almacén por rotación (ABC)** con códigos ZONA-RACK-NIVEL (p. ej. A-01-1) | Lo que más se vende queda cerca del despacho; el picking es más rápido | Almacén y ubicaciones |
| **Gemelo digital 3D** del local de dos pisos | Ver si cabe, encontrar la mercadería, recoger con menos camino y probar un cambio antes de mover cajas. Medidas del local estimadas; cajas con su medida real | Gemelo digital 3D |
| **Reposición probabilística** (política s, S) | Pedir a tiempo sin quedarse sin stock ni sobrestockearse. Considera ventas por día, tiempo del proveedor y la **probabilidad de que las cotizaciones abiertas se vuelvan venta** (cantidad, descuento, precio, tipo de cliente, esperas, campañas) | Reposición inteligente |
| **Conciliación de 3 vías** (orden de compra = recepción = comprobante) | No pagar al proveedor lo que no llegó o lo que cobró de más | Compras y comprobantes |
| **Plan de mantenimiento** (días y km por equipo) | No usar un equipo vencido; prever el preventivo antes de que falle | Equipos y mantenimiento |
| **Factura con constancia de entrega** | No facturar lo que el cliente no recibió | Caso integrado → paso de Finanzas |
| **Conciliación bancaria** | Aplicar el cobro solo cuando el banco confirma monto y referencia | Conciliación bancaria |
| **Asientos automáticos con el PCGE** (compra 60/40/42; recepción 20/61; venta 12/70/40; costo 69/20; banco 104) | Contabilidad sin digitar a mano, con controles | Libros contables |
| **Orquestador** | Que el caso pase solo de un área a otra, en orden, y se detenga cuando debe decidir una persona | Caso integrado |

**Regla de oro del proyecto:** los agentes **no escriben ni deciden**. Revisan, aplican su regla y dicen qué falta y quién debe actuar. Las acciones las hacen personas: confirmar la venta, aprobar excepciones, entregar, emitir la factura y conciliar.

---

## 2. Los agentes y el orquestador

**Dos capas.** Los **7 agentes del proceso** viven en el orquestador y trabajan con reglas fijas sobre los datos de Odoo. Los **3 chats** (burbujas abajo a la derecha) sirven para consultarlos en lenguaje natural:

| Chat (burbuja) | Agentes que consulta | Quién lo usa |
|---|---|---|
| Comercial (W4) | Comercial | Ventas, Gerencia |
| Operaciones (W6) | Abastecimiento y almacén, Mantenimiento, Logística, Finanzas | Almacén, Compras, Contabilidad, Gerencia |
| CEO (W7) | CEO | Gerencia |

**¿Chatbot o agente?** Un chatbot contesta una pregunta. Un agente recibe un objetivo, hace varios pasos, cambia de plan según lo que encuentra y deja acciones listas. Con *«prepara la entrega de Ana Villanueva»*, Operaciones identifica la venta por el nombre, revisa el stock, calcula el recojo en el almacén y revisa el reparto. Luego propone un botón y la persona lo aprueba. Si el nombre no está claro, pregunta «¿cuál?» y muestra opciones.

**¿Son independientes?** Cada uno tiene su área, sus herramientas y los permisos de quien lo usa. Comparten los datos de Odoo y la bitácora de encargos. No conversan entre ellos: el orquestador pasa el caso de un área a otra. Más detalle en `app/docs/ANALISIS_SISTEMA.md`.

**El orquestador** sigue una tabla de ruta: Comercial → Abastecimiento → Mantenimiento → Logística → Finanzas (factura) → Finanzas (cobro) → CEO. Despierta con cada **evento** del negocio: venta confirmada, entrega validada, factura emitida, decisión del gerente, conciliación o mantenimiento cerrado. Cuando despierta, llama al agente de la etapa actual:
- Si la regla **se cumple**, anota el paso y pasa el caso al siguiente agente.
- Si la regla **pide una persona**, se detiene y le deja la tarea, con actividad y correo, al responsable.

El orquestador **no decide**: solo hace cumplir el orden y deja la evidencia de cada paso (qué recibió, qué regla aplicó, qué resultado dio y quién sigue).

---

## 3. Agente por agente

Cada ficha tiene lo que el agente recibe, su regla, lo que entrega, quién decide, los casos para practicar con datos del sistema y preguntas probables con una respuesta corta.

### 3.1 Agente Comercial

| | |
|---|---|
| **Recibe** | La venta confirmada: cliente, documento (RUC o DNI), descuento y estado |
| **Regla** | El pedido debe estar confirmado, con el cliente identificado y un descuento de hasta 5 %, o aprobado por el gerente |
| **Entrega** | «Pedido válido» y el caso sigue a Abastecimiento; o bloqueo con la tarea para el vendedor o el gerente |
| **Decide una persona** | El vendedor confirma la venta; el **gerente** aprueba los descuentos mayores a 5 % |

**Casos para practicar**
- **Normal:** CASO-2026-001, venta S00002, descuento de 0 % → «Pedido válido».
- **Excepción:** en *Evaluación comercial*, filtrar por estado **Rechazada**. Hay 41 casos de **descuento sin aprobación** y 16 de **no autorizado**. En *Decisiones del dueño* están las 56 decisiones del gerente.
- **Disponibilidad parcial:** 15 evaluaciones con **promesa condicionada** (hay stock, pero no todo).
- **Burbuja Comercial:** «¿Cuánto stock hay de RAD-10X?», «¿Qué cotizaciones están por vencer?».

**Preguntas probables**
1. *¿Por qué el agente no aprueba el descuento?* La regla limita el descuento al 5 %. Por encima afecta el margen y esa decisión es del dueño. El agente lo detecta y lo escala.
2. *¿Qué pasa si el cliente no tiene documento?* No se puede emitir comprobante válido: sin RUC no hay factura y sin DNI tampoco boleta. Se bloquea antes de llegar a Finanzas.
3. *¿Cómo afecta esto a otro proceso?* Un descuento sin control baja el margen que luego reporta el CEO. Una venta mal registrada bloquea la factura y el cobro.

### 3.2 Agente de Abastecimiento y Almacén

| | |
|---|---|
| **Recibe** | La orden de despacho de la venta, lo reservado y la posición de stock del producto |
| **Regla** | Solo se despacha lo **reservado** (disponible = físico − reservado). Si después de la venta la posición queda bajo el mínimo, se sugiere reponer |
| **Entrega** | «7 de 7 reservadas en A-01-1» y sugerencia de reponer; o «stock insuficiente» |
| **Decide una persona** | **Compras** decide la orden de compra; el agente solo sugiere la cantidad |

**Casos para practicar**
- **Reposición:** *Reposición inteligente* → **RAD-10X**: disponible 7, mínimo 7,2 → **pedir 13** (cubre 10 días de entrega y 7 de revisión).
- **3 vías, coincide:** *Compras y comprobantes* → **F001-00000245 · P00001**: «COINCIDE».
- **3 vías, no coincide:** **F002-00001877 · P00003**: el proveedor facturó **S/ 410,05 de más** → excepción **EXC-2026-0001** (diferencia de factura).
- **Proveedor atrasado:** **P00002, P00003 y P00004** → excepciones EXC-2026-0003 a 0005.
- **Ubicación ABC:** *Almacén y ubicaciones* → cada producto con su clase y su código (p. ej. RAD-10X en A-01-1).
- **Burbuja Operaciones:** «¿Qué productos debo reponer?», «¿Dónde está el RAD-10X?», «¿Qué compras están atrasadas?».

**Preguntas probables**
1. *¿Por qué no se usa el stock físico?* Parte ya está comprometida con otros pedidos. Si se vende lo reservado de otro cliente, el sistema promete lo que no tiene. *(Es el caso de dos pedidos de 200 con solo 200 en stock: se reserva el primero que se confirma y el segundo queda parcial o espera.)*
2. *¿Por qué la reposición es «probabilística»?* Además de las ventas por día, suma lo que probablemente se venderá de las cotizaciones abiertas, según la probabilidad de cada una. Así no se pide de más, lo que inmoviliza dinero y genera costo de almacenaje, ni de menos, lo que provoca quiebres.
3. *¿Qué es la conciliación de 3 vías?* Se compara la orden de compra, lo recibido y lo facturado. Si no coinciden, no se paga: se crea una excepción para que decida una persona.

### 3.3 Agente de Mantenimiento

| | |
|---|---|
| **Recibe** | El vehículo que haría la entrega, su último preventivo (días y km) y sus órdenes abiertas |
| **Regla** | Un equipo no se usa si tiene un correctivo abierto o el preventivo vencido (por días o por km). Si se bloquea, **decide el gerente**: mantenimiento más despacho por tercero, o postergar |
| **Entrega** | «Disponible» y el caso sigue a Logística; o «NO disponible», con la excepción escalada al gerente |
| **Decide una persona** | El **gerente** elige la opción; Mantenimiento cierra la orden preventiva |

**Casos para practicar** (con los datos de práctica, ver la sección 4)
- **Vencido:** **ACT-TRI-01**, la trimoto: 376 días sin preventivo, cuando el máximo es 180, y 2 960 km, cuando el máximo es 1 500. Es la del caso del video.
- **Por vencer:** **ACT-MUL-01**, el multímetro: el preventivo vence en 4 días.
- **En reparación:** **ACT-FUE-02**, la fuente de la tienda 2: tiene un correctivo abierto. Sin ella no hay demostración en mostrador, así que se vende menos.
- **Disponibles:** ACT-FUE-01, ACT-MAN-01 y ACT-TI-DEMO-01.
- **Burbuja Operaciones:** «¿La trimoto puede salir hoy?», «¿Qué equipos están por vencer?».

**Preguntas probables**
1. *¿Por qué el mantenimiento afecta a Finanzas?* Sin vehículo no hay entrega; sin entrega no hay factura; sin factura no corre el plazo de cobro y la caja se retrasa.
2. *¿Por qué decide el gerente y no el agente?* Las dos opciones cuestan: el tercero cuesta unos S/ 25 y postergar retrasa al cliente. Es una decisión de negocio con dinero de por medio.
3. *¿Qué recomienda el CEO al final?* Un plan preventivo cada 90 días o 1 500 km, para no volver a pagar un tercero.

### 3.4 Agente de Logística

| | |
|---|---|
| **Recibe** | El despacho, el tipo de transporte (trimoto, tercero o recojo) y el distrito |
| **Regla** | **La factura exige constancia de entrega**: quién entregó y cuándo. Con vehículo propio, la entrega va en una hoja de ruta; con tercero, Almacén la registra |
| **Entrega** | «Entrega aceptada el dd/mm, registrada por…» y el caso sigue a Finanzas; o la espera con la tarea para quien debe actuar |
| **Decide una persona** | Almacén planifica y registra; el repartidor marca «Entregado»; el gerente autoriza un tercero |

**Casos para practicar** (con los datos de práctica)
1. Como `almacen01`, en *Rutas de reparto*, pulsar **Planificar rutas de hoy** con la trimoto vencida. El sistema **no planifica**: crea la excepción **MANTENIMIENTO_VENCIDO** y se la pasa al gerente.
2. En *Equipos y mantenimiento* → **ACT-TRI-01** → **Solicitar preventivo** → abrir la orden y pasarla a **Reparado**. La trimoto vuelve a estar disponible.
3. **Planificar rutas de hoy** otra vez. Resultado esperado:
   - **Viaje 1:** 6 paradas, unos 192 kg y 0,97 m³ (**97 %** de la trimoto), alrededor de 58 km, unos 220 minutos y S/ 26 de costo.
   - **Viaje 2:** la entrega de San Martín de Porres (108 kg), que ya no cabía en el primero.
   - **Nota:** la venta PRACTICA-4 (18 subwoofers, 1,08 m³) **supera la capacidad** de la trimoto. Hay que dividir el despacho o usar otro vehículo.
4. **Recojo en tienda:** CASO-2026-002, venta S00001. No necesita vehículo; espera a que el cliente recoja y firme.
- **Burbuja Operaciones:** «¿Qué rutas hay hoy?», «¿Qué entregas faltan programar?».

**Preguntas probables**
1. *¿Por qué no se factura antes de entregar?* La regla del proceso O2C dice que se factura lo **entregado y aceptado**. Si el cliente no recibió, la factura y la cuenta por cobrar no tienen sustento.
2. *¿Qué hace el algoritmo de rutas, en palabras simples?* Elige qué pedidos caben en la trimoto, dando prioridad a lo prometido para hoy y a lo atrasado. Luego ordena las paradas por el camino más corto entre distritos.
3. *¿Qué pasa si un pedido no cabe ni solo?* El sistema no lo fuerza: avisa que hay que dividir el despacho o usar otro vehículo, y decide una persona.

### 3.5 Agente de Finanzas · factura

| | |
|---|---|
| **Recibe** | La venta, la constancia de entrega y el documento del cliente |
| **Regla** | Solo se factura lo entregado y aceptado. **Factura (F001)** si el cliente tiene RUC; **boleta (B001)** si tiene DNI. Los precios incluyen IGV |
| **Entrega** | «LISTA PARA EMITIR» o «BLOQUEADA: falta la constancia de entrega» |
| **Decide una persona** | **Contabilidad** (`contador01`) pulsa «Emitir factura». Se genera el asiento 12/70/40 y nace la cuenta por cobrar |

**Casos para practicar**
- **Lista:** CASO-2026-001, después de la entrega → F001: base S/ 3 084,75 + IGV S/ 555,25 = **S/ 3 640,00**, a 30 días.
- **Bloqueada:** CASO-2026-002 (S00001): sin constancia, el botón «Emitir factura» no aparece.
- **Por cobrar:** facturas emitidas y no pagadas, como F001-00000007.
- **Burbuja Operaciones**, como `contador01`: «¿Ya se puede facturar la S00002?» (lista) y «¿Ya se puede facturar la S00001?» (bloqueada).

**Preguntas probables**
1. *¿Por qué F y no B?* El cliente de S00002 tiene RUC, así que lleva factura, que permite usar el crédito fiscal del IGV. Con DNI va boleta.
2. *¿Qué asiento se genera?* Debe 12 (cuentas por cobrar) por S/ 3 640; Haber 70 (ventas) S/ 3 084,75 y 40 (IGV) S/ 555,25. Al entregar se reconoce el costo: 69 contra 20.

### 3.6 Agente de Finanzas · cobro y conciliación

| | |
|---|---|
| **Recibe** | La factura emitida y las líneas del extracto bancario |
| **Regla** | El cobro se aplica solo si el abono del banco **coincide en monto y referencia** con la factura. Un abono sin referencia **no se aplica**: se escala |
| **Entrega** | «Conciliado: cuenta por cobrar en cero y banco (104) actualizado»; o «abono sin referencia» y una excepción |
| **Decide una persona** | **Contabilidad** registra el cobro e importa el extracto; identifica con el banco los abonos dudosos |

**Casos para practicar**
- **Conciliable:** en el caso, importar el extracto con la referencia de la F001 → se concilia.
- **Sin referencia:** *Conciliación bancaria* → extracto con 12 líneas conciliadas y **1 pendiente**: un depósito en efectivo de **S/ 1 250** sin referencia → excepción **EXC-2026-0002** (BANCO_SIN_IDENTIFICAR).
- **Burbuja Operaciones:** «¿Cómo está el flujo de caja?», «¿Qué abonos no se identificaron?».

**Preguntas probables**
1. *¿Por qué no se aplica automáticamente un abono parecido?* Aplicarlo a la factura equivocada deja mal dos cuentas por cobrar y el saldo de caja. Hay que confirmarlo antes.
2. *¿Qué pasa en contabilidad al conciliar?* Debe 104 (banco), Haber 12 (cuentas por cobrar): la cuenta por cobrar queda en cero.

### 3.7 Agente CEO

| | |
|---|---|
| **Recibe** | El recorrido completo del caso, la factura, el costo del despacho y las excepciones |
| **Regla** | Resume ingreso, costo, margen, tiempos y riesgos, y **recomienda**. La decisión es del gerente |
| **Entrega** | Un resumen ejecutivo y una decisión recomendada: aprobar un plan preventivo de la trimoto cada 90 días o 1 500 km y su presupuesto |
| **Decide una persona** | El **gerente** aprueba o no el plan |

**Casos para practicar**
- CASO-2026-001 cerrado: tarjeta del CEO en *Caso integrado*. Ingreso S/ 3 084,75 sin IGV, menos el costo de ventas y el transporte tercero, da el margen y los días de pedido→entrega y pedido→cobro.
- **Burbuja CEO**, como `gerente`: «¿Cómo va el CASO-2026-001?», «¿Qué debería decidir hoy?».

**Preguntas probables**
1. *¿Por qué el margen sale 79 %?* El costo del RAD-10X es **académico, no real**. Es una limitación declarada en el informe, y el margen real sería menor.
2. *¿Qué evidencia sostiene la recomendación?* La excepción aprobada con su motivo, el costo del tercero, los días de retraso y la factura y el cobro conciliados. Todo queda en la bitácora del caso.

---

## 4. Datos de práctica y estado del video

El caso del video (CASO-2026-001) debe estar **al inicio** cuando se grabe. Practicar lo hace avanzar. Por eso:

1. **Cargar la práctica:** `python scripts/seed_practica.py`. Primero toma un respaldo y luego agrega los datos sintéticos:
   - **4 ventas a domicilio**, PRACTICA-1 a PRACTICA-4, con subwoofers a San Martín de Porres, Rímac, Independencia y Los Olivos.
   - El **multímetro por vencer**.
   - La **fuente de la tienda 2 en reparación**.
   La práctica **no modifica** CASO-2026-001 ni CASO-2026-002.
2. **Practicar** con las cuentas de prueba (contraseña igual al usuario): `gerente`, `vendedor01`, `almacen01`, `compras01`, `contador01`.
3. **Antes de grabar**, volver al estado limpio: `python scripts/restaurar.py backups/<carpeta que imprimió el paso 1>`.

**Qué es real, sintético o simulado** (lo pide I3):
- **Real (PC3):** las tiendas en La 50, el almacén en Carabayllo, la trimoto sin preventivo por cerca de un año, las fuentes 7POWER y el catálogo.
- **Sintético:** clientes, proveedores, km, fechas de servicio, costos, el extracto bancario, el historial de cotizaciones y las ventas de práctica.
- **Simulado:** la entrega por inDrive (se registra, no se contrata), el correo al proveedor (Mailpit) y el banco (extracto en CSV).
