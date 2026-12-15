### Acciones sin conexión (cola local)

Además de ver los datos guardados, la app permite **crear y cancelar reservas sin internet**:

1. Si no hay red al guardar, la acción se almacena en SQLite (tabla `pendientes`) y la reserva aparece
   en la lista con el estado **«Por enviar»** (la cancelación, como **«Cancelación por enviar»**).
2. La franja superior muestra «N por enviar».
3. Al volver la conexión, la app envía las acciones **en orden** y actualiza la pantalla. Cada acción
   lleva un identificador único (`Idempotency-Key`).
4. Si la API rechaza una reserva (por ejemplo, otra persona ocupó esas fechas), queda como
   **«Con error»** con el motivo, y el usuario puede descartarla.
5. Si el token vence (401), el envío se pausa; la cola se conserva y continúa al volver a entrar.
6. Al cerrar sesión se intenta enviar lo pendiente; si no se puede, la app avisa antes de borrar.

Solo se guardan acciones cuya petición no llegó al servidor, para no duplicarlas. Reprogramar,
editar y eliminar siguen necesitando conexión.
