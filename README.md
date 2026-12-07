# HotelPro Móvil

Aplicación móvil de **HotelPro** (hospedaje de lujo) hecha con **Python y Flet**. Es la versión móvil de la
plataforma web: no tiene base de datos propia, todo se lee y se guarda a través de la **API v1** del proyecto
Laravel. Lo que se crea en la app se ve en la web, y lo que se crea en la web se ve en la app.

## Funcionalidades

- **Sesión:** inicio de sesión, registro de cuenta y cierre de sesión (revoca el token en el servidor). La sesión
  se conserva al cerrar y volver a abrir la app mientras el token sea válido.
- **Roles:** el *administrador* crea, edita y elimina; el *cliente* consulta, reserva, reprograma y cancela sus
  propias reservas.
- **Categorías:** listado ordenable con búsqueda y paginación; CRUD para el administrador.
- **Habitaciones:** tarjetas con foto, etiqueta, calificación, precio y capacidad; ventana de detalles, foto
  ampliada y botón para reservar; filtros por título y categoría; CRUD para el administrador.
- **Reservas:** historial en tabla con filtros (texto, estado y rango de fechas) enviados a la API, orden,
  paginación y formulario con `DatePicker`.
- **Dashboard:** indicadores, `BarChart` (reservas por mes), `PieChart` (por categoría), `LineChart` (tendencia de
  ingresos) y últimas reservas.
- **Ajustes:** cambio de tema claro/oscuro, cierre de sesión, nombre y versión de la app.
- **Manejo de errores:** 401 vuelve al inicio de sesión, 403 muestra un aviso, 422 muestra el error de cada campo y
  la falta de conexión permite reintentar sin cerrar la app.

## Estructura

```
main.py                  Punto de entrada
config.py                URL base de la API y configuración general
models.py                Clases de datos (Usuario, Categoria, Habitacion, Reserva)
validators.py            Validaciones de campos
services/
  api_client.py          Cliente HTTP central (URL, token Bearer y manejo de errores)
  base_service.py        CRUD genérico con filtros y paginación
  auth_service.py        Login, registro y logout
  session.py             Token guardado en el dispositivo
  categorias_service.py, habitaciones_service.py, reservas_service.py
ui/
  theme.py               Paleta negro y dorado, temas claro y oscuro
  components.py          Componentes reutilizables, logo y formato de dinero
  shell.py               Barra superior y menú lateral
  screens/               login, registro, dashboard, categorías, habitaciones, reservas, ajustes
```

## Instalación

Requisitos: Python 3.10 o superior.

```bash
git clone <URL-DEL-REPOSITORIO>
cd <carpeta-del-proyecto>

python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

## Configuración de la URL de la API

Abre `config.py` y cambia la URL base (sin barra final):

```python
API_BASE_URL = "https://TU-DOMINIO.com/api/v1"
```

Para desarrollar con la API local usa `http://127.0.0.1:8000/api/v1` (solo funciona en el mismo equipo). Los montos
se guardan en pesos en la API y la app los muestra en dólares con la tasa `TASA_COP_USD` de `config.py`.

> No guardes tokens ni credenciales en el repositorio. La sesión se almacena en el dispositivo en tiempo de
> ejecución, no en el código.

## Ejecución

```bash
flet run main.py
```

## Endpoints de la API que consume

| Recurso | Endpoints |
|---|---|
| Sesión | `POST /login`, `POST /register`, `POST /logout` |
| Categorías | `GET/POST /categories`, `PUT/DELETE /categories/{id}` |
| Habitaciones | `GET/POST /rooms`, `PUT/DELETE /rooms/{id}` |
| Reservas | `GET/POST /reservations`, `PUT/DELETE /reservations/{id}` |

Todas las peticiones protegidas envían `Authorization: Bearer <token>`.

## Tecnologías

Python, Flet 1.x, flet-charts, requests y la API REST (Laravel) del proyecto HotelPro.