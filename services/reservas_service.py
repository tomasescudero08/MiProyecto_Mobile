from models import Reserva
from services.base_service import BaseService


class ReservasService(BaseService):
    ruta = "reservations"  # TODO: confirma el nombre real del endpoint
    modelo = Reserva


reservas_service = ReservasService()
