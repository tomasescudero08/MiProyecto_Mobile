"""Habitaciones: listado con orden, búsqueda, filtro por categoría y paginación.
El admin puede crear, editar y eliminar; el cliente solo visualiza."""
import asyncio

import flet as ft

from models import Habitacion, Usuario
from services.api_client import ValidacionError
from services.categorias_service import categorias_service
from services.habitaciones_service import habitaciones_service
from ui.components import (EXITO, ERROR, confirmar, manejar_error,
                           mostrar_mensaje, poner_error, tiene_error)
from validators import (generar_slug, validar_entero, validar_numero,
                        validar_texto, validar_url)


def _precio(valor: float) -> str:
    return f"${valor:,.0f}"


def construir_habitaciones(page: ft.Page, usuario: Usuario, al_sesion_vencida):
    es_admin = usuario.es_admin
    estado = {"pagina": 1, "meta": {}, "items": [], "categorias": [], "col": 0, "asc": True}

    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    texto_error = ft.Text(color=ft.Colors.RED_400)
    boton_reintentar = ft.TextButton("Reintentar")
    caja_error = ft.Row([texto_error, boton_reintentar], visible=False)
    buscar = ft.TextField(label="Buscar por título", prefix_icon=ft.Icons.SEARCH, width=260)
    filtro_cat = ft.Dropdown(
        label="Categoría", value="todas", width=200,
        options=[ft.DropdownOption(key="todas", text="Todas")],
    )
    texto_pagina = ft.Text()
    boton_ant = ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Anterior")
    boton_sig = ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Siguiente")

    # columnas: 0 título, 1 categoría, 2 precio, 3 capacidad, 4 estado, 5 acciones
    columnas = [
        ft.DataColumn(label=ft.Text("Título")),
        ft.DataColumn(label=ft.Text("Categoría")),
        ft.DataColumn(label=ft.Text("Precio/noche"), numeric=True),
        ft.DataColumn(label=ft.Text("Capacidad"), numeric=True),
        ft.DataColumn(label=ft.Text("Estado")),
    ]
    if es_admin:
        columnas.append(ft.DataColumn(label=ft.Text("Acciones")))
    tabla = ft.DataTable(columns=columnas, rows=[], sort_column_index=0, sort_ascending=True)

    def nombre_categoria(id_) -> str:
        for c in estado["categorias"]:
            if c.id == id_:
                return c.name
        return "—"

    # ---------- tabla ----------
    def _fila(h: Habitacion) -> ft.DataRow:
        activa = ft.Text("Activa" if h.is_active else "Inactiva",
                         color=EXITO if h.is_active else ERROR)
        celdas = [
            ft.DataCell(ft.Text(h.title)),
            ft.DataCell(ft.Text(nombre_categoria(h.category_id))),
            ft.DataCell(ft.Text(_precio(h.price_per_night))),
            ft.DataCell(ft.Text(str(h.capacity))),
            ft.DataCell(activa),
        ]
        if es_admin:
            celdas.append(ft.DataCell(ft.Row([
                ft.IconButton(icon=ft.Icons.EDIT, tooltip="Editar",
                              on_click=lambda e, x=h: abrir_formulario(x)),
                ft.IconButton(icon=ft.Icons.DELETE, tooltip="Eliminar",
                              icon_color=ft.Colors.RED_400,
                              on_click=lambda e, x=h: pedir_eliminar(x)),
            ], spacing=0)))
        return ft.DataRow(cells=celdas)

    def refrescar_tabla() -> None:
        texto = (buscar.value or "").strip().lower()
        items = [h for h in estado["items"] if texto in h.title.lower()]
        if filtro_cat.value and filtro_cat.value != "todas":
            items = [h for h in items if str(h.category_id) == filtro_cat.value]
        claves = {
            0: lambda h: h.title.lower(),
            1: lambda h: nombre_categoria(h.category_id).lower(),
            2: lambda h: h.price_per_night,
            3: lambda h: h.capacity,
        }
        items.sort(key=claves.get(estado["col"], claves[0]), reverse=not estado["asc"])
        tabla.sort_column_index = estado["col"]
        tabla.sort_ascending = estado["asc"]
        tabla.rows = [_fila(h) for h in items]
        meta = estado["meta"]
        actual, ultima = meta.get("current_page", 1), meta.get("last_page", 1)
        texto_pagina.value = f"Página {actual} de {ultima}"
        boton_ant.disabled = actual <= 1
        boton_sig.disabled = actual >= ultima
        page.update()

    def al_ordenar(e):
        estado["col"], estado["asc"] = e.column_index, e.ascending
        refrescar_tabla()

    for i in (0, 1, 2, 3):
        columnas[i].on_sort = al_ordenar
    buscar.on_change = lambda e: refrescar_tabla()
    filtro_cat.on_select = lambda e: refrescar_tabla()

    # ---------- carga desde la API ----------
    async def cargar(e=None):
        cargando.visible = True
        caja_error.visible = False
        page.update()
        try:
            # Las categorías se leen de la API: el Dropdown no tiene datos quemados.
            categorias, _ = await asyncio.to_thread(categorias_service.listar, per_page=100)
            estado["categorias"] = categorias
            filtro_cat.options = [ft.DropdownOption(key="todas", text="Todas")] + [
                ft.DropdownOption(key=str(c.id), text=c.name) for c in categorias]
            items, meta = await asyncio.to_thread(
                habitaciones_service.listar, page=estado["pagina"])
            estado["items"], estado["meta"] = items, meta
            refrescar_tabla()
        except Exception as ex:
            texto_error.value = await manejar_error(page, ex, al_sesion_vencida)
            caja_error.visible = True
        finally:
            cargando.visible = False
            page.update()

    async def pagina_anterior(e):
        estado["pagina"] -= 1
        await cargar()

    async def pagina_siguiente(e):
        estado["pagina"] += 1
        await cargar()

    boton_reintentar.on_click = cargar
    boton_ant.on_click = pagina_anterior
    boton_sig.on_click = pagina_siguiente

    # ---------- crear / editar ----------
    def abrir_formulario(hab: Habitacion | None = None) -> None:
        titulo = ft.TextField(label="Título", value=hab.title if hab else "", autofocus=True)
        categoria = ft.Dropdown(
            label="Categoría",
            value=str(hab.category_id) if hab and hab.category_id else None,
            options=[ft.DropdownOption(key=str(c.id), text=c.name) for c in estado["categorias"]],
        )
        descripcion = ft.TextField(label="Descripción", multiline=True, min_lines=2, max_lines=4,
                                   value=hab.description if hab else "")
        precio = ft.TextField(label="Precio por noche", keyboard_type=ft.KeyboardType.NUMBER,
                              value=f"{hab.price_per_night:.0f}" if hab else "")
        capacidad = ft.TextField(label="Capacidad (personas)", keyboard_type=ft.KeyboardType.NUMBER,
                                 value=str(hab.capacity) if hab else "")
        resumen = ft.TextField(label="Descripción corta (opcional)",
                               value=hab.short_description if hab else "")
        etiqueta = ft.TextField(label="Etiqueta, ej. Más popular (opcional)",
                                value=hab.badge_tag if hab else "")
        calificacion = ft.TextField(label="Calificación 0 a 5 (opcional)",
                                    keyboard_type=ft.KeyboardType.NUMBER,
                                    value=f"{hab.rating:g}" if hab else "")
        imagen = ft.TextField(label="URL de la imagen (opcional)",
                              value=(hab.image_url or "") if hab else "")
        activa = ft.Switch(label="Habitación activa", value=hab.is_active if hab else True)

        async def guardar(e):
            poner_error(titulo, validar_texto(titulo.value, 3, 100))
            poner_error(categoria, None if categoria.value else "Selecciona una categoría.")
            poner_error(descripcion, validar_texto(descripcion.value, 10, 500))
            poner_error(precio, validar_numero(precio.value, 1))
            poner_error(capacidad, validar_entero(capacidad.value, 1, 20))
            poner_error(resumen, validar_texto(resumen.value, 3, 120, obligatorio=False))
            poner_error(etiqueta, validar_texto(etiqueta.value, 3, 30, obligatorio=False))
            vacia = not (calificacion.value or "").strip()
            poner_error(calificacion, None if vacia else validar_numero(calificacion.value, 0, 5))
            poner_error(imagen, validar_url(imagen.value))
            campos = (titulo, categoria, descripcion, precio, capacidad,
                      resumen, etiqueta, calificacion, imagen)
            if any(tiene_error(c) for c in campos):
                page.update()
                return

            async def confirmado():
                nombre = titulo.value.strip()
                # El slug se genera desde el título (se conserva si el título no cambió).
                slug = hab.slug if hab and hab.slug and nombre == hab.title else generar_slug(nombre)
                datos = {
                    "title": nombre,
                    "slug": slug,
                    "category_id": int(categoria.value),
                    "description": descripcion.value.strip(),
                    "price_per_night": float(precio.value),
                    "capacity": int(capacidad.value),
                    "is_active": bool(activa.value),
                    "short_description": (resumen.value or "").strip() or None,
                    "badge_tag": (etiqueta.value or "").strip() or None,
                    "rating": None if vacia else float(calificacion.value),
                    "image_url": (imagen.value or "").strip() or None,
                }
                if not hab:   # al crear, los opcionales vacíos no se envían
                    datos = {k: v for k, v in datos.items() if v is not None}
                try:
                    if hab:
                        await asyncio.to_thread(habitaciones_service.actualizar, hab.id, datos)
                    else:
                        await asyncio.to_thread(habitaciones_service.crear, datos)
                except ValidacionError as ex:      # 422: errores por campo
                    destino = {"title": titulo, "category_id": categoria,
                               "description": descripcion, "price_per_night": precio,
                               "capacity": capacidad, "short_description": resumen,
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
                              width=380, height=520, scroll=ft.ScrollMode.AUTO),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                ft.Button(content="Guardar", icon=ft.Icons.SAVE, on_click=guardar),
            ],
        ))

    # ---------- eliminar ----------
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
            ft.Row(encabezado, wrap=True),
            caja_error,
            ft.Row([tabla], scroll=ft.ScrollMode.AUTO),
            ft.Row([boton_ant, texto_pagina, boton_sig], alignment=ft.MainAxisAlignment.CENTER),
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )
    return control, cargar
