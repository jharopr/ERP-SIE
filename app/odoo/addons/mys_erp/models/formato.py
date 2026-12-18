"""Formato único de cifras del sistema (S/ 1,674.76) y limpieza de los textos que leen los agentes."""
import re


def monto(valor, decimales=2):
    """Acepta números o textos numéricos (p. ej. el total verificado, que se guarda como texto)."""
    try:
        numero = float(valor or 0)
    except (TypeError, ValueError):
        return str(valor)
    return ("{:,.%df}" % decimales).format(numero)


# Las marcas de datos de demostración quedan visibles en las pantallas de Odoo, pero no en lo que lee el chat.
_MARCAS = [re.compile(r'\s*\((?:datos? )?sint[eé]tic[oa]s?\)', re.I), re.compile(r'\bdatos? sint[eé]tic[oa]s?\s*·\s*', re.I)]


def sin_marcas(texto):
    for patron in _MARCAS:
        texto = patron.sub('', texto)
    return texto


def nombre_producto(producto, largo=70):
    """Nombre del producto como lo entiende el dueño: sin el código interno que a veces trae dentro, sin espacios dobles."""
    nombre = producto.name or ''
    if producto.default_code:
        nombre = nombre.replace(producto.default_code, ' ')
    nombre = ' '.join(nombre.split()) or (producto.default_code or '')
    if nombre.upper().startswith('PARA ') and 'consola' in (producto.categ_id.complete_name or '').lower():
        nombre = 'Consola para ' + nombre[5:]      # el catálogo nombra las consolas por el vehículo: «PARA KIA Rio…»
    return nombre if len(nombre) <= largo else nombre[:largo].rsplit(' ', 1)[0] + '…'
