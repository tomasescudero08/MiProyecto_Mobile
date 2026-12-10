"""Reportes: exporta las reservas a Excel o PDF aplicando filtros (los genera la API)."""
import asyncio
from datetime import date, datetime

import flet as ft

from models import Usuario
from services.categorias_service import categorias_service
from services.reportes_service import FORMATOS, reportes_service
from ui.components import (ESTADOS_RESERVA, elegir_fecha, manejar_error,
                           mostrar_mensaje, titulo_seccion)
from ui.theme import GRIS_CALIDO

_selector_archivos = None   # un solo FilePicker para toda la app


def _selector(page: ft.Page) -> ft.FilePicker:
    global _selector_archivos
    if _selector_archivos is None:
        _selector_archivos = ft.FilePicker()
    if _selector_archivos not in page.services:
        page.services.append(_selector_archivos)
    return _selector_archivos


def construir_reportes(page: ft.Page, usuario: Usuario, al_sesion_vencida):
    estado = {"desde": None, "hasta": None}

    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    filtro_estado = ft.Dropdown(
        label="Estado", value="todos", width=200,
        options=[ft.DropdownOption(key="todos", text="Todos")] + [
            ft.DropdownOption(key=k, text=v) for k, v in ESTADOS_RESERVA.items()],
    )
    filtro_categoria = ft.Dropdown(
        label="Categoría", value="todas", width=220,
        options=[ft.DropdownOption(key="todas", text="Todas")],
    )
    boton_desde = ft.OutlinedButton(content="Desde", icon=ft.Icons.CALENDAR_MONTH)
    boton_hasta = ft.OutlinedButton(content="Hasta", icon=ft.Icons.CALENDAR_MONTH)
    boton_limpiar = ft.IconButton(icon=ft.Icons.FILTER_ALT_OFF, tooltip="Limpiar filtros")
    resumen = ft.Text(size=12, color=GRIS_CALIDO)
    boton_excel = ft.Button(content="Descargar Excel", icon=ft.Icons.TABLE_CHART)
    boton_pdf = ft.Button(content="Descargar PDF", icon=ft.Icons.PICTURE_AS_PDF)

    def _filtros_api() -> dict:
        """Filtros con los nombres que acepta la API (los vacíos no se envían)."""
        return {
            "status": filtro_estado.value if filtro_estado.value != "todos" else None,
            "category_id": filtro_categoria.value if filtro_categoria.value != "todas" else None,
            "desde": estado["desde"].isoformat() if estado["desde"] else None,
            "hasta": estado["hasta"].isoformat() if estado["hasta"] else None,
        }

    def actualizar_resumen(e=None) -> None:
        partes = []
        if filtro_estado.value != "todos":
            partes.append(f"Estado: {ESTADOS_RESERVA.get(filtro_estado.value, filtro_estado.value)}")
        if filtro_categoria.value != "todas":
            nombre = next((o.text for o in filtro_categoria.options
                           if o.key == filtro_categoria.value), "")
            partes.append(f"Categoría: {nombre}")
        if estado["desde"]:
            partes.append(f"Desde: {estado['desde']:%d/%m/%Y}")
        if estado["hasta"]:
            partes.append(f"Hasta: {estado['hasta']:%d/%m/%Y}")
        boton_desde.content = f"Desde: {estado['desde']:%d/%m/%Y}" if estado["desde"] else "Desde"
        boton_hasta.content = f"Hasta: {estado['hasta']:%d/%m/%Y}" if estado["hasta"] else "Hasta"
        resumen.value = ("Filtros: " + " · ".join(partes)) if partes else \
            "Sin filtros: se exportarán todas las reservas."
        page.update()

    def elegir_desde(e):
        def listo(d: date):
            if estado["hasta"] and d > estado["hasta"]:
                mostrar_mensaje(page, "«Desde» no puede ser posterior a «Hasta».", "alerta")
                return
            estado["desde"] = d
            actualizar_resumen()
        elegir_fecha(page, listo, inicial=estado["desde"])

    def elegir_hasta(e):
        def listo(d: date):
            if estado["desde"] and d < estado["desde"]:
                mostrar_mensaje(page, "«Hasta» no puede ser anterior a «Desde».", "alerta")
                return
            estado["hasta"] = d
            actualizar_resumen()
        elegir_fecha(page, listo, inicial=estado["hasta"])

    def limpiar(e):
        filtro_estado.value = "todos"
        filtro_categoria.value = "todas"
        estado["desde"] = estado["hasta"] = None
        actualizar_resumen()

    async def exportar(formato: str) -> None:
        cargando.visible = True
        boton_excel.disabled = boton_pdf.disabled = True
        page.update()
        try:
            contenido = await asyncio.to_thread(
                reportes_service.reservas, formato, **_filtros_api())
            nombre = f"reporte-reservas-{datetime.now():%Y%m%d-%H%M%S}.{FORMATOS[formato]}"
            ruta = await _selector(page).save_file(
                dialog_title="Guardar reporte",
                file_name=nombre,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=[FORMATOS[formato]],
                src_bytes=contenido,          # obligatorio en web, Android e iOS
            )
            if page.web:
                mostrar_mensaje(page, "Descarga iniciada.", "exito")
            elif ruta:
                mostrar_mensaje(page, f"Reporte guardado: {ruta}", "exito")
            else:
                mostrar_mensaje(page, "Guardado cancelado.", "alerta")
        except Exception as ex:
            await manejar_error(page, ex, al_sesion_vencida)
        finally:
            cargando.visible = False
            boton_excel.disabled = boton_pdf.disabled = False
            page.update()

    async def exportar_excel(e):
        await exportar("excel")

    async def exportar_pdf(e):
        await exportar("pdf")

    boton_desde.on_click = elegir_desde
    boton_hasta.on_click = elegir_hasta
    boton_limpiar.on_click = limpiar
    boton_excel.on_click = exportar_excel
    boton_pdf.on_click = exportar_pdf
    filtro_estado.on_select = actualizar_resumen
    filtro_categoria.on_select = actualizar_resumen

    async def cargar(e=None):
        """Carga las categorías desde la API para el filtro."""
        try:
            categorias, _ = await asyncio.to_thread(categorias_service.listar, per_page=50)
            filtro_categoria.options = [ft.DropdownOption(key="todas", text="Todas")] + [
                ft.DropdownOption(key=str(c.id), text=c.name) for c in categorias]
        except Exception as ex:
            await manejar_error(page, ex, al_sesion_vencida)
        actualizar_resumen()

    alcance = ("Se exportarán las reservas de todos los clientes." if usuario.es_admin
               else "Se exportarán solo tus reservas.")
    control = ft.Column(
        [
            ft.Container(height=8),
            ft.Row([titulo_seccion("Reportes"), cargando]),
            ft.Text(f"Genera el historial de reservas con un resumen de indicadores. {alcance}",
                    size=12, color=GRIS_CALIDO),
            ft.Container(height=4),
            ft.Row([filtro_estado, filtro_categoria, boton_desde, boton_hasta, boton_limpiar],
                   wrap=True),
            resumen,
            ft.Container(height=4),
            ft.Row([boton_excel, boton_pdf], wrap=True),
            ft.Text("Excel: hojas «Reservas» y «Resumen». PDF: reporte con formato para imprimir.",
                    size=12, color=GRIS_CALIDO, italic=True),
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )
    return control, cargar
