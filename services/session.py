"""Guarda, lee y borra la sesión (token + usuario) en el dispositivo."""
import dataclasses
import json

import flet as ft

import config
from models import Usuario

_USER_KEY = config.TOKEN_KEY + "_user"


async def guardar(token: str, usuario: Usuario) -> None:
    prefs = ft.SharedPreferences()
    await prefs.set(config.TOKEN_KEY, token)
    await prefs.set(_USER_KEY, json.dumps(dataclasses.asdict(usuario)))


async def cargar() -> tuple[str, Usuario] | None:
    """Devuelve (token, usuario) si hay sesión guardada; si no, None."""
    prefs = ft.SharedPreferences()
    token = await prefs.get(config.TOKEN_KEY)
    datos = await prefs.get(_USER_KEY)
    if not token or not datos:
        return None
    try:
        return token, Usuario.desde_dict(json.loads(datos))
    except (ValueError, KeyError):
        return None


async def borrar() -> None:
    prefs = ft.SharedPreferences()
    await prefs.remove(config.TOKEN_KEY)
    await prefs.remove(_USER_KEY)
