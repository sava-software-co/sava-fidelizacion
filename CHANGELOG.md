# Changelog

## 0.4.0 (2026-12-18)
Tema claro con la identidad de SAVA y dos vistas: escritorio (completa) y celular (compacta).
- **Fondo blanco** (adiós al modo oscuro): superficies gris muy claro, títulos azul marino, azul SAVA, etiqueta verde, sombras suaves y tarjetas redondeadas. Todo el texto y los botones cumplen contraste WCAG AA. Las animaciones siguen siendo solo CSS y se desactivan con `prefers-reduced-motion`.
- **Escritorio**: página ancha con ancho máximo según la sección (cliente 1080 px, mostrador 880 px, admin 1240 px). En Cliente y NFC la tarjeta queda a la izquierda y a la derecha el progreso (sellos, faltan, meta), el próximo paso y el premio. Inicio muestra la acción principal al lado de "Cómo funciona". Admin muestra los indicadores en rejilla y la lista de pasos en dos columnas; los formularios conservan un ancho cómodo.
- **Celular**: una sola columna compacta, botones y campos de al menos 48 px, la acción principal primero y más grande.
- **Marca SAVA en todas partes**: barra superior con el logo de SAVA a color, "Programa de fidelización por SAVA Software" y etiqueta verde; pie con logo, lema, WhatsApp e Instagram; cada tarjeta lleva el sello "SAVA". Nuevos logos para fondo claro: `assets/sava-logo-color.png` y `assets/sava-colibri-azul.png` (`scripts/make_brand_assets.py --from-assets`).
- **Tarjeta nueva**: tarjeta blanca con franja del color del negocio, número en cada casilla vacía y sello SAVA.
- **Color del negocio siempre legible**: si el color elegido es muy claro (por ejemplo blanco o amarillo) los botones, pestañas y sellos usan el azul SAVA; si es medio, se oscurece un poco conservando el tono. Nuevas funciones puras con pruebas en `sava_loyalty.colors`: `contrast_ratio`, `mix` y `readable_accent`.
- Reportes con gráfico claro (`plotly_white`).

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
