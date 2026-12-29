# Manual de uso rápido

Todo se hace desde la app web; no hay que correr scripts.

La app es **una sola pantalla** con **un solo enlace** por negocio. Arriba están tres botones: **Cliente**, **Mostrador** y **Administración**. Toca el que necesites; Mostrador y Administración piden el PIN de ese negocio la primera vez.

**Sesión de 6 horas:** al entrar con el PIN, Mostrador y Administración quedan abiertos **6 horas** en ese celular o computador, aunque recargues la página o cierres la pestaña. A las 6 horas vuelve a pedir el PIN. Toca **Salir** si dejas el equipo a otra persona; si cambian el PIN, hay que entrar de nuevo con el PIN nuevo.

**¿Se guardó?** Cada vez que algo se guarda (un sello, un premio, un cliente, un cambio de regla o de datos) sale abajo un aviso pequeño: **«Cambio guardado»** (o «Sello guardado», «Cliente guardado»…). Si no se pudo guardar, el aviso dice **«Tu cambio NO se guardó»** y por qué: vuelve a intentarlo. Si la conexión falla un momento, la app reintenta sola unos segundos sin repetir lo que ya quedó guardado.

**Actualizar** (el botón redondo con la flecha, en la esquina de arriba): vuelve a leer los datos para ver lo último que guardó otra persona.

## Primera vez (administrador)
1. Toca **Administración** arriba y escribe el PIN de administración.
2. Pestaña **⚙️ Ajustes**. Arriba eliges una sección y solo se ve esa (así la pantalla queda corta). Cada una empieza con una frase que dice para qué sirve:
   - **🏪 Negocio:** nombre, color, logo, WhatsApp, enlace de pago y política de datos. Pulsa **Guardar negocio**.
   - **🎁 Regla del premio:** "por visita", "por compra", puntos o sellos según el valor; sellos necesarios, premio, compra mínima y vigencia. Cada código nuevo del mostrador suma su sello aunque el cliente haya comprado hace pocos minutos. Mira cómo la verá tu cliente y pulsa **Guardar regla**.
   - **🔗 Enlace y QR:** la app detecta su dirección y te da un solo enlace con su **QR**. Ese mismo enlace sirve para clientes, mostrador y administración: grábalo en el chip NFC, imprime el QR o envíalo por WhatsApp.
   - **🔒 Seguridad y PIN:** quién entra con cada PIN, cuándo se cierra sola la sesión y si tus datos están en privado. Aquí cambias la **vigencia del código** del cliente (menos minutos = más seguro) con **Guardar seguridad**. Los PIN nunca se muestran; si se pierde uno, pídele a SAVA unos nuevos.
   - **📱 Google Wallet** (solo en el programa propio de SAVA; los negocios clientes no la ven): dice si está **activo** o no. Si no lo está, muestra los 4 pasos que te tocan una sola vez (cuenta de emisor, cuenta de servicio, permiso y Secrets). Guía completa: `docs/GOOGLE_WALLET.md`.
3. Pestaña **Resumen**: cuántos clientes, sellos y premios entregados llevas. Mientras falte algo, te muestra la lista de lo que falta configurar.

## Día a día (mostrador)
1. Toca **Mostrador** arriba, escribe el PIN del personal y escribe tu nombre en "¿Quién atiende?".
2. Cada pestaña es un camino corto con pasos numerados y botones grandes:
   - **🎟️ Sumar compra:** ① escribe el valor de la compra (si la regla lo usa; el cliente nunca lo escribe), ② pulsa **Generar código** (sale «Código listo»), ③ díctale los 6 dígitos: él lo escribe en su celular y suma al instante.
   - **🎁 Entregar premio:** ① busca al cliente por su celular (ves su nombre y si le alcanza), ② elige el premio (si hay varios), ③ confirma con tu PIN y **Entregar premio**. Si aún no le alcanza, la app te dice cuánto le falta. Con 5 PIN equivocados seguidos, ese equipo se bloquea unos minutos.
   - **➕ Cliente nuevo:** ① nombre y celular, ② su autorización de datos, ③ **Guardar cliente**.

## Cliente
Con **Cliente** seleccionado (así abre la app) escribe su celular y pulsa **Ver mi tarjeta**. Si es nueva, escribe su nombre, acepta el tratamiento de datos y se crea la tarjeta. Para sumar un sello, escribe el código que le dan en el mostrador.

Arriba tiene **una fila de botones pequeños con ícono**: **Tarjeta**, **Cómo sumo** y **Preguntas** lo llevan a esa parte de la pantalla; **Pagar** y **Escríbenos** salen solo si llenaste el enlace de pago y el WhatsApp en **⚙️ Administración → Ajustes → Negocio**. Sus premios van justo debajo de la tarjeta («Tus premios»). Al abrir su tarjeta ve en grande cuánto le falta para el próximo premio, y los tres pasos de **Cómo sumo** (en una franja corta) se ponen en verde a medida que avanza. Solo hay **3 preguntas**: cómo sumo, cómo reclamo mi premio y qué datos guardan; se abren con un toque y se escriben solas según tu regla.

## A quién escribirle (administrador)
Desde **Administración** → **Resumen** → **A quién escribirle**. La app arma la lista de clientes con **Premio listo**, **Sellos por vencer** o **A un sello** del premio. Pulsa **Abrir en WhatsApp**: se abre tu WhatsApp con el mensaje escrito; revísalo y envíalo tú. Marca **Ya lo envié** para sacarlo de la lista. Solo aparecen clientes que autorizaron el uso de sus datos; son mensajes uno a uno, nunca envíos masivos.

## Clientes y datos (administrador)
Pestaña **Clientes**:
- **Descargar todo:** un archivo .zip con la lista de clientes y la de sellos (abren en Excel).
- **Borrar un cliente (Ley 1581):** si un cliente pide que borren sus datos, escribe su celular, revisa su nombre y cuántos sellos y premios tiene, marca la casilla que confirma que lo pidió y pulsa **Borrar cliente**. Se borran el cliente, sus sellos y sus premios. No se puede deshacer. Las versiones anteriores del Excel siguen en el historial del repositorio de datos.

## Demos para visitas comerciales (solo SAVA)
En `/Negocios`, sección **Demos listos**: **Crear Perfumes Demo** (enlace `?n=perfumes-demo`) y **Crear Celulares Demo** (enlace `?n=celulares-demo`). Cada botón deja el negocio con su regla, su premio y 6 clientes ficticios. Escribe los PIN si quieres elegirlos o déjalos vacíos para que se generen. Cuando el cliente mande su logo y sus colores, entra a su página de **⚙️ Administración → Ajustes → Negocio** y personalízalo. El enlace queda igual, así que los QR ya impresos siguen sirviendo.

## Nuevo cliente de SAVA (solo SAVA)
1. Abre `https://sava-fidelizacion.streamlit.app/Negocios` y escribe el PIN de administración de SAVA.
2. En **Nuevo negocio** escribe el nombre. El enlace corto es opcional (sale del nombre, por ejemplo `barberia-el-paisa`). Para una **demo**, elige en **Datos de ejemplo** Barbería, Perfumería o Celulares y tecnología: queda con su regla, su premio y 6 clientes ficticios. Si quieres escoger tú los PIN, escríbelos en **PIN del mostrador** y **PIN de administración** (solo números, 6 a 12 dígitos; pueden ser iguales si el cliente lo pide, y entonces quien tenga el PIN del mostrador también entra a Administración); si los dejas vacíos se generan solos. Pulsa **Crear negocio**.
3. Anota los dos PIN que salen en pantalla (mostrador y administración) y entrégaselos al dueño. Solo se muestran esa vez.
4. En la misma pantalla sale su **enlace único** con su QR: `https://sava-fidelizacion.streamlit.app/?n=<enlace>`. Sirve para todos: el cliente lo abre y ve su tarjeta; el personal toca **Mostrador** y el dueño **Administración**, y cada uno escribe su PIN.
5. Programa el chip NFC con ese enlace: copia el enlace, abre una app para escribir etiquetas NFC en el celular (por ejemplo NFC Tools), elige "Escribir" → "URL" y acerca el chip.
6. Prueba el chip con otro celular: debe abrir la tarjeta del negocio con los tres botones arriba. Si sale "Este enlace no es válido", el enlace quedó mal copiado.
7. Con el PIN de administración, el dueño toca **Administración** → **⚙️ Ajustes** y llena sus datos y la regla del premio. Sin regla, el mostrador no puede dar sellos.

Los chips y QR que ya estaban programados con los enlaces antiguos (`/NFC`, `/Mostrador`, `/Admin` o `/Cliente`) siguen funcionando: abren esta misma pantalla. No hace falta volver a grabarlos.

Después, en **Negocios** → **Enlace y QR para el chip NFC** vuelves a ver el enlace de cada negocio. **Nuevos PIN** cambia sus PIN (los anteriores dejan de servir; puedes escribirlos tú o dejarlos automáticos) y **Pausar** cierra su acceso sin borrar sus datos. Cada negocio tiene su propio archivo de datos: ninguno ve los clientes de otro.

## Puntos por compra con premios por escalas (administrador)
- En **Administración → Ajustes → Regla del premio** elige «Puntos por compra, con premios por escalas».
- Escribe cuántos pesos de compra dan un punto y de 1 a 3 premios, del más barato al más caro (por ejemplo 50 puntos = café, 120 = almuerzo).
- En el mostrador escribes el valor de la compra y generas el código, igual que antes. Al entregar un premio eliges cuál se lleva el cliente y confirmas con tu PIN.
- El cliente ve sus puntos y una barra por cada premio con lo que le falta.

## Sellos según el valor de la compra (administrador)
Sirve cuando una compra grande debe valer más que un sello. Ejemplo: 1 sello por cada $40.000 y 3 sellos = premio.
- En **Administración → Ajustes → Regla del premio** elige «Sellos según el valor de la compra».
- Escribe el **valor de un sello** (también es la compra mínima), los **sellos para el premio**, el **premio** y los **pesos por punto** (normalmente 1.000). El valor del sello debe ser múltiplo de los pesos por punto (40.000 ÷ 1.000 = 40 puntos por sello).
- Por dentro son puntos: cada $1.000 es 1 punto y 40 puntos son 1 sello. Así:

  | Compra | Puntos | Sellos |
  |---|---|---|
  | $39.000 | 0 | no suma |
  | $40.000 | 40 | 1 |
  | $70.000 | 70 | 1,75 |
  | $100.000 | 100 | 2,5 |
  | $120.000 | 120 | 3 (premio de una vez) |

  El premio cuesta 120 puntos, o sea, sale con $120.000 en compras. Tres compras de $70.000 suman 210 puntos: se entrega el premio y quedan 90 puntos (2,25 sellos) para el siguiente. Nunca se pierde un peso.
- **Máximo de sellos por compra** (opcional): por defecto no hay límite. Si lo activas (por ejemplo 2), una compra de $120.000 suma solo 80 puntos (2 sellos) y nadie completa el premio con una sola compra.
- Debajo del formulario ves la tarjeta de ejemplo y una tabla con lo que dan $40.000, $70.000, $100.000 y $120.000 antes de guardar.
- Si antes tenías sellos por compra, los sellos que tus clientes ya tienen siguen valiendo: cada uno cuenta como 1 sello entero (40 puntos) con su misma fecha de vencimiento. Para eso deja marcada «Los sellos de versiones anteriores siguen contando» (Opciones avanzadas).
- **Mostrador**: al escribir el valor de la compra ves cuánto suma antes de generar el código («Esta compra suma 70 puntos = 1,75 sellos»). El premio se entrega igual que siempre, con tu PIN.
- **Cliente**: la tarjeta llena los sellos completos y pinta la parte del siguiente, con una línea como «1,75 sellos · 70 de 120 puntos · te faltan 50 puntos (2 compras de $40.000 o 1 de $50.000)».

## Tarjeta en el celular
- **Android**: Google Wallet existe solo en el programa propio de SAVA; en los negocios clientes no aparece. El cliente puede dejar el enlace como ícono en su pantalla de inicio.
- **iPhone**: el cliente abre el enlace en Safari, toca Compartir y «Agregar a pantalla de inicio». No usamos Apple Wallet.

## Importante
- Los comprobantes de esta app **no son factura**; la factura electrónica sigue en el sistema del negocio.
- Cambiar la regla no borra los sellos anteriores.
- La dirección antigua `/Cliente` lleva a la página de inicio del mismo negocio, así que los QR ya impresos siguen sirviendo.
