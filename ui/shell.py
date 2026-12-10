"""Estructura de la app tras iniciar sesión: barra superior, menú lateral y cuerpo."""
import flet as ft

from models import Usuario
from ui.components import logo
from ui.theme import GRIS_CALIDO, ORO, ORO_OSCURO
from ui.screens.ajustes_screen import construir_ajustes
from ui.screens.categorias_screen import construir_categorias
from ui.screens.conflictos_screen import construir_conflictos
from ui.screens.dashboard_screen import construir_dashboard
from ui.screens.habitaciones_screen import construir_habitaciones
from ui.screens.reportes_screen import construir_reportes
from ui.screens.reservas_screen import construir_reservas

# (título, ícono, ícono seleccionado, constructor de la pantalla)
# Cada constructor devuelve (control, cargar), donde `cargar` es una función async.
MENU = [
    ("Dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD, construir_dashboard),
    ("Categorías", ft.Icons.CATEGORY_OUTLINED, ft.Icons.CATEGORY, construir_categorias),
    ("Habitaciones", ft.Icons.BED_OUTLINED, ft.Icons.BED, construir_habitaciones),
    ("Reservas", ft.Icons.EVENT_NOTE_OUTLINED, ft.Icons.EVENT_NOTE, construir_reservas),
    ("Historial de cruces", ft.Icons.EVENT_BUSY_OUTLINED, ft.Icons.EVENT_BUSY, construir_conflictos),
    ("Reportes", ft.Icons.ASSESSMENT_OUTLINED, ft.Icons.ASSESSMENT, construir_reportes),
    ("Ajustes", ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS, construir_ajustes),
    # Siguientes pasos: regla de negocio, API pública, ...
]


async def montar_app(page: ft.Page, usuario: Usuario, al_cerrar_sesion,
                     al_sesion_vencida, al_cambiar_tema) -> None:
    # El cliente solo ve sus propias reservas (lo filtra la API), por eso el nombre cambia.
    menu = [("Mis reservas" if nombre == "Reservas" and not usuario.es_admin else nombre,
             icono, icono_sel, constructor)
            for nombre, icono, icono_sel, constructor in MENU
            # El historial de cruces es solo para administradores.
            if usuario.es_admin or constructor is not construir_conflictos]
    titulo = ft.Text(weight=ft.FontWeight.BOLD, color=ORO, size=16)
    cuerpo = ft.Container(expand=True, padding=16)

    async def navegar(indice: int, **extra) -> None:
        nombre, _, _, constructor = menu[indice]
        titulo.value = nombre
        if constructor is construir_habitaciones:
            extra["al_reservar"] = reservar_habitacion
        elif constructor is construir_ajustes:
            extra["al_cerrar_sesion"] = al_cerrar_sesion
            extra["al_cambiar_tema"] = al_cambiar_tema
        control, cargar = constructor(page, usuario, al_sesion_vencida, **extra)
        cuerpo.content = control
        page.update()
        await cargar()

    async def reservar_habitacion(habitacion) -> None:
        """Desde una habitación: abre Reservas con el formulario listo."""
        indice = next(i for i, (_, _, _, c) in enumerate(menu) if c is construir_reservas)
        page.drawer.selected_index = indice
        await navegar(indice, habitacion_inicial=habitacion)

    async def al_cambiar_destino(e):
        await page.close_drawer()
        await navegar(e.control.selected_index)

    async def abrir_menu(e):
        await page.show_drawer()

    page.drawer = ft.NavigationDrawer(
        selected_index=0,
        indicator_color=ORO_OSCURO,
        on_change=al_cambiar_destino,
        controls=[
            ft.Container(
                padding=20,
                content=ft.Column([
                    logo(30),
                    ft.Text("HOSPEDAJE DE LUJO",
                            style=ft.TextStyle(size=10, color=GRIS_CALIDO, letter_spacing=3)),
                    ft.Container(height=10),
                    ft.Row([ft.Icon(ft.Icons.ACCOUNT_CIRCLE, color=ORO),
                            ft.Column([
                                ft.Text(usuario.name, weight=ft.FontWeight.BOLD),
                                ft.Text(usuario.role.capitalize(), size=12, color=ORO),
                            ], spacing=0)], spacing=10),
                ], spacing=4),
            ),
            ft.Divider(color=ORO_OSCURO),
            *[ft.NavigationDrawerDestination(label=nombre, icon=icono, selected_icon=icono_sel)
              for nombre, icono, icono_sel, _ in menu],
        ],
    )
    page.appbar = ft.AppBar(
        leading=ft.IconButton(icon=ft.Icons.MENU, tooltip="Menú", on_click=abrir_menu),
        title=ft.Row([logo(22), ft.Container(width=1, height=18, bgcolor=ORO_OSCURO), titulo],
                     spacing=12),
        actions=[
            ft.IconButton(icon=ft.Icons.BRIGHTNESS_6, tooltip="Cambiar tema",
                          on_click=al_cambiar_tema),
            ft.IconButton(icon=ft.Icons.LOGOUT, tooltip="Cerrar sesión",
                          on_click=al_cerrar_sesion),
        ],
    )
    page.controls.clear()
    page.add(ft.SafeArea(
        content=ft.Column([ft.Divider(height=1, color=ORO_OSCURO), cuerpo], spacing=0, expand=True),
        expand=True))
    await navegar(0)
