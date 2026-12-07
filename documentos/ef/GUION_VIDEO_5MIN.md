# Guion del video · 5 minutos · GE703_EF_Video_G7_MYS.mp4

**Antes de grabar:**
- Hacer el respaldo con `python scripts/backup.py`.
- Abrir cuatro ventanas de incógnito, una por usuario: `gerente`, `almacen01`, `contador01` y `vendedor01`.
- Ventanas de Chrome a 1280 de ancho y zoom del 90 %.
- Grabar con OBS o la grabación de pantalla de Windows (Win+Alt+R).
- Tener lista la página **Caso integrado** (CASO-2026-001, etapa Comercial).
- Preparar el CSV del extracto: una línea con la referencia de la factura que salga en el paso 4.

| Tiempo | En pantalla | Qué se dice (resumen) |
|---|---|---|
| **0:00–0:20** | Diapositiva de portada: MYS Hermanos, La 50 (Independencia), almacén en Carabayllo | «Importaciones MYS Hermanos importa y vende audio para autos y lo instala en dos tiendas de La 50, con almacén en Carabayllo. Reparte con una trimoto propia.» |
| **0:20–0:45** | Diapositiva del problema: la trimoto lleva cerca de un año sin preventivo (dato de la PC3); sin entrega aceptada no hay factura y sin factura no hay cobro | «Un equipo descuidado no solo es un tema de mantenimiento: retrasa la entrega, la factura y el cobro.» |
| **0:45–1:00** | Página Caso integrado: venta S00002, 7 RAD-10X, S/ 3 640, a domicilio en Los Olivos | «Evento inicial: se confirma la venta S00002. Resultado esperado: entregar a tiempo, facturar con constancia y cobrar conciliado, con la decisión humana registrada.» |
| **1:00–1:40** | Botón «Avanzar con el orquestador». Se ven los pasos 2 a 6 | «El orquestador sigue su tabla de ruta. El Agente Comercial recibe la venta y aplica su regla: pedido confirmado, cliente con documento y descuento de 0 %, que cumple. Abastecimiento ve 7 de 7 reservadas en A-01-1 y sugiere a Compras reponer 13, una decisión de Compras. Mantenimiento recibe la trimoto: 370 días sin preventivo, cuando el máximo es 180. La bloquea y escala la excepción.» |
| **1:40–2:20** | Gerente → Excepciones → EXC-…: escribe el motivo y pulsa Aprobar. Vuelta al caso | «Aquí decide una persona, no el agente: hacer el preventivo hoy y despachar por inDrive, a un costo estimado de S/ 25. Con esa decisión el orquestador continúa solo: Mantenimiento autoriza el despacho por tercero y Logística espera la constancia.» |
| **2:20–2:50** | `almacen01`: «Registrar entrega por tercero». Paso de Logística en verde | «Almacén registra quién entregó y cuándo. Esa es la constancia de entrega. El evento de entrega reactiva al orquestador, que pasa el caso a Finanzas.» |
| **2:50–3:30** | `contador01`: «Emitir factura». Se abre el PDF F001 (diseño MYS, IGV, QR) | «Regla de Finanzas: solo se factura lo entregado. Como hay constancia, la factura está lista y Contabilidad la emite: base S/ 3 084,75 más IGV S/ 555,25 da S/ 3 640,00, a 30 días. Nace la cuenta por cobrar en la 12. Como contraste, la venta S00001, sin entrega, tiene la factura bloqueada.» |
| **3:30–4:00** | Registrar el cobro e importar y conciliar el extracto. El caso pasa a CEO | «Cuando el banco abona con la referencia F001-…, el agente de cobro lo concilia: la cuenta por cobrar queda en cero y el banco 104 se actualiza. Un abono sin referencia no se aplica: se escala.» |
| **4:00–4:40** | Tarjeta del Agente CEO en el caso y, opcional, la burbuja del Agente CEO (abajo a la derecha) con la sugerencia «¿Cómo va el CASO-2026-001?» | «El CEO consolida el caso: ingreso de S/ 3 084,75 sin IGV, costo y transporte tercero, margen y tiempos. La excepción quedó aprobada con motivo. Su recomendación es aprobar un plan preventivo para la trimoto, cada 90 días o 1 500 km.» |
| **4:40–5:00** | Libro Diario o Balance con «✓ cuadra» y la tabla de evidencias | «La evidencia está en la bitácora del caso, la factura, los asientos y el extracto. La decisión que queda en manos del gerente es aprobar el plan y su presupuesto. Los proveedores, el banco, el kilometraje y los costos son sintéticos.» |

**Consejos:**
- Hablar sobre la acción, no leer pantallas.
- Si algo falla, cortar y retomar desde el respaldo.
- Cuidar que el video no pase de 5:00.
