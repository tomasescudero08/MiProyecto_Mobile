from models import Habitacion
from services.base_service import BaseService


class HabitacionesService(BaseService):
    ruta = "rooms"        # TODO: confirma el nombre real del endpoint
    modelo = Habitacion


habitaciones_service = HabitacionesService()
