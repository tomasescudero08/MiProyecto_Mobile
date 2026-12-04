"""Piezas reutilizables de la interfaz, paleta de colores y manejo de errores."""
import flet as ft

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
