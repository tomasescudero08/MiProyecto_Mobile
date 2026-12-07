"""Historial de cruces rechazados (regla de negocio: una habitación no puede tener
dos reservas que se crucen). El admin ve todos; el cliente, solo los suyos."""
import asyncio

import flet as ft

from models import Usuario
from services.conflictos_service import conflictos_service
from ui.components import ERROR, estilo_tabla, manejar_error, titulo_seccion
from ui.theme import GRIS_CALIDO

ACCIONES = {"create": "Nueva reserva", "update": "Cambio de fechas"}


def construir_conflictos(page: ft.Page, usuario: Usuario, al_sesion_vencida):
    es_admin = usuario.es_admin
    estado = {"pagina": 1, "meta": {}, "items": []}

    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    texto_error = ft.Text(color=ft.Colors.RED_400)
    boton_reintentar = ft.TextButton("Reintentar")
    caja_error = ft.Row([texto_error, boton_reintentar], visible=False)
    vacio = ft.Text("Aún no hay cruces rechazados.", italic=True, visible=False)
    texto_pagina = ft.Text()
    boton_ant = ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Anterior")
    boton_sig = ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Siguiente")

    columnas = [
        ft.DataColumn(label=ft.Text("Intento")),
        ft.DataColumn(label=ft.Text("Habitación")),
        ft.DataColumn(label=ft.Text("Fechas pedidas")),
        ft.DataColumn(label=ft.Text("Ya ocupada")),
        ft.DataColumn(label=ft.Text("Acción")),
    ]
    if es_admin:
        columnas.append(ft.DataColumn(label=ft.Text("Usuario")))
    tabla = ft.DataTable(columns=columnas, rows=[])
    estilo_tabla(tabla)

    def _fila(c) -> ft.DataRow:
        celdas = [
            ft.DataCell(ft.Text(c.created_at.replace("T", " ")[:16])),
            ft.DataCell(ft.Text(c.room_title or "—")),
            ft.DataCell(ft.Text(f"{c.check_in} → {c.check_out}")),
            ft.DataCell(ft.Text(
                f"{c.conflicting_check_in} → {c.conflicting_check_out}"
                if c.conflicting_check_in else "—", color=ERROR)),
            ft.DataCell(ft.Text(ACCIONES.get(c.action, c.action))),
        ]
        if es_admin:
            celdas.append(ft.DataCell(ft.Text(c.user_name or "—")))
        return ft.DataRow(cells=celdas)

    def refrescar() -> None:
        tabla.rows = [_fila(c) for c in estado["items"]]
        vacio.visible = not estado["items"]
        meta = estado["meta"]
        actual, ultima = meta.get("current_page", 1), meta.get("last_page", 1)
        texto_pagina.value = f"Página {actual} de {ultima}"
        boton_ant.disabled = actual <= 1
        boton_sig.disabled = actual >= ultima
        page.update()

    async def cargar(e=None):
        cargando.visible = True
        caja_error.visible = False
        page.update()
        try:
            items, meta = await asyncio.to_thread(
                conflictos_service.listar, page=estado["pagina"])
            estado["items"], estado["meta"] = items, meta
            refrescar()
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

    control = ft.Column(
        [
            ft.Container(height=8),
            ft.Row([titulo_seccion("Historial de cruces"), cargando]),
            ft.Text("Cada vez que alguien intenta reservar o reprogramar una habitación en fechas "
                    "que ya están ocupadas, el sistema lo rechaza y el intento queda registrado aquí.",
                    size=12, color=GRIS_CALIDO),
            caja_error,
            vacio,
            ft.Row([tabla], scroll=ft.ScrollMode.AUTO),
            ft.Row([boton_ant, texto_pagina, boton_sig], alignment=ft.MainAxisAlignment.CENTER),
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )
    return control, cargar
