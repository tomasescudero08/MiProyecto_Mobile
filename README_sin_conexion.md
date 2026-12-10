## Funcionamiento sin conexión

La app guarda en una base de datos **SQLite** local (`hotelpro_cache.db`, en la carpeta privada de la
app) una copia de cada consulta que descarga de la API (categorías, habitaciones, reservas, historial
de cruces, etc.), junto con sus filtros y la hora de descarga.

- **Sin conexión:** cuando una consulta falla por falta de internet (o porque el servidor no responde),
  la app muestra la última copia guardada de esa misma consulta en lugar de fallar. Si esa consulta
  nunca se había abierto con conexión, avisa que aún no tiene datos guardados.
- **Indicador:** una franja bajo la barra superior muestra **En línea** o **Sin conexión** (en
  ámbar) y la **fecha de la última sincronización**.
- **Al recuperar la conexión:** cada ~9 segundos la app comprueba el servidor; al volver, avisa
  «Conexión recuperada», vuelve a descargar los datos de la pantalla abierta y actualiza la copia local.
- **Sesión:** si el token vence (401) la app informa, lleva al inicio de sesión y, al entrar de nuevo,
  regresa a la pantalla en la que estaba. La copia local se conserva. Al **cerrar sesión** se revoca el
  token en el servidor y se **borran todos los datos locales**. Si otra persona inicia sesión, se
  descarta la copia de la anterior.
- **Edición sin conexión:** esta versión es de **solo lectura** sin conexión. Crear, editar, cancelar o
  eliminar requieren conexión; sin ella la app lo informa y no guarda nada. Por eso no hay conflictos
  entre cambios hechos en el móvil y en la web: todo cambio se envía directo a la API, que aplica sus
  reglas (por ejemplo, rechazar reservas que se crucen).
