# Tarjeta de fidelización en Google Wallet

Con esto, cada cliente con Android puede guardar su tarjeta del negocio (sellos o puntos y su próximo
premio) en **Google Wallet** con un botón «Agregar a Google Wallet». Todo lo que te toca a ti se hace
**desde páginas web**: no hay que correr ningún script.

Mientras la sección `[google_wallet]` no esté completa en los Secrets de la app, el botón **no aparece**
y la app sigue funcionando igual.

---

## Lo que tienes que hacer tú (una sola vez para SAVA)

> Aceptar términos y crear cuentas te corresponde a ti. Claude no lo hace por ti.

### 1. Crear la cuenta de emisor (Issuer) en Google Pay & Wallet Console

1. Abre la consola: <https://goo.gle/wallet-console> (te lleva a <https://pay.google.com/business/console/>).
   Entra con la cuenta de Google que va a ser administradora (la de SAVA).
2. Llena el formulario con el **nombre público del negocio** (SAVA Software) y acepta los
   *Google Wallet API Additional Terms of Service* y la política de privacidad de Google.
3. En el tablero, en la tarjeta **Google Wallet API**, pulsa **Create a pass** → **Build your first pass**
   y acepta los términos de la Google Wallet API. Así queda creada la cuenta de emisor.
4. Copia el **Issuer ID** (un número largo) que muestra la página de Google Wallet API. Lo necesitas
   en el paso 4.

Fuente: <https://developers.google.com/wallet/retail/loyalty-cards/getting-started/issuer-onboarding>

### 2. Crear el proyecto de Google Cloud, activar la API y crear la cuenta de servicio

1. Entra a <https://console.cloud.google.com> y crea un proyecto (por ejemplo «sava-wallet»).
2. Activa la API: <https://console.cloud.google.com/apis/library/walletobjects.googleapis.com> → **Enable**.
3. Crea la cuenta de servicio: <https://console.cloud.google.com/iam-admin/serviceaccounts/create>.
   Ponle un nombre (por ejemplo «wallet-signer») y anota el correo que aparece en
   **Service account ID** (termina en `.iam.gserviceaccount.com`). Pulsa **DONE**; los demás pasos
   no hacen falta.
4. Abre la cuenta de servicio → pestaña **KEYS** → **ADD KEY** → **Create new key** → tipo **JSON** →
   **CREATE**. Se descarga un archivo `.json`. **Guárdalo solo en tu computador**; nunca lo subas a
   GitHub ni lo mandes por chat.

Fuente: <https://developers.google.com/wallet/retail/loyalty-cards/getting-started/auth/rest>

**¿Cuesta?** Ninguna de las páginas oficiales leídas habla de precio ni pide una cuenta de facturación
para la Google Wallet API, y el botón «Agregar a Google Wallet» solo usa un enlace firmado, sin otros
servicios de Cloud. Aun así, que sea gratis **está sin verificar** en una página oficial. Si Google
Cloud te pide una tarjeta o cuenta de facturación en algún paso, **detente** y no la pongas sin
decidirlo antes.

### 3. Darle permiso a la cuenta de servicio en la consola de Wallet

1. En <https://pay.google.com/business/console/>, menú izquierdo → **Users**.
2. **Invite a user** → pega el correo de la cuenta de servicio → **Access level: Developer** → **Invite**.

Fuente: la misma guía del paso 2.

### 4. Pegar los datos en los Secrets de la app de Streamlit

En <https://share.streamlit.io> → la app **sava-fidelizacion** → **⋮** → **Settings** → **Secrets**,
agrega esta sección al final (los valores de abajo son **ejemplos**, pon los tuyos):

```toml
[google_wallet]
issuer_id = "3388000000000000000"
service_account_email = "wallet-signer@tu-proyecto.iam.gserviceaccount.com"
private_key = "-----BEGIN PRIVATE KEY-----\nMIIE...ejemplo...\n-----END PRIVATE KEY-----\n"
origins = ["https://sava-fidelizacion.streamlit.app"]
card_base_url = "https://sava-fidelizacion.streamlit.app"
logo_url = "https://sava-fidelizacion.streamlit.app/app/static/sava-icon.png"

[google_wallet.logos]   # opcional: logo público de cada negocio, por su enlace (?n=...)
# barberia-centro = "https://.../logo-barberia.png"
```

- `issuer_id`: el número del paso 1 (solo dígitos).
- `service_account_email`: el campo `client_email` del archivo `.json`.
- `private_key`: el campo `private_key` del archivo `.json`, **copiado tal cual, con las comillas**
  (incluye los `\n`; la app los entiende).
- `origins`: la dirección de la app, solo `https://dominio`, sin rutas.
- `card_base_url`: la misma dirección; con ella el pase lleva un QR y un enlace a la tarjeta del cliente.
- `logo_url` y `[google_wallet.logos]`: Google exige un logo en una dirección pública `https`. El logo
  que subes en Administración vive en el repositorio privado y Google no lo puede leer, así que aquí va una
  dirección pública (por ejemplo, la imagen del negocio en la carpeta `static/` de la app).

Pulsa **Save** y luego **Reboot app**. Si algo está mal escrito, la app te dice cuál campo revisar.

**Solo para el programa propio de SAVA:** en los negocios clientes no se muestran ni el botón ni la sección.

**¿Quedó activo?** En la app: **⚙️ Administración → ⚙️ Ajustes → 📱 Google Wallet**. Dice «Google Wallet activo» o, si no, qué campo falta o está mal escrito (solo el nombre del campo, nunca su valor) y estos 4 pasos.

---

## Modo demo (Demo Mode) y cómo publicar

- Las cuentas nuevas empiezan en **Demo Mode**: los pases solo se pueden guardar en cuentas de Google
  con rol Admin o Developer en tu cuenta de emisor, o en las **cuentas de prueba** que agregues en la
  consola, y salen marcados **«[TEST ONLY]»**. Sirve para probar con tu celular y el de tu equipo.
  (Los pasos exactos para agregar cuentas de prueba no están descritos en la página leída: sin verificar.)
- Para que **cualquier cliente** pueda guardarla:
  1. En la consola, menú izquierdo → **Business Profile**: completa los datos del negocio y crea o elige
     un perfil de pagos.
  2. Ten al menos una clase de pase creada (se crea sola la primera vez que alguien guarda una tarjeta).
  3. Ve a **Google Wallet API** → recuadro **Get publishing access** → **Request publishing access**
     (el botón aparece solo cuando lo anterior está completo).
  4. Google revisa y te avisa cuando lo aprueba; ya no piden capturas de pantalla. Al aprobarse,
     desaparece el «[TEST ONLY]».

Fuente: <https://developers.google.com/wallet/retail/loyalty-cards/test-and-go-live/request-publishing-access>

---

## Qué lleva la tarjeta (y qué no)

- **Lleva**: nombre y color del negocio, logo, el **primer nombre** del cliente, un código interno del
  cliente (no el celular), los sellos (`5/8`) o los puntos, una línea «Te faltan X para …», y un QR
  y un enlace a la tarjeta web del cliente.
- **No lleva**: el celular, apellidos, PIN, claves ni nada de los Secrets. El programa se niega a crear
  un pase si el celular aparece en cualquier parte.
- **Logo**: Google exige un logo (`programLogo`) en una dirección **https pública**. El logo guardado en
  el repositorio privado de datos no sirve; hay que servirlo desde una dirección pública
  (por ejemplo la carpeta `static` de la app). Sin logo público, el botón no se muestra.
- El enlace «Agregar a Google Wallet» de cada cliente solo se muestra en **su propia tarjeta**: quien
  tenga ese enlace puede guardar esa tarjeta.

## Límite de tamaño del enlace

Las preguntas frecuentes de Google mencionan un límite de **1800 caracteres** en algunos navegadores
para el enlace de guardado y recomiendan crear la clase antes con la API
(<https://developers.google.com/wallet/retail/loyalty-cards/resources/faq>). Medido con datos de
prueba: el enlace que incluye la clase del negocio mide unos **2.090** caracteres y el que lleva solo
la tarjeta del cliente unos **1.570**. Por eso el programa permite mandar la clase solo la primera vez
(`loyalty_class=None` después). Los navegadores actuales de Android abren enlaces más largos sin
problema, pero conviene probarlo en Demo Mode.

## iPhone

- Google Wallet en iPhone **solo está anunciado para EE. UU.** Según nuestra investigación
  (`investigacion/fuentes-y-repos.md`, sección 2): «Google publicó el 17-nov-2026 que Google Wallet
  "ya está disponible en iOS en EE. UU."… No menciona otros países. **Conclusión: para clientes con
  iPhone en Colombia no hay que contar con Google Wallet; la ruta es Apple Wallet o la web.**»
- Por ahora, los clientes con iPhone usan la **tarjeta web** y la guardan con Safari →
  Compartir → **«Agregar a pantalla de inicio»**. Es gratis.
- **Apple Wallet** (archivos `.pkpass`) exige inscribirse en el **Apple Developer Program, US$99 al
  año**, para obtener el certificado de firma (<https://developer.apple.com/support/enrollment/>).
  No encontramos ninguna ruta gratuita. **Es una decisión tuya**; si un día la tomas, se agrega
  como otro módulo con el mismo diseño de tarjeta.

---

## Para el desarrollador

- Lógica pura en `sava_loyalty/wallet.py` (sin Streamlit): `WalletConfig.from_mapping(st.secrets.get("google_wallet"))`,
  `build_loyalty_class`, `build_loyalty_object`, `save_url`, `fits_all_browsers`. Pruebas en
  `tests/test_wallet.py`.
- Hay que agregar a `requirements.txt` esta línea (versión instalada y probada):

  ```
  PyJWT[crypto]==2.15.0
  ```

  El extra `crypto` instala `cryptography` (probado con `cryptography==50.0.1`), necesaria para firmar
  RS256.
- Botón: usar solo los botones oficiales «Agregar a Google Wallet» en español de Latinoamérica, mínimo
  48 dp de alto y 8 dp de espacio alrededor
  (<https://developers.google.com/wallet/retail/loyalty-cards/resources/brand-guidelines>).
- Referencias de campos: <https://developers.google.com/wallet/retail/loyalty-cards/rest/v1/loyaltyclass>,
  <https://developers.google.com/wallet/retail/loyalty-cards/rest/v1/loyaltyobject>,
  <https://developers.google.com/pay-wallet/products/wallet/reference/rest/v1/Jwt> y el ejemplo oficial
  `google-wallet/rest-samples/python/demo_loyalty.py` (Apache-2.0).
