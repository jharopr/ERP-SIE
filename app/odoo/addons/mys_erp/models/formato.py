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
