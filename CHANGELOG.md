# Changelog

## 0.4.0 (2026-12-18)
- **Admin → Recordatorios** (pestaña nueva): lista de clientes para escribirles por WhatsApp, uno por uno, desde el WhatsApp del negocio. Tres grupos: *Premio listo sin canjear*, *Sellos por vencer* (en los próximos 7 días, contados por días de Bogotá) y *A un sello del premio*. Cada cliente aparece con su primer nombre, el celular enmascarado, el motivo y el botón "Escribir por WhatsApp", que abre el chat con el mensaje listo (enlace `wa.me`). Nada se envía solo: el negocio decide si lo manda. Solo aparecen clientes que autorizaron el tratamiento de sus datos y cada cliente sale en un solo grupo (prioridad: premio listo, sellos por vencer, a un sello).
- **Admin → Reportes**: nuevos indicadores de los últimos 30 días: clientes nuevos (junto a los activos que ya se mostraban), cada cuántos días regresan (mediana), premios canjeados, tasa de canje (clientes que reclamaron su premio entre los que lo alcanzaron) y clientes en riesgo.
- **Clientes en riesgo**: clientes con 2 o más sellos que no vienen hace más de 30 días o del doble de lo que suelen tardar. Se listan con primer nombre, celular enmascarado y días sin venir, con botón "Escribir" (WhatsApp, solo si autorizaron sus datos) y descarga en CSV.
- Nuevo módulo puro `sava_loyalty.insights` (estado por cliente, sellos por vencer, mensajes y enlaces `wa.me`); `reports` suma `return_intervals`, `median_return_days`, `at_risk_customers`, `new_customers`, `redemptions_since` y `redemption_rate`; `exports.at_risk_csv`. Todo con pruebas.

## 0.3.2 (2026-12-18)
- Corrige: un número no registrado mostraba un error en Cliente y NFC en vez del registro. Tras una actualización, Streamlit conservaba el servicio creado con el código anterior; ahora el servicio se recrea cuando cambia el código y el caso "cliente no encontrado" se reconoce aunque venga de una copia anterior del módulo.
- Los errores ya no muestran detalles técnicos al cliente (los detalles quedan en los registros de Streamlit Cloud).

## 0.3.1 (2026-12-18)
- Corrige: con el negocio sin configurar, la pantalla de inicio ahora trae el botón "Ir a Admin" (antes no había forma de llegar a Admin sin la barra lateral).

## 0.3.0 (2026-12-18)
Rediseño visual y de usabilidad con la identidad de SAVA (fondo azul marino con brillo y rejilla, colibrí, paneles de vidrio, botones con degradado).
- **Cliente / NFC**: formulario de un paso ("Ver mi tarjeta"), pasos 1-2-3, tarjeta con sellos animados, barra de progreso, premio dorado con confeti, registro en dos campos y "Consultar otro número". El encabezado dice "Junta N sellos y gana: premio" a partir de la regla activa.
- **Mostrador**: pestañas 1 · Código / 2 · Sello / 3 · Premio; código grande con cuenta regresiva que cambia de color al final; vista previa del cliente (nombre y sellos) antes de sumar; resultado grande de éxito o error con el motivo; "Registrar cliente nuevo" plegable; el canje avisa cuántos sellos faltan.
- **Admin**: pestaña **Inicio** con lista de pasos (negocio, regla, enlace, primer sello) y KPIs; nueva pestaña **Enlaces** con QR imprimible (SVG descargable) para Cliente y NFC; reportes con tarjetas de indicadores.
- Navegación superior para el personal (sin barra lateral), pie con logo, lema, WhatsApp e Instagram de SAVA.
- Animaciones solo con CSS y desactivadas con `prefers-reduced-motion`.
- Nuevos módulos puros con pruebas: `sava_loyalty.colors`, `html_blocks`, `qr` (dependencia `segno`); `card.stamp_card_html` acepta título y titular y conserva los invariantes anteriores.
- Logos transparentes de SAVA en `assets/` (script `scripts/make_brand_assets.py`) y capturas nuevas en `docs/screenshots/`.
- Se reemplaza `use_container_width` por `width="stretch"` (API vigente de Streamlit).

## 0.2.0 (2026-12-18)
- Nuevo backend `github`: base de datos en un Excel de un repositorio privado, token fine-grained, bloqueo optimista; alerta en Admin si el repositorio es público.
- Llave de Google Sheets aceptada como JSON pegado.

## 0.1.0 (2026-12-18)
- Tarjeta de fidelización white-label: reglas por visita o por compra, sellos con código de un solo uso, premio con FIFO.
- Páginas: Cliente, Mostrador (PIN), Administración (PIN), NFC (opcional).
- Almacenamiento: Excel (por defecto), Google Sheets y memoria (pruebas).
- Reglas versionadas, antiabuso por horas entre sellos y vencimiento de sellos.
- Consentimiento de datos (Ley 1581 de 2012), exportes CSV y reportes con Plotly.
