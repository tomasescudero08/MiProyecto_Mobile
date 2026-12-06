"""Pantalla para crear una cuenta nueva."""
import asyncio

import flet as ft

from services import auth_service, session
from services.api_client import ApiError, SinConexionError, ValidacionError
from ui.components import (mostrar_mensaje, pantalla_auth, poner_error,
                           tiene_error)
from validators import (validar_confirmacion, validar_email, validar_password,
                        validar_texto)


def construir_registro(page: ft.Page, al_entrar, al_volver) -> ft.Control:
    """`al_entrar(usuario)` navega a la app; `al_volver()` regresa al login (ambas async)."""
    nombre = ft.TextField(label="Nombre", prefix_icon=ft.Icons.PERSON, autofocus=True)
    email = ft.TextField(label="Correo", prefix_icon=ft.Icons.EMAIL,
                         keyboard_type=ft.KeyboardType.EMAIL)
    password = ft.TextField(label="Contraseña", prefix_icon=ft.Icons.LOCK,
                            password=True, can_reveal_password=True)
    confirmacion = ft.TextField(label="Confirmar contraseña", prefix_icon=ft.Icons.LOCK_OUTLINE,
                                password=True, can_reveal_password=True)
    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    boton = ft.Button(content="Crear cuenta", icon=ft.Icons.PERSON_ADD)

    def _ocupado(ocupado: bool) -> None:
        boton.disabled = ocupado
        cargando.visible = ocupado
        page.update()

    async def registrar(e):
        poner_error(nombre, validar_texto(nombre.value, 3, 50))
        poner_error(email, validar_email(email.value))
        poner_error(password, validar_password(password.value, 8))
        poner_error(confirmacion, validar_confirmacion(password.value, confirmacion.value))
        if any(tiene_error(c) for c in (nombre, email, password, confirmacion)):
            page.update()
            return

        _ocupado(True)
        try:
            resultado = await asyncio.to_thread(
                auth_service.registrar, nombre.value.strip(), email.value.strip(),
                password.value, confirmacion.value)
            if resultado:                       # la API devolvió token: entra directo
                token, usuario = resultado
                await session.guardar(token, usuario)
                await al_entrar(usuario)
                return
            mostrar_mensaje(page, "Cuenta creada. Ya puedes iniciar sesión.", "exito")
            await al_volver()
            return
        except ValidacionError as ex:           # 422
            for clave, campo in (("name", nombre), ("email", email), ("password", password)):
                poner_error(campo, " ".join(ex.errores.get(clave, [])) or None)
            if not any(k in ex.errores for k in ("name", "email", "password")):
                mostrar_mensaje(page, ex.mensaje, "error")
        except SinConexionError as ex:
            mostrar_mensaje(page, ex.mensaje, "alerta")
        except ApiError as ex:
            mostrar_mensaje(page, ex.mensaje, "error")
        _ocupado(False)

    async def volver(e):
        await al_volver()

    boton.on_click = registrar
    confirmacion.on_submit = registrar

    return pantalla_auth(page, "Crea tu cuenta", [
        nombre, email, password, confirmacion,
        ft.Row([boton, cargando], alignment=ft.MainAxisAlignment.CENTER),
        ft.TextButton("¿Ya tienes cuenta? Inicia sesión", on_click=volver),
    ])
