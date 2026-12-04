"""Validaciones de datos. Cada función devuelve un mensaje de error o None si es válido.

La validación de la app no reemplaza la de la API: los errores 422 también se muestran.
"""
import re

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Letras (con tildes y ñ), números, espacios y signos básicos.
_TEXTO = re.compile(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9\s.,\-]+$")


def validar_email(valor: str | None) -> str | None:
    valor = (valor or "").strip()
    if not valor:
        return "El correo es obligatorio."
    if not _EMAIL.match(valor):
        return "Escribe un correo válido (nombre@dominio.com)."
    return None


def validar_password(valor: str | None, minimo: int = 6) -> str | None:
    if not valor:
        return "La contraseña es obligatoria."
    if len(valor) < minimo:
        return f"La contraseña debe tener al menos {minimo} caracteres."
    return None


def validar_texto(valor: str | None, minimo: int = 3, maximo: int = 100,
                  obligatorio: bool = True) -> str | None:
    valor = (valor or "").strip()
    if not valor:
        return "Este campo es obligatorio." if obligatorio else None
    if len(valor) < minimo:
        return f"Escribe al menos {minimo} caracteres."
    if len(valor) > maximo:
        return f"Máximo {maximo} caracteres."
    if not _TEXTO.match(valor):
        return "No uses caracteres especiales."
    return None


def validar_numero(valor: str | None, minimo: float | None = None,
                   maximo: float | None = None) -> str | None:
    valor = (valor or "").strip()
    if not valor:
        return "Este campo es obligatorio."
    try:
        numero = float(valor)
    except ValueError:
        return "Solo se permiten números."
    if minimo is not None and numero < minimo:
        return f"El valor mínimo es {minimo:g}."
    if maximo is not None and numero > maximo:
        return f"El valor máximo es {maximo:g}."
    return None


def validar_entero(valor: str | None, minimo: int | None = None,
                   maximo: int | None = None) -> str | None:
    error = validar_numero(valor, minimo, maximo)
    if error:
        return error
    if not (valor or "").strip().isdigit():
        return "Debe ser un número entero."
    return None
