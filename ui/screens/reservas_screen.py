"""Reservas (historial): filtros enviados a la API, orden, paginación y CRUD para el admin."""
import asyncio
from dataclasses import replace
from datetime import date

import flet as ft

from models import Reserva, Usuario
from services import cola_offline, conexion
from services.api_client import SinConexionError, ValidacionError
from services.habitaciones_service import habitaciones_service
from services.reservas_service import reservas_service
from ui.components import (ALERTA, COLOR_ESTADO_RESERVA, ERROR, ESTADOS_RESERVA,
                           confirmar, elegir_fecha, manejar_error,
                           mostrar_mensaje, poner_error, tiene_error)
from ui.components import avisar_cruce, dinero, estilo_tabla
from validators import (validar_email, validar_fechas, validar_telefono,
                        validar_texto)


def _dinero(valor: float) -> str:
    return dinero(valor)


# Estados que solo existen en el dispositivo (acciones guardadas sin conexión).
ETIQUETAS_LOCALES = {"por_enviar": "Por enviar", "con_error": "Con error",
                     "cancel_pendiente": "Cancelación por enviar"}
COLORES_LOCALES = {"por_enviar": ALERTA, "con_error": ERROR, "cancel_pendiente": ALERTA}


def _reserva_pendiente(p, habitaciones) -> Reserva:
    """Fila provisional para una reserva guardada sin conexión (id negativo = aún no existe en el servidor)."""
    d = p.cuerpo or {}
    hab = next((h for h in habitaciones if h.id == d.get("room_id")), None)
    try:
        noches = (date.fromisoformat(d["check_out"]) - date.fromisoformat(d["check_in"])).days
    except (KeyError, ValueError):
        noches = 0
    return Reserva(
        id=-p.id, room_id=d.get("room_id"), room=hab,
        customer_name=d.get("customer_name") or "", customer_email=d.get("customer_email") or "",
        customer_phone=d.get("customer_phone") or "",
        check_in=d.get("check_in") or "", check_out=d.get("check_out") or "",
        total_price=max(noches, 0) * (hab.price_per_night if hab else 0),   # estimado
        status="con_error" if p.con_error else "por_enviar",
        special_requests=d.get("special_requests") or "")


def _parametros(estado: dict) -> dict:
    """Filtros que acepta GET /reservations (desde y hasta se aplican a la fecha de entrada)."""
    return {
        "page": estado["pagina"],
        "status": estado["estado"] if estado["estado"] != "todos" else None,
        "desde": estado["desde"].isoformat() if estado["desde"] else None,
        "hasta": estado["hasta"].isoformat() if estado["hasta"] else None,
        "buscar": estado["texto"] or None,
    }


def construir_reservas(page: ft.Page, usuario: Usuario, al_sesion_vencida,
                       habitacion_inicial=None):
    es_admin = usuario.es_admin
    estado = {"pagina": 1, "meta": {}, "items": [], "habitaciones": [], "pend": {},
              "col": 1, "asc": False, "estado": "todos", "desde": None, "hasta": None,
              "texto": ""}

    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    texto_error = ft.Text(color=ft.Colors.RED_400)
    boton_reintentar = ft.TextButton("Reintentar")
    vacio = ft.Text(visible=False, italic=True)
    caja_error = ft.Row([texto_error, boton_reintentar], visible=False)
    buscar = ft.TextField(label="Buscar huésped o correo", prefix_icon=ft.Icons.SEARCH, width=260)
    filtro_estado = ft.Dropdown(
        label="Estado", value="todos", width=170,
        options=[ft.DropdownOption(key="todos", text="Todos")] + [
            ft.DropdownOption(key=k, text=v) for k, v in ESTADOS_RESERVA.items()],
    )
    boton_desde = ft.OutlinedButton(content="Desde", icon=ft.Icons.CALENDAR_MONTH)
    boton_hasta = ft.OutlinedButton(content="Hasta", icon=ft.Icons.CALENDAR_MONTH)
    boton_limpiar = ft.IconButton(icon=ft.Icons.FILTER_ALT_OFF, tooltip="Limpiar filtros")
    texto_pagina = ft.Text()
    boton_ant = ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Anterior")
    boton_sig = ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Siguiente")

    # columnas: 0 huésped, 1 entrada, 2 salida, 3 habitación, 4 total, 5 estado, 6 acciones
    columnas = [
        ft.DataColumn(label=ft.Text("Huésped")),
        ft.DataColumn(label=ft.Text("Entrada")),
        ft.DataColumn(label=ft.Text("Salida")),
        ft.DataColumn(label=ft.Text("Habitación")),
        ft.DataColumn(label=ft.Text("Total (USD)"), numeric=True),
        ft.DataColumn(label=ft.Text("Estado")),
    ]
    columnas.append(ft.DataColumn(label=ft.Text("Acciones")))
    tabla = ft.DataTable(columns=columnas, rows=[], sort_column_index=1, sort_ascending=False)

    estilo_tabla(tabla)

    # ---------- tabla ----------
    def _fila(r: Reserva) -> ft.DataRow:
        color = COLORES_LOCALES.get(r.status) or COLOR_ESTADO_RESERVA.get(r.status, ALERTA)
        celdas = [
            ft.DataCell(ft.Text(r.customer_name)),
            ft.DataCell(ft.Text(r.check_in)),
            ft.DataCell(ft.Text(r.check_out)),
            ft.DataCell(ft.Text(r.room.title if r.room else "—")),
            ft.DataCell(ft.Text(_dinero(r.total_price))),
            ft.DataCell(ft.Text(ETIQUETAS_LOCALES.get(r.status) or ESTADOS_RESERVA.get(r.status, r.status),
                                color=color, weight=ft.FontWeight.BOLD)),
        ]
        if r.id < 0:
            # Reserva guardada sin conexión: aún no existe en el servidor.
            p = estado["pend"][r.id]
            botones = []
            if p.con_error:
                botones.append(ft.IconButton(icon=ft.Icons.INFO_OUTLINE, tooltip="Ver motivo",
                                             icon_color=ERROR, on_click=lambda e, x=p: ver_motivo(x)))
            botones.append(ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Descartar",
                                         on_click=lambda e, x=p: pedir_descartar(x)))
            celdas.append(ft.DataCell(ft.Row(botones, spacing=0)))
        elif es_admin:
            celdas.append(ft.DataCell(ft.Row([
                ft.IconButton(icon=ft.Icons.EDIT, tooltip="Editar",
                              on_click=lambda e, x=r: abrir_formulario(x)),
                ft.IconButton(icon=ft.Icons.DELETE, tooltip="Eliminar",
                              icon_color=ft.Colors.RED_400,
                              on_click=lambda e, x=r: pedir_eliminar(x)),
            ], spacing=0)))
        else:
            # El cliente puede reprogramar o cancelar sus reservas vigentes.
            vigente = (r.status not in ("cancelled", "cancel_pendiente")
                       and r.check_out[:10] >= date.today().isoformat())
            botones = []
            if vigente:
                botones = [
                    ft.IconButton(icon=ft.Icons.EVENT_REPEAT, tooltip="Reprogramar",
                                  on_click=lambda e, x=r: abrir_reprogramar(x)),
                    ft.IconButton(icon=ft.Icons.CANCEL, tooltip="Cancelar reserva",
                                  icon_color=ft.Colors.RED_400,
                                  on_click=lambda e, x=r: pedir_cancelar(x)),
                ]
            celdas.append(ft.DataCell(ft.Row(botones, spacing=0)))
        return ft.DataRow(cells=celdas)

    def refrescar_tabla() -> None:
        claves = {
            0: lambda r: r.customer_name.lower(),
            1: lambda r: r.check_in,
            2: lambda r: r.check_out,
            3: lambda r: (r.room.title if r.room else "").lower(),
            4: lambda r: r.total_price,
        }
        # Acciones guardadas sin conexión: se muestran junto a los datos del servidor.
        guardadas = cola_offline.listar()
        estado["pend"] = {-p.id: p for p in guardadas if p.tipo == cola_offline.CREAR_RESERVA}
        cancelando = {p.objetivo for p in guardadas if p.tipo == cola_offline.CANCELAR_RESERVA}
        reales = [replace(r, status="cancel_pendiente") if r.id in cancelando else r
                  for r in estado["items"]]
        items = sorted(reales, key=claves.get(estado["col"], claves[1]),
                       reverse=not estado["asc"])
        sin_filtros = not (estado["texto"] or estado["desde"] or estado["hasta"]) \
            and estado["estado"] in ("todos", "pending")
        nuevas = ([_reserva_pendiente(p, estado["habitaciones"]) for p in estado["pend"].values()]
                  if estado["pagina"] == 1 and sin_filtros else [])
        tabla.sort_column_index = estado["col"]
        tabla.sort_ascending = estado["asc"]
        tabla.rows = [_fila(r) for r in nuevas + items]
        vacio.value = ("No hay reservas con esos filtros." if es_admin or any(
            [estado["texto"], estado["desde"], estado["hasta"], estado["estado"] != "todos"])
            else "Aún no tienes reservas. Pulsa «Reservar» para crear la primera.")
        vacio.visible = not tabla.rows
        meta = estado["meta"]
        actual, ultima = meta.get("current_page", 1), meta.get("last_page", 1)
        texto_pagina.value = f"Página {actual} de {ultima}"
        boton_ant.disabled = actual <= 1
        boton_sig.disabled = actual >= ultima
        boton_desde.content = f"Desde: {estado['desde']}" if estado["desde"] else "Desde"
        boton_hasta.content = f"Hasta: {estado['hasta']}" if estado["hasta"] else "Hasta"
        page.update()

    def al_ordenar(e):
        estado["col"], estado["asc"] = e.column_index, e.ascending
        refrescar_tabla()

    for i in range(5):
        columnas[i].on_sort = al_ordenar

    # ---------- carga desde la API (los filtros los aplica el servidor) ----------
    async def cargar(e=None):
        cargando.visible = True
        caja_error.visible = False
        page.update()
        try:
            habs, _ = await asyncio.to_thread(habitaciones_service.listar, per_page=50)
            estado["habitaciones"] = habs
            items, meta = await asyncio.to_thread(reservas_service.listar, **_parametros(estado))
            estado["items"], estado["meta"] = items, meta
            refrescar_tabla()
        except Exception as ex:
            texto_error.value = await manejar_error(page, ex, al_sesion_vencida)
            caja_error.visible = True
        finally:
            cargando.visible = False
            page.update()

    async def filtrar(e=None):
        estado["pagina"] = 1
        estado["texto"] = (buscar.value or "").strip()
        estado["estado"] = filtro_estado.value or "todos"
        await cargar()

    async def limpiar(e):
        buscar.value = ""
        filtro_estado.value = "todos"
        estado["desde"] = estado["hasta"] = None
        await filtrar()

    def elegir_desde(e):
        def listo(d):
            if estado["hasta"] and d > estado["hasta"]:
                mostrar_mensaje(page, "«Desde» no puede ser posterior a «Hasta».", "alerta")
                return
            estado["desde"] = d
            page.run_task(filtrar)
        elegir_fecha(page, listo, inicial=estado["desde"])

    def elegir_hasta(e):
        def listo(d):
            if estado["desde"] and d < estado["desde"]:
                mostrar_mensaje(page, "«Hasta» no puede ser anterior a «Desde».", "alerta")
                return
            estado["hasta"] = d
            page.run_task(filtrar)
        elegir_fecha(page, listo, inicial=estado["hasta"])

    async def pagina_anterior(e):
        estado["pagina"] -= 1
        await cargar()

    async def pagina_siguiente(e):
        estado["pagina"] += 1
        await cargar()

    async def al_escribir(e):
        valor = buscar.value
        await asyncio.sleep(0.5)          # espera a que termine de escribir
        if buscar.value == valor:
            await filtrar()

    buscar.on_submit = filtrar
    buscar.on_change = al_escribir
    filtro_estado.on_select = filtrar
    boton_desde.on_click = elegir_desde
    boton_hasta.on_click = elegir_hasta
    boton_limpiar.on_click = limpiar
    boton_reintentar.on_click = cargar
    boton_ant.on_click = pagina_anterior
    boton_sig.on_click = pagina_siguiente

    # ---------- crear / editar ----------
    def abrir_formulario(res: Reserva | None = None, hab_inicial=None) -> None:
        habitacion = ft.Dropdown(
            label="Habitación",
            value=str(res.room_id) if res and res.room_id else (str(hab_inicial.id) if hab_inicial else None),
            options=[ft.DropdownOption(key=str(h.id), text=h.title)
                     for h in estado["habitaciones"] if h.is_active or es_admin],
        )
        nombre = ft.TextField(label="Nombre del huésped",
                              value=res.customer_name if res else (usuario.name if not es_admin else ""))
        correo = ft.TextField(label="Correo",
                              value=res.customer_email if res else (usuario.email if not es_admin else ""),
                              keyboard_type=ft.KeyboardType.EMAIL)
        telefono = ft.TextField(label="Teléfono (opcional)", value=res.customer_phone if res else "",
                                keyboard_type=ft.KeyboardType.PHONE)
        entrada = ft.TextField(label="Entrada", value=res.check_in[:10] if res else "",
                               read_only=True, expand=True)
        salida = ft.TextField(label="Salida", value=res.check_out[:10] if res else "",
                              read_only=True, expand=True)
        estado_dd = ft.Dropdown(
            label="Estado", value=res.status if res else "pending",
            options=[ft.DropdownOption(key=k, text=v) for k, v in ESTADOS_RESERVA.items()],
        )
        pedidos = ft.TextField(label="Peticiones especiales (opcional)", multiline=True,
                               min_lines=2, max_lines=3,
                               value=res.special_requests if res else "")

        departamento = ft.TextField(label="Departamento de origen (opcional)",
                                    value=res.departamento_origen if res else "")
        ciudad = ft.TextField(label="Ciudad de origen (opcional)",
                              value=res.ciudad_origen if res else "")
        total_texto = ft.Text(weight=ft.FontWeight.BOLD)

        def recalcular() -> float | None:
            """Estimación del total (la API lo calcula al guardar): noches x precio por noche."""
            hab = next((h for h in estado["habitaciones"] if str(h.id) == habitacion.value), None)
            if hab and entrada.value and salida.value:
                noches = (date.fromisoformat(salida.value) - date.fromisoformat(entrada.value)).days
                if noches > 0:
                    total = noches * hab.price_per_night
                    total_texto.value = f"Total estimado: {_dinero(total)} ({noches} noche{'s' if noches > 1 else ''})"
                    return total
            total_texto.value = "Total estimado: —"
            return None

        recalcular()
        habitacion.on_select = lambda e: (recalcular(), page.update())

        def asignar(campo: ft.TextField):
            def poner(d: date):
                campo.value = d.isoformat()
                poner_error(campo, None)
                recalcular()
                page.update()
            return poner

        def abrir_selector(campo: ft.TextField):
            def abrir(e):
                inicial = date.fromisoformat(campo.value) if campo.value else None
                elegir_fecha(page, asignar(campo), inicial=inicial)
            return abrir

        async def guardar(e):
            poner_error(habitacion, None if habitacion.value else "Selecciona una habitación.")
            poner_error(nombre, validar_texto(nombre.value, 3, 100))
            poner_error(correo, validar_email(correo.value))
            poner_error(telefono, validar_telefono(telefono.value))
            err_in, err_out = validar_fechas(entrada.value, salida.value,
                                             permitir_pasado=res is not None)
            poner_error(entrada, err_in)
            poner_error(salida, err_out)
            poner_error(pedidos, validar_texto(pedidos.value, 3, 300, obligatorio=False))
            poner_error(departamento, validar_texto(departamento.value, 3, 60, obligatorio=False))
            poner_error(ciudad, validar_texto(ciudad.value, 3, 60, obligatorio=False))
            campos = (habitacion, nombre, correo, telefono, entrada, salida, pedidos,
                      departamento, ciudad)
            if any(tiene_error(c) for c in campos):
                page.update()
                return

            async def confirmado():
                datos = {
                    "room_id": int(habitacion.value),
                    "customer_name": nombre.value.strip(),
                    "customer_email": correo.value.strip(),
                    "customer_phone": (telefono.value or "").strip() or None,
                    "check_in": entrada.value,
                    "check_out": salida.value,
                    "special_requests": (pedidos.value or "").strip() or None,
                    "departamento_origen": (departamento.value or "").strip() or None,
                    "ciudad_origen": (ciudad.value or "").strip() or None,
                }
                # El estado de una reserva nueva siempre es "pending" (lo fija la API).
                # Al editar solo se envía si el admin lo cambió.
                if res and estado_dd.value != res.status:
                    datos["status"] = estado_dd.value
                try:
                    if res:
                        await asyncio.to_thread(reservas_service.actualizar, res.id, datos)
                    else:
                        await asyncio.to_thread(reservas_service.crear, datos)
                except ValidacionError as ex:      # 422: errores por campo
                    destino = {"room_id": habitacion, "customer_name": nombre,
                               "customer_email": correo, "customer_phone": telefono,
                               "check_in": entrada, "check_out": salida,
                               "special_requests": pedidos, "status": estado_dd,
                               "departamento_origen": departamento, "ciudad_origen": ciudad}
                    avisar_cruce(page, ex)   # regla de negocio: habitación ya reservada
                    for clave, campo in destino.items():
                        poner_error(campo, " ".join(ex.errores.get(clave, [])) or None)
                    if not any(k in ex.errores for k in destino):
                        mostrar_mensaje(page, ex.mensaje, "error")
                    page.update()
                    return
                except SinConexionError as ex:
                    if res is None and ex.sin_red:      # sin internet: se guarda y se envía luego
                        guardar_sin_conexion(datos)
                        return
                    await manejar_error(page, ex, al_sesion_vencida)
                    return
                except Exception as ex:
                    await manejar_error(page, ex, al_sesion_vencida)
                    return
                page.pop_dialog()
                mostrar_mensaje(page, "Reserva guardada.", "exito")
                await cargar()

            confirmar(page, "Confirmar",
                      "¿Guardar los cambios de la reserva?" if res else "¿Crear la reserva?",
                      confirmado)

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar reserva" if res else ("Nueva reserva" if es_admin else "Reservar habitación")),
            content=ft.Column([
                habitacion, nombre, correo, telefono,
                ft.Row([entrada, ft.IconButton(icon=ft.Icons.CALENDAR_MONTH, tooltip="Elegir entrada",
                                               on_click=abrir_selector(entrada))]),
                ft.Row([salida, ft.IconButton(icon=ft.Icons.CALENDAR_MONTH, tooltip="Elegir salida",
                                              on_click=abrir_selector(salida))]),
                total_texto, *([estado_dd] if res else []), departamento, ciudad, pedidos,
            ], width=380, height=560, scroll=ft.ScrollMode.AUTO),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                ft.Button(content="Guardar", icon=ft.Icons.SAVE, on_click=guardar),
            ],
        ))

    # ---------- acciones guardadas sin conexión ----------
    def guardar_sin_conexion(datos: dict) -> None:
        conexion.marcar_sin_conexion()
        if cola_offline.encolar_reserva(datos) is None:
            mostrar_mensaje(page, "Sin conexión y no se pudo guardar la reserva en el dispositivo.", "error")
            return
        page.pop_dialog()
        mostrar_mensaje(page, "Sin conexión: la reserva quedó guardada y se enviará sola al volver la red. "
                              "Si las fechas ya no están libres, te avisaremos.", "alerta")
        refrescar_tabla()

    def ver_motivo(p) -> None:
        page.show_dialog(ft.AlertDialog(
            title=ft.Text("No se pudo enviar"),
            content=ft.Text(f"{p.resumen}\n\n{p.error or 'El servidor la rechazó.'}"),
            actions=[ft.TextButton("Cerrar", on_click=lambda e: page.pop_dialog())]))

    def pedir_descartar(p) -> None:
        async def descartar():
            cola_offline.descartar(p.id)
            refrescar_tabla()
            mostrar_mensaje(page, "Reserva descartada.", "info")

        confirmar(page, "Descartar reserva",
                  "Esta reserva todavía no se envió al servidor. ¿Descartarla?", descartar)

    # ---------- eliminar ----------
    def pedir_eliminar(res: Reserva) -> None:
        async def eliminar():
            try:
                await asyncio.to_thread(reservas_service.eliminar, res.id)
            except Exception as ex:
                await manejar_error(page, ex, al_sesion_vencida)
                return
            mostrar_mensaje(page, "Reserva eliminada.", "exito")
            await cargar()

        confirmar(page, "Eliminar reserva",
                  f"¿Eliminar la reserva de «{res.customer_name}»? No se puede deshacer.", eliminar)

    # ---------- cancelar (cliente) ----------
    def pedir_cancelar(res: Reserva) -> None:
        async def cancelar():
            try:
                await asyncio.to_thread(reservas_service.actualizar, res.id,
                                        {"status": "cancelled"})
            except SinConexionError as ex:
                if ex.sin_red:                          # sin internet: se guarda y se envía luego
                    conexion.marcar_sin_conexion()
                    if cola_offline.encolar_cancelacion(
                            res.id, f"{res.check_in[:10]} al {res.check_out[:10]}") is None:
                        mostrar_mensaje(page, "Sin conexión y no se pudo guardar la cancelación.", "error")
                    else:
                        mostrar_mensaje(page, "Sin conexión: la cancelación quedó guardada y se "
                                              "enviará sola al volver la red.", "alerta")
                        refrescar_tabla()
                    return
                await manejar_error(page, ex, al_sesion_vencida)
                return
            except Exception as ex:
                await manejar_error(page, ex, al_sesion_vencida)
                return
            mostrar_mensaje(page, "Reserva cancelada.", "exito")
            await cargar()

        confirmar(page, "Cancelar reserva",
                  f"¿Cancelar tu reserva del {res.check_in[:10]} al {res.check_out[:10]}?",
                  cancelar)

    # ---------- reprogramar (cliente) ----------
    def abrir_reprogramar(res: Reserva) -> None:
        entrada = ft.TextField(label="Nueva entrada", value=res.check_in[:10],
                               read_only=True, expand=True)
        salida = ft.TextField(label="Nueva salida", value=res.check_out[:10],
                              read_only=True, expand=True)

        def selector(campo: ft.TextField):
            def abrir(e):
                def poner(d: date):
                    campo.value = d.isoformat()
                    poner_error(campo, None)
                    page.update()
                inicial = date.fromisoformat(campo.value) if campo.value else None
                elegir_fecha(page, poner, inicial=inicial)
            return abrir

        async def guardar(e):
            err_in, err_out = validar_fechas(entrada.value, salida.value)
            poner_error(entrada, err_in)
            poner_error(salida, err_out)
            if tiene_error(entrada) or tiene_error(salida):
                page.update()
                return

            async def confirmado():
                datos = {"check_in": entrada.value, "check_out": salida.value}
                try:
                    await asyncio.to_thread(reservas_service.actualizar, res.id, datos)
                except ValidacionError as ex:
                    avisar_cruce(page, ex)   # regla de negocio: habitación ya reservada
                    poner_error(entrada, " ".join(ex.errores.get("check_in", [])) or None)
                    poner_error(salida, " ".join(ex.errores.get("check_out", [])) or None)
                    if not any(k in ex.errores for k in ("check_in", "check_out")):
                        mostrar_mensaje(page, ex.mensaje, "error")
                    page.update()
                    return
                except Exception as ex:
                    await manejar_error(page, ex, al_sesion_vencida)
                    return
                page.pop_dialog()
                mostrar_mensaje(page, "Reserva reprogramada. El total se recalculó.", "exito")
                await cargar()

            confirmar(page, "Reprogramar", "¿Cambiar las fechas de tu reserva?", confirmado)

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Reprogramar reserva"),
            content=ft.Column([
                ft.Text(f"Habitación: {res.room.title if res.room else '—'}"),
                ft.Row([entrada, ft.IconButton(icon=ft.Icons.CALENDAR_MONTH,
                                               tooltip="Elegir entrada",
                                               on_click=selector(entrada))]),
                ft.Row([salida, ft.IconButton(icon=ft.Icons.CALENDAR_MONTH,
                                              tooltip="Elegir salida",
                                              on_click=selector(salida))]),
                ft.Text("El total se recalculará con las nuevas fechas.", italic=True),
            ], tight=True, width=380),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                ft.Button(content="Guardar", icon=ft.Icons.SAVE, on_click=guardar),
            ],
        ))

    # ---------- diseño ----------
    filtros = [buscar, filtro_estado, boton_desde, boton_hasta, boton_limpiar, cargando]
    filtros.append(ft.Button(content="Nueva" if es_admin else "Reservar",
                             icon=ft.Icons.ADD if es_admin else ft.Icons.EVENT_AVAILABLE,
                             on_click=lambda e: abrir_formulario()))
    control = ft.Column(
        [
            ft.Container(height=8),   # evita que se corte la etiqueta de los campos
            ft.Row(filtros, wrap=True),
            caja_error,
            vacio,
            ft.Row([tabla], scroll=ft.ScrollMode.AUTO),
            ft.Row([boton_ant, texto_pagina, boton_sig], alignment=ft.MainAxisAlignment.CENTER),
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )
    async def cargar_inicial(e=None):
        await cargar()
        if habitacion_inicial:      # llegó desde «Reservar» en una habitación
            abrir_formulario(None, habitacion_inicial)

    return control, cargar_inicial
