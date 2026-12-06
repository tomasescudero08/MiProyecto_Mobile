"""CRUD genérico para no repetir código en cada entidad."""
from services.api_client import api
import config


class BaseService:
    ruta = ""      # p. ej. "categories"
    modelo = None  # clase de models.py

    def listar(self, **filtros):
        """GET con filtros y paginación. Devuelve (lista_de_modelos, meta)."""
        params = {"per_page": config.PER_PAGE, **{k: v for k, v in filtros.items() if v not in (None, "")}}
        datos = api.get(self.ruta, params=params)
        items = datos.get("data", datos) if isinstance(datos, dict) else datos
        meta = datos.get("meta", {}) if isinstance(datos, dict) else {}
        return [self.modelo.desde_dict(i) for i in items], meta

    def obtener(self, id_):
        datos = api.get(f"{self.ruta}/{id_}")
        return self.modelo.desde_dict(datos.get("data", datos))

    def crear(self, datos: dict):
        return api.post(self.ruta, json=datos)

    def actualizar(self, id_, datos: dict):
        return api.put(f"{self.ruta}/{id_}", json=datos)

    def eliminar(self, id_):
        return api.delete(f"{self.ruta}/{id_}")

    def todas(self, max_paginas: int = 10, **filtros):
        """Recorre todas las páginas (50 por página, el máximo de la API). Devuelve una lista."""
        items, pagina = [], 1
        while pagina <= max_paginas:
            lote, meta = self.listar(page=pagina, per_page=50, **filtros)
            items.extend(lote)
            if pagina >= meta.get("last_page", 1):
                break
            pagina += 1
        return items
