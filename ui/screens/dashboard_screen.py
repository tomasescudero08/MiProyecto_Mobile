"""Dashboard provisional: confirma que el login funciona. Se completa después."""
import flet as ft

from models import Usuario


def construir_dashboard(page: ft.Page, usuario: Usuario, al_cerrar_sesion,
                        al_cambiar_tema) -> ft.Control:
    return ft.Column(
        [
            ft.Row([
                ft.Text("Dashboard", size=28, weight=ft.FontWeight.BOLD),
                ft.Row([
                    ft.IconButton(ft.Icons.BRIGHTNESS_6, tooltip="Cambiar tema",
                                  on_click=al_cambiar_tema),
                    ft.IconButton(ft.Icons.LOGOUT, tooltip="Cerrar sesión",
                                  on_click=al_cerrar_sesion),
                ]),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Text(f"Hola, {usuario.name}"),
            ft.Text(f"Rol: {usuario.role}"),
        ],
        expand=True,
        spacing=12,
    )
