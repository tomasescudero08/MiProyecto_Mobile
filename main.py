"""Punto de entrada de HotelPro (Flet 1.x)."""
import asyncio

import flet as ft

from models import Usuario
from services import auth_service, session
from services.api_client import ApiError, NoAutenticadoError, api
from services.reservas_service import reservas_service
from ui.components import mostrar_mensaje
from ui.screens.dashboard_screen import construir_dashboard
from ui.screens.login_screen import construir_login


async def main(page: ft.Page):
    page.title = "HotelPro"
    page.padding = 20
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.AMBER_700)
    page.theme_mode = ft.ThemeMode.DARK

    def mostrar(control: ft.Control) -> None:
        page.controls.clear()
        page.add(ft.SafeArea(control, expand=True))
        page.update()

    def cambiar_tema(e=None) -> None:
        oscuro = page.theme_mode == ft.ThemeMode.DARK
        page.theme_mode = ft.ThemeMode.LIGHT if oscuro else ft.ThemeMode.DARK
        page.update()

    async def ir_login() -> None:
        api.token = None
        mostrar(construir_login(page, ir_dashboard))

    async def ir_dashboard(usuario: Usuario) -> None:
        async def cerrar_sesion(e=None):
            try:   # revoca el token en el servidor; si falla igual se cierra localmente
                await asyncio.to_thread(auth_service.cerrar_sesion)
            except ApiError:
                pass
            await session.borrar()
            await ir_login()

        mostrar(construir_dashboard(page, usuario, cerrar_sesion, cambiar_tema))

    # Si hay sesión guardada y el token sigue siendo válido, entra directo.
    guardada = await session.cargar()
    if guardada:
        token, usuario = guardada
        api.token = token
        try:
            await asyncio.to_thread(reservas_service.listar)   # prueba el token
            await ir_dashboard(usuario)
            return
        except NoAutenticadoError:       # token vencido
            await session.borrar()
        except ApiError:                 # sin conexión: deja entrar, ya se avisará luego
            await ir_dashboard(usuario)
            return
    await ir_login()


ft.run(main)
