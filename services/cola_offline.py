"""Cola de acciones hechas sin conexión.

Si el usuario crea o cancela una reserva sin internet, la acción se guarda en SQLite y la app la
envía sola, en orden, cuando vuelve la conexión.

Reglas:
- Solo se encolan acciones cuya petición no llegó al servidor (sin internet), así no se duplican.
- Error de red al enviar: la acción sigue en la cola y se reintenta.
- Error de la API (422 cruce de fechas, 403, 404...): la acción queda «con error», con el motivo,
  para que el usuario la vea y la descarte. No se reintenta.
- 401: se detiene el envío y se pide iniciar sesión; la cola se conserva.
"""
import threading
import uuid
from dataclasses import dataclass, field

from services import cache_local, conexion
from services.api_client import (ApiError, NoAutenticadoError, SinConexionError,
                                 ValidacionError, api)

CREAR_RESERVA = "crear_reserva"
CANCELAR_RESERVA = "cancelar_reserva"

MAX_INTENTOS = 3          # fallos del servidor (5xx) antes de dar la acción por fallida
_candado = threading.Lock()   # evita dos envíos al mismo tiempo


@dataclass
class Pendiente:
    id: int
    tipo: str
    metodo: str
    ruta: str
    cuerpo: dict | None
    objetivo: int | None      # id de la reserva afectada (solo al cancelar)
    resumen: str
    estado: str               # pendiente | error
    error: str
    intentos: int
    clave: str = ""          # identifica la acción (encabezado Idempotency-Key)

    @property
    def con_error(self) -> bool:
        return self.estado == "error"


@dataclass
class Resultado:
    enviadas: int = 0
    fallidas: list[tuple[str, str]] = field(default_factory=list)   # (resumen, motivo)
    restantes: int = 0


# ---------- guardar acciones ----------
def encolar_reserva(datos: dict) -> int | None:
    """Guarda la creación de una reserva. Devuelve el id de la acción, o None si no se pudo guardar."""
    resumen = f"Reserva del {datos.get('check_in', '')[:10]} al {datos.get('check_out', '')[:10]}"
    return cache_local.encolar(CREAR_RESERVA, "POST", "reservations", datos, None,
                               resumen, uuid.uuid4().hex)


def encolar_cancelacion(reserva_id: int, rango: str) -> int | None:
    """Guarda la cancelación de una reserva existente (sin duplicarla si ya estaba guardada)."""
    for p in listar():
        if p.tipo == CANCELAR_RESERVA and p.objetivo == reserva_id and not p.con_error:
            return p.id
    return cache_local.encolar(CANCELAR_RESERVA, "PUT", f"reservations/{reserva_id}",
                               {"status": "cancelled"}, reserva_id,
                               f"Cancelación de la reserva del {rango}", uuid.uuid4().hex)


# ---------- consultar ----------
def listar() -> list[Pendiente]:
    return [Pendiente(id=f["id"], tipo=f["tipo"], metodo=f["metodo"], ruta=f["ruta"],
                      cuerpo=f["cuerpo"], objetivo=f["objetivo"], resumen=f["resumen"] or "",
                      estado=f["estado"], error=f["error"] or "", intentos=f["intentos"],
                      clave=f["clave_unica"])
            for f in cache_local.listar_pendientes()]


def contar() -> tuple[int, int]:
    """(acciones por enviar, acciones con error)."""
    todas = listar()
    con_error = sum(1 for p in todas if p.con_error)
    return len(todas) - con_error, con_error


def descartar(id_: int) -> None:
    """El usuario decide no enviar (o quitar de la lista) una acción guardada."""
    cache_local.quitar_pendiente(id_)


def _motivo(ex: ApiError) -> str:
    if isinstance(ex, ValidacionError):
        mensajes = [m for lista in ex.errores.values() for m in lista]
        return " ".join(mensajes) or ex.mensaje
    return ex.mensaje


def _dar_por_fallida(p: Pendiente, motivo: str) -> None:
    """Una reserva nueva rechazada queda a la vista «con error» para que el usuario la descarte.
    Una cancelación rechazada se quita: la lista real de reservas ya muestra su estado."""
    if p.tipo == CANCELAR_RESERVA:
        cache_local.quitar_pendiente(p.id)
    else:
        cache_local.actualizar_pendiente(p.id, estado="error", error=motivo)


# ---------- enviar ----------
def sincronizar() -> Resultado:
    """Envía, en orden, las acciones guardadas. Es bloqueante: llamar con asyncio.to_thread.

    Lanza NoAutenticadoError si el token venció (la cola queda intacta).
    """
    resultado = Resultado()
    if not _candado.acquire(blocking=False):      # ya hay un envío en curso
        resultado.restantes = contar()[0]
        return resultado
    try:
        for p in listar():
            if p.con_error:
                continue
            try:
                api.enviar(p.metodo, p.ruta, json=p.cuerpo, clave=p.clave)
            except NoAutenticadoError:
                raise
            except SinConexionError as ex:
                if ex.sin_red:                    # sigue sin internet: se reintenta luego
                    conexion.marcar_sin_conexion()
                    break
                intentos = p.intentos + 1         # el servidor falló: se reintenta unas veces
                if intentos >= MAX_INTENTOS:
                    _dar_por_fallida(p, "El servidor no pudo procesarla.")
                    resultado.fallidas.append((p.resumen, "El servidor no pudo procesarla."))
                    continue
                cache_local.actualizar_pendiente(p.id, intentos=intentos)
                break
            except ApiError as ex:                # rechazada por la API: no se reintenta
                motivo = _motivo(ex)
                _dar_por_fallida(p, motivo)
                resultado.fallidas.append((p.resumen, motivo))
                continue
            cache_local.quitar_pendiente(p.id)
            conexion.marcar_en_linea()
            resultado.enviadas += 1
        resultado.restantes = contar()[0]
        return resultado
    finally:
        _candado.release()
