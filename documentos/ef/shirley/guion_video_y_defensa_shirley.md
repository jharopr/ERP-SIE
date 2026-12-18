# Shirley · Tramo del video (2:20–2:55) y preparación del turno individual

## Antes de grabar
- Grabar en 1920 × 1080, con el zoom al 100 % y el caso ya cargado por Jharo.
- Entrar con un usuario de **Gerencia** o de **Compras**. Almacén no ve todo.
- Ocultar los usuarios y las URL, o avisar a Benjamín para que los recorte.
- Probar las dos preguntas una vez antes de grabar. Si el chat no da **39 / 45 / bloqueada**, avisar a Jharo antes de las 09:00. No grabar cifras distintas.
- Entregar el clip sin editar a Benjamín.

## Lo que debe responder el chat W6 (probado el 17/12/2026)

Entrar como gerente → Centro de Agentes IA → Operaciones. Esperar unos 30 segundos entre una pregunta y otra: la clave gratuita de Gemini tiene un límite por minuto. El chat responde con una tabla y escribe las cifras con punto decimal (S/ 1,674.76). El texto cambia un poco cada vez, pero las cifras deben ser estas:

Pregunta 1, «¿Qué consolas compro en Perú y cuáles importo?»: tabla por modelo y fila Total.

| Modelo | Local (u.) | Costo local | Importación (u.) | Costo importación |
|---|---|---|---|---|
| Changan Star | 13 | S/ 549.77 | 12 | S/ 130.92 |
| Kia Rio | 19 | S/ 834.10 | 18 | S/ 168.84 |
| Toyota Yaris | 6 | S/ 253.50 | 9 | S/ 75.33 |
| Hyundai Accent | 1 | S/ 37.39 | 6 | S/ 31.50 |
| Changan CS35 | 0 | S/ 0.00 | 0 | S/ 0.00 |
| **Total** | **39** | **S/ 1,674.76** | **45** | **S/ 406.59** |

Distingue el sobrecosto de C (39 locales, S/ 1,299.24) del de B (38 locales, S/ 1,267.10). La trimoto está bloqueada.

Pregunta 2, «¿La trimoto puede recoger la compra?»: «no puede, está bloqueada», 380 días y 2,960 km frente a 180 días o 1,500 km, y una tabla con dos alternativas: preventivo S/ 180.00 + transporte externo S/ 25.00 = S/ 205.00, o usar la trimoto sin preventivo (S/ 0.00, con riesgo). Cierra con «Decide el gerente».

Si sale «Gemini no pudo generar la respuesta», esperar un minuto y volver a preguntar. Si dice 381 días, avisar: es la cifra contada hasta hoy y no la del caso.

## Guion de 35 segundos (qué recibe → regla → qué entrega → a quién pasa)

| Tiempo | En pantalla | Qué decir |
|---|---|---|
| 2:20–2:27 | Chat W6 en Odoo con el caso abierto | «W6 recibe de Logística el conteo de 22 consolas y las fechas: Star se agota el 23 y Rio el 26.» |
| 2:27–2:40 | Escribir: **¿Qué consolas compro en Perú y cuáles importo?** | «La regla: en Perú se compra la demanda de 90 días más 15 de reserva, menos el conteo. Resultado: 39 consolas locales por S/ 1 674,76 y 45 importadas por S/ 406,59.» |
| 2:40–2:50 | Escribir: **¿La trimoto puede recoger la compra?** | «La trimoto lleva 380 días y 2 960 km. El preventivo es cada 180 días o 1 500 km, así que queda bloqueada.» |
| 2:50–2:55 | Excepción escalada al gerente | «El agente propone y el gerente decide. El caso pasa a Finanzas.» |

Una idea por frase y la cifra a la vista en pantalla. Si el tramo pasa de 35 segundos, se corta la primera frase.

## Lo que debo dominar (preguntas probables)

**¿Por qué la consola local cuesta 4 a 5 veces más y aun así conviene?**
Ejemplo: Kia Rio cuesta S/ 43,90 en Perú y S/ 9,38 importada, unas 4,7 veces más. Pero el 77 % de las consolas se vende con una pantalla de S/ 605 en promedio, y cada consola que falta pone en riesgo S/ 483 de venta. Pagar unos S/ 34 más protege S/ 483. Además, la importación llega el 16/03/2027 y Star se agota el 23/12: no llega a tiempo.

**¿Cómo salen 39 y 45?**
- Local, por modelo: Rio 19, Star 13, Yaris 6, Accent 1 y CS35 0 (CS35 tiene sobrestock de 240 días).
- Importación: 18, 12, 9, 6 y 0.
- Lo local llega en 3 días y lo importado en 90.

**¿Por qué no se importa todo?**
Porque la importación cubre el siguiente ciclo de 90 días. Star se agota el 23/12 y Rio el 26/12, y sin consola no se instala la pantalla. Por eso se compra en Perú lo que falta antes y se importan 45 para el ciclo siguiente, más barato.

**¿Qué propone el agente y qué decide el gerente?**
- El agente propone las cantidades (39 y 45), bloquea la trimoto y escala la excepción.
- Compras cotiza.
- El gerente aprueba la compra y elige entre hacer el preventivo con transporte externo (S/ 180 + S/ 25 = S/ 205) o arriesgar el vehículo.
- El agente no aprueba, no compra y no mueve stock.

**¿Por qué los 15 días de reserva?**
Para cubrir la demora de la compra local y los errores de conteo. El ERP decía 25 consolas y el conteo físico dio 22.

**¿Por qué se bloquea la trimoto y no solo se advierte?**
Está vencida por los dos criterios, días y kilómetros. Si se avería en diciembre, la compra no llega y se pierde la venta que se quería proteger. Por eso la regla la bloquea y la decisión pasa a una persona.

**¿Qué es simulado?**
Las ventas por modelo, el stock y los km de la trimoto son simulados. Los precios, el catálogo y los cobros son reales. Usar la misma frase que Adrián en el cierre.

## Recorrido completo en 75 segundos (para el turno individual)
1. El 16/12 llega una solicitud de abastecimiento y el orquestador abre el caso.
2. **W4 (Comercial):** demanda de 30 consolas al mes. 5 modelos son el 53 %.
3. **W8 (Logística):** el conteo da 22 y el ERP decía 25 (−3). Star se agota el 23/12 y Rio el 26/12. Hay S/ 14 973 de venta en riesgo. Almacén valida el ajuste.
4. **W6 (Operaciones):** 39 consolas en Perú y 45 importadas. La trimoto queda bloqueada (380 días, 2 960 km). Compras cotiza y el gerente aprueba.
5. **W9 (Finanzas):** −S/ 230 (Yape duplicado y comisión Culqi). Hay S/ 17 000 disponibles: la caja alcanza y el límite es el margen. Finanzas aprueba la corrección.
6. **W7 (CEO):** presenta A, B y C y recomienda B. S/ 1 267,10 de sobrecosto protegen S/ 14 973 de venta. El gerente decide.
7. Las ventas por modelo y el stock son simulados. Los precios y los cobros son reales.
