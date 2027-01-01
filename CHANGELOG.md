# Changelog

## Sin publicar (2027-01-01)
- **La tarjeta de SAVA se integra al programa**: fondo blanco, borde y botones con el color del negocio y logo oscuro, sin el fondo grafito ni los botones verde y morado.

## 0.19.0 (2026-12-31)
- **Ningún botón cambia de pestaña**: en Administración, la primera acción después del PIN devolvía a «Resumen». La pestaña abierta ahora la recuerda el servidor y queda en la dirección (`?tab=`), así que sigue igual al guardar, al cambiar de vista y al recargar (`ui/stay.py`).
- **«A quién escribirle» abre en la misma pantalla**, con «Volver a Administración». La dirección vieja `/Seguimiento` sigue sirviendo.
- **Lo escrito no se pierde**: al ir a otra vista y volver siguen el nombre de quien atiende, el valor de la compra y el celular buscado; «Salir» los borra. Si a «Cliente nuevo» le falta algo, los campos quedan como estaban. Cuando el cliente usa el código, solo cambia ese recuadro.
- **La tarjeta del cliente sigue abierta al recargar**, hasta 30 minutos o hasta «Consultar otro número». El navegador guarda solo un número al azar, nunca el celular (`sava_loyalty/open_cards.py`).
- **Doble toque**: entregar un premio, registrar un cliente, sumar o generar un código se guarda una sola vez.
- **Más rápido**: las lecturas salen de memoria y no esperan a GitHub ni a un guardado en curso; un guardado ya no descarga antes la base (la versión `sha` demuestra que nadie la cambió; si cambió, se repite sobre los datos nuevos).
- **Datos**: la regla nueva y su activación van en un solo guardado; un celular no se registra dos veces ni un sello se gasta dos veces aunque escriban dos a la vez; tras un guardado de resultado dudoso se vuelve a leer antes de seguir. Si GitHub falla un momento, se muestra lo último leído (máximo 10 minutos; 5 para la lista de negocios y sus PIN) y nada se da por guardado sin confirmación.

## 0.18.0 (2026-12-29)
- **Sellos con el logo del negocio**: cada sello ganado muestra el logo que el negocio subió. Quien no tiene logo propio sigue con el chulo de siempre. La imagen viaja una sola vez por tarjeta, en tamaño de sello.
- **Estilo «frasco» en negro, blanco y dorado**: portada toda negra con letras doradas y blancas, títulos, botones, sellos y perfume dorados. Los títulos sobre blanco usan un dorado más oscuro para que se lean bien.

## 0.17.0 (2026-12-29)
- **Estilo «frasco» con filos dorados y relieve**: borde dorado fino en el nombre, el logo, los botones, los sellos, el frasco y el tiquete del premio; sombras suaves y brillo de vidrio para que no se vea plano. El dorado va solo en líneas y en la tapa del frasco, nunca como fondo. La estructura, los textos y los demás negocios no cambian.

## 0.16.0 (2026-12-29)
- **Estilo propio por negocio** (campo `style` del negocio, vacío = el de siempre). Primer estilo: **«frasco»**, para perfumerías: blanco y negro, títulos con serifa, tarjeta en forma de frasco de perfume que se llena con cada sello, pasos en vertical y premio como tiquete. Vive en `ui/style_frasco.py`; los negocios sin estilo no cambian en nada.

## 0.15.0 (2026-12-29)
- **Todo se administra desde SAVA Master**: se quita la pantalla «Negocios» y su PIN maestro. Crear negocios, cambiar PIN y pausar se hace en Master, sobre el mismo registro. Antes, quien supiera el PIN de administración de los demos podía cambiar los PIN de los clientes. Si el secret `sava_master_pin` existe, se ignora.
- **Enlace de pago solo a páginas de SAVA**: el botón «Pagar» acepta únicamente `https` de `savasoftware.streamlit.app` y `olatata.streamlit.app`.
- El nombre del negocio sale ya escrito la primera vez que se abre Administración.

## 0.14.0 (2026-12-29)
- **Google Wallet oculto en los negocios clientes**: ni el botón de la tarjeta ni la sección de Ajustes. Solo lo ve el programa propio de SAVA. El código y los datos no cambian.
- **Una sola columna centrada** en computador y celular. Se quitan los paneles que repetían lo mismo («Tu programa de fidelización», «Así se usa», «Así lo usa el cliente»); la regla activa queda en el Mostrador dentro de un desplegable.
- **Celular sin cortes**: los botones Cliente, Mostrador y Administración (ahora sin emoji), las pestañas y los tres pasos de «Cómo sumo» se ven completos.
- **Más compacto**: encabezados y tarjeta de SAVA más pequeños, «Actualizar» es un botón redondo en la esquina y los textos del mostrador y del PIN son más cortos.
- **Más ágil**: sin animaciones de entrada y con la letra Inter incluida en la app (`static/inter-latin.woff2`, licencia OFL), sin pedirla a Google Fonts.

## 0.13.1 (2026-12-28)
- **Mismo PIN para los dos perfiles**: en «Negocios» (crear negocio o **Nuevos PIN**) SAVA puede escribir el mismo PIN para Mostrador y Administración cuando el cliente lo pida. Quien lo tenga entra a los dos. Si se deja alguno vacío, el generado sigue siendo distinto. No cambia los PIN ya guardados ni los del negocio principal (Secrets).

## 0.13.0 (2026-12-27)
- **Sesión de 6 horas por perfil**: al entrar con el PIN, **Mostrador** y **Administración** quedan abiertos **6 horas** en ese dispositivo, aunque se recargue la página o se cierre la pestaña (antes una recarga pedía el PIN otra vez). Las 6 horas cuentan desde que se escribió el PIN, así que también es el máximo sin uso. La constante es `STAFF_SESSION_HOURS` en `sava_loyalty/staff_session.py`; el secret `session_hours` ya no se usa (si sigue en los Secrets, se ignora). La página «Negocios» de SAVA sigue en 2 horas y no se guarda al recargar.
- **Seguridad de la sesión**: el navegador guarda solo una ficha firmada (HMAC-SHA256 con una llave sacada de `code_pepper`) con el enlace del negocio, el perfil, la hora de entrada y un número al azar; nunca el PIN ni un secreto, y nunca en la dirección. La firma está atada al PIN vigente (huella con llave), así que **cambiar el PIN, apagar el negocio o pedir PIN nuevos cierra las sesiones abiertas**. Una ficha de un negocio no abre otro y una de Mostrador no abre Administración. Cookie `SameSite=Lax`, `Secure` en https, `path=/` y `max-age` igual a la vida que le queda; tamaño y caracteres revisados antes de leerla; comparación en tiempo constante.
- **«Salir»** anula la ficha en el servidor (también en las otras pestañas abiertas) y la borra del navegador. El límite de intentos con PIN errado sigue igual.
- **Seguridad y PIN** y la pantalla del PIN dicen ahora «6 horas».

## 0.12.0 (2026-12-27)
- **Portal del cliente compacto** (pensado para un celular de ~390 px):
  - Arriba, **una sola fila de botones pequeños con ícono**: Tarjeta, Cómo sumo y Preguntas; **Pagar** y **Escríbenos** solo si el negocio los configuró. Cada botón conserva su nombre accesible y mide al menos 44 px.
  - **Mis premios** pasa a la zona de la tarjeta («Tus premios», justo debajo), en líneas compactas.
  - **Cómo sumo** en una franja corta de 3 pasos; menos relleno arriba y abajo, y el encabezado del negocio más bajo en el celular.
  - **Preguntas frecuentes: solo 3** (cómo sumo, cómo reclamo mi premio y qué datos guardan; 2 si aún no hay regla). La duración del código, el vencimiento y cómo borrar los datos quedan dentro de esas respuestas.
- **Mostrador paso a paso**: pestañas **🎟️ Sumar compra**, **🎁 Entregar premio** y **➕ Cliente nuevo**, cada una con pasos numerados (1 busca al cliente / valor de la compra, 2 genera el código o elige el premio, 3 díselo o confirma con tu PIN), botones grandes y resultados claros.
- **Administración más clara**: la pestaña **⚙️ Ajustes** se divide en **Negocio**, **Regla del premio**, **Enlace y QR**, **Seguridad y PIN** y **Google Wallet**, con una frase que explica cada una; solo se dibuja la sección elegida. La vigencia del código pasa a **Seguridad y PIN**. Nada se quitó.
- **«Cambio guardado»**: cada sello, premio, cliente nuevo o borrado, y cada cambio de negocio, regla, seguridad o negocios de SAVA muestra un aviso pequeño (`ui/feedback.py`, textos en `sava_loyalty/feedback.py`). Si falla, el aviso dice que el cambio **no** se guardó y la página sigue funcionando.
- **Conexión con la base más firme**: las lecturas de GitHub se reintentan hasta 3 veces con espera creciente ante errores pasajeros (500/502/503/504, tiempo agotado o conexión cortada; `sava_loyalty/retry.py`). Un guardado nunca se envía dos veces a ciegas: tras un fallo la app mira el archivo y solo repite si sigue la versión anterior; si el guardado sí quedó, lo da por hecho, y si otra persona guardó en medio, se trata como conflicto y se aplica sobre los datos nuevos (como antes). El caché de lecturas de 15 s que ya existía se mantiene y se reemplaza en cada guardado.
- **Botón Actualizar** con ícono que gira al pasar el mouse o con el foco del teclado (quieto si el celular pide menos movimiento).
- **Google Wallet (Android)**: en **Ajustes → Google Wallet** se ve si está activo; si no, los 4 pasos que le tocan al dueño y la guía `docs/GOOGLE_WALLET.md`. Nunca se muestran los valores de los Secrets. Unos Secrets mal escritos ya no rompen la tarjeta del cliente (el botón simplemente no sale). iPhone sigue con el ícono en la pantalla de inicio.

## 0.11.0 (2026-12-27)
- **Sellos según el valor de la compra**: nuevo tipo de regla para cualquier negocio. Cada compra del valor de un sello (por ejemplo $40.000) suma 1 sello y una compra mayor suma la parte que corresponde: $70.000 = 1,75 sellos. Por dentro son puntos (1 punto por cada $1.000, 40 puntos = 1 sello, premio de 3 sellos = 120 puntos), así lo que sobra pasa a la siguiente compra y no se pierde ningún peso.
  - Opcional: **máximo de sellos por compra** (por defecto sin límite).
  - **Administración**: vista previa en vivo con lo que dan $40.000, $70.000, $100.000 y $120.000 y «el premio sale con $X en compras». El valor del sello debe ser múltiplo de los pesos por punto.
  - **Mostrador**: antes de generar el código muestra cuántos puntos y sellos da la compra.
  - **Cliente**: la tarjeta llena los sellos completos y pinta la parte del siguiente, con «1,75 sellos · 70 de 120 puntos · te faltan 50 puntos (2 compras de $40.000 o 1 de $50.000)». Guía, preguntas frecuentes, recordatorios, Seguimiento y Google Wallet hablan en sellos.
  - Los sellos que los clientes ya tenían con la regla de sellos por compra conservan su valor (1 sello = 40 puntos), con su fecha de vencimiento y solo si «siguen contando» está activo.
  - Dos columnas nuevas en `rules` (`stamp_value_cop`, `max_stamps_per_purchase`); los libros anteriores cargan sin cambios. Las demás reglas funcionan igual.

## 0.10.0 (2026-12-27)
- **Portal del cliente más interactivo** (pensado primero para el celular):
  - Arriba, cuadros grandes de dos en dos: **Ver mi tarjeta**, **Mis premios**, **Cómo sumo** y **Preguntas** llevan a su parte de la pantalla; **Pagar** y **Escríbenos** aparecen solo si el negocio puso su enlace de pago o su WhatsApp. Siempre queda un número par de cuadros.
  - **Cómo sumo en 3 pasos**, escritos según la regla (visita, compra o puntos). Al abrir la tarjeta, los pasos hechos se ponen en verde y la barra se llena.
  - Con la tarjeta abierta, **lo que falta para el próximo premio** sale en grande con su barra («¡Solo te falta 1 sello!», «Te faltan 20 puntos»).
  - **Mis premios**: cada premio con lo que cuesta y, con la tarjeta abierta, cuánto le falta o si ya está listo.
  - **Preguntas frecuentes** que se abren con un toque: cómo sumar, cómo reclamar, cuánto dura el código, vencimiento (solo si la regla lo tiene), qué datos se guardan y cómo borrarlos.
  - Los textos salen de `sava_loyalty/guide.py` (con pruebas); los cuadros son enlaces normales, sin JavaScript propio y sin datos del cliente en la dirección.

## 0.9.2 (2026-12-26)
- **La fidelización de SAVA estrena el diseño de los clientes**: logo oficial completo arriba, en la tarjeta y en Mostrador y Administración, con grafito, blanco y azul oscuro, la paleta de su página de pago.

## 0.9.1 (2026-12-26)
- **Pantalla del cliente más fácil de usar**: accesos grandes a «Pagar» (si el negocio tiene enlace de pago) y «Escríbenos» por WhatsApp, y una guía de tres botones («Cómo sumo», «Mis premios», «Mis datos») escrita para la regla de cada negocio.

## 0.9.0 (2026-12-26)
- **Puntos por compra con premios por escalas**: nuevo tipo de regla. Cada compra suma puntos (por ejemplo 1 punto por cada $1.000) y el negocio ofrece de 1 a 3 premios de distinto costo. El cliente ve cuánto le falta para cada uno y en el mostrador se elige cuál se lleva. Los puntos más antiguos se gastan primero y vencen según la vigencia de la regla. Los recordatorios y el resumen de premios también funcionan con puntos.
- **Guardar en Google Wallet** (opcional): botón bajo la tarjeta del cliente para Android. Aparece solo cuando la sección `[google_wallet]` está completa en los Secrets (ver `docs/GOOGLE_WALLET.md`). El pase lleva solo el primer nombre y un número interno, nunca el celular.
- **iPhone**: indicación para dejar la tarjeta como ícono en la pantalla de inicio.

## 0.8.4 (2026-12-22)
- **Programa 100 % del cliente**: arriba van el logo y el nombre del negocio en todas las pantallas, y también en la tarjeta de sellos y en la pestaña del navegador. SAVA aparece solo en la tarjeta del pie.
- **Colores más marcados**: el color del negocio pinta fondo, bordes, botones, pestañas y tarjeta. Sin logo se muestran las iniciales del negocio.

## 0.8.3 (2026-12-22)
- **Demos con los PIN de SAVA**: Perfumes Demo y Celulares Demo, si no tienen PIN propios, abren con los mismos PIN de la app (los de Secrets). Los negocios de clientes siempre necesitan los suyos.

## 0.8.2 (2026-12-22)
- **El logo ya no se pierde**: se guarda en el repositorio privado de datos, junto a la base del negocio (`<enlace>-logo.png`). Antes quedaba en el disco del servidor y desaparecía cada vez que la app se reiniciaba.

## Colores y tarjeta de SAVA · 2026-12-22
- Colores de SAVA: grafito y un solo azul oscuro (#1D4ED8). Los negocios guardados con el azul anterior toman el nuevo; los demás conservan su color.
- Tarjeta de SAVA nueva: logo oficial en blanco, nombre, lema y botones de WhatsApp e Instagram, con una franja del color del negocio.

## 0.8.1 (2026-12-22)
- **Datos a salvo cuando GitHub falla**: GitHub responde 404 tanto si el archivo no existe como si el token no ve el repositorio. Ahora la app lo comprueba antes de tratar la base como nueva; si el repositorio no está al alcance, se detiene y lo dice.
- **Partición por mes**: si un mes que está en la lista no se puede leer, la app se detiene en vez de guardar un historial incompleto.
- **Varios negocios guardando al tiempo**: los reintentos esperan un momento al azar, para no volver a chocar a la vez.
- Un cambio que no se pudo guardar ya no aparece en pantalla como guardado.
- El aviso de «demasiadas solicitudes» de GitHub se distingue del de token vencido.
- Los PIN nuevos se guardan con PBKDF2 de 600.000 iteraciones; los anteriores siguen sirviendo.

## 0.8.0 (2026-12-21)
- **Medidor de capacidad** en «Negocios»: cuenta los guardados a GitHub de la última hora por repositorio y por archivo, y avisa desde 300 (tope recomendado 400; GitHub frena cerca de 500). Cuenta solo lo que guarda esta app.
- **Partición por mes (opcional, apagada por defecto)**: con `github_partitioned = true` los negocios creados en «Negocios» guardan `negocios/<enlace>/catalogo.xlsx` y un archivo por mes; cada sello reescribe solo el mes en curso. En una simulación de 40 sellos al día en 6 meses, 2.073 MB escritos pasan a 657 MB. El negocio principal no cambia.
- `scripts/measure_storage.py` (medir) y `scripts/export_business.py` (exportar un negocio a un solo libro: copia de seguridad o entrega).
- Guía `docs/ARQUITECTURA_MULTINEGOCIO.md` y reglas nuevas en `CLAUDE.md`.

## 0.7.0 (2026-12-19)
- **Demo de Celulares y tecnología** (sellos por compra desde $30.000, premio: vidrio templado e instalación gratis), junto a los de Barbería y Perfumería.
- **Negocios**: al crear un negocio se puede elegir **Datos de ejemplo** (regla, premio y 6 clientes ficticios listos) y **escribir los PIN** del mostrador y de administración. Se validan (solo números, 6 a 12 dígitos, nada obvio como 111111 o 123456, y distintos entre sí) y se guardan solo como hash. Lo que se deja vacío se genera solo. **Nuevos PIN** también permite elegirlos.
- El demo usa el nombre que se le dio al negocio, no "… Demo".
- **Demos listos** en Negocios: un botón crea **Perfumes Demo** (`?n=perfumes-demo`) y otro **Celulares Demo** (`?n=celulares-demo`), con sus datos de ejemplo y PIN opcionales. Una vez creados, el botón desaparece y no se pueden duplicar.

## 0.6.0 (2026-12-18)
- **PIN del personal**: el límite de intentos ahora es por navegador (5 errores en 5 minutos bloquean solo ese navegador) más un tope total de 60 errores por hora entre todos. Así un extraño que prueba PIN ya no deja al personal sin entrar, y adivinar el PIN sigue igual de limitado.
- **Página del cliente**: la consulta por celular tiene límite (6 por navegador cada 10 minutos y 150 por hora en total) y el nombre sale enmascarado ("A•••"), para que nadie pueda ver nombres ajenos escribiendo números.
- **SECURITY.md** con el protocolo de seguridad de SAVA, revisión semanal de dependencias con `pip-audit` (flujo **Seguridad**) y Dependabot.

## 0.5.1 (2026-12-18)
- Seguimiento: la lista de clientes que dejaron de venir se puede descargar en CSV (nombre, celular, última visita, días sin venir, sellos y consentimiento). Tomado de la rama `feat/insights-recordatorios`; el resto de esa rama ya estaba cubierto por Seguimiento.

## 0.5.0 (2026-12-18)
- **Mostrador más simple**: dos pestañas (1 · Sello y 2 · Premio). El sello se suma con el celular y el PIN del personal, sin código de 6 dígitos. 5 PIN equivocados seguidos bloquean unos minutos. Las reglas de la tarjeta (compra mínima, tiempo entre sellos, vencimiento) siguen igual.
- **Borrar un cliente (Ley 1581)** en Admin → Datos: muestra al cliente, pide confirmar y borra cliente, sellos y premios en un solo guardado. El historial de git del repositorio de datos no se modifica.

## 0.4.1 (2026-12-18)
- Cada sello se guarda en **un solo guardado**: el código queda usado y el sello sumado a la vez (antes eran dos commits en el repositorio de datos). Si dos equipos usan el mismo código casi al tiempo, solo el primero suma el sello y el segundo ve "código ya usado".
- Limpieza automática de códigos: al generar un código nuevo se borran, en el mismo guardado, los códigos que nadie usó y vencieron hace más de un día. Los códigos usados se conservan porque cada sello apunta al suyo.

## 0.4.0 (2026-12-18)
- Nueva página **Seguimiento** (solo administración), enlazada desde Admin:
  - **Recordatorios** uno a uno por WhatsApp para clientes con premio listo, sellos por vencer (aviso a 3, 7, 15 o 30 días) o a un sello del premio. Cada botón abre el WhatsApp del negocio con el mensaje ya escrito; lo envía el negocio. Solo clientes con autorización de datos; sin envíos masivos.
  - **Clientes que vuelven**: porcentaje que volvió, días entre visitas, gráfica mensual de nuevos y que volvieron, ritmo de visitas, quién dejó de venir (con mensaje para invitarlo a volver) y premios entregados o sin reclamar.
- Módulos puros nuevos con pruebas: `sava_loyalty.reminders` y `sava_loyalty.retention`.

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
