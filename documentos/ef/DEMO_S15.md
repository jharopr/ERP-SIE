> **Archivo histórico de S15.** Para el examen final de consolas, consultar [el guion actualizado](GUION_VIDEO_5MIN.md) y [la guía de revisión](GUIA_CARPETA_AGENTES.md).

# Demostración S15 · 8 minutos + 3 de preguntas · G7 MYS

**Decisión que apoya el agente:** ¿se puede emitir la factura de esta venta? (Agente de Finanzas · facturación).
**Quién decide:** Contabilidad (`contador01`) emite la factura. El agente solo declara si está lista o bloqueada.
**Conexión con el negocio:** sin entrega aceptada no hay factura; sin factura no corre el plazo de cobro, y eso mueve la caja proyectada.

## Roles sugeridos
| Rol | Integrante |
|---|---|
| Coordinación | … |
| Explicación del proceso | … |
| Ejecución del agente | … |
| Verificación de datos | … |
| Evidencia | … |

## Caso normal (CASO-2026-001 · venta S00002)
1. Dato fuente:
   - despacho WH/OUT/00002 validado, con quién lo entregó y cuándo;
   - transporte por tercero autorizado por el gerente en la excepción EXC-…
2. Como `contador01`, abrir la **burbuja del Agente de Operaciones** (abajo a la derecha, en cualquier pantalla de Finanzas) y preguntar: «¿Ya se puede facturar la S00002?». La pregunta ya aparece como sugerencia.
3. **Esperado:** LISTA PARA EMITIR. **Observado:** lo que responde el agente (herramienta `factura_lista`), contrastado con el paso de Finanzas en el caso.
4. Contabilidad pulsa **Emitir factura** y se obtiene la F001-… (S/ 3 640,00). El paso queda en verde con la evidencia.

## Excepción (CASO-2026-002 · venta S00001)
1. **Condición que cambia:** el despacho de S00001 no tiene constancia de entrega (recojo en tienda pendiente).
2. Preguntar: «¿Ya se puede facturar la S00001?».
3. **Esperado:** BLOQUEADA, porque falta la constancia de entrega. **Control:** el botón «Emitir factura» no aparece en el caso. La persona que actúa es Almacén, que debe validar la salida cuando el cliente recoja.
4. **Variante de banco:** el depósito de S/ 1 250,00 sin referencia del extracto no se aplica. Está en la excepción BANCO_SIN_IDENTIFICAR y lo resuelve Contabilidad.

## Evidencia y reproducción
- Bitácora: la página **Caso integrado** (pasos con lo que recibió el agente, la regla y el resultado) y la pestaña Recorrido del caso.
- Versión: `mys_erp` 18.0.5.0.0 · prompt o-1.1 (W6) · compuerta `/ops/factura`.
- Pasos para repetir: `python scripts/iniciar.py` y luego `python scripts/seed_caso_final.py --reiniciar` (si no hubo entrega).
- Respaldo: captura del recorrido en `documentos/ef/evidencias/recorrido_CASO-2026-001.txt`.
