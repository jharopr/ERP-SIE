# Gemelo digital del local

Menú **Gemelo digital 3D** en Odoo (Almacén, Compras y Gerencia). Es el local de dos pisos en 3D, con el stock de Odoo, actualizado cada 30 segundos.

## Por qué es un gemelo y no solo un dibujo

Un dibujo 3D muestra cómo es el lugar. El gemelo además **lee los datos reales del sistema, calcula con ellos y permite probar un cambio antes de hacerlo**.

| Pestaña | Pregunta que responde |
|---|---|
| Estado | ¿Qué hay en cada pila, cuánto espacio queda y qué está mal ubicado? |
| Recojo | ¿En qué orden recojo estas entregas y cuánto camino? |
| Mejora | ¿Cómo convendría reacomodar el almacén? |
| «Simular cambio» (clic en una pila) | ¿Y si muevo este producto a otro sitio: cabe, y cuánto camino ahorro? |

También hay un buscador (*¿dónde está el bass pro nano?*) y capas de color por ocupación, rotación y antigüedad. Nada de esto mueve stock: lo decide y valida Almacén.

## Dónde está cada cosa y por qué

| Zona | Lugar | Qué se guarda | Motivo |
|---|---|---|---|
| A | Piso 1, junto al despacho (2,5 a 11 m) | Lo que más rota | Se recoge sin subir la escalera |
| B | Piso 2, primeras pilas (19 a 22 m) | Rotación media | Lo primero al llegar arriba |
| C | Piso 2, lado izquierdo, centro y cuarto Pioneer (23 a 28 m) | Lo que menos rota y lo voluminoso | Hay espacio y se visita poco |

En las fotos no hay estanterías, hay cajas apiladas. Por eso en `C-09-3`, `09` es la pila y `3` la altura en ella.

## Qué encontró

- El espacio está al 75 %: el piso 1 al 19 % y el piso 2 al 87 %. **Arriba está casi lleno y abajo hay sitio.**
- 9 ubicaciones tienen registrado más volumen del que cabe, y 6 productos no tienen ubicación.
- Reacomodar dejaría 0 ubicaciones excedidas. La caminata casi no baja (de 484 a 475 m en 90 días) y habría que mover 148 de 163 productos. **La ganancia es de espacio y orden, no de tiempo.**

El stock y las ventas son datos de demostración, así que estas cifras muestran el método, no la situación real de MYS.

## Qué es real y qué es estimado

| Dato | Origen |
|---|---|
| Dos pisos, salas, puertas, ventanas, columnas, forma de apilar | Fotos y video del local |
| Frente izquierdo del piso 2 lleno y sin tablero | Indicación del grupo |
| Tamaño de las cajas | Leído en sus etiquetas |
| Ancho (8 m), fondo (14 m) y alturas | **Estimado** |
| Posición de la escalera | **Supuesta:** no aparece en las fotos ni en el video |
| Que la sala de la segunda foto esté en el piso 1 | **Deducido** por su puerta y sus ventanas a la calle |

**Para volverlo exacto:** medir con wincha el ancho, el fondo y la altura de cada piso, y ubicar la escalera. Se cambian en `gemelo/plano_local.py` y se regenera todo.

## Cómo está hecho

El proyecto de referencia del estadio genera el modelo en Blender con un programa, no a mano. Aquí se siguió la misma idea.

```mermaid
flowchart LR
  F[Fotos y video] --> P[plano_local.py · medidas, pilas y pasillos]
  P --> B[Blender] --> M[Modelo 3D · 1 MB]
  P --> O[Odoo · capacidad y caminos]
  M --> V[Visor en Odoo]
  O --> V
```

Las medidas están en un solo archivo: el dibujo y los cálculos no se pueden contradecir. El camino se calcula con Dijkstra sobre los pasillos y la escalera.

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b -P gemelo/construir_blender.py -- --sin-vistas
python scripts/actualizar_odoo.py
docker compose up -d
```

Sin `--sin-vistas` también genera las 7 imágenes de `gemelo/renders/`, útiles para el informe y el video.
