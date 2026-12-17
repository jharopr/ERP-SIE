# Guía de la carpeta de agentes · GE703 · Examen final · G7 Importaciones MYS Hermanos

**Caso integrado:** CASO-2026-001 · pedido de 7 autorradios RAD-10X (venta S00002) con entrega a domicilio desde La 50 (Independencia) hasta Los Olivos.

**Archivos relacionados:** `GE703_EF_Video_G7_MYS.mp4` · `GE703_EF_Informe_G7_MYS.pdf` · `GE703_EF_Agentes_G7_MYS.zip`

## 1. Qué hay en la carpeta

| Elemento | Dónde está | Qué es |
|---|---|---|
| **Orquestador** | `app/odoo/addons/mys_erp/models/orquestador.py` | Tabla de ruta y motor por eventos. Llama a cada agente, guarda cada paso y se detiene cuando una regla exige a una persona |
| Agente Comercial | `orquestador.py` (`_agente_comercial`) + chat n8n `W4_odoo_integrado.json` + compuerta (motor R01–R12) | Valida el pedido: confirmado, cliente identificado, descuento ≤ 5 % o aprobado |
| Agente de Abastecimiento y Almacén | `_agente_abastecimiento` + `scm_reposicion.py`, `scm_compras.py`, `scm_almacen.py` | Comprueba la reserva y la ubicación, y sugiere reponer (lo decide Compras) |
| Agente de Mantenimiento | `_agente_mantenimiento` + `mantenimiento.py` (módulo Mantenimiento de Odoo) | Aplica la regla de disponibilidad del vehículo: preventivo vencido u orden correctiva abierta |
| Agente de Logística | `_agente_logistica` + `scm_despacho.py` (Dijkstra y rutas) | Exige la constancia de entrega (POD): con vehículo propio, por hoja de ruta; con tercero, la registra Almacén |
| Agente de Finanzas (facturación) | `_agente_factura` + `fin_contabilidad.py` | Una factura solo está lista si hay entrega aceptada; si no, queda bloqueada. F001 o B001, con IGV incluido |
| Agente de Finanzas (cobro) | `_agente_cobro` + `fin_tesoreria.py` | Un abono se aplica si coinciden monto y referencia; si no tiene referencia, se escala |
| **Agente CEO** | `_agente_ceo` (cálculo) + chat n8n `W7_agente_ceo.json` (redacta para el gerente) | Ingreso, costo, margen, tiempos, excepciones y decisión recomendada |
| Agente de operaciones (chat) | `app/agente-sie/n8n/workflows/W6_agente_operaciones.json` | Consulta en lenguaje natural reposición, compras, mantenimiento, rutas, caja, factura y caso |
| Prompts de los agentes de IA | `app/agente-sie/n8n/prompts/` | `system_prompt_agente.md` (comercial), `system_prompt_operaciones.md`, `system_prompt_ceo.md` |
| Compuerta (API de solo lectura) | `app/agente-sie/compuerta/app/operaciones.py` | Endpoints `/ops/*` que usan los agentes de IA; nunca escriben en Odoo |
| Encargos y reconocimiento de nombres | `app/agente-sie/compuerta/app/encargos.py`, `entender.py`, `sin_ia.py` | Un objetivo en varios pasos, hablar sin códigos y respaldo por reglas si falla la IA |
| Gemelo digital 3D | `app/gemelo/`, `models/gemelo.py`, `static/src/gemelo.js` | Local de dos pisos con el stock de Odoo, recorridos y simulación. Ver `app/docs/GEMELO_DIGITAL.md` |
| Análisis del sistema | `app/docs/ANALISIS_SISTEMA.md` | Chatbot y agente, arquitectura, rapidez, puntos débiles y crecimiento |
| Datos de prueba | `app/odoo/seed_operaciones.py`, `app/odoo/seed_caso_final.py` | Escenario sintético reproducible: proveedores, compras, ventas, equipos de la PC3 y casos |
| Pruebas | `app/odoo/pruebas/`, `app/agente-sie/compuerta/tests/` | 7 pruebas de algoritmos y 86 de la compuerta |
| Evidencias | `documentos/ef/evidencias/` | Recorrido completo del caso de referencia (`recorrido_CASO-2026-001.txt`), factura en PDF y capturas |
| Documentación | `app/docs/PC4_OPERACIONES_FINANZAS.md`, `documentos/ef/` | Procesos, reglas, datos sintéticos, guion del video y de la demo |

## 2. Caso y datos de prueba

- **Caso del video: CASO-2026-001.**
  - Venta S00002: 7 RAD-10X por S/ 3 640,00 con IGV, entrega a domicilio en Los Olivos y pago a 30 días.
  - Vehículo: trimoto ACT-TRI-01, con el preventivo vencido (370 días desde el último servicio; el máximo es 180).
- **Caso de contraste: CASO-2026-002.** Venta S00001 con recojo en tienda. Sirve para mostrar una factura **bloqueada** por falta de entrega aceptada.
- **Datos sintéticos:** proveedores y sus RUC, compras, extracto bancario, kilometraje, fechas y costos de mantenimiento, costo del transporte tercero (S/ 25) e historial para aprender. Ver la sección 7 del informe.
- **Hechos declarados por el propietario (PC3):** las sedes en La 50 y Carabayllo, la trimoto sin preventivo en un año y las fuentes 7POWER.
- **Escenarios de práctica (opcionales, sintéticos):** `python scripts/seed_practica.py` respalda la base y agrega cuatro ventas a domicilio para ver la capacidad de la trimoto y las rutas, un equipo por vencer y otro en reparación. Se vuelve al estado del caso con `python scripts/restaurar.py backups/<carpeta>`. Casos y preguntas por agente: `GUIA_ESTUDIO_AGENTES.md`.
- **Chats de los agentes:** aparecen como burbuja abajo a la derecha de cada pantalla, con el agente que corresponde a esa pantalla y al rol.

## 3. Cómo revisar el caso (unos 10 minutos)

1. Requisitos: Docker Desktop, Python 3.10 o superior y la carpeta `app/`. Ejecutar `python scripts/iniciar.py` y abrir http://localhost:8088.
2. Entrar como `gerente` (la contraseña es igual al usuario) y abrir **Caso integrado** en el menú lateral.
3. Pulsar **Avanzar con el orquestador**. Los agentes Comercial y de Abastecimiento cumplen; Mantenimiento bloquea la trimoto y crea la excepción **MANTENIMIENTO_VENCIDO**.
4. En **Excepciones**, abrir la excepción, escribir el motivo y pulsar **Aprobar**. El orquestador continúa solo y autoriza el despacho por tercero.
5. Entrar como `almacen01` y pulsar **Registrar entrega por tercero** en el caso. Esa es la constancia de entrega.
6. Entrar como `contador01`:
   - pulsar **Emitir factura** (F001, IGV incluido);
   - registrar el cobro desde la factura;
   - en **Conciliación bancaria**, importar el extracto con la referencia de la factura y pulsar **Conciliar**.
7. Volver al caso: Finanzas concilia el cobro, el CEO publica su resumen y el caso se cierra.
8. Opcional: cerrar el preventivo de la trimoto en **Equipos y mantenimiento**. La trimoto vuelve a estar disponible.

Para repetir la demostración:
- **Si aún no se registró la entrega**, basta con `python scripts/seed_caso_final.py --reiniciar`.
- **Si ya se registró**, hay que restaurar el respaldo previo con `scripts/backup.py`.

## 4. Requisitos y acceso

- Plataforma: Odoo 18 Community, n8n 2.46, FastAPI (compuerta), PostgreSQL 16 y nginx, todos en Docker.
- No se incluyen contraseñas privadas. `scripts/configurar.py` genera un `.env` local nuevo, con usuarios de demostración cuya contraseña es igual al usuario.
- La clave de Gemini (`GEMINI_API_KEY`) solo es necesaria para los chats de IA (W4, W6 y W7). **El orquestador y los agentes de proceso funcionan sin IA.**

## 5. Limitaciones de revisión

- **Se ejecuta de verdad en Odoo:** las reglas, el orquestador, los asientos, la factura, la conciliación y el mantenimiento.
- **Es simulado:**
  - el transportista tercero (inDrive): solo se registra la constancia;
  - el envío a SUNAT: la factura es una representación impresa simulada;
  - el banco: el extracto es un CSV sintético.
- **Los chats de IA** dependen de la cuota de Gemini. Si se agota, el sistema sigue funcionando y los chats lo avisan.
- **El costo del RAD-10X** viene del catálogo académico (costo bajo), por eso el margen del caso es alto. Está declarado como limitación.
