"""Inicio y cierre de sesión contra la API."""
from services.api_client import api


def iniciar_sesion(email: str, password: str) -> dict:
    """POST /login. Devuelve el JSON de la API y deja el token en el cliente.

    TODO: ajusta las claves según la respuesta real de tu API
    (por ejemplo 'token' o 'access_token', y 'user').
    """
    datos = api.post("login", json={"email": email, "password": password})
    api.token = datos.get("token") or datos.get("access_token")
    return datos


def cerrar_sesion() -> None:
    """POST /logout: revoca el token en el servidor."""
    try:
        api.post("logout")
    finally:
        api.token = None
