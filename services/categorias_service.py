from models import Categoria
from services.base_service import BaseService


class CategoriasService(BaseService):
    ruta = "categories"   # TODO: confirma el nombre real del endpoint
    modelo = Categoria


categorias_service = CategoriasService()
