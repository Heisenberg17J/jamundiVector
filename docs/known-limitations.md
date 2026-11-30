# Limitaciones conocidas — JamundiEco-Vector

Prototipo académico. Estas limitaciones deben decirse en la demostración y no ocultarse en la interfaz.

## Datos y alcance

- **Datos sintéticos y geometrías ficticias**: los 24 reportes, los 2 sectores y el centro `3.26, -76.54` son inventados (ver [data-provenance.md](data-provenance.md)). Ninguna cifra describe la realidad de Jamundí.
- **No diagnostica ni predice**: no confirma enfermedades, no estima probabilidad de contagio ni sustituye a SIVIGILA.
- **La regla de prioridad no está validada**: `base (25/55/85) + 5 por vecino a ≤ 300 m (máx. 15)` con umbrales 40/70 es una regla operativa de demostración. No la ha revisado ningún experto en salud pública ni se calibró con datos reales.
- Los vecinos se cuentan por distancia, sin considerar el tiempo ni el tipo de criadero; un reporte duplicado suma como vecino.

## Ollama / clasificación

- **Latencia**: ~10–15 s por clasificación en CPU (medido: 9.8–15.2 s en las pruebas en vivo; la primera llamada incluye la carga del modelo). Por eso corre en segundo plano y el reporte nace `pendiente`. El tiempo máximo de espera es `OLLAMA_TIMEOUT_S=60`.
- **Calidad de `llama3.2` (3B)**: puede equivocar categoría o prioridad, repetir factores y escribir justificaciones torpes (ejemplo documentado: la justificación del caso malicioso se dirige a "ti"). Es una **sugerencia** no verificada; la interfaz debe presentarla así.
- **Resistencia a inyección de prompt**: se probó un solo caso malicioso en vivo. La garantía real es la validación estricta del servidor (listas cerradas), no el prompt.
- Sin cola de trabajos: la clasificación usa `BackgroundTasks` en el mismo proceso. Si la API se reinicia durante una clasificación, el reporte puede quedar `pendiente` hasta reintentarlo con `POST /reports/{id}/classify`.

## Notificaciones (Firebase Cloud Messaging)

- **FCM real sin probar**: solo se ha ejecutado el modo simulado y pruebas con el SDK simulado. Nada se ha enviado a un dispositivo real. Hasta que Angelo lo configure y lo valide ([firebase-setup.md](firebase-setup.md)), `mode: "simulado"` significa que **no se envió nada**.
- `/health` solo comprueba, como primer filtro, que exista el archivo de credenciales (y, si existe, consulta el modo efectivo del servicio); no verifica que Firebase acepte la credencial ni que haya permisos de envío. La confirmación real es `POST /notifications/test` con `mode: "real"` y `result: "enviada"`.
- Los tokens no se guardan (suscripción por tema `operadores`); no se puede notificar a una persona concreta ni cancelar una suscripción desde la API.

## Seguridad

- **Sin autenticación ni autorización**: cualquiera con acceso a la API puede crear reportes, cambiar estados y consultar todo. No hay roles de operador ni de ciudadano, ni límite de tasa.
- CORS restringido a `CORS_ORIGINS`, pero la contraseña de la base de datos local (`jamundi_dev`) es de desarrollo y está en archivos versionados; no usar fuera de local.
- Los textos ciudadanos pueden contener datos personales (nombres, direcciones); no hay detección ni anonimización.

## Técnicas

- **Errores 500 y CORS**: un middleware propio (`CatchAllMiddleware`, dentro de `CORSMiddleware`) convierte las excepciones no controladas en `{"detail": "Error interno del servidor"}` con cabeceras CORS para los orígenes permitidos; el detalle real solo queda en el log. Si la respuesta ya había empezado a enviarse, no se puede reemplazar.
- **La prioridad de los vecinos no se recalcula al descartar**: la prioridad de un reporte se calcula solo al clasificarlo (o reclasificarlo). Si después otro reporte cercano pasa a `descartado` (o se crea uno nuevo cerca), la prioridad ya guardada de los vecinos no cambia hasta que se vuelva a ejecutar `POST /reports/{id}/classify`. Decisión: recalcular en cascada exige reclasificar o guardar la sugerencia original por reporte y no es trivial; queda como mejora.
- **Clasificaciones simultáneas del mismo reporte**: se serializan con un bloqueo de fila solo en la fase de escritura (no durante la llamada a Ollama); gana la última en terminar (ambos intentos quedan en `classifications`) y la notificación de prioridad alta se envía una sola vez. Un `PATCH status` concurrente no se pisa.
- **Texto normalizado**: se eliminan NUL y caracteres de control (salvo salto de línea y tabulación) de `description` y `note`; en el prompt a Ollama `<` y `>` del texto ciudadano se sustituyen por `‹` y `›` para que no pueda cerrar el delimitador `<reporte>`.
- `offset` mayor que el máximo de bigint se recorta (devuelve lista vacía) en lugar de fallar.
- Sectores demo como `Polygon`; las capas reales con `MultiPolygon` requieren migración.
- La aproximación de `ST_ClusterDBSCAN` en grados (eps 0.0027°) equivale a ~300 m solo cerca del ecuador.
- Las pruebas usan una BD aparte; las bases `jamundi_test*` solo se crean al inicializar el volumen de Docker (hay que `docker compose down -v` si el volumen es anterior).
- Mock y API real comparten el puerto 8000; no se pueden ejecutar a la vez sin cambiar uno de ellos.

## Estado de la BD de desarrollo (`jamundi`)

- Las pruebas manuales del orquestador dejaron reportes `citizen_report` en la base de desarrollo `jamundi` (y la verificación del 23-nov añadió una fila `test` en `notification_logs`). Se ven en el tablero (`citizen_count`) junto a los 24 sintéticos. `seed --reset` borra **solo** los sintéticos y los sectores demo; los reportes ciudadanos se conservan y `DELETE /reports/{id}` no los elimina (409). Para una demostración limpia: `docker compose down -v` y repetir el arranque (o borrarlos con `psql`: `DELETE FROM reports WHERE source_type = 'citizen_report';`).
- Defectos menores D-01 y D-02: resueltos (ver [test-plan.md](test-plan.md)).
