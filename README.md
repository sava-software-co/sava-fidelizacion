# SAVA Fidelización

Tarjeta de sellos digital (white-label) para barberías, perfumerías y comercios de visita presencial. Un despliegue por negocio; nombre, logo, colores y reglas se configuran desde la página **Administración**, sin tocar código.

> Comprobante de fidelización, no es factura. SAVA no emite factura electrónica DIAN.

## Qué hace

| Página | Quién | Para qué |
|---|---|---|
| `pages/1_Cliente.py` | Cliente | Cuadros de acceso rápido, su tarjeta animada con lo que falta para el próximo premio en grande, «Cómo sumo» en 3 pasos que se ponen en verde, sus premios y preguntas frecuentes. Si es nuevo, se registra con consentimiento. |
| `pages/2_Mostrador.py` | Personal (PIN) | Suma el sello con celular + PIN del personal (ve al cliente antes), canjea premios. |
| `pages/3_Admin.py` | Admin (PIN) | Lista de pasos, marca, regla con vista previa, enlaces y QR imprimible, reportes (Plotly), exportes CSV, datos demo. |
| `pages/4_NFC.py` | Cliente (opcional) | Destino de la etiqueta NFC: "Ver mis sellos" y botón "Pagar" si hay enlace de pago. Activar con `nfc_enabled = true`. |

## Arquitectura

```
sava_loyalty/   lógica pura (sin Streamlit): models, rules, codes, services, reports,
                repository, phone, money, clock, auth, config, exports, demo,
                card, html_blocks, colors, qr
ui/             pegamento de Streamlit (contexto, PIN, componentes, marca SAVA)
pages/, app.py  solo interfaz
theme.py        sistema visual SAVA (azul marino, vidrio, animaciones CSS); el color del
                negocio solo tiñe la tarjeta y los botones principales
tests/          pytest (cobertura de sava_loyalty/ ≥ 90 %)
```

## Instalación local

```bash
pip install -r requirements-dev.txt
cp .streamlit/secrets.example.toml .streamlit/secrets.toml   # y cambia los PIN y code_pepper
streamlit run app.py
```

Calidad:

```bash
ruff check . && ruff format --check . && pytest
```

## Secretos (`.streamlit/secrets.toml`, ignorado por git)

Ver `.streamlit/secrets.example.toml`. Obligatorios: `staff_pin`, `admin_pin` (distintos entre sí) y `code_pepper` (clave larga aleatoria para hashear los códigos). `storage_backend` = `excel` (por defecto) o `gsheets`. Nunca pongas PIN, tokens ni IDs de hojas en el código.

## Configurar un negocio nuevo (todo desde la web)

1. **Admin → Ajustes → Negocio**: nombre, logo, color, WhatsApp, enlace de pago (`https://…`) y URL de la política de datos. La vigencia del código está en **Ajustes → Seguridad y PIN**.
2. **Admin → Ajustes → Regla del premio**: tipo (visita/compra), sellos requeridos, premio, compra mínima en COP, horas mínimas entre sellos, vigencia de sellos y si los sellos de versiones anteriores siguen contando.
3. (Opcional) Para una demo, en la página **Negocios** (PIN maestro) crea el negocio eligiendo **Datos de ejemplo**: Barbería, Perfumería o Celulares y tecnología. Carga la regla, el premio y 6 clientes ficticios (`+573000000001`…). También puedes escribir los PIN del mostrador y de administración (solo números, 6 a 12 dígitos); si los dejas vacíos se generan solos. `scripts/seed_demo.py` hace lo mismo desde la terminal para desarrolladores.

## Reglas de negocio

- **Sello**: en el Mostrador lo suma el personal confirmando con su PIN (5 intentos fallidos bloquean ese navegador unos minutos). El flujo con código de 6 dígitos de un solo uso sigue en el servicio como `register_stamp` (se guarda solo un hash HMAC).
- **Borrar un cliente** (Ley 1581): Admin → Datos. Borra cliente, sellos y premios en un solo guardado, previa confirmación. No reescribe el historial del repositorio de datos.
- **Antiabuso** (`min_hours_between_stamps`, por defecto 20 h = un sello por día) y **vencimiento** (`stamp_expiry_days`) son parámetros distintos. Un sello vence cuando su edad llega a `stamp_expiry_days` (el instante exacto ya cuenta como vencido). Un cliente que se corta cada 15 días completa 5 sellos en 60 días; cada 30 días, en 120; cada 45 días ya no con vencimiento de 120.
- **Compra**: solo suma si el valor es ≥ `min_purchase_cop` ($49.999 no, $50.000 sí). Dinero siempre en `int` COP.
- **Sellos según el valor de la compra** (`sava_loyalty/stamp_value.py`): una regla de puntos con un solo premio más `stamp_value_cop` (valor de un sello, también compra mínima) y `max_stamps_per_purchase` opcional. Puntos = `monto // cop_per_point` si el monto ≥ valor del sello, con tope de `max × puntos_por_sello`; 1 sello = `stamp_value_cop // cop_per_point` puntos (debe dividir exacto). Saldo, vencimiento y canje usan el mismo motor de puntos; los sellos de una regla anterior sin canjear valen 1 sello cada uno (con carry over).
- **Canje**: consume exactamente `stamps_required` sellos válidos, los más antiguos primero (FIFO).
- **Reglas versionadas**: editar crea la versión N+1; los sellos pasados nunca se reescriben. Con "carry over" (por defecto) siguen contando.
- **Zona horaria**: `America/Bogota` para cortes de día/semana; se guarda ISO-8601 UTC con offset.

## Almacenamiento

- `ExcelRepository`: un `.xlsx`, una hoja por entidad, escritura atómica con candado. Para demo y uso local.
- `GitHubRepository`: el Excel en un repositorio privado vía API de GitHub (recomendado; ver sección siguiente).
- `GoogleSheetsRepository`: `gspread` con cuenta de servicio (`gcp_service_account_json`, o la tabla `[gcp_service_account]`, y `sheet_id`). **Límites**: la API de Sheets tiene límites de escritura por minuto y no tiene transacciones; sirve para **un negocio con poco tráfico**. Cuando un cliente lo supere, el siguiente paso es Supabase/Postgres implementando el protocolo `Repository`.
- Los clientes reales deben usar el repositorio privado de GitHub (o Google Sheets / una base de datos): en Streamlit Community Cloud el disco es efímero y un Excel local se pierde al reiniciar. Por la misma razón, el logo subido desde Admin se pierde al reiniciar en Cloud; para producción, deja el logo en `assets/` dentro del repositorio privado del cliente.

## Despliegue en Streamlit Community Cloud

El código es público (así lo exige publicar la app); **los datos y las llaves son privados** y viven solo en un repositorio privado de datos y en los Secrets de Streamlit, nunca en este repositorio (`.gitignore` bloquea `secrets.toml`, `data/` y `*.xlsx`).

1. *New app* en Streamlit Community Cloud → repositorio `sava-software-co/sava-fidelizacion`, rama `main`, archivo `app.py`.
2. *Advanced settings → Secrets*: pega el `secrets.toml` (ver abajo).
3. Riesgo operativo: Community Cloud suspende las apps por inactividad; si el cliente paga soporte, avísale y considera un chequeo periódico.

## Base de datos privada (repositorio de GitHub) y token

El código es público; los datos viven en un **Excel dentro de un repositorio privado** de GitHub (`sava-fidelizacion-database`) y la app lo lee y escribe con un token. Escritura con bloqueo optimista (si dos personas guardan a la vez, se reintenta sobre los datos más recientes; no se pierden sellos). Cada guardado queda como un commit, lo que da historial y respaldo gratis.

Se hace una sola vez por cliente:

1. Crea el repositorio **privado** `sava-fidelizacion-database` (puede estar vacío; la app crea `data/loyalty.xlsx` sola).
2. GitHub → tu foto → *Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token*.
   - *Repository access*: **Only select repositories** → solo `sava-fidelizacion-database`.
   - *Repository permissions*: **Contents → Read and write** (nada más).
   - Vencimiento: el máximo permitido; anota la fecha de renovación.
   - *Generate token* y **copia el token** (solo se muestra una vez).
3. En los Secrets de Streamlit pega:

```toml
staff_pin = "tu-pin-de-mostrador"
admin_pin = "tu-pin-de-admin"            # distinto al anterior
sava_master_pin = "pin-solo-de-sava"     # abre «Negocios»; distinto a los dos anteriores
code_pepper = "una-frase-larga-y-aleatoria"
storage_backend = "github"
nfc_enabled = true
github_repo = "dueño/sava-fidelizacion-database"
github_token = "github_pat_..."
```

4. Abre la app → **Admin → Datos**: debe decir "Base de datos en GitHub privado". Si el repositorio fuera público, la app muestra una alerta roja.

Notas: el límite de la API de GitHub (5.000 solicitudes/hora por token) sobra para un negocio; el historial de commits contiene los datos, así que mantén el repositorio privado. Alternativa: `storage_backend = "gsheets"` con una cuenta de servicio de Google (`sheet_id` y `gcp_service_account_json`, ver `secrets.example.toml`).

## Legal y datos personales

El registro de celulares es tratamiento de datos personales (Ley 1581 de 2012): el negocio es el responsable y SAVA el encargado. La app exige consentimiento y muestra el enlace a la política configurada; **confirma el texto de autorización con un abogado** antes de usarlo con clientes reales.

## Seguridad

PIN por rol comparado en tiempo constante, sesión de 6 h por perfil (`STAFF_SESSION_HOURS` en `sava_loyalty/staff_session.py`) que sigue abierta aunque se recargue la página (cookie firmada con HMAC-SHA256, sin el PIN, atada al negocio, al perfil y al PIN vigente; «Salir» la anula) y límite de intentos en el servidor (`SessionLimiter`): 5 fallos en 5 minutos bloquean solo ese navegador y hay un tope de 60 fallos por hora entre todos, así un extraño no deja sin acceso al personal y la fuerza bruta sigue limitada. La consulta pública por celular tiene su propio límite y muestra el nombre enmascarado. Ver `SECURITY.md`. Texto libre saneado; CSV protegidos contra fórmulas; URLs solo `http(s)`.

## Fuera de alcance (puntos de extensión)

Pagos, factura DIAN, envío de WhatsApp/SMS, IA y multi-tenant en un solo despliegue. `Repository` es el punto de extensión para otras bases de datos.
