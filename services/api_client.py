"""Cliente HTTP central: URL base, encabezados, token y manejo de errores."""
import requests

import config
from services import cache_local, conexion


class ApiError(Exception):
    """Error genérico de la API."""

    def __init__(self, mensaje: str, status: int | None = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status = status


class NoAutenticadoError(ApiError):
    """401: token inválido o vencido -> llevar al inicio de sesión."""


class SinPermisoError(ApiError):
    """403: el rol no tiene permiso -> mostrar aviso."""


class ValidacionError(ApiError):
    """422: errores de validación por campo."""

    def __init__(self, mensaje: str, errores: dict):
        super().__init__(mensaje, 422)
        self.errores = errores  # {"campo": ["mensaje", ...]}


class SinConexionError(ApiError):
    """Sin internet o servidor caído -> permitir reintentar.

    `sin_red` es True solo cuando la petición ni siquiera llegó al servidor (sin internet).
    Solo en ese caso es seguro guardar la acción y reenviarla después sin riesgo de duplicarla.
    """

    def __init__(self, mensaje: str, sin_red: bool = False):
        super().__init__(mensaje)
        self.sin_red = sin_red


class ApiClient:
    def __init__(self):
        self.token: str | None = None

    def _headers(self) -> dict:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    @staticmethod
    def _lanzar_error(resp) -> None:
        """Convierte una respuesta con error en la excepción que corresponde."""
        try:
            datos = resp.json()
        except ValueError:
            datos = {}
        mensaje = datos.get("message", "Error del servidor") if isinstance(datos, dict) else "Error del servidor"
        if resp.status_code == 401:
            raise NoAutenticadoError("Tu sesión venció. Inicia sesión de nuevo.", 401)
        if resp.status_code == 403:
            raise SinPermisoError("No tienes permiso para esta acción.", 403)
        if resp.status_code == 422:
            raise ValidacionError(mensaje, datos.get("errors", {}) if isinstance(datos, dict) else {})
        if resp.status_code >= 500:
            raise SinConexionError("El servidor no está disponible. Intenta de nuevo.")
        raise ApiError(mensaje, resp.status_code)

    def _request(self, metodo: str, ruta: str, params=None, json=None, clave: str | None = None):
        url = f"{config.API_BASE_URL}/{ruta.lstrip('/')}"
        headers = self._headers()
        if clave:   # identifica la acción: el servidor puede usarla para no repetirla
            headers["Idempotency-Key"] = clave
        try:
            resp = requests.request(
                metodo, url, headers=headers,
                params=params, json=json, timeout=config.TIMEOUT,
            )
        except requests.ConnectionError:      # incluye no poder conectar: la petición no salió
            raise SinConexionError("No hay conexión con el servidor. Intenta de nuevo.", sin_red=True)
        except requests.Timeout:              # el servidor pudo haberla recibido
            raise SinConexionError("El servidor tardó demasiado en responder. Intenta de nuevo.")

        if resp.status_code == 204:
            return None
        if resp.ok:
            try:
                return resp.json()
            except ValueError:
                return {}
        self._lanzar_error(resp)

    def descargar(self, ruta: str, params=None) -> bytes:
        """GET que devuelve el contenido de un archivo (Excel, PDF...). Los errores se tratan igual."""
        url = f"{config.API_BASE_URL}/{ruta.lstrip('/')}"
        headers = self._headers()
        headers.pop("Content-Type", None)
        try:
            resp = requests.get(url, headers=headers, params=params,
                                timeout=max(config.TIMEOUT, 60))   # generar el reporte puede tardar
        except (requests.ConnectionError, requests.Timeout):
            raise SinConexionError("No hay conexión con el servidor. Intenta de nuevo.")
        if resp.ok:
            return resp.content
        self._lanzar_error(resp)

    def get(self, ruta, params=None):
        """GET con copia local: guarda cada respuesta y, sin conexión, devuelve la última guardada."""
        consulta = cache_local.clave(ruta, params)
        try:
            datos = self._request("GET", ruta, params=params)
        except SinConexionError:
            conexion.marcar_sin_conexion()
            guardada = cache_local.leer(consulta)
            if guardada is None:
                raise SinConexionError(
                    "Sin conexión y esta consulta aún no tiene datos guardados.")
            return guardada[0]
        cache_local.guardar(consulta, datos)
        conexion.marcar_en_linea()
        return datos

    def ping(self) -> None:
        """Comprueba si hay conexión (sin contar como sincronización). Lanza SinConexionError."""
        try:
            self._request("GET", "me")
        except SinConexionError:
            conexion.marcar_sin_conexion()
            raise
        conexion.marcar_en_linea(sincronizo=False)

    def enviar(self, metodo: str, ruta: str, json=None, clave: str | None = None):
        """Envía una acción guardada (cola sin conexión) con su clave de identificación."""
        return self._request(metodo, ruta, json=json, clave=clave)

    def post(self, ruta, json=None):
        return self._request("POST", ruta, json=json)

    def put(self, ruta, json=None):
        return self._request("PUT", ruta, json=json)

    def delete(self, ruta):
        return self._request("DELETE", ruta)


# Instancia única que usan todos los servicios.
api = ApiClient()
