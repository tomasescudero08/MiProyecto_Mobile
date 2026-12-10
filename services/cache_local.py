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
                con.execute("INSERT OR REPLACE INTO meta VALUES ('usuario_id', ?)", (str(usuario_id),))
    except sqlite3.Error:
        pass


def borrar_todo() -> None:
    """Cierre de sesión: elimina todos los datos locales del usuario."""
    try:
        with closing(_conectar()) as con, con:
            con.execute("DELETE FROM respuestas")
            con.execute("DELETE FROM meta")
    except sqlite3.Error:
        pass
