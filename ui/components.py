"""Piezas reutilizables de la interfaz y paleta de colores."""
import flet as ft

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


def poner_error(campo: ft.TextField, mensaje: str | None) -> None:
    """Muestra (o limpia) el error de un campo.

    Si tu versión de Flet no reconoce `error`, cámbialo SOLO aquí (por `error_text`).
    """
    campo.error = mensaje


def mostrar_mensaje(page: ft.Page, texto: str, tipo: str = "info") -> None:
    """SnackBar de color según el tipo: exito, error, alerta o info."""
    color = {"exito": EXITO, "error": ERROR, "alerta": ALERTA}.get(tipo)
    page.show_dialog(ft.SnackBar(ft.Text(texto), bgcolor=color))
