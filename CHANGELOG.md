# Changelog

## 0.2.0 (2026-12-18)
- Nuevo backend `github`: base de datos en un Excel de un repositorio privado, token fine-grained, bloqueo optimista; alerta en Admin si el repositorio es público.
- Llave de Google Sheets aceptada como JSON pegado.

## 0.1.0 (2026-12-18)
- Tarjeta de fidelización white-label: reglas por visita o por compra, sellos con código de un solo uso, premio con FIFO.
- Páginas: Cliente, Mostrador (PIN), Administración (PIN), NFC (opcional).
- Almacenamiento: Excel (por defecto), Google Sheets y memoria (pruebas).
- Reglas versionadas, antiabuso por horas entre sellos y vencimiento de sellos.
- Consentimiento de datos (Ley 1581 de 2012), exportes CSV y reportes con Plotly.
