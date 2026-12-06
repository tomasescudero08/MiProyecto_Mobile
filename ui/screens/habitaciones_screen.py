"""Habitaciones en tarjetas: foto, etiqueta, calificación, precio, «Ver detalles» y «Reservar».
El admin además puede crear, editar y eliminar."""
import asyncio

import flet as ft

from models import Habitacion, Usuario
from services.api_client import ValidacionError
from services.categorias_service import categorias_service
from services.habitaciones_service import habitaciones_service
from ui.components import (FUENTE_TITULOS, a_api, a_usd, confirmar, dinero,
                           manejar_error, mostrar_mensaje, poner_error, tiene_error)
from ui.theme import BLANCO, CARBON, GRAFITO, GRIS_CALIDO, NEGRO, ORO, ORO_OSCURO
from validators import validar_entero, validar_numero, validar_texto, validar_url

# En Flet 1.x el enum de ajuste de imagen puede llamarse BoxFit o ImageFit.
_AJUSTE = getattr(ft, "BoxFit", None) or getattr(ft, "ImageFit")
FIT_COVER, FIT_CONTAIN = _AJUSTE.COVER, _AJUSTE.CONTAIN

POR_PAGINA = 9
ANCHO_TARJETA = 340


def _largo(valor: str | None, minimo: int, maximo: int, obligatorio: bool = True) -> str | None:
    """Validación de longitud para textos libres (descripciones), sin restringir signos."""
    valor = (valor or "").strip()
    if not valor:
        return "Este campo es obligatorio." if obligatorio else None
    if len(valor) < minimo:
        return f"Escribe al menos {minimo} caracteres."
    if len(valor) > maximo:
        return f"Máximo {maximo} caracteres."
    return None


def _placeholder(alto: int, ancho: int | None) -> ft.Control:
    return ft.Container(
        height=alto, width=ancho, bgcolor=CARBON,
        content=ft.Column([ft.Icon(ft.Icons.HOTEL, size=48, color=ORO_OSCURO)],
                          alignment=ft.MainAxisAlignment.CENTER,
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER),
    )


def _imagen(h: Habitacion, alto: int, ancho: int | None = None, ajuste=FIT_COVER) -> ft.Control:
    if not h.image_url:
        return _placeholder(alto, ancho)
    try:
        return ft.Image(src=h.image_url, height=alto, width=ancho, fit=ajuste,
                        error_content=_placeholder(alto, ancho))
    except TypeError:   # versión sin error_content
        return ft.Image(src=h.image_url, height=alto, width=ancho, fit=ajuste)


def _estrellas(valor: float) -> ft.Control:
    llenas = round(valor)
    return ft.Row(
        [ft.Icon(ft.Icons.STAR if i < llenas else ft.Icons.STAR_BORDER, color=ORO, size=16)
         for i in range(5)] + [ft.Text(f"({valor:g})", size=12, color=GRIS_CALIDO)],
        spacing=2,
    )


def _etiqueta(texto: str, color=ORO) -> ft.Control:
    return ft.Container(
        content=ft.Text(texto.upper(), size=10, color=NEGRO, weight=ft.FontWeight.BOLD),
        bgcolor=color, border_radius=4, padding=6,
    )


def construir_habitaciones(page: ft.Page, usuario: Usuario, al_sesion_vencida, al_reservar=None):
    """`al_reservar(habitacion)` (async) lleva a Reservas con esa habitación elegida."""
    es_admin = usuario.es_admin
    estado = {"pagina": 1, "meta": {}, "items": [], "categorias": []}

    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    texto_error = ft.Text(color=ft.Colors.RED_400)
    boton_reintentar = ft.TextButton("Reintentar")
    caja_error = ft.Row([texto_error, boton_reintentar], visible=False)
    vacio = ft.Text("No hay habitaciones para mostrar.", italic=True, visible=False)
    buscar = ft.TextField(label="Buscar por título", prefix_icon=ft.Icons.SEARCH, width=260)
    filtro_cat = ft.Dropdown(label="Categoría", value="todas", width=200,
                             options=[ft.DropdownOption(key="todas", text="Todas")])
    rejilla = ft.Row(wrap=True, spacing=20, run_spacing=20)
    texto_pagina = ft.Text()
    boton_ant = ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Anterior")
    boton_sig = ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Siguiente")

    def nombre_categoria(id_) -> str:
        return next((c.name for c in estado["categorias"] if c.id == id_), "—")

    # ---------- reservar ----------
    async def reservar(h: Habitacion):
        if al_reservar:
            await al_reservar(h)

    # ---------- foto y detalles ----------
    def abrir_foto(h: Habitacion) -> None:
        page.show_dialog(ft.AlertDialog(
            title=ft.Text(h.title, font_family=FUENTE_TITULOS),
            content=_imagen(h, 420, 640, FIT_CONTAIN),
            actions=[ft.TextButton("Cerrar", on_click=lambda e: page.pop_dialog())],
        ))

    def abrir_detalles(h: Habitacion) -> None:
        async def reservar_desde_dialogo(e):
            page.pop_dialog()
            await reservar(h)

        datos = [
            ft.Row([_estrellas(h.rating)] + ([_etiqueta(h.badge_tag)] if h.badge_tag else []),
                   spacing=12),
            ft.Text(h.title, size=22, font_family=FUENTE_TITULOS),
            ft.Text(f"Categoría: {nombre_categoria(h.category_id)}"),
            ft.Text(f"Capacidad: {h.capacity} persona{'s' if h.capacity != 1 else ''}"),
            ft.Text(f"{dinero(h.price_per_night)} / noche", size=18, color=ORO,
                    weight=ft.FontWeight.BOLD),
            ft.Text("Disponible" if h.is_active else "No disponible por ahora",
                    color=ft.Colors.GREEN_500 if h.is_active else ft.Colors.RED_400),
            ft.Divider(color=ORO_OSCURO),
            ft.Text(h.description or h.short_description or "Sin descripción."),
        ]
        acciones = []
        if h.image_url:
            acciones.append(ft.TextButton("Ver foto", icon=ft.Icons.PHOTO,
                                          on_click=lambda e: abrir_foto(h)))
        acciones.append(ft.TextButton("Cerrar", on_click=lambda e: page.pop_dialog()))
        if h.is_active:
            acciones.append(ft.Button(content="Reservar", icon=ft.Icons.EVENT_AVAILABLE,
                                      on_click=reservar_desde_dialogo))
        page.show_dialog(ft.AlertDialog(
            modal=True,
            content=ft.Column([_imagen(h, 200, 420), *datos], width=420, height=520,
                              scroll=ft.ScrollMode.AUTO, spacing=8),
            actions=acciones,
        ))

    # ---------- tarjeta ----------
    def _tarjeta(h: Habitacion) -> ft.Control:
        oscuro = page.theme_mode == ft.ThemeMode.DARK
        sobre_imagen = []
        if h.badge_tag:
            sobre_imagen.append(ft.Container(content=_etiqueta(h.badge_tag), top=10, right=10))
        if not h.is_active:
            sobre_imagen.append(ft.Container(content=_etiqueta("Inactiva", ft.Colors.RED_400),
                                             top=10, left=10 if not es_admin else 90))
        if es_admin:
            sobre_imagen.append(ft.Container(
                top=6, left=6, bgcolor=NEGRO, border_radius=18,
                content=ft.Row([
                    ft.IconButton(icon=ft.Icons.EDIT, icon_size=18, tooltip="Editar",
                                  on_click=lambda e, x=h: abrir_formulario(x)),
                    ft.IconButton(icon=ft.Icons.DELETE, icon_size=18, tooltip="Eliminar",
                                  icon_color=ft.Colors.RED_400,
                                  on_click=lambda e, x=h: pedir_eliminar(x)),
                ], spacing=0),
            ))

        botones = []
        if h.is_active:
            botones.append(ft.TextButton("Reservar", on_click=lambda e, x=h: page.run_task(reservar, x)))
        botones.append(ft.Button(content="VER DETALLES", on_click=lambda e, x=h: abrir_detalles(x)))

        return ft.Container(
            width=ANCHO_TARJETA,
            bgcolor=GRAFITO if oscuro else BLANCO,
            border_radius=12,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Column([
                ft.Stack([_imagen(h, 180, ANCHO_TARJETA), *sobre_imagen], height=180),
                ft.Container(padding=16, content=ft.Column([
                    _estrellas(h.rating),
                    ft.Text(h.title, size=20, font_family=FUENTE_TITULOS),
                    ft.Text(f"Capacidad: {h.capacity} persona{'s' if h.capacity != 1 else ''}",
                            size=12, color=GRIS_CALIDO),
                    ft.Text(h.short_description or h.description, size=12,
                            max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Divider(color=ORO_OSCURO, height=12),
                    ft.Row([
                        ft.Row([ft.Text(dinero(h.price_per_night), size=22,
                                        font_family=FUENTE_TITULOS, weight=ft.FontWeight.BOLD),
                                ft.Text("/ noche", size=11, color=GRIS_CALIDO)],
                               spacing=4, vertical_alignment=ft.CrossAxisAlignment.END),
                    ]),
                    ft.Row(botones, alignment=ft.MainAxisAlignment.END),
                ], spacing=6)),
            ], spacing=0),
        )

    def refrescar() -> None:
        rejilla.controls = [_tarjeta(h) for h in estado["items"]]
        vacio.visible = not estado["items"]
        meta = estado["meta"]
        actual, ultima = meta.get("current_page", 1), meta.get("last_page", 1)
        texto_pagina.value = f"Página {actual} de {ultima}"
        boton_ant.disabled = actual <= 1
        boton_sig.disabled = actual >= ultima
        page.update()

    # ---------- carga desde la API ----------
    async def cargar(e=None):
        cargando.visible = True
        caja_error.visible = False
        page.update()
        try:
            categorias, _ = await asyncio.to_thread(categorias_service.listar, per_page=50)
            estado["categorias"] = categorias
            filtro_cat.options = [ft.DropdownOption(key="todas", text="Todas")] + [
                ft.DropdownOption(key=str(c.id), text=c.name) for c in categorias]
            categoria = filtro_cat.value
            items, meta = await asyncio.to_thread(
                habitaciones_service.listar,
                page=estado["pagina"], per_page=POR_PAGINA,
                buscar=(buscar.value or "").strip() or None,
                category_id=None if categoria in (None, "todas") else categoria,
            )
            estado["items"], estado["meta"] = items, meta
            refrescar()
        except Exception as ex:
            texto_error.value = await manejar_error(page, ex, al_sesion_vencida)
            caja_error.visible = True
        finally:
            cargando.visible = False
            page.update()

    async def filtrar(e=None):
        estado["pagina"] = 1
        await cargar()

    async def al_escribir(e):
        valor = buscar.value
        await asyncio.sleep(0.5)          # espera a que termine de escribir
        if buscar.value == valor:
            await filtrar()

    async def pagina_anterior(e):
        estado["pagina"] -= 1
        await cargar()

    async def pagina_siguiente(e):
        estado["pagina"] += 1
        await cargar()

    buscar.on_change = al_escribir
    buscar.on_submit = filtrar
    filtro_cat.on_select = filtrar
    boton_reintentar.on_click = cargar
    boton_ant.on_click = pagina_anterior
    boton_sig.on_click = pagina_siguiente

    # ---------- crear / editar (admin) ----------
    def abrir_formulario(hab: Habitacion | None = None) -> None:
        titulo = ft.TextField(label="Título", value=hab.title if hab else "", autofocus=True)
        categoria = ft.Dropdown(
            label="Categoría",
            value=str(hab.category_id) if hab and hab.category_id else None,
            options=[ft.DropdownOption(key=str(c.id), text=c.name) for c in estado["categorias"]],
        )
        descripcion = ft.TextField(label="Descripción", multiline=True, min_lines=2, max_lines=4,
                                   value=hab.description if hab else "")
        resumen = ft.TextField(label="Descripción corta (opcional)",
                               value=hab.short_description if hab else "")
        precio = ft.TextField(label="Precio por noche (USD)", keyboard_type=ft.KeyboardType.NUMBER,
                              value=f"{round(a_usd(hab.price_per_night), 2):g}" if hab else "")
        capacidad = ft.TextField(label="Capacidad (personas)", keyboard_type=ft.KeyboardType.NUMBER,
                                 value=str(hab.capacity) if hab else "")
        etiqueta = ft.TextField(label="Etiqueta, ej. Vista al mar (opcional)",
                                value=hab.badge_tag if hab else "")
        calificacion = ft.TextField(label="Calificación 0 a 5 (opcional)",
                                    keyboard_type=ft.KeyboardType.NUMBER,
                                    value=f"{hab.rating:g}" if hab else "")
        imagen = ft.TextField(label="URL de la foto (opcional)",
                              value=(hab.image_url or "") if hab else "")
        activa = ft.Switch(label="Habitación activa", value=hab.is_active if hab else True)

        async def guardar(e):
            poner_error(titulo, validar_texto(titulo.value, 3, 100))
            poner_error(categoria, None if categoria.value else "Selecciona una categoría.")
            poner_error(descripcion, _largo(descripcion.value, 10, 500))
            poner_error(resumen, _largo(resumen.value, 3, 120, obligatorio=False))
            poner_error(precio, validar_numero(precio.value, 1))
            poner_error(capacidad, validar_entero(capacidad.value, 1, 20))
            poner_error(etiqueta, validar_texto(etiqueta.value, 3, 30, obligatorio=False))
            vacia = not (calificacion.value or "").strip()
            poner_error(calificacion, None if vacia else validar_numero(calificacion.value, 0, 5))
            poner_error(imagen, validar_url(imagen.value))
            campos = (titulo, categoria, descripcion, resumen, precio, capacidad,
                      etiqueta, calificacion, imagen)
            if any(tiene_error(c) for c in campos):
                page.update()
                return

            async def confirmado():
                datos = {
                    "title": titulo.value.strip(),
                    "category_id": int(categoria.value),
                    "description": descripcion.value.strip(),
                    "price_per_night": a_api(float(precio.value)),
                    "capacity": int(capacidad.value),
                    "is_active": bool(activa.value),
                    "short_description": (resumen.value or "").strip() or None,
                    "badge_tag": (etiqueta.value or "").strip() or None,
                    "image_url": (imagen.value or "").strip() or None,
                }
                if not vacia:   # la API no acepta rating nulo: solo se envía con valor
                    datos["rating"] = float(calificacion.value)
                if not hab:     # al crear, los opcionales vacíos no se envían
                    datos = {k: v for k, v in datos.items() if v is not None}
                try:
                    if hab:
                        await asyncio.to_thread(habitaciones_service.actualizar, hab.id, datos)
                    else:
                        await asyncio.to_thread(habitaciones_service.crear, datos)
                except ValidacionError as ex:      # 422: errores por campo
                    destino = {"title": titulo, "category_id": categoria,
                               "description": descripcion, "short_description": resumen,
                               "price_per_night": precio, "capacity": capacidad,
                               "badge_tag": etiqueta, "rating": calificacion,
                               "image_url": imagen}
                    for nombre, campo in destino.items():
                        poner_error(campo, " ".join(ex.errores.get(nombre, [])) or None)
                    if "slug" in ex.errores:
                        poner_error(titulo, "Ya existe una habitación con un título parecido.")
                    if not any(n in ex.errores for n in list(destino) + ["slug"]):
                        mostrar_mensaje(page, ex.mensaje, "error")
                    page.update()
                    return
                except Exception as ex:
                    await manejar_error(page, ex, al_sesion_vencida)
                    return
                page.pop_dialog()
                mostrar_mensaje(page, "Habitación guardada.", "exito")
                await cargar()

            confirmar(page, "Confirmar",
                      "¿Guardar los cambios de la habitación?" if hab else "¿Crear la habitación?",
                      confirmado)

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar habitación" if hab else "Nueva habitación"),
            content=ft.Column([titulo, categoria, descripcion, resumen, precio, capacidad,
                               etiqueta, calificacion, imagen, activa],
                              width=380, height=540, scroll=ft.ScrollMode.AUTO),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                ft.Button(content="Guardar", icon=ft.Icons.SAVE, on_click=guardar),
            ],
        ))

    # ---------- eliminar (admin) ----------
    def pedir_eliminar(hab: Habitacion) -> None:
        async def eliminar():
            try:
                await asyncio.to_thread(habitaciones_service.eliminar, hab.id)
            except Exception as ex:
                await manejar_error(page, ex, al_sesion_vencida)
                return
            mostrar_mensaje(page, "Habitación eliminada.", "exito")
            await cargar()

        confirmar(page, "Eliminar habitación",
                  f"¿Eliminar «{hab.title}»? Esta acción no se puede deshacer.", eliminar)

    # ---------- diseño ----------
    encabezado = [buscar, filtro_cat, cargando]
    if es_admin:
        encabezado.append(ft.Button(content="Nueva", icon=ft.Icons.ADD,
                                    on_click=lambda e: abrir_formulario()))
    control = ft.Column(
        [
            ft.Container(height=8),   # evita que se corte la etiqueta de los campos
            ft.Row(encabezado, wrap=True),
            caja_error,
            vacio,
            rejilla,
            ft.Row([boton_ant, texto_pagina, boton_sig], alignment=ft.MainAxisAlignment.CENTER),
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=16,
    )
    return control, cargar
