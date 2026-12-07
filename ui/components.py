"""Piezas reutilizables de la interfaz, paleta de colores y manejo de errores."""
import flet as ft

import config

from services.api_client import (ApiError, NoAutenticadoError,
                                 SinConexionError, SinPermisoError)

# Paleta consistente para los estados de la app
EXITO = ft.Colors.GREEN_600
ERROR = ft.Colors.RED_600
ALERTA = ft.Colors.AMBER_700

# Estados propios de las reservas (ajusta a los valores reales de tu API)
COLOR_ESTADO_RESERVA = {
    "pending": ALERTA,
    "confirmed": EXITO,
    "cancelled": ERROR,
}


def poner_error(campo, mensaje: str | None) -> None:
    """Muestra (o limpia) el error de un campo (TextField o Dropdown).

    Según la versión de Flet la propiedad se llama `error_text` o `error`.
    """
    if hasattr(campo, "error_text"):
        campo.error_text = mensaje
    else:
        campo.error = mensaje


def tiene_error(campo) -> bool:
    """True si el campo muestra un error."""
    return bool(getattr(campo, "error_text", None) or getattr(campo, "error", None))


def mostrar_mensaje(page: ft.Page, texto: str, tipo: str = "info") -> None:
    """SnackBar de color según el tipo: exito, error, alerta o info."""
    color = {"exito": EXITO, "error": ERROR, "alerta": ALERTA}.get(tipo)
    page.show_dialog(ft.SnackBar(ft.Text(texto), bgcolor=color))


def confirmar(page: ft.Page, titulo: str, texto: str, al_confirmar) -> None:
    """Dialog de confirmación. `al_confirmar` es una función async."""
    async def aceptar(e):
        page.pop_dialog()
        await al_confirmar()

    page.show_dialog(ft.AlertDialog(
        modal=True,
        title=ft.Text(titulo),
        content=ft.Text(texto),
        actions=[
            ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
            ft.TextButton("Confirmar", on_click=aceptar),
        ],
    ))


async def manejar_error(page: ft.Page, ex: Exception, al_sesion_vencida) -> str:
    """Avisa según el tipo de error y devuelve el mensaje mostrado.

    401 -> vuelve al login; 403 -> aviso de permiso; sin conexión -> aviso.
    """
    if isinstance(ex, NoAutenticadoError):
        await al_sesion_vencida()
        return ex.mensaje
    if isinstance(ex, SinPermisoError):
        mostrar_mensaje(page, ex.mensaje, "alerta")
        return ex.mensaje
    if isinstance(ex, SinConexionError):
        mostrar_mensaje(page, ex.mensaje, "alerta")
        return ex.mensaje
    mensaje = ex.mensaje if isinstance(ex, ApiError) else "Ocurrió un error inesperado."
    mostrar_mensaje(page, mensaje, "error")
    return mensaje


# Estados de reserva: clave de la API -> texto mostrado
# TODO: ajusta a los estados reales de tu API
ESTADOS_RESERVA = {
    "pending": "Pendiente",
    "confirmed": "Confirmada",
    "cancelled": "Cancelada",
}


def elegir_fecha(page: ft.Page, al_elegir, inicial=None) -> None:
    """Abre el DatePicker de Flet. `al_elegir(date)` recibe la fecha elegida."""
    from datetime import date, datetime

    def cambio(e):
        valor = e.control.value
        if valor:
            al_elegir(valor.date() if isinstance(valor, datetime) else valor)

    selector = ft.DatePicker(
        first_date=datetime(2020, 1, 1),
        last_date=datetime(2100, 12, 31),
        on_change=cambio,
    )
    if inicial:
        selector.value = datetime(inicial.year, inicial.month, inicial.day)
    page.show_dialog(selector)


# ---------- dinero ----------
# La API guarda los montos en pesos (COP); la app los muestra en dólares (USD).
MONEDA = "USD"


def a_usd(valor_api: float) -> float:
    """Monto de la API (COP) -> dólares."""
    return valor_api / config.TASA_COP_USD


def a_api(valor_usd: float) -> int:
    """Dólares escritos en un formulario -> monto que se guarda en la API (COP)."""
    return round(valor_usd * config.TASA_COP_USD)


def dinero(valor_api: float) -> str:
    """180000 (COP en la API) -> 'US$45.00'."""
    return f"US${a_usd(valor_api):,.2f}"


def dinero_corto(valor_api: float) -> str:
    """Para ejes de gráficos: 'US$1.5M', 'US$300k', 'US$45'."""
    valor = a_usd(valor_api)
    if valor >= 1_000_000:
        return f"US${valor / 1_000_000:.1f}M"
    if valor >= 1_000:
        return f"US${valor / 1_000:.0f}k"
    return f"US${valor:.0f}"


# ---------- identidad visual ----------
from ui.theme import BLANCO, CARBON, GRAFITO, GRIS_CALIDO, ORO, ORO_OSCURO  # noqa: E402

FUENTE_TITULOS = "Georgia"   # serif elegante; si no existe en el dispositivo usa la de sistema


def logo(tamano: int = 28) -> ft.Control:
    """Logo HOTEL + PRO (PRO en dorado y cursiva). El color de HOTEL sigue el tema."""
    return ft.Row(
        [
            ft.Text("HOTEL", size=tamano, font_family=FUENTE_TITULOS),
            ft.Text("PRO", size=tamano, font_family=FUENTE_TITULOS, italic=True, color=ORO),
        ],
        spacing=0, tight=True,
    )


def titulo_seccion(texto: str) -> ft.Control:
    """Título con una línea dorada debajo."""
    return ft.Column(
        [
            ft.Text(texto, size=20, weight=ft.FontWeight.BOLD, font_family=FUENTE_TITULOS),
            ft.Container(width=48, height=2, bgcolor=ORO),
        ],
        spacing=4, tight=True,
    )


def estilo_tabla(tabla: ft.DataTable) -> None:
    """Encabezados dorados y divisiones finas."""
    tabla.heading_text_style = ft.TextStyle(color=ORO, weight=ft.FontWeight.BOLD)
    tabla.divider_thickness = 0.5


def pantalla_auth(page: ft.Page, subtitulo: str, controles: list) -> ft.Control:
    """Tarjeta centrada con logo, para login y registro."""
    oscuro = page.theme_mode == ft.ThemeMode.DARK
    tarjeta = ft.Container(
        width=400,
        bgcolor=GRAFITO if oscuro else BLANCO,
        border_radius=14,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Column(
            [
                ft.Container(height=4, bgcolor=ORO),
                ft.Container(
                    padding=28,
                    content=ft.Column(
                        [
                            logo(44),
                            ft.Text("HOSPEDAJE DE LUJO",
                                    style=ft.TextStyle(size=11, color=GRIS_CALIDO, letter_spacing=3)),
                            ft.Container(width=60, height=1, bgcolor=ORO_OSCURO),
                            ft.Text(subtitulo, size=16),
                            ft.Container(height=4),
                            *controles,
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                ),
            ],
            spacing=0,
        ),
    )
    return ft.Column(
        [tarjeta, ft.Text("© HotelPro", size=11, color=GRIS_CALIDO)],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=16,
    )


def avisar_cruce(page: ft.Page, ex) -> bool:
    """Aviso visual de la regla de negocio: la habitación ya está reservada en esas fechas.
    Devuelve True si el error 422 era un cruce y se mostró el aviso."""
    mensajes = [m for m in ex.errores.get("check_in", []) if "no está disponible" in m]
    if not mensajes:
        return False
    page.show_dialog(ft.AlertDialog(
        modal=True,
        title=ft.Row([ft.Icon(ft.Icons.EVENT_BUSY, color=ERROR),
                      ft.Text("Habitación no disponible")], spacing=10),
        content=ft.Text(mensajes[0] + "\n\nElige otras fechas u otra habitación."),
        actions=[ft.Button(content="Entendido", on_click=lambda e: page.pop_dialog())],
    ))
    return True
