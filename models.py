"""Clases de datos de las entidades de HotelPro (según el JSON real de la API)."""
from dataclasses import dataclass


@dataclass
class Usuario:
    id: int
    name: str
    email: str
    role: str = "cliente"
    is_admin: bool = False

    @property
    def es_admin(self) -> bool:
        return self.is_admin or self.role == "admin"

    @classmethod
    def desde_dict(cls, d: dict) -> "Usuario":
        return cls(
            id=d["id"],
            name=d.get("name", ""),
            email=d.get("email", ""),
            role=d.get("role", "cliente"),
            is_admin=bool(d.get("is_admin", False)),
        )


@dataclass
class Categoria:
    id: int
    name: str
    slug: str = ""
    price: float | None = None   # precio por noche; puede ser null

    @classmethod
    def desde_dict(cls, d: dict) -> "Categoria":
        precio = d.get("price")
        return cls(
            id=d["id"],
            name=d.get("name", ""),
            slug=d.get("slug") or "",
            price=float(precio) if precio is not None else None,
        )


@dataclass
class Habitacion:
    id: int
    title: str
    slug: str = ""
    badge_tag: str = ""
    short_description: str = ""
    category_id: int | None = None
    description: str = ""
    price_per_night: float = 0.0
    capacity: int = 0
    rating: float = 0.0
    is_active: bool = True
    image_url: str | None = None

    @classmethod
    def desde_dict(cls, d: dict) -> "Habitacion":
        return cls(
            id=d["id"],
            title=d.get("title", ""),
            slug=d.get("slug") or "",
            badge_tag=d.get("badge_tag") or "",
            short_description=d.get("short_description") or "",
            category_id=d.get("category_id"),
            description=d.get("description") or "",
            price_per_night=float(d.get("price_per_night") or 0),
            capacity=int(d.get("capacity") or 0),
            rating=float(d.get("rating") or 0),
            is_active=bool(d.get("is_active", True)),
            image_url=d.get("image_url"),
        )


@dataclass
class Reserva:
    id: int
    room_id: int | None = None
    room: Habitacion | None = None
    user_id: int | None = None
    customer_name: str = ""
    customer_email: str = ""
    customer_phone: str = ""
    check_in: str = ""        # YYYY-MM-DD
    check_out: str = ""
    total_price: float = 0.0
    status: str = "pending"
    special_requests: str = ""
    departamento_origen: str = ""
    ciudad_origen: str = ""
    created_at: str = ""

    @classmethod
    def desde_dict(cls, d: dict) -> "Reserva":
        room = d.get("room")
        return cls(
            id=d["id"],
            room_id=d.get("room_id"),
            room=Habitacion.desde_dict(room) if room else None,
            user_id=d.get("user_id"),
            customer_name=d.get("customer_name") or "",
            customer_email=d.get("customer_email") or "",
            customer_phone=d.get("customer_phone") or "",
            check_in=d.get("check_in") or "",
            check_out=d.get("check_out") or "",
            total_price=float(d.get("total_price") or 0),
            status=d.get("status") or "pending",
            special_requests=d.get("special_requests") or "",
            departamento_origen=d.get("departamento_origen") or "",
            ciudad_origen=d.get("ciudad_origen") or "",
            created_at=d.get("created_at") or "",
        )


@dataclass
class Conflicto:
    """Intento rechazado por cruce de fechas (historial de la regla de negocio)."""
    id: int
    action: str = "create"          # create | update
    room_id: int | None = None
    room_title: str = ""
    check_in: str = ""
    check_out: str = ""
    conflicting_check_in: str = ""
    conflicting_check_out: str = ""
    user_name: str = ""
    created_at: str = ""

    @classmethod
    def desde_dict(cls, d: dict) -> "Conflicto":
        return cls(
            id=d["id"],
            action=d.get("action") or "create",
            room_id=d.get("room_id"),
            room_title=d.get("room_title") or "",
            check_in=d.get("check_in") or "",
            check_out=d.get("check_out") or "",
            conflicting_check_in=d.get("conflicting_check_in") or "",
            conflicting_check_out=d.get("conflicting_check_out") or "",
            user_name=d.get("user_name") or "",
            created_at=d.get("created_at") or "",
        )
