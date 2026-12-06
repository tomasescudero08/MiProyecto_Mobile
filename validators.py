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


def validar_telefono(valor: str | None, obligatorio: bool = False) -> str | None:
    valor = (valor or "").strip()
    if not valor:
        return "El teléfono es obligatorio." if obligatorio else None
    if not re.fullmatch(r"\+?[0-9\s\-]{7,15}", valor):
        return "Escribe un teléfono válido (7 a 15 dígitos)."
    return None


def validar_fechas(entrada: str | None, salida: str | None,
                   permitir_pasado: bool = False) -> tuple[str | None, str | None]:
    """Devuelve (error_entrada, error_salida). Las fechas vienen como YYYY-MM-DD."""
    from datetime import date
    if not entrada:
        return "Selecciona la fecha de entrada.", None
    if not salida:
        return None, "Selecciona la fecha de salida."
    f_in, f_out = date.fromisoformat(entrada), date.fromisoformat(salida)
    if not permitir_pasado and f_in < date.today():
        return "La entrada no puede ser en el pasado.", None
    if f_out <= f_in:
        return None, "La salida debe ser posterior a la entrada."
    return None, None


def validar_url(valor: str | None) -> str | None:
    """URL opcional: vacía es válida."""
    valor = (valor or "").strip()
    if not valor:
        return None
    if not re.match(r"^https?://[^\s]+\.[^\s]+$", valor):
        return "Escribe una URL válida (https://...)."
    return None


def generar_slug(texto: str) -> str:
    """'Habitación Estándar' -> 'habitacion-estandar'."""
    import unicodedata
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def validar_confirmacion(password: str | None, confirmacion: str | None) -> str | None:
    if not confirmacion:
        return "Confirma la contraseña."
    if password != confirmacion:
        return "Las contraseñas no coinciden."
    return None
