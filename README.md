# SAVA Fidelización

Tarjeta de sellos digital (white-label) para barberías, perfumerías y comercios de visita presencial. Un despliegue por negocio; nombre, logo, colores y reglas se configuran desde la página **Administración**, sin tocar código.

> Comprobante de fidelización, no es factura. SAVA no emite factura electrónica DIAN.

## Qué hace

| Página | Quién | Para qué |
|---|---|---|
| `pages/1_Cliente.py` | Cliente | Ve su tarjeta (círculos llenos/vacíos), sellos que faltan, premio listo, vencimiento. Si es nuevo, se registra con consentimiento. |
| `pages/2_Mostrador.py` | Personal (PIN) | Genera código con cuenta regresiva, suma sellos, canjea premios. |
| `pages/3_Admin.py` | Admin (PIN) | Marca, regla con vista previa, reportes (Plotly), exportes CSV, datos demo. |
| `pages/4_NFC.py` | Cliente (opcional) | Destino de la etiqueta NFC: "Ver mis sellos" y botón "Pagar" si hay enlace de pago. Activar con `nfc_enabled = true`. |

## Arquitectura

```
sava_loyalty/   lógica pura (sin Streamlit): models, rules, codes, services, reports,
                repository, phone, money, clock, auth, config, exports, demo
ui/             pegamento de Streamlit (contexto, PIN, componentes)
pages/, app.py  solo interfaz
theme.py        identidad visual (fondo #0D1117, superficies #1E232B, acento #2563EB)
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

1. **Admin → Negocio**: nombre, logo, color, WhatsApp, enlace de pago (`https://…`), URL de la política de datos, vigencia del código.
2. **Admin → Regla**: tipo (visita/compra), sellos requeridos, premio, compra mínima en COP, horas mínimas entre sellos, vigencia de sellos y si los sellos de versiones anteriores siguen contando.
3. (Opcional) **Admin → Datos → Cargar datos demo** para probar con "Barbería Demo" o "Perfumería Demo" (clientes ficticios `+573000000001`…). También existe `scripts/seed_demo.py` para desarrolladores.

## Reglas de negocio

- **Sello**: lo suma el personal con un código de 6 dígitos de un solo uso (vence a los `code_ttl_minutes`, por defecto 10; se guarda solo un hash HMAC).
- **Antiabuso** (`min_hours_between_stamps`, por defecto 20 h = un sello por día) y **vencimiento** (`stamp_expiry_days`) son parámetros distintos. Un sello vence cuando su edad llega a `stamp_expiry_days` (el instante exacto ya cuenta como vencido). Un cliente que se corta cada 15 días completa 5 sellos en 60 días; cada 30 días, en 120; cada 45 días ya no con vencimiento de 120.
- **Compra**: solo suma si el valor es ≥ `min_purchase_cop` ($49.999 no, $50.000 sí). Dinero siempre en `int` COP.
- **Canje**: consume exactamente `stamps_required` sellos válidos, los más antiguos primero (FIFO).
- **Reglas versionadas**: editar crea la versión N+1; los sellos pasados nunca se reescriben. Con "carry over" (por defecto) siguen contando.
- **Zona horaria**: `America/Bogota` para cortes de día/semana; se guarda ISO-8601 UTC con offset.

## Almacenamiento

- `ExcelRepository`: un `.xlsx`, una hoja por entidad, escritura atómica con candado. Para demo y uso local.
- `GoogleSheetsRepository`: `gspread` con cuenta de servicio (`gcp_service_account_json`, o la tabla `[gcp_service_account]`, y `sheet_id`). **Límites**: la API de Sheets tiene límites de escritura por minuto y no tiene transacciones; sirve para **un negocio con poco tráfico**. Cuando un cliente lo supere, el siguiente paso es Supabase/Postgres implementando el protocolo `Repository`.
- Los clientes reales deben usar Google Sheets (o una base de datos): en Streamlit Community Cloud el disco es efímero y un Excel local se pierde al reiniciar. Por la misma razón, el logo subido desde Admin se pierde al reiniciar en Cloud; para producción, deja el logo en `assets/` dentro del repositorio privado del cliente.

## Despliegue en Streamlit Community Cloud

El código es público (así lo exige publicar la app); **los datos y las llaves son privados** y viven solo en Google Sheets y en los Secrets de Streamlit, nunca en este repositorio (`.gitignore` bloquea `secrets.toml`, `data/` y `*.xlsx`).

1. *New app* en Streamlit Community Cloud → repositorio `sava-software-co/sava-fidelizacion`, rama `main`, archivo `app.py`.
2. *Advanced settings → Secrets*: pega el `secrets.toml` (ver abajo).
3. Riesgo operativo: Community Cloud suspende las apps por inactividad; si el cliente paga soporte, avísale y considera un chequeo periódico.

## Base de datos privada (Google Sheets) y token

Se hace una sola vez por cliente, en el navegador:

1. En [Google Cloud Console](https://console.cloud.google.com/) crea un proyecto y activa **Google Sheets API** y **Google Drive API**.
2. *IAM y administración → Cuentas de servicio → Crear cuenta de servicio* (ej. `sava-fidelizacion`).
3. Entra a esa cuenta → pestaña **Claves** → *Agregar clave → Crear clave nueva → JSON*. Se descarga un archivo `.json`: **ese es el token**. No lo subas a GitHub.
4. Crea una hoja de cálculo vacía en Google Sheets (déjala **privada**) y compártela como **Editor** con el `client_email` del JSON. La app crea las pestañas y encabezados sola.
5. En los Secrets de Streamlit pega:

```toml
staff_pin = "tu-pin-de-mostrador"
admin_pin = "tu-pin-de-admin"            # distinto al anterior
code_pepper = "una-frase-larga-y-aleatoria"
storage_backend = "gsheets"
nfc_enabled = true
sheet_id = "ID-DE-LA-HOJA"               # lo que está entre /d/ y /edit en la URL
gcp_service_account_json = '''
(pega aquí el contenido completo del archivo .json)
'''
```

6. Abre la app → **Admin → Datos**: debe decir "Google Sheets conectado" y mostrar el correo con el que compartiste la hoja.

## Legal y datos personales

El registro de celulares es tratamiento de datos personales (Ley 1581 de 2012): el negocio es el responsable y SAVA el encargado. La app exige consentimiento y muestra el enlace a la política configurada; **confirma el texto de autorización con un abogado** antes de usarlo con clientes reales.

## Seguridad

PIN por rol comparado en tiempo constante, sesión de 8 h (`session_hours`) y bloqueo tras 5 fallos en 5 minutos (por rol y por proceso: un atacante podría bloquear temporalmente el PIN, a cambio de impedir fuerza bruta). Texto libre saneado; CSV protegidos contra fórmulas; URLs solo `http(s)`.

## Fuera de alcance (puntos de extensión)

Pagos, factura DIAN, envío de WhatsApp/SMS, IA y multi-tenant en un solo despliegue. `Repository` es el punto de extensión para otras bases de datos.
