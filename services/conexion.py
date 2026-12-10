"""Estado de la conexión con la API (lo lee la interfaz para mostrar el indicador)."""
from datetime import datetime

from services import cache_local


class _Estado:
    en_linea: bool = True
    ultima_sync: float | None = None   # última vez que se descargaron datos del servidor
    pantalla: int = 0                  # pantalla abierta, para volver a ella tras renovar la sesión


estado = _Estado()


def marcar_en_linea(sincronizo: bool = True) -> None:
    import time
    estado.en_linea = True
    if sincronizo:
        estado.ultima_sync = time.time()


def marcar_sin_conexion() -> None:
    estado.en_linea = False


def ultima_sincronizacion() -> float | None:
    """Última sincronización de esta sesión o, si aún no hubo, la de la copia local."""
    return estado.ultima_sync or cache_local.ultima_sincronizacion()


def formato(marca: float | None) -> str:
    return datetime.fromtimestamp(marca).strftime("%d/%m/%Y %H:%M") if marca else "—"
