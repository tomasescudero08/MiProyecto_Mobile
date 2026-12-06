"""Identidad visual de HotelPro: negro, dorado y tonos oscuros elegantes."""
import flet as ft

# Paleta
NEGRO = "#0A0A0B"
CARBON = "#141416"
GRAFITO = "#1D1D20"
ORO = "#C9A227"
ORO_CLARO = "#E3C567"
ORO_OSCURO = "#8A6D1B"
MARFIL = "#F2EDE0"
GRIS_CALIDO = "#9B9484"
CREMA = "#FAF7F0"
BLANCO = "#FFFFFF"
TINTA = "#1A1712"


def tema_oscuro() -> ft.Theme:
    """Negro con dorado (tema principal)."""
    return ft.Theme(
        color_scheme=ft.ColorScheme(
            primary=ORO, on_primary=NEGRO,
            secondary=ORO_OSCURO, on_secondary=MARFIL,
            surface=NEGRO, on_surface=MARFIL,
            error="#CF6679", on_error=NEGRO,
            outline=ORO_OSCURO,
        ),
    )


def tema_claro() -> ft.Theme:
    """Crema con dorado oscuro."""
    return ft.Theme(
        color_scheme=ft.ColorScheme(
            primary=ORO_OSCURO, on_primary=BLANCO,
            secondary=ORO, on_secondary=TINTA,
            surface=CREMA, on_surface=TINTA,
            error="#B3261E", on_error=BLANCO,
            outline="#BFA763",
        ),
    )
