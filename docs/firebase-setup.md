# Activar notificaciones reales con Firebase Cloud Messaging

Guía para Angelo. Sin credenciales, el backend funciona en **modo simulado**: nada se envía a ningún
dispositivo; solo se registra el intento en `notification_logs`.

## 1. Crear el proyecto y habilitar FCM

1. Entrar a <https://console.firebase.google.com> y crear un proyecto (p. ej. `jamundi-eco-vector`).
2. En *Configuración del proyecto > Cloud Messaging*, verificar que **Firebase Cloud Messaging API (V1)**
   esté habilitada.
3. Registrar una app web (*Configuración del proyecto > General > Tus apps > Web*).

## 2. Clave de cuenta de servicio (backend)

1. *Configuración del proyecto > Cuentas de servicio > Generar nueva clave privada*. Se descarga un JSON.
2. Guardarlo **fuera del repositorio** (p. ej. `C:\secretos\jamundi-fcm.json`). Nunca subirlo a git, ni
   pegarlo en chats o documentos.
3. En `backend/.env` (ignorado por git) poner solo la ruta:

   ```
   FIREBASE_CREDENTIALS_PATH=C:\secretos\jamundi-fcm.json
   FCM_TOPIC=operadores
   ```
4. Reiniciar el backend (el servicio se inicializa una sola vez al primer uso).

## Opción B: sin archivo de clave (ADC)

**Por qué:** muchas organizaciones de Google Cloud activan la política `iam.disableServiceAccountKeyCreation`, que
impide generar la clave JSON de la sección 2. Alternativa: usar *Application Default Credentials* (ADC) de tipo
`authorized_user`, generadas con tu propia cuenta de Google.

1. Instalar y autenticar gcloud:

   ```
   gcloud auth application-default login --scopes=https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/firebase.messaging
   gcloud auth application-default set-quota-project <PROJECT_ID>
   ```
2. En Google Cloud Console, habilitar la API **Firebase Cloud Messaging API** en el proyecto.
3. La cuenta usada debe tener rol Editor/Propietario o **Firebase Cloud Messaging API Admin** en el proyecto.
4. En `backend/.env` (valores de ejemplo):

   ```
   FIREBASE_CREDENTIALS_PATH=
   FIREBASE_USE_ADC=true
   FIREBASE_PROJECT_ID=mi-proyecto-firebase
   GOOGLE_CLOUD_QUOTA_PROJECT=mi-proyecto-firebase
   # Solo si el archivo no está en la ubicación por defecto de gcloud:
   GOOGLE_APPLICATION_CREDENTIALS=C:\Users\usuario\AppData\Roaming\gcloud\application_default_credentials.json
   ```
5. **gcloud en WSL y backend en Windows:** `GOOGLE_APPLICATION_CREDENTIALS` debe apuntar a
   `//wsl.localhost/<distro>/home/<usuario>/.config/gcloud/application_default_credentials.json`.
   Use **barras normales** en `backend/.env`: con barras invertidas el lector de `.env` reduce la doble barra
   inicial y la ruta deja de existir. Verificado el 30-nov con el proyecto `jamundivector`:
   `POST /notifications/test` devolvió `mode: real`, `result: enviada`.
6. Reiniciar el backend. Si `FIREBASE_CREDENTIALS_PATH` apunta a un archivo existente, este tiene prioridad sobre
   ADC. Si la credencial no se puede obtener o refrescar, el backend cae a `simulado` y deja una advertencia con
   solo el tipo de excepción.

> **Advertencia:** `application_default_credentials.json` contiene un token de actualización (refresh token).
> No lo subas a git ni lo compartas ni lo pegues en chats.

## 3. Valores para el frontend (Emanuel)

Desde la configuración de la app web de Firebase, pasar a Emanuel para sus variables `NEXT_PUBLIC_FIREBASE_*`
(son valores públicos de cliente, no la clave de servicio):

- `NEXT_PUBLIC_FIREBASE_API_KEY`
- `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN`
- `NEXT_PUBLIC_FIREBASE_PROJECT_ID`
- `NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID`
- `NEXT_PUBLIC_FIREBASE_APP_ID`
- `NEXT_PUBLIC_FIREBASE_VAPID_KEY`: *Cloud Messaging > Certificados push web > Generar par de claves*
  (clave pública VAPID).

El frontend obtiene el token del navegador y lo envía a `POST /api/v1/notifications/subscribe`
(`{"token": "..."}`), lo que lo suscribe al tema `FCM_TOPIC`. El token no se guarda en la base de datos.

## 4. Verificación

1. `GET /api/v1/health` debe devolver `"notifications": "real"`. Si dice `"simulado"`, la ruta no existe o
   el archivo no es legible.
2. `POST /api/v1/notifications/test` debe devolver `{"mode": "real", "result": "enviada", ...}` y el
   navegador suscrito recibe el aviso de prueba.
3. Revisar la tabla `notification_logs` (columnas `kind`, `mode`, `result`, `error_detail`).

Nota: `/health` solo comprueba que el archivo exista; el modo efectivo del servicio (`mode` en la respuesta
de `/notifications/test`) es el que confirma que Firebase inicializó bien. Si la inicialización falla, el
backend cae a `simulado` y deja una advertencia en el log (sin imprimir la credencial).

## 5. Significado de `result`

| result | Significado |
|---|---|
| `enviada` | FCM aceptó el mensaje (modo `real`). `detail` incluye el id del mensaje. |
| `fallida` | Modo `real`, pero el envío lanzó error (credencial revocada, red, API deshabilitada). La API responde 200; el motivo queda en `notification_logs.error_detail`. |
| `simulada` | Modo `simulado`: **no se envió nada**. |

## Advertencia

En modo simulado ninguna notificación llega a ningún dispositivo, aunque la API responda 200 o 204. Compruebe
siempre que `mode` sea `real` antes de dar por probado el flujo.
