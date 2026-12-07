"""Ajustes: cuenta, tema claro/oscuro, cierre de sesión y datos de la app."""
import flet as ft

import config
from models import Usuario
from ui.components import confirmar, logo, titulo_seccion
from ui.theme import BLANCO, GRAFITO, GRIS_CALIDO, ORO

# Si no están en config.py, se usan estos valores.
NOMBRE = getattr(config, "APP_NOMBRE", "HotelPro")
VERSION = getattr(config, "APP_VERSION", "1.0.0")


def construir_ajustes(page: ft.Page, usuario: Usuario, al_sesion_vencida,
                      al_cerrar_sesion=None, al_cambiar_tema=None):
    """`al_cerrar_sesion` es async y `al_cambiar_tema` es una función normal (las da el shell)."""
    cuerpo = ft.Column(spacing=16)

    def seccion(titulo: str, controles: list) -> ft.Control:
        oscuro = page.theme_mode == ft.ThemeMode.DARK
        return ft.Container(
            width=520, padding=20, border_radius=12,
            bgcolor=GRAFITO if oscuro else BLANCO,
            content=ft.Column([
                ft.Text(titulo.upper(), style=ft.TextStyle(
                    size=11, color=ORO, letter_spacing=2, weight=ft.FontWeight.BOLD)),
                *controles,
            ], spacing=10),
        )

    def cambiar_tema(e):
        if al_cambiar_tema:
            al_cambiar_tema()
        dibujar()          # se vuelve a dibujar para que las tarjetas tomen los colores del tema

    def pedir_cierre(e):
        if al_cerrar_sesion:
            confirmar(page, "Cerrar sesión", "¿Quieres cerrar tu sesión en este dispositivo?",
                      al_cerrar_sesion)

    def dibujar(actualizar: bool = True) -> None:
        oscuro = page.theme_mode == ft.ThemeMode.DARK
        cuerpo.controls = [
            seccion("Cuenta", [ft.Row([
                ft.Icon(ft.Icons.ACCOUNT_CIRCLE, size=44, color=ORO),
                ft.Column([
                    ft.Text(usuario.name, size=18, weight=ft.FontWeight.BOLD),
                    ft.Text(usuario.email, size=12, color=GRIS_CALIDO),
                    ft.Text(usuario.role.capitalize(), size=12, color=ORO),
                ], spacing=2),
            ], spacing=14)]),
            seccion("Apariencia", [
                ft.Text("Elige entre el tema oscuro (negro y dorado) y el claro (crema).",
                        size=13),
                ft.Button(
                    content="Cambiar a tema claro" if oscuro else "Cambiar a tema oscuro",
                    icon=ft.Icons.LIGHT_MODE if oscuro else ft.Icons.DARK_MODE,
                    on_click=cambiar_tema),
            ]),
            seccion("Sesión", [
                ft.Text("Al cerrar sesión se revoca tu acceso en este dispositivo.", size=13),
                ft.OutlinedButton(content="Cerrar sesión", icon=ft.Icons.LOGOUT,
                                  on_click=pedir_cierre),
            ]),
            seccion("Acerca de", [
                logo(30),
                ft.Text(f"{NOMBRE} · aplicación móvil"),
                ft.Text(f"Versión {VERSION}", weight=ft.FontWeight.BOLD),
                ft.Text(f"Servidor: {config.API_BASE_URL}", size=11, color=GRIS_CALIDO),
                ft.Text("© 2026 HotelPro", size=11, color=GRIS_CALIDO),
            ]),
        ]
        if actualizar:
            page.update()

    dibujar(actualizar=False)

    control = ft.Column(
        [ft.Container(height=8), titulo_seccion("Ajustes"), cuerpo],
        scroll=ft.ScrollMode.AUTO, expand=True, spacing=16,
    )

    async def cargar():
        pass

    return control, cargar
