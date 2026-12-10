"""Inicio y cierre de sesión contra la API."""
from models import Usuario
from services import cache_local
from services.api_client import api


def iniciar_sesion(email: str, password: str) -> tuple[str, Usuario]:
    """POST /login. Devuelve (token, usuario) y deja el token en el cliente."""
    datos = api.post("login", json={"email": email, "password": password})
    token = datos["token"]
    api.token = token
    usuario = Usuario.desde_dict(datos["user"])
    cache_local.preparar_para_usuario(usuario.id)   # descarta la copia de otra persona
    return token, usuario


def cerrar_sesion() -> None:
    """POST /logout: revoca el token en el servidor y borra los datos locales."""
    try:
        api.post("logout")
    finally:
        api.token = None
        cache_local.borrar_todo()


def registrar(nombre: str, email: str, password: str, confirmacion: str):
    """POST /register. Si la API devuelve token y usuario (como el login), inicia sesión
    directamente y devuelve (token, usuario); si no, devuelve None.

    TODO: confirma la ruta y los campos con tu routes/api.php y tu controlador.
    """
    datos = api.post("register", json={
        "name": nombre,
        "email": email,
        "password": password,
        "password_confirmation": confirmacion,
    })
    if isinstance(datos, dict) and datos.get("token") and datos.get("user"):
        api.token = datos["token"]
        usuario = Usuario.desde_dict(datos["user"])
        cache_local.preparar_para_usuario(usuario.id)
        return datos["token"], usuario
    return None
