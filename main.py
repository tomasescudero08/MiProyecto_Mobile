"""Punto de entrada de HotelPro (Flet 1.x)."""
import asyncio

import flet as ft

from models import Usuario
from services import auth_service, cola_offline, conexion, session
from services.api_client import ApiError, NoAutenticadoError, api
from services.categorias_service import categorias_service
from ui.components import confirmar, mostrar_mensaje
from ui.screens.login_screen import construir_login
from ui.screens.register_screen import construir_registro
from ui.shell import montar_app
from ui.theme import tema_claro, tema_oscuro


async def main(page: ft.Page):
    page.title = "HotelPro"
    page.theme = tema_claro()
    page.dark_theme = tema_oscuro()
    page.theme_mode = ft.ThemeMode.DARK

    def cambiar_tema(e=None) -> None:
        oscuro = page.theme_mode == ft.ThemeMode.DARK
        page.theme_mode = ft.ThemeMode.LIGHT if oscuro else ft.ThemeMode.DARK
        page.update()

    async def ir_login() -> None:
        api.token = None
        page.appbar = None
        page.drawer = None
        page.controls.clear()
        page.add(ft.SafeArea(content=construir_login(page, ir_app, ir_registro), expand=True))
        page.update()

    async def ir_registro() -> None:
        page.controls.clear()
        page.add(ft.SafeArea(content=construir_registro(page, ir_app, ir_login), expand=True))
        page.update()

    async def sesion_vencida() -> None:
        """401 en cualquier pantalla: borra la sesión y vuelve al login.

        Se recuerda la pantalla abierta (conexion.estado.pantalla): al iniciar sesión otra vez
        la app vuelve a ella. La copia local no se borra, solo al cerrar sesión.
        """
        await session.borrar()
        await ir_login()
        mostrar_mensaje(page, "Tu sesión venció. Inicia sesión de nuevo.", "alerta")

    async def ir_app(usuario: Usuario) -> None:
        async def salir():
            try:   # revoca el token en el servidor; si falla igual se cierra localmente
                await asyncio.to_thread(auth_service.cerrar_sesion)
            except ApiError:
                pass
            await session.borrar()
            conexion.estado.pantalla = 0     # cierre voluntario: la próxima vez empieza en el Dashboard
            await ir_login()

        async def cerrar_sesion(e=None):
            if cola_offline.contar()[0]:     # antes de salir intenta enviar lo guardado sin conexión
                try:
                    await asyncio.to_thread(cola_offline.sincronizar)
                except ApiError:
                    pass
            por_enviar, con_error = cola_offline.contar()
            if por_enviar or con_error:      # cerrar sesión borra los datos locales
                n = por_enviar + con_error
                confirmar(page, "Acciones sin enviar",
                          f"Tienes {n} acción{'es' if n > 1 else ''} guardada{'s' if n > 1 else ''} "
                          "que no se enviaron. Si cierras sesión se perderán. "
                          "¿Cerrar sesión de todos modos?", salir)
                return
            await salir()

        await montar_app(page, usuario, cerrar_sesion, sesion_vencida, cambiar_tema,
                         indice_inicial=conexion.estado.pantalla)

    # Si hay sesión guardada y el token sigue siendo válido, entra directo.
    guardada = await session.cargar()
    if guardada:
        token, usuario = guardada
        api.token = token
        try:
            await asyncio.to_thread(categorias_service.listar)   # prueba el token
            await ir_app(usuario)
            return
        except NoAutenticadoError:       # token vencido
            await session.borrar()
        except ApiError:                 # sin conexión: deja entrar, ya se avisará luego
            await ir_app(usuario)
            return
    await ir_login()


ft.run(main)
