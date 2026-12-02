"""Clases de datos de las entidades de HotelPro.

TODO: ajusta los campos a los que devuelve tu API (revisa un JSON real).
"""
from dataclasses import dataclass


@dataclass
class Categoria:
    id: int
    name: str
    description: str = ""

    @classmethod
    def desde_dict(cls, d: dict) -> "Categoria":
        return cls(id=d["id"], name=d.get("name", ""), description=d.get("description") or "")


@dataclass
class Habitacion:
    id: int
    number: str
    category_id: int | None = None
    price: float = 0.0
    capacity: int = 0
    status: str = ""

    @classmethod
    def desde_dict(cls, d: dict) -> "Habitacion":
        return cls(
            id=d["id"],
            number=str(d.get("number", d.get("name", ""))),
            category_id=d.get("category_id"),
            price=float(d.get("price", 0) or 0),
            capacity=int(d.get("capacity", 0) or 0),
            status=d.get("status", ""),
        )


@dataclass
class Reserva:
    id: int
    room_id: int | None = None
    guest: str = ""
    check_in: str = ""    # formato YYYY-MM-DD
    check_out: str = ""
    status: str = ""
    total: float = 0.0

    @classmethod
    def desde_dict(cls, d: dict) -> "Reserva":
        return cls(
            id=d["id"],
            room_id=d.get("room_id"),
            guest=d.get("guest_name", d.get("guest", "")),
            check_in=d.get("check_in", ""),
            check_out=d.get("check_out", ""),
            status=d.get("status", ""),
            total=float(d.get("total", 0) or 0),
        )
