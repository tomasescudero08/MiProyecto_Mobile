"""Estructura de la app tras iniciar sesión: barra superior, menú lateral y cuerpo."""
import flet as ft

from models import Usuario
from ui.screens.categorias_screen import construir_categorias
from ui.screens.dashboard_screen import construir_dashboard
from ui.screens.habitaciones_screen import construir_habitaciones
from ui.screens.reservas_screen import construir_reservas

# (título, ícono, ícono seleccionado, constructor de la pantalla)
# Cada constructor devuelve (control, cargar), donde `cargar` es una función async.
MENU = [
    ("Dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD, construir_dashboard),
    ("Categorías", ft.Icons.CATEGORY_OUTLINED, ft.Icons.CATEGORY, construir_categorias),
    ("Habitaciones", ft.Icons.BED_OUTLINED, ft.Icons.BED, construir_habitaciones),
    ("Reservas", ft.Icons.EVENT_NOTE_OUTLINED, ft.Icons.EVENT_NOTE, construir_reservas),
    # Siguientes pasos: regla de negocio, API pública, ...
]


async def montar_app(page: ft.Page, usuario: Usuario, al_cerrar_sesion,
                     al_sesion_vencida, al_cambiar_tema) -> None:
    titulo = ft.Text(weight=ft.FontWeight.BOLD)
    cuerpo = ft.Container(expand=True, padding=16)

    async def navegar(indice: int) -> None:
        nombre, _, _, constructor = MENU[indice]
        titulo.value = nombre
        control, cargar = constructor(page, usuario, al_sesion_vencida)
        cuerpo.content = control
        page.update()
        await cargar()

    async def al_cambiar_destino(e):
        await page.close_drawer()
        await navegar(e.control.selected_index)

    async def abrir_menu(e):
        await page.show_drawer()

    page.drawer = ft.NavigationDrawer(
        selected_index=0,
        on_change=al_cambiar_destino,
        controls=[
            ft.Container(
                padding=16,
                content=ft.Column([
                    ft.Text(usuario.name, size=18, weight=ft.FontWeight.BOLD),
                    ft.Text(f"Rol: {usuario.role}"),
                ]),
            ),
            ft.Divider(),
            *[ft.NavigationDrawerDestination(label=nombre, icon=icono, selected_icon=icono_sel)
              for nombre, icono, icono_sel, _ in MENU],
        ],
    )
    page.appbar = ft.AppBar(
        leading=ft.IconButton(icon=ft.Icons.MENU, tooltip="Menú", on_click=abrir_menu),
        title=titulo,
        actions=[
            ft.IconButton(icon=ft.Icons.BRIGHTNESS_6, tooltip="Cambiar tema",
                          on_click=al_cambiar_tema),
            ft.IconButton(icon=ft.Icons.LOGOUT, tooltip="Cerrar sesión",
                          on_click=al_cerrar_sesion),
        ],
    )
    page.controls.clear()
    page.add(ft.SafeArea(content=cuerpo, expand=True))
    await navegar(0)
