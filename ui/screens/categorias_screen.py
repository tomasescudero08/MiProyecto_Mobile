"""Categorías: listado con orden, búsqueda y paginación. El admin puede crear, editar y eliminar."""
import asyncio

import flet as ft

from models import Categoria, Usuario
from services.api_client import ValidacionError
from services.categorias_service import categorias_service
from ui.components import (confirmar, manejar_error, mostrar_mensaje,
                           poner_error, tiene_error)
from ui.components import a_api, a_usd, dinero, estilo_tabla
from validators import validar_numero, validar_texto


def _precio(valor: float | None) -> str:
    return dinero(valor) if valor is not None else "—"


def construir_categorias(page: ft.Page, usuario: Usuario, al_sesion_vencida):
    es_admin = usuario.es_admin
    estado = {"pagina": 1, "meta": {}, "items": [], "col": 0, "asc": True}

    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    texto_error = ft.Text(color=ft.Colors.RED_400)
    boton_reintentar = ft.TextButton("Reintentar")
    caja_error = ft.Row([texto_error, boton_reintentar], visible=False)
    buscar = ft.TextField(label="Buscar por nombre", prefix_icon=ft.Icons.SEARCH, expand=True)
    texto_pagina = ft.Text()
    boton_ant = ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Anterior")
    boton_sig = ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Siguiente")

    columnas = [
        ft.DataColumn(label=ft.Text("Nombre")),
        ft.DataColumn(label=ft.Text("Precio"), numeric=True),
    ]
    if es_admin:
        columnas.append(ft.DataColumn(label=ft.Text("Acciones")))
    tabla = ft.DataTable(columns=columnas, rows=[], sort_column_index=0, sort_ascending=True)

    estilo_tabla(tabla)

    # ---------- tabla ----------
    def _fila(cat: Categoria) -> ft.DataRow:
        celdas = [ft.DataCell(ft.Text(cat.name)), ft.DataCell(ft.Text(_precio(cat.price)))]
        if es_admin:
            celdas.append(ft.DataCell(ft.Row([
                ft.IconButton(icon=ft.Icons.EDIT, tooltip="Editar",
                              on_click=lambda e, c=cat: abrir_formulario(c)),
                ft.IconButton(icon=ft.Icons.DELETE, tooltip="Eliminar",
                              icon_color=ft.Colors.RED_400,
                              on_click=lambda e, c=cat: pedir_eliminar(c)),
            ], spacing=0)))
        return ft.DataRow(cells=celdas)

    def _ancho_tabla() -> float:
        """Ancho para que la tabla ocupe toda la pantalla (menos los márgenes).

        El administrador tiene una columna más (Acciones): si no cabe, la tabla se desplaza.
        """
        disponible = (page.width or 360) - 56
        return max(disponible, 460 if es_admin else 0)

    def refrescar_tabla() -> None:
        tabla.width = _ancho_tabla()
        filtro = (buscar.value or "").strip().lower()
        items = [c for c in estado["items"] if filtro in c.name.lower()]
        if estado["col"] == 0:
            items.sort(key=lambda c: c.name.lower(), reverse=not estado["asc"])
        else:
            items.sort(key=lambda c: c.price or 0, reverse=not estado["asc"])
        tabla.sort_column_index = estado["col"]
        tabla.sort_ascending = estado["asc"]
        tabla.rows = [_fila(c) for c in items]
        meta = estado["meta"]
        actual, ultima = meta.get("current_page", 1), meta.get("last_page", 1)
        texto_pagina.value = f"Página {actual} de {ultima}"
        boton_ant.disabled = actual <= 1
        boton_sig.disabled = actual >= ultima
        page.update()

    def al_ordenar(e):
        estado["col"], estado["asc"] = e.column_index, e.ascending
        refrescar_tabla()

    columnas[0].on_sort = al_ordenar
    columnas[1].on_sort = al_ordenar
    buscar.on_change = lambda e: refrescar_tabla()

    # ---------- carga desde la API ----------
    async def cargar(e=None):
        cargando.visible = True
        caja_error.visible = False
        page.update()
        try:
            items, meta = await asyncio.to_thread(
                categorias_service.listar, page=estado["pagina"])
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
    def abrir_formulario(cat: Categoria | None = None) -> None:
        nombre = ft.TextField(label="Nombre", value=cat.name if cat else "", autofocus=True)
        precio = ft.TextField(
            label="Precio por noche en USD (opcional)",
            value=f"{round(a_usd(cat.price), 2):g}" if cat and cat.price is not None else "",
            keyboard_type=ft.KeyboardType.NUMBER,
        )

        async def guardar(e):
            poner_error(nombre, validar_texto(nombre.value, 3, 50))
            vacio = not (precio.value or "").strip()
            poner_error(precio, None if vacio else validar_numero(precio.value, 0))
            if tiene_error(nombre) or tiene_error(precio):
                page.update()
                return

            async def confirmado():
                datos = {"name": nombre.value.strip()}
                datos["price"] = None if vacio else a_api(float(precio.value))
                try:
                    if cat:
                        await asyncio.to_thread(categorias_service.actualizar, cat.id, datos)
                    else:
                        await asyncio.to_thread(categorias_service.crear, datos)
                except ValidacionError as ex:      # 422: errores por campo
                    errores_nombre = list(ex.errores.get("name", []))
                    if "slug" in ex.errores:   # la API genera el slug desde el nombre
                        errores_nombre.append("Ya existe una categoría con ese nombre.")
                    poner_error(nombre, " ".join(errores_nombre) or None)
                    poner_error(precio, " ".join(ex.errores.get("price", [])) or None)
                    if not any(k in ex.errores for k in ("name", "slug", "price")):
                        mostrar_mensaje(page, ex.mensaje, "error")
                    page.update()
                    return
                except Exception as ex:
                    await manejar_error(page, ex, al_sesion_vencida)
                    return
                page.pop_dialog()   # cierra el formulario
                mostrar_mensaje(page, "Categoría guardada.", "exito")
                await cargar()

            confirmar(page, "Confirmar",
                      "¿Guardar los cambios de la categoría?" if cat else "¿Crear la categoría?",
                      confirmado)

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar categoría" if cat else "Nueva categoría"),
            content=ft.Column([nombre, precio], tight=True, width=360),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                ft.Button(content="Guardar", icon=ft.Icons.SAVE, on_click=guardar),
            ],
        ))

    # ---------- eliminar ----------
    def pedir_eliminar(cat: Categoria) -> None:
        async def eliminar():
            try:
                await asyncio.to_thread(categorias_service.eliminar, cat.id)
            except Exception as ex:
                await manejar_error(page, ex, al_sesion_vencida)
                return
            mostrar_mensaje(page, "Categoría eliminada.", "exito")
            await cargar()

        confirmar(page, "Eliminar categoría",
                  f"¿Eliminar «{cat.name}»? Esta acción no se puede deshacer.", eliminar)

    # ---------- diseño ----------
    encabezado = [buscar, cargando]
    if es_admin:
        encabezado.append(ft.Button(content="Nueva", icon=ft.Icons.ADD,
                                    on_click=lambda e: abrir_formulario()))
    control = ft.Column(
        [
            ft.Container(height=8),   # evita que se corte la etiqueta de los campos
            ft.Row(encabezado),
            caja_error,
            ft.Row([tabla], scroll=ft.ScrollMode.AUTO),
            ft.Row([boton_ant, texto_pagina, boton_sig], alignment=ft.MainAxisAlignment.CENTER),
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )
    return control, cargar