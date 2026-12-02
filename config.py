"""Configuración general de la aplicación.

La URL base de la API vive SOLO aquí. Ninguna pantalla debe repetirla.
"""

# TODO: cambia por la URL de tu API en producción (sin barra final).
API_BASE_URL = "https://TU-DOMINIO.com/api/v1"

# Segundos máximos de espera por cada petición.
TIMEOUT = 15

# Registros por página en los listados.
PER_PAGE = 10

# Clave con la que se guarda el token en el dispositivo.
TOKEN_KEY = "hotelpro_token"
