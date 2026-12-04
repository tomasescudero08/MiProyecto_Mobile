"""Dashboard provisional. Se completa en un paso posterior."""
import flet as ft

from models import Usuario


def construir_dashboard(page: ft.Page, usuario: Usuario, al_sesion_vencida):
    control = ft.Column(
        [
            ft.Text(f"Hola, {usuario.name}", size=22, weight=ft.FontWeight.BOLD),
            ft.Text("Aquí irán los indicadores, gráficos y últimas reservas."),
        ],
        spacing=12,
    )

    async def cargar():
        pass

    return control, cargar
