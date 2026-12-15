"""Copia local (SQLite) de las respuestas de la API para el modo sin conexión.

Cada consulta GET exitosa se guarda con su ruta y sus filtros como clave. Si luego no hay
conexión, la app muestra la última copia guardada de esa misma consulta.
En Android la base de datos queda en la carpeta privada de la app (FLET_APP_STORAGE_DATA).
"""
import json
import os
import sqlite3
import time
from contextlib import closing
from urllib.parse import urlencode


def _ruta_db() -> str:
    base = os.getenv("FLET_APP_STORAGE_DATA")
    if not base:   # en el computador: carpeta junto al proyecto (está en .gitignore)
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        base = os.path.join(raiz, "datos_locales")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "hotelpro_cache.db")


def _conectar() -> sqlite3.Connection:
    con = sqlite3.connect(_ruta_db(), timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS respuestas ("
                "clave TEXT PRIMARY KEY, cuerpo TEXT NOT NULL, guardado REAL NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS meta (clave TEXT PRIMARY KEY, valor TEXT)")
    # Cola de acciones hechas sin conexión (se envían solas al volver la red).
    con.execute("CREATE TABLE IF NOT EXISTS pendientes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT NOT NULL, metodo TEXT NOT NULL, "
                "ruta TEXT NOT NULL, cuerpo TEXT, objetivo INTEGER, resumen TEXT, "
                "clave_unica TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'pendiente', "
                "error TEXT, intentos INTEGER NOT NULL DEFAULT 0, creado REAL NOT NULL)")
    return con


def clave(ruta: str, params: dict | None = None) -> str:
    """Identifica una consulta: ruta + filtros (sin los vacíos), siempre en el mismo orden."""
    filtros = sorted((k, str(v)) for k, v in (params or {}).items() if v not in (None, ""))
    return ruta.strip("/") + ("?" + urlencode(filtros) if filtros else "")


def guardar(clave_consulta: str, datos) -> float:
    """Guarda (o reemplaza) la respuesta de una consulta. Devuelve la hora de guardado."""
    ahora = time.time()
    try:
        with closing(_conectar()) as con, con:
            con.execute("INSERT OR REPLACE INTO respuestas VALUES (?, ?, ?)",
                        (clave_consulta, json.dumps(datos, ensure_ascii=False), ahora))
    except sqlite3.Error:
        pass   # si el disco falla, la app sigue funcionando sin copia local
    return ahora


def leer(clave_consulta: str):
    """Devuelve (datos, hora_de_guardado) o None si esa consulta nunca se guardó."""
    try:
        with closing(_conectar()) as con:
            fila = con.execute("SELECT cuerpo, guardado FROM respuestas WHERE clave = ?",
                               (clave_consulta,)).fetchone()
    except sqlite3.Error:
        return None
    return (json.loads(fila[0]), fila[1]) if fila else None


def ultima_sincronizacion() -> float | None:
    """Hora de la copia más reciente guardada, o None si no hay nada."""
    try:
        with closing(_conectar()) as con:
            return con.execute("SELECT MAX(guardado) FROM respuestas").fetchone()[0]
    except sqlite3.Error:
        return None


def preparar_para_usuario(usuario_id: int) -> None:
    """Si inicia sesión otra persona, descarta la copia de la anterior."""
    try:
        with closing(_conectar()) as con, con:
            fila = con.execute("SELECT valor FROM meta WHERE clave = 'usuario_id'").fetchone()
            if fila is None or fila[0] != str(usuario_id):
                con.execute("DELETE FROM respuestas")
                con.execute("DELETE FROM pendientes")   # las acciones de otra persona no se envían
                con.execute("INSERT OR REPLACE INTO meta VALUES ('usuario_id', ?)", (str(usuario_id),))
    except sqlite3.Error:
        pass


def borrar_todo() -> None:
    """Cierre de sesión: elimina todos los datos locales del usuario."""
    try:
        with closing(_conectar()) as con, con:
            con.execute("DELETE FROM respuestas")
            con.execute("DELETE FROM pendientes")
            con.execute("DELETE FROM meta")
    except sqlite3.Error:
        pass


# ---------- cola de acciones pendientes ----------
def encolar(tipo: str, metodo: str, ruta: str, cuerpo: dict | None, objetivo: int | None,
            resumen: str, clave_unica: str) -> int | None:
    """Guarda una acción para enviarla más tarde. Devuelve su id, o None si no se pudo guardar."""
    try:
        with closing(_conectar()) as con, con:
            cur = con.execute(
                "INSERT INTO pendientes (tipo, metodo, ruta, cuerpo, objetivo, resumen, clave_unica, creado) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (tipo, metodo, ruta, json.dumps(cuerpo, ensure_ascii=False) if cuerpo is not None else None,
                 objetivo, resumen, clave_unica, time.time()))
            return cur.lastrowid
    except sqlite3.Error:
        return None


def listar_pendientes() -> list[dict]:
    """Todas las acciones guardadas (por enviar y con error), de la más antigua a la más nueva."""
    try:
        with closing(_conectar()) as con:
            con.row_factory = sqlite3.Row
            filas = con.execute("SELECT * FROM pendientes ORDER BY id").fetchall()
    except sqlite3.Error:
        return []
    return [{**dict(f), "cuerpo": json.loads(f["cuerpo"]) if f["cuerpo"] else None} for f in filas]


def actualizar_pendiente(id_: int, **campos) -> None:
    """Cambia estado, error o intentos de una acción guardada."""
    validos = {k: v for k, v in campos.items() if k in ("estado", "error", "intentos")}
    if not validos:
        return
    try:
        with closing(_conectar()) as con, con:
            con.execute(f"UPDATE pendientes SET {', '.join(k + ' = ?' for k in validos)} WHERE id = ?",
                        (*validos.values(), id_))
    except sqlite3.Error:
        pass


def quitar_pendiente(id_: int) -> None:
    try:
        with closing(_conectar()) as con, con:
            con.execute("DELETE FROM pendientes WHERE id = ?", (id_,))
    except sqlite3.Error:
        pass
