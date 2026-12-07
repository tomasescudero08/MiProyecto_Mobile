from models import Conflicto
from services.base_service import BaseService


class ConflictosService(BaseService):
    ruta = "reservation-conflicts"
    modelo = Conflicto


conflictos_service = ConflictosService()
