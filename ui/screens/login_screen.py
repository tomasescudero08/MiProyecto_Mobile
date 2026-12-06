"""Pantalla de inicio de sesión."""
import asyncio

import flet as ft

from services import auth_service, session
from services.api_client import (ApiError, NoAutenticadoError,
                                 SinConexionError, ValidacionError)
from ui.components import (mostrar_mensaje, pantalla_auth, poner_error,
                           tiene_error)
from validators import validar_email, validar_password


def construir_login(page: ft.Page, al_entrar, al_registrarse) -> ft.Control:
    """`al_entrar(usuario)` y `al_registrarse()` son funciones async de navegación."""
    email = ft.TextField(label="Correo", prefix_icon=ft.Icons.EMAIL,
                         keyboard_type=ft.KeyboardType.EMAIL, autofocus=True)
    password = ft.TextField(label="Contraseña", prefix_icon=ft.Icons.LOCK,
                            password=True, can_reveal_password=True)
    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    boton = ft.Button(content="Iniciar sesión", icon=ft.Icons.LOGIN)

    def _ocupado(ocupado: bool) -> None:
        boton.disabled = ocupado
        cargando.visible = ocupado
        page.update()

    async def entrar(e):
        poner_error(email, validar_email(email.value))
        poner_error(password, validar_password(password.value))
        if tiene_error(email) or tiene_error(password):
            page.update()
            return

        _ocupado(True)
        try:
            # requests es bloqueante: se ejecuta en un hilo para no congelar la UI
            token, usuario = await asyncio.to_thread(
                auth_service.iniciar_sesion, email.value.strip(), password.value)
            await session.guardar(token, usuario)
            await al_entrar(usuario)
            return
        except ValidacionError as ex:               # 422
            poner_error(email, " ".join(ex.errores.get("email", [])) or None)
            poner_error(password, " ".join(ex.errores.get("password", [])) or None)
            if not ex.errores:
                mostrar_mensaje(page, ex.mensaje, "error")
        except NoAutenticadoError:                  # 401 en el login = datos incorrectos
            mostrar_mensaje(page, "Correo o contraseña incorrectos.", "error")
        except SinConexionError as ex:              # el mismo botón sirve para reintentar
            mostrar_mensaje(page, ex.mensaje, "alerta")
        except ApiError as ex:
            mostrar_mensaje(page, ex.mensaje, "error")
        _ocupado(False)

    boton.on_click = entrar
    password.on_submit = entrar

    return pantalla_auth(page, "Inicia sesión para continuar", [
        email,
        password,
        ft.Row([boton, cargando], alignment=ft.MainAxisAlignment.CENTER),
        ft.TextButton("¿No tienes cuenta? Regístrate",
                      on_click=lambda e: page.run_task(al_registrarse)),
    ])
