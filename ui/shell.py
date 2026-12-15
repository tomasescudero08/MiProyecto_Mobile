"""Estructura de la app tras iniciar sesión: barra superior, menú lateral y cuerpo."""
import asyncio

import flet as ft

from models import Usuario
from services import cola_offline, conexion
from services.api_client import ApiError, NoAutenticadoError, api
from ui.components import ALERTA, EXITO, logo, mostrar_mensaje
from ui.theme import GRIS_CALIDO, ORO, ORO_OSCURO
from ui.screens.ajustes_screen import construir_ajustes
from ui.screens.categorias_screen import construir_categorias
from ui.screens.conflictos_screen import construir_conflictos
from ui.screens.dashboard_screen import construir_dashboard
from ui.screens.habitaciones_screen import construir_habitaciones
from ui.screens.reportes_screen import construir_reportes
from ui.screens.reservas_screen import construir_reservas

# (título, ícono, ícono seleccionado, constructor de la pantalla)
# Cada constructor devuelve (control, cargar), donde `cargar` es una función async.
MENU = [
    ("Dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD, construir_dashboard),
    ("Categorías", ft.Icons.CATEGORY_OUTLINED, ft.Icons.CATEGORY, construir_categorias),
    ("Habitaciones", ft.Icons.BED_OUTLINED, ft.Icons.BED, construir_habitaciones),
    ("Reservas", ft.Icons.EVENT_NOTE_OUTLINED, ft.Icons.EVENT_NOTE, construir_reservas),
    ("Historial de cruces", ft.Icons.EVENT_BUSY_OUTLINED, ft.Icons.EVENT_BUSY, construir_conflictos),
    ("Reportes", ft.Icons.ASSESSMENT_OUTLINED, ft.Icons.ASSESSMENT, construir_reportes),
    ("Ajustes", ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS, construir_ajustes),
    # Siguientes pasos: regla de negocio, API pública, ...
]


_vigilancia = 0   # identifica la vigilancia activa: al montar la app de nuevo, la anterior termina


async def montar_app(page: ft.Page, usuario: Usuario, al_cerrar_sesion,
                     al_sesion_vencida, al_cambiar_tema, indice_inicial: int = 0) -> None:
    global _vigilancia
    # El cliente solo ve sus propias reservas (lo filtra la API), por eso el nombre cambia.
    menu = [("Mis reservas" if nombre == "Reservas" and not usuario.es_admin else nombre,
             icono, icono_sel, constructor)
            for nombre, icono, icono_sel, constructor in MENU
            # El historial de cruces es solo para administradores.
            if usuario.es_admin or constructor is not construir_conflictos]
    titulo = ft.Text(weight=ft.FontWeight.BOLD, color=ORO, size=16)
    cuerpo = ft.Container(expand=True, padding=16)

    # Indicador de conexión: franja bajo la barra superior, siempre visible.
    fila_estado = ft.Row(spacing=6)
    barra_estado = ft.Container(content=fila_estado, padding=ft.Padding(left=16, right=16, top=4, bottom=4))
    ultimo_texto = {"valor": None}

    def pintar_estado() -> None:
        sync = conexion.formato(conexion.ultima_sincronizacion())
        por_enviar, con_error = cola_offline.contar()
        extra = (f" · {por_enviar} por enviar" if por_enviar else "") \
            + (f" · {con_error} con error" if con_error else "")
        if conexion.estado.en_linea:
            texto = f"En línea · Última sincronización: {sync}{extra}"
            icono, color_icono, color_texto, fondo = ft.Icons.CLOUD_DONE, EXITO, GRIS_CALIDO, None
        else:
            texto = f"Sin conexión · mostrando datos guardados · Última sincronización: {sync}{extra}"
            icono, color_icono, color_texto, fondo = ft.Icons.CLOUD_OFF, ft.Colors.BLACK, ft.Colors.BLACK, ALERTA
        if texto == ultimo_texto["valor"]:
            return
        ultimo_texto["valor"] = texto
        fila_estado.controls = [ft.Icon(icono, size=14, color=color_icono),
                                ft.Text(texto, size=11, color=color_texto, expand=True)]
        barra_estado.bgcolor = fondo
        page.update()

    async def navegar(indice: int, **extra) -> None:
        conexion.estado.pantalla = indice   # para volver aquí si la sesión vence
        nombre, _, _, constructor = menu[indice]
        titulo.value = nombre
        if constructor is construir_habitaciones:
            extra["al_reservar"] = reservar_habitacion
        elif constructor is construir_ajustes:
            extra["al_cerrar_sesion"] = al_cerrar_sesion
            extra["al_cambiar_tema"] = al_cambiar_tema
        control, cargar = constructor(page, usuario, al_sesion_vencida, **extra)
        cuerpo.content = control
        page.update()
        await cargar()
        pintar_estado()

    async def reservar_habitacion(habitacion) -> None:
        """Desde una habitación: abre Reservas con el formulario listo."""
        indice = next(i for i, (_, _, _, c) in enumerate(menu) if c is construir_reservas)
        page.drawer.selected_index = indice
        await navegar(indice, habitacion_inicial=habitacion)

    async def al_cambiar_destino(e):
        await page.close_drawer()
        await navegar(e.control.selected_index)

    async def abrir_menu(e):
        await page.show_drawer()

    indice = min(max(indice_inicial, 0), len(menu) - 1)
    page.drawer = ft.NavigationDrawer(
        selected_index=indice,
        indicator_color=ORO_OSCURO,
        on_change=al_cambiar_destino,
        controls=[
            ft.Container(
                padding=20,
                content=ft.Column([
                    logo(30),
                    ft.Text("HOSPEDAJE DE LUJO",
                            style=ft.TextStyle(size=10, color=GRIS_CALIDO, letter_spacing=3)),
                    ft.Container(height=10),
                    ft.Row([ft.Icon(ft.Icons.ACCOUNT_CIRCLE, color=ORO),
                            ft.Column([
                                ft.Text(usuario.name, weight=ft.FontWeight.BOLD),
                                ft.Text(usuario.role.capitalize(), size=12, color=ORO),
                            ], spacing=0)], spacing=10),
                ], spacing=4),
            ),
            ft.Divider(color=ORO_OSCURO),
            *[ft.NavigationDrawerDestination(label=nombre, icon=icono, selected_icon=icono_sel)
              for nombre, icono, icono_sel, _ in menu],
        ],
    )
    page.appbar = ft.AppBar(
        leading=ft.IconButton(icon=ft.Icons.MENU, tooltip="Menú", on_click=abrir_menu),
        title=ft.Row([logo(22), ft.Container(width=1, height=18, bgcolor=ORO_OSCURO), titulo],
                     spacing=12),
        # El cambio de tema y el cierre de sesión viven en la pantalla Ajustes.
    )
    page.controls.clear()
    page.add(ft.SafeArea(
        content=ft.Column([ft.Divider(height=1, color=ORO_OSCURO), barra_estado, cuerpo],
                          spacing=0, expand=True),
        expand=True))
    pintar_estado()

    def aviso_envio(r) -> tuple[str, str] | None:
        """Mensaje para el usuario tras enviar las acciones guardadas sin conexión."""
        partes = []
        if r.enviadas:
            partes.append("Se envió 1 acción guardada." if r.enviadas == 1
                          else f"Se enviaron {r.enviadas} acciones guardadas.")
        if r.fallidas:
            resumen, motivo = r.fallidas[0]
            mas = f" (y {len(r.fallidas) - 1} más)" if len(r.fallidas) > 1 else ""
            partes.append(f"No se pudo enviar: {resumen}. {motivo}{mas}")
        if not partes:
            return None
        return " ".join(partes), ("error" if r.fallidas else "exito")

    async def vigilar(mi_id: int) -> None:
        """Cada pocos segundos comprueba la conexión; al recuperarla envía lo guardado y actualiza."""
        tick, estaba_en_linea = 0, True
        while mi_id == _vigilancia and api.token:
            await asyncio.sleep(3)
            tick += 1
            aviso, refrescar = None, False
            if tick % 3 == 0:        # cada ~9 segundos
                try:
                    await asyncio.to_thread(api.ping)
                except NoAutenticadoError:
                    await al_sesion_vencida()     # token vencido: pide iniciar sesión de nuevo
                    return
                except ApiError:
                    pass                           # sin conexión: el estado ya quedó marcado
                if conexion.estado.en_linea and cola_offline.contar()[0]:
                    try:   # hay acciones guardadas sin conexión: se envían en orden
                        envio = await asyncio.to_thread(cola_offline.sincronizar)
                    except NoAutenticadoError:
                        await al_sesion_vencida()  # la cola se conserva hasta volver a entrar
                        return
                    except ApiError:
                        envio = None
                    if envio:
                        aviso = aviso_envio(envio)
                        refrescar = bool(envio.enviadas or envio.fallidas)
            pintar_estado()
            if conexion.estado.en_linea and not estaba_en_linea:
                aviso = aviso or ("Conexión recuperada. Datos actualizados.", "exito")
                refrescar = True
            estaba_en_linea = conexion.estado.en_linea
            if aviso:
                mostrar_mensaje(page, *aviso)
            if refrescar:
                await navegar(conexion.estado.pantalla)   # vuelve a descargar y guarda la copia

    _vigilancia += 1
    page.run_task(vigilar, _vigilancia)
    await navegar(indice)
