"""Descarga de reportes generados por la API (Excel y PDF)."""
from services.api_client import api

FORMATOS = {"excel": "xlsx", "pdf": "pdf"}


class ReportesService:
    def reservas(self, formato: str, **filtros) -> bytes:
        """formato: 'excel' o 'pdf'. Filtros: status, desde, hasta, category_id, room_id."""
        if formato not in FORMATOS:
            raise ValueError("Formato de reporte no válido")
        return api.descargar(f"reports/reservations/{formato}", params=filtros)


reportes_service = ReportesService()
