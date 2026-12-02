"""Inicio y cierre de sesión contra la API."""
from models import Usuario
from services.api_client import api


def iniciar_sesion(email: str, password: str) -> tuple[str, Usuario]:
    """POST /login. Devuelve (token, usuario) y deja el token en el cliente."""
    datos = api.post("login", json={"email": email, "password": password})
    token = datos["token"]
    api.token = token
    return token, Usuario.desde_dict(datos["user"])


def cerrar_sesion() -> None:
    """POST /logout: revoca el token en el servidor."""
    try:
        api.post("logout")
    finally:
        api.token = None