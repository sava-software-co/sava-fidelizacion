# Manual de uso rápido

Todo se hace desde la app web; no hay que correr scripts.

La app es **una sola pantalla**. Arriba están tres botones: **👤 Cliente**, **🧾 Mostrador** y **⚙️ Administración**. Toca el que necesites; Mostrador y Administración piden el PIN de ese negocio la primera vez.

## Primera vez (administrador)
1. Toca **⚙️ Administración** arriba y escribe el PIN de administración.
2. Pestaña **Negocio**:
   - **Datos del negocio:** nombre, color, logo, WhatsApp, enlace de pago, política de datos y vigencia del código. Guarda.
   - **Regla del premio:** "por visita" o "por compra", sellos necesarios, premio, compra mínima y vigencia de los sellos. Las horas entre sellos están en **Opciones avanzadas**. Mira cómo la verá tu cliente y pulsa **Guardar regla**.
   - **Enlace y QR:** la app detecta su dirección; descarga el **QR** e imprímelo para el mostrador, o copia el enlace y envíalo por WhatsApp. Si usas NFC, también sale su QR.
3. Pestaña **Resumen**: cuántos clientes, sellos y premios entregados llevas.

## Día a día (mostrador)
1. Toca **🧾 Mostrador** arriba, escribe el PIN del personal y escribe tu nombre en "¿Quién atiende?".
2. Pestaña **🎟️ Código**: si la regla es por compra, escribe el valor de la compra (el cliente nunca lo escribe). Pulsa **Generar código** y díctale los 6 dígitos al cliente. Él escribe su celular y el código en su teléfono, y el sello aparece en su tarjeta.
3. Pestaña **🎁 Premio**: celular, tu PIN y **Entregar premio**. Si aún no completa los sellos, la app te dice cuántos le faltan. Con 5 PIN equivocados seguidos, ese equipo se bloquea unos minutos.
4. Pestaña **➕ Cliente nuevo**: nombre, celular y autorización de datos, si prefieres registrarlo tú.

## Cliente
Con **👤 Cliente** seleccionado (así abre la app) escribe su celular y pulsa **Ver mi tarjeta**. Si es nueva, escribe su nombre, acepta el tratamiento de datos y se crea la tarjeta. Para sumar un sello, escribe el código que le dan en el mostrador.

## A quién escribirle (administrador)
Desde **⚙️ Administración** → **Resumen** → **A quién escribirle**. La app arma la lista de clientes con **Premio listo**, **Sellos por vencer** o **A un sello** del premio. Pulsa **Abrir en WhatsApp**: se abre tu WhatsApp con el mensaje escrito; revísalo y envíalo tú. Marca **Ya lo envié** para sacarlo de la lista. Solo aparecen clientes que autorizaron el uso de sus datos; son mensajes uno a uno, nunca envíos masivos.

## Clientes y datos (administrador)
Pestaña **Clientes**:
- **Descargar todo:** un archivo .zip con la lista de clientes y la de sellos (abren en Excel).
- **Borrar un cliente (Ley 1581):** si un cliente pide que borren sus datos, escribe su celular, revisa su nombre y cuántos sellos y premios tiene, marca la casilla que confirma que lo pidió y pulsa **Borrar cliente**. Se borran el cliente, sus sellos y sus premios. No se puede deshacer. Las versiones anteriores del Excel siguen en el historial del repositorio de datos.

## Nuevo cliente de SAVA (solo SAVA)
1. Abre `https://sava-fidelizacion.streamlit.app/Negocios` y escribe el PIN de administración de SAVA.
2. En **Nuevo negocio** escribe el nombre. El enlace corto es opcional (sale del nombre, por ejemplo `barberia-el-paisa`). Deja marcado **Activar acceso NFC** si le entregas el chip. Pulsa **Crear negocio**.
3. Anota los dos PIN que salen en pantalla (mostrador y administración) y entrégaselos al dueño. Solo se muestran esa vez.
4. En la misma pantalla salen sus **3 enlaces**, cada uno con su QR:
   - **Clientes:** `https://sava-fidelizacion.streamlit.app/NFC?n=<enlace>` (o `/?n=<enlace>` si el negocio no tiene NFC).
   - **Mostrador:** `https://sava-fidelizacion.streamlit.app/Mostrador?n=<enlace>`
   - **Administración:** `https://sava-fidelizacion.streamlit.app/Admin?n=<enlace>`
5. Programa cada chip NFC con su enlace: copia el enlace, abre una app para escribir etiquetas NFC en el celular (por ejemplo NFC Tools), elige "Escribir" → "URL" y acerca el chip.
6. Prueba cada chip con otro celular: el de clientes abre la tarjeta del negocio; el de mostrador y el de administración piden el PIN de ese negocio. Si sale "Este enlace no es válido", el enlace quedó mal copiado.
7. Con el PIN de administración, el dueño toca **⚙️ Administración** → **Negocio** y llena sus datos y la regla del premio. Sin regla, el mostrador no puede dar sellos.

Todos los enlaces abren la misma pantalla, solo que con otro botón ya elegido. Los QR y chips que ya estaban impresos siguen sirviendo, incluido el antiguo `/Cliente`. También sirve `/?n=<enlace>&vista=mostrador` (o `vista=admin` / `vista=cliente`).

Después, en **Negocios** → **Enlaces y QR** vuelves a ver los 3 enlaces de cada negocio. **Nuevos PIN** cambia sus PIN (los anteriores dejan de servir), **Pausar** cierra su acceso sin borrar sus datos y **Activar/Quitar NFC** cambia la página del chip de clientes. Cada negocio tiene su propio archivo de datos: ninguno ve los clientes de otro.

## Importante
- Los comprobantes de esta app **no son factura**; la factura electrónica sigue en el sistema del negocio.
- Cambiar la regla no borra los sellos anteriores.
- La dirección antigua `/Cliente` lleva a la página de inicio del mismo negocio, así que los QR ya impresos siguen sirviendo.
