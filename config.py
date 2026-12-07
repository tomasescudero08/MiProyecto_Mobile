"""Configuración general de la aplicación.

La URL base de la API vive SOLO aquí. Ninguna pantalla debe repetirla.
"""

# Para desarrollar en tu PC (la app de escritorio de Flet sí alcanza localhost):
API_BASE_URL = "https://www.miproyecto.website/api/v1/login"

# TODO: antes de entregar, cambia por la URL de la API EN PRODUCCIÓN
# (la actividad exige consumir la API desplegada, sin barra final):
# API_BASE_URL = "https://TU-DOMINIO.com/api/v1"

# Segundos máximos de espera por cada petición.
TIMEOUT = 15

# Registros por página en los listados.
PER_PAGE = 10

# Clave con la que se guarda el token en el dispositivo.
TOKEN_KEY = "hotelpro_token"

TASA_COP_USD = 4000

APP_NOMBRE = "HotelPro"
APP_VERSION = "1.0.0"