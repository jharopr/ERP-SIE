# Planificación de compras de consolas automotrices

**Problema de negocio de Importaciones MYS Hermanos S.A.C.**

La gerencia necesita decidir qué modelos de consola importar con unos tres meses de anticipación. Hoy le cuesta estimar cuánto venderá durante ese plazo, cuántas unidades tiene realmente entre tienda y almacén y cuánto dinero puede comprometer en la compra.

### Qué ocurre cuando se agota un modelo

Un cliente solicita una consola para su vehículo. El vendedor consulta el inventario, pero la cantidad registrada en tienda no coincide con el conteo físico. Para confirmar si puede atender el pedido, debe consultar al almacén y, en ocasiones, volver a contar las unidades del modelo solicitado.

Si el producto se agotó y la siguiente importación aún no llega, Compras debe buscarlo en el mercado peruano. La compra local puede costar más y reducir el margen. Si tampoco hay disponibilidad local, la empresa corre el riesgo de perder la venta.

### Tres obstáculos para planificar la reposición

| Área | Dificultad reportada | Efecto en la compra |
|---|---|---|
| Comercial | La selección de modelos no aprovecha de forma sistemática las ventas históricas. | Se puede pedir tarde un modelo de alta rotación. |
| Logística | Las diferencias entre saldos y conteos obligan a verificar tienda y almacén. | La cantidad por reponer puede estar sobreestimada o subestimada. |
| Finanzas | Conciliar las dos cajas, el efectivo, Yape, Plin y las cuentas bancarias toma cerca de una hora. | La gerencia desconoce qué saldo puede destinar a nuevas compras durante el cierre. |

> **Decisión central**  
> ¿Qué modelos conviene comprar hoy en Perú para cubrir la espera y cuáles incluir en la siguiente importación, dadas las existencias verificadas y el dinero disponible?

---

## Cobertura de inventario a 90 días

**Caso simulado.** El equipo revisa las consolas al preparar un nuevo pedido. Usa un plazo de 90 días como aproximación a los tres meses reportados. Los modelos son ilustrativos y sus compatibilidades deben verificarse por código de producto.

### 1. Revisar ventas y existencias por ubicación

Todas las cantidades se expresan en unidades. Las columnas de tienda y almacén muestran los saldos del sistema antes del conteo.

| Modelo de referencia | Ventas al mes | Tienda | Almacén | Total registrado | Demanda a 90 días |
|---|---:|---:|---:|---:|---:|
| Kia Rio | 30 | 5 | 10 | 15 | 90 |
| Changan Van | 20 | 2 | 8 | 10 | 60 |
| Toyota Yaris | 15 | 5 | 20 | 25 | 45 |
| Hyundai Accent | 10 | 3 | 12 | 15 | 30 |
| Changan CS35 | 8 | 2 | 30 | 32 | 24 |
| **Total** | **83** | **17** | **80** | **97** | **249** |

### 2. Corregir las diferencias y estimar la cobertura

El conteo revela tres unidades menos de Kia Rio y tres menos de Changan Van. En este ejercicio no hay reservas ni pedidos en tránsito. La cobertura equivale a las unidades verificadas divididas entre las ventas diarias promedio.

| Modelo | Conteo físico | Diferencia | Cobertura estimada | Faltante a 90 días |
|---|---:|---:|---:|---:|
| Kia Rio | 12 | −3 | 12 días | 78 |
| Changan Van | 7 | −3 | 10,5 días | 53 |
| Toyota Yaris | 25 | 0 | 50 días | 20 |
| Hyundai Accent | 15 | 0 | 45 días | 15 |
| Changan CS35 | 32 | 0 | 120 días | 0 |

> **Faltarían 166 unidades en cuatro modelos** durante la espera (78 + 53 + 20 + 15). Las ocho consolas sobrantes de Changan CS35 no sirven para los otros vehículos. La importación debe cubrir el periodo posterior a su llegada.

---

## Cuánto dinero puede destinarse a la compra

**Cierre simulado de las dos cajas.** Finanzas compara los comprobantes de venta con el efectivo contado y los abonos bancarios. Cada cobro se identifica por importe, fecha y referencia de operación. Una diferencia pendiente requiere revisión antes de comprometer ese dinero.

### 3. Consolidar los fondos sin duplicar cobros

| Concepto | Importe | Criterio de validación |
|---|---:|---|
| Efectivo de la caja 1 | S/ 3 500 | Arqueo de la primera caja. |
| Efectivo de la caja 2 | S/ 2 500 | Arqueo de la segunda caja. |
| Cobros por Yape | S/ 4 000 | Abonos identificados en la cuenta receptora. |
| Cobros por Plin | S/ 2 000 | Abonos identificados en la cuenta receptora. |
| Otros fondos bancarios | S/ 18 000 | Excluyen los abonos de Yape y Plin ya incluidos. |
| **Fondos conciliados** | **S/ 30 000** | Saldo verificado al cierre. |
| Obligaciones pendientes | −S/ 8 000 | Pagos comprometidos. |
| Reserva operativa | −S/ 5 000 | Fondos para mantener la operación. |
| **Presupuesto de compra** | **S/ 17 000** | Límite propuesto para ambas modalidades. |

### 4. Priorizar la compra local y preparar la importación

Changan Van se agotaría primero, en unos 10,5 días. Kia Rio duraría 12 días y tiene la mayor demanda mensual. Compras debe cotizar ambos modelos en Perú y verificar que la entrega local llegue antes de que se agoten.

Para la importación, Compras proyecta las ventas posteriores a la llegada y descuenta el inventario previsto para esa fecha. Debe considerar también los anticipos que tendría que pagar hoy.

> **Decisión de gerencia**  
> Autorizar las cotizaciones prioritarias y revisar después las cantidades por comprar. Sin precios, fechas de entrega y condiciones de pago, aún no se puede afirmar que S/ 17 000 alcancen para cubrir la brecha.

---

## Cómo coordina el orquestador la reposición

**Evento inicial.** La cobertura prevista de un modelo cae por debajo del plazo de abastecimiento. El orquestador abre un caso y vincula las ventas, los conteos, el cierre de cajas y las cotizaciones mediante el mismo identificador.

### Recorrido propuesto para los cinco agentes

| Agente | Regla de negocio y resultado que entrega |
|---|---|
| **Comercial · W4** | Agrupa ventas por código, modelo y año. Proyecta la demanda e identifica solicitudes no atendidas cuando hay registros. |
| **Logística · W8** | Contrasta saldos y conteos por ubicación. Descuenta reservas y propone un traslado si el almacén puede cubrir la falta en tienda. |
| **Finanzas · W9** | Concilia ambas cajas y los abonos. Excluye cobros duplicados, obligaciones y reserva operativa para calcular el límite de compra. |
| **Operaciones · W6** | Compara plazos y precios locales con la fecha prevista de importación. Si se requiere un traslado propio, verifica con Mantenimiento que el vehículo esté habilitado. |
| **CEO · W7** | Presenta a gerencia los modelos prioritarios, el costo cotizado, el saldo restante y las consecuencias de aplazar cada compra. |

### Cuándo se detiene el caso

Si el conteo difiere del sistema, el orquestador solicita a Almacén que valide la diferencia. Si hay abonos sin identificar, Finanzas revisa el cierre. Cuando las cotizaciones superan el presupuesto, el CEO presenta alternativas para que **gerencia apruebe, ajuste o postergue la compra**.

### Cómo evaluar la mejora

| Indicador | Situación de partida | Meta propuesta |
|---|---|---|
| Tiempo de conciliación de las dos cajas | Unos 60 minutos | Hasta 10 minutos |
| Registros que coinciden con el conteo físico | Por medir | Al menos 98 % |
| Compras locales de emergencia al mes | Por medir | Reducirlas en 30 % |

**Fuentes y alcance.** El diagnóstico recoge lo reportado por la empresa. Los cálculos usan cifras simuladas y demanda constante. Las metas y funciones de los agentes son propuestas que deben validarse en el ERP.

---

## Horizonte temporal del caso

**Datos simulados.** El caso cubre del 1 de diciembre de 2025 al 14 de abril de 2027. Los agentes solo usan información registrada hasta la **fecha de corte**. Lo posterior es proyección y se guarda separado.

| Periodo | Fechas | Uso en el caso |
|---|---|---|
| Situación inicial | 01/12/2025 | Stock y saldos de partida |
| Histórico de operaciones | 01/12/2025 – 30/11/2026 | 12 meses de ventas, compras y cobros |
| Ventana de pronóstico | 01/06/2026 – 30/11/2026 | Promedio de 6 meses para la demanda |
| Situación actual | 01/12/2026 – 15/12/2026 | Ventas recientes, conteo físico y cierre de cajas |
| **Fecha de corte** | **15/12/2026** | Último dato que leen los agentes |
| **Fecha de decisión** | **16/12/2026** | El orquestador abre el caso |
| Espera de la importación | 16/12/2026 – 15/03/2027 | 90 días cubiertos con stock y compra local |
| Llegada prevista | 16/03/2027 | Recepción de la importación |
| Cobertura posterior | 16/03/2027 – 14/04/2027 | 30 días que cubre la importación |

---

## Ventas de los últimos 12 meses

Unidades vendidas por modelo, simuladas.

| Mes | Kia Rio | Changan Van | Toyota Yaris | Hyundai Accent | Changan CS35 |
|---|---:|---:|---:|---:|---:|
| Dic-25 | 18 | 10 | 9 | 6 | 5 |
| Ene-26 | 17 | 10 | 8 | 7 | 5 |
| Feb-26 | 19 | 11 | 9 | 7 | 6 |
| Mar-26 | 20 | 12 | 10 | 8 | 6 |
| Abr-26 | 21 | 13 | 10 | 8 | 6 |
| May-26 | 23 | 14 | 11 | 9 | 7 |
| Jun-26 | 25 | 15 | 12 | 8 | 6 |
| Jul-26 | 28 | 18 | 13 | 9 | 7 |
| Ago-26 | 27 | 17 | 15 | 10 | 8 |
| Sep-26 | 30 | 20 | 15 | 10 | 8 |
| Oct-26 | 35 | 25 | 17 | 11 | 9 |
| Nov-26 | 35 | 25 | 18 | 12 | 10 |
| **Total 12 meses** | **298** | **190** | **147** | **105** | **83** |
| **Promedio Jun–Nov** | **30** | **20** | **15** | **10** | **8** |

La demanda crece en todos los modelos. Para Kia Rio, el promedio de 12 meses da 24,8 unidades al mes, el de 6 meses da 30 y el de 3 meses da 33,3. **El promedio anual subestima un producto en crecimiento.** El caso usa el de 6 meses, y el agente Comercial muestra los otros dos para comparar.

---

## Cómo se llega a la situación del 15 de diciembre

### Stock: de dónde sale cada saldo

Toda la historia cumple la regla **stock final = stock inicial + entradas − ventas ± ajustes**. Los traslados entre tienda y almacén cambian la ubicación, no el total.

| Modelo | Stock al 01/12/2025 | Entradas por importación | Ventas al 15/12/2026 | Stock ERP | Conteo | Diferencia |
|---|---:|---|---:|---:|---:|---:|
| Kia Rio | 68 | Mar 100 · Jun 90 · Sep 70 | 313 | 15 | 12 | −3 |
| Changan Van | 42 | Mar 60 · Jun 60 · Sep 50 | 202 | 10 | 7 | −3 |
| Toyota Yaris | 41 | Mar 50 · Jun 50 · Sep 40 | 156 | 25 | 25 | 0 |
| Hyundai Accent | 46 | Mar 40 · Jul 40 | 111 | 15 | 15 | 0 |
| Changan CS35 | 40 | Mar 40 · Sep 40 | 88 | 32 | 32 | 0 |
| **Total** | **237** | **730** | **870** | **97** | **91** | **−6** |

Las ventas incluyen las del 1 al 15 de diciembre: Kia Rio 15, Van 12, Yaris 9, Accent 6 y CS35 5. La última importación llegó en septiembre y **no se pidió otra para los modelos críticos**. Ese es el origen del problema.

---

## Cierre de cajas y estado del vehículo

### Origen de la diferencia de S/ 230

| Concepto | Saldo en el sistema | Saldo conciliado | Causa |
|---|---:|---:|---|
| Efectivo de cajas 1 y 2 | S/ 6 000 | S/ 6 000 | Coincide con el arqueo |
| Cobros por Yape | S/ 4 150 | S/ 4 000 | Abono de S/ 150 registrado dos veces |
| Cobros por Plin | S/ 2 000 | S/ 2 000 | Coincide |
| Otros fondos bancarios | S/ 18 080 | S/ 18 000 | Comisión POS de S/ 80 sin registrar |
| **Total** | **S/ 30 230** | **S/ 30 000** | **Diferencia: −S/ 230** |

### Vehículo para recoger la compra local

La trimoto ACT-TRI-01 tuvo su último preventivo el 01/12/2025, con 1 900 km. Hoy marca 4 860 km. Su regla es un preventivo cada **180 días o 1 500 km**: lleva **380 días y 2 960 km**, así que está vencida por ambos criterios. No puede asignarse al recojo hasta que una persona decida.

---

## Resultados esperados antes de ejecutar

**Reglas de cálculo.** La compra local cubre la espera de la importación y deja 15 días de stock de seguridad al llegar: **demanda de 90 días + 15 días − conteo físico**. La importación cubre los 30 días posteriores a su llegada. Costos simulados por unidad, local / importado: Kia Rio S/ 80 / 48, Van 70 / 42, Yaris 75 / 45, Accent 65 / 39 y CS35 85 / 51.

| Modelo | Compra local | Costo local | Importación | Costo importación |
|---|---:|---:|---:|---:|
| Kia Rio | 93 | S/ 7 440 | 30 | S/ 1 440 |
| Changan Van | 63 | S/ 4 410 | 20 | S/ 840 |
| Toyota Yaris | 28 | S/ 2 100 | 15 | S/ 675 |
| Hyundai Accent | 20 | S/ 1 300 | 10 | S/ 390 |
| Changan CS35 | 0 | S/ 0 | 4 | S/ 204 |
| **Total** | **204** | **S/ 15 250** | **79** | **S/ 3 549** |

Al pedir la importación se paga un adelanto del 20 % (S/ 709,80). El saldo de S/ 2 839,20 vence el 10/03/2027. También se pagan el preventivo de la trimoto (S/ 180) y un transporte externo para el recojo (S/ 120).

---

## Dos alternativas para la gerencia

| Alternativa | Pago del 16/12 | Pago del 15/01 | Presupuesto libre tras el 16/12 |
|---|---:|---:|---:|
| A. Comprar todo hoy | S/ 16 259,80 | — | S/ 740,20 |
| **B. Comprar en dos tramos** | **S/ 12 859,80** | **S/ 3 400** | **S/ 4 140,20** |

En la alternativa B, el 16/12 se compran Kia Rio y Van, que se agotan el 28/12 y el 26/12. Ese día se pagan también el adelanto, el preventivo y el transporte. El 15/01 se compran Yaris y Accent, que duran hasta el 04/02 y el 30/01. Ambas alternativas caben en el presupuesto de S/ 17 000. **B mantiene cuatro veces más margen** durante diciembre y permite revisar la demanda antes del segundo pedido.

### Cómo se comprueba que el resultado es correcto

- La compra local llega en 3 días, el 19/12, antes del primer agotamiento.
- Al llegar la importación, el 16/03, quedan exactamente 15 días de seguridad: Kia Rio 12 + 93 − 90 = **15**; Van 7 + 63 − 60 = **10**.
- La suma de entradas, ventas y conteos reproduce el stock de 97 en el ERP y de 91 en el conteo.

> **Decisiones que toman personas**  
> Almacén valida el ajuste de −6 unidades. Finanzas aprueba la corrección de S/ 230. El gerente elige entre preventivo con transporte externo o arriesgar la trimoto, y aprueba la alternativa A o la B.

---

## Correspondencia con el sistema actual

| Función del recorrido | Dónde está hoy | Qué falta para este caso |
|---|---|---|
| Comercial · W4 | Agente Comercial y etapa del orquestador | Promedios de 3, 6 y 12 meses por modelo |
| Logística · W8 (propuesto) | Etapas de Abastecimiento y Logística; chat W6 | Conteo físico por ubicación |
| Finanzas · W9 (propuesto) | Etapas de Finanzas; chat W6 | Cierre de las dos cajas con Yape y Plin |
| Operaciones y Mantenimiento · W6 | Etapa de Mantenimiento (trimoto ACT-TRI-01) | Ninguno: la regla de 180 días o 1 500 km ya existe |
| CEO · W7 | Agente CEO y etapa final | Comparar las alternativas A y B |
| Orquestador | Abre un caso al confirmarse una venta | Nuevo evento: «solicitud de abastecimiento» del 16/12 |

**Datos por cargar en el ERP.** Los cinco modelos con sus costos, las ventas mensuales como pedidos fechados, las entradas de importación, el conteo del 15/12, los saldos de cajas y bancos con las dos causas de la diferencia, y el flujo proyectado de enero a marzo, marcado como proyección.

**Fuentes y alcance.** Ventas, stock, saldos, costos, kilometraje y fechas son **sintéticos**. Se construyeron para que los totales cuadren con el diagnóstico reportado por la empresa. La trimoto y su regla de mantenimiento provienen del sistema implementado. Los resultados de esta página son los esperados y se compararán con lo que entreguen los agentes.
