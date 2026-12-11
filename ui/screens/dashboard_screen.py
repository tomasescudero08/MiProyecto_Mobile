"""Dashboard: indicadores, gráficos (BarChart, PieChart, LineChart) y últimas reservas.

Todo se calcula con datos de la API. El cliente ve el resumen de sus propias reservas
(la API ya filtra por usuario) y el admin el de todas.
"""
import asyncio
from datetime import date

import flet as ft
import flet_charts as fch

from models import Reserva, Usuario
from services.categorias_service import categorias_service
from services.reservas_service import reservas_service
from ui.components import (ALERTA, COLOR_ESTADO_RESERVA, ERROR, ESTADOS_RESERVA,
                           EXITO, dinero, dinero_corto, manejar_error,
                           titulo_seccion)
from ui.theme import ORO, ORO_CLARO

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
PALETA = [ORO, "#8A6D1B", ORO_CLARO, "#6F6F6F", "#B07D3A", "#4F7F6A", "#8C5A4A", "#A8A08C"]


def _dinero(valor: float) -> str:
    return dinero(valor)


def _corto(valor: float) -> str:
    return dinero_corto(valor)

def _meses() -> list[tuple[int, int]]:
    """Seis meses: 2 antes del actual, el actual y 3 después (por fecha de entrada)."""
    base = date.today().year * 12 + date.today().month - 1
    return [((base + i) // 12, (base + i) % 12 + 1) for i in range(-2, 4)]


def _tarjeta(icono, titulo: str, valor: str, color) -> ft.Card:
    return ft.Card(clip_behavior=ft.ClipBehavior.ANTI_ALIAS, content=ft.Container(
        width=190, height=96,
        content=ft.Row([
            ft.Container(width=4, height=96, bgcolor=color),
            ft.Container(padding=14, content=ft.Column([
                ft.Row([ft.Icon(icono, color=color, size=18), ft.Text(titulo, size=12)], spacing=6),
                ft.Text(valor, size=22, weight=ft.FontWeight.BOLD),
            ], spacing=6)),
        ], spacing=0),
    ))


def _bloque(titulo: str, grafico: ft.Control, ancho: int = 440, alto: int = 230) -> ft.Control:
    return ft.Container(width=ancho, content=ft.Column([
        ft.Text(titulo, weight=ft.FontWeight.BOLD),
        ft.Container(content=grafico, height=alto),
    ]))


def construir_dashboard(page: ft.Page, usuario: Usuario, al_sesion_vencida):
    es_admin = usuario.es_admin
    cargando = ft.ProgressRing(width=20, height=20, visible=False)
    texto_error = ft.Text(color=ft.Colors.RED_400)
    boton_reintentar = ft.TextButton("Reintentar")
    caja_error = ft.Row([texto_error, boton_reintentar], visible=False)
    cuerpo = ft.Column(spacing=16)

    # ---------- cálculos ----------
    def _kpis(reservas: list[Reserva]) -> ft.Control:
        por_estado = {e: sum(1 for r in reservas if r.status == e) for e in ESTADOS_RESERVA}
        ingresos = sum(r.total_price for r in reservas if r.status == "confirmed")
        return ft.Row([
            _tarjeta(ft.Icons.EVENT_NOTE, "Reservas", str(len(reservas)), ORO),
            _tarjeta(ft.Icons.HOURGLASS_TOP, "Pendientes", str(por_estado["pending"]), ALERTA),
            _tarjeta(ft.Icons.CHECK_CIRCLE, "Confirmadas", str(por_estado["confirmed"]), EXITO),
            _tarjeta(ft.Icons.CANCEL, "Canceladas", str(por_estado["cancelled"]), ERROR),
            _tarjeta(ft.Icons.PAYMENTS,
                     "Ingresos confirmados" if es_admin else "Total confirmado",
                     _dinero(ingresos), ORO_CLARO),
        ], wrap=True)

    def _barras(reservas: list[Reserva]) -> ft.Control:
        meses = _meses()
        indice = {m: i for i, m in enumerate(meses)}
        conteo = {e: [0] * 6 for e in ("pending", "confirmed", "cancelled")}
        for r in reservas:
            try:
                clave = (int(r.check_in[:4]), int(r.check_in[5:7]))
            except ValueError:
                continue
            if clave in indice and r.status in conteo:
                conteo[r.status][indice[clave]] += 1
        maximo = max([max(v) for v in conteo.values()] + [1])
        grupos = [
            fch.BarChartGroup(x=i, rods=[
                fch.BarChartRod(from_y=0, to_y=conteo[e][i], width=12,
                                color=COLOR_ESTADO_RESERVA[e])
                for e in ("pending", "confirmed", "cancelled")
            ])
            for i in range(6)
        ]
        return fch.BarChart(
            groups=grupos, min_y=0, max_y=maximo + 1, interactive=True,
            tooltip=fch.BarChartTooltip(),
            left_axis=fch.ChartAxis(label_size=30),
            bottom_axis=fch.ChartAxis(label_size=30, labels=[
                fch.ChartAxisLabel(value=i, label=ft.Text(MESES[m - 1]))
                for i, (_, m) in enumerate(meses)]),
        )

    def _circular(reservas: list[Reserva], categorias) -> ft.Control:
        nombres = {c.id: c.name for c in categorias}
        conteo: dict[str, int] = {}
        for r in reservas:
            nombre = nombres.get(r.room.category_id, "Sin categoría") if r.room else "Sin categoría"
            conteo[nombre] = conteo.get(nombre, 0) + 1
        secciones, leyenda = [], []
        for i, (nombre, n) in enumerate(sorted(conteo.items(), key=lambda x: -x[1])):
            color = PALETA[i % len(PALETA)]
            secciones.append(fch.PieChartSection(
                value=n, title=str(n), color=color, radius=70,
                title_style=ft.TextStyle(color=ft.Colors.WHITE, size=12,
                                         weight=ft.FontWeight.BOLD)))
            leyenda.append(ft.Row([
                ft.Container(width=12, height=12, bgcolor=color, border_radius=6),
                ft.Text(f"{nombre} ({n})", size=12),
            ], spacing=6))
        grafico = fch.PieChart(sections=secciones, center_space_radius=35, sections_space=2)
        return ft.Column([ft.Container(content=grafico, height=190), ft.Row(leyenda, wrap=True)])

    def _linea(reservas: list[Reserva]) -> ft.Control:
        meses = _meses()
        indice = {m: i for i, m in enumerate(meses)}
        ingresos = [0.0] * 6
        for r in reservas:
            if r.status != "confirmed":
                continue
            try:
                clave = (int(r.check_in[:4]), int(r.check_in[5:7]))
            except ValueError:
                continue
            if clave in indice:
                ingresos[indice[clave]] += r.total_price
        tope = max(ingresos + [1]) * 1.2
        return fch.LineChart(
            data_series=[fch.LineChartData(
                color=ORO, stroke_width=4, curved=True,
                points=[fch.LineChartDataPoint(i, v) for i, v in enumerate(ingresos)])],
            min_x=0, max_x=5, min_y=0, max_y=tope, interactive=True,
            tooltip=fch.LineChartTooltip(),
            left_axis=fch.ChartAxis(label_size=56, labels=[
                fch.ChartAxisLabel(value=v, label=ft.Text(_corto(v), size=11))
                for v in (0, tope / 2, tope)]),
            bottom_axis=fch.ChartAxis(label_size=30, labels=[
                fch.ChartAxisLabel(value=i, label=ft.Text(MESES[m - 1]))
                for i, (_, m) in enumerate(meses)]),
        )

    def _ultimas(reservas: list[Reserva]) -> ft.Control:
        recientes = sorted(reservas, key=lambda r: (r.created_at, r.id), reverse=True)[:5]
        return ft.Column([
            ft.ListTile(
                leading=ft.Icon(ft.Icons.EVENT_NOTE),
                title=ft.Text(r.customer_name),
                subtitle=ft.Text(f"{r.room.title if r.room else '—'} · {r.check_in[:10]} → {r.check_out[:10]}"),
                trailing=ft.Text(ESTADOS_RESERVA.get(r.status, r.status),
                                 color=COLOR_ESTADO_RESERVA.get(r.status, ALERTA),
                                 weight=ft.FontWeight.BOLD),
            ) for r in recientes
        ])

    # ---------- carga desde la API ----------
    async def cargar(e=None):
        cargando.visible = True
        caja_error.visible = False
        page.update()
        try:
            reservas = await asyncio.to_thread(reservas_service.todas)
            categorias = await asyncio.to_thread(categorias_service.todas)
            if not reservas:
                cuerpo.controls = [ft.Text(
                    "Aún no hay reservas para mostrar." if es_admin
                    else "Aún no tienes reservas. Crea la primera desde «Mis reservas».",
                    italic=True)]
            else:
                cuerpo.controls = [
                    _kpis(reservas),
                    ft.Row([
                        _bloque("Reservas por mes de entrada", _barras(reservas)),
                        _bloque("Reservas por categoría", _circular(reservas, categorias), alto=280),
                    ], wrap=True, spacing=24, run_spacing=24),
                    # Los ingresos del hotel solo le interesan al administrador.
                    *([_bloque("Tendencia de ingresos confirmados", _linea(reservas), ancho=900)]
                      if es_admin else []),
                    titulo_seccion("Últimas reservas"),
                    _ultimas(reservas),
                ]
        except Exception as ex:
            texto_error.value = await manejar_error(page, ex, al_sesion_vencida)
            caja_error.visible = True
        finally:
            cargando.visible = False
            page.update()

    boton_reintentar.on_click = cargar

    control = ft.Column(
        [
            ft.Container(height=8),
            ft.Row([
                titulo_seccion("Resumen general" if es_admin else "Resumen de tus reservas"),
                cargando,
            ]),
            caja_error,
            cuerpo,
        ],
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )
    return control, cargar