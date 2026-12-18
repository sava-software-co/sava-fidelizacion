# Manual de uso rápido

Todo se hace desde la app web; no hay que correr scripts.

## Primera vez (administrador)
1. Entra a **Admin** con el PIN de administración.
2. Pestaña **Negocio**:
   - **Datos del negocio:** nombre, color, logo, WhatsApp, enlace de pago, política de datos y vigencia del código. Guarda.
   - **Regla del premio:** "por visita" o "por compra", sellos necesarios, premio, compra mínima y vigencia de los sellos. Las horas entre sellos están en **Opciones avanzadas**. Mira cómo la verá tu cliente y pulsa **Guardar regla**.
   - **Enlace y QR:** la app detecta su dirección; descarga el **QR** e imprímelo para el mostrador, o copia el enlace y envíalo por WhatsApp. Si usas NFC, también sale su QR.
3. Pestaña **Resumen**: cuántos clientes, sellos y premios entregados llevas.

## Día a día (mostrador)
1. Entra a **Mostrador** con el PIN del personal y escribe tu nombre en "¿Quién atiende?".
2. Pestaña **🎟️ Código**: si la regla es por compra, escribe el valor de la compra (el cliente nunca lo escribe). Pulsa **Generar código** y díctale los 6 dígitos al cliente. Él escribe su celular y el código en su teléfono, y el sello aparece en su tarjeta.
3. Pestaña **🎁 Premio**: celular, tu PIN y **Entregar premio**. Si aún no completa los sellos, la app te dice cuántos le faltan. Con 5 PIN equivocados seguidos, ese equipo se bloquea unos minutos.
4. Pestaña **➕ Cliente nuevo**: nombre, celular y autorización de datos, si prefieres registrarlo tú.

## Cliente
En la página de inicio escribe su celular y pulsa **Ver mi tarjeta**. Si es nueva, escribe su nombre, acepta el tratamiento de datos y se crea la tarjeta. Para sumar un sello, escribe el código que le dan en el mostrador.

## A quién escribirle (administrador)
Desde **Admin** → **Resumen** → **A quién escribirle**. La app arma la lista de clientes con **Premio listo**, **Sellos por vencer** o **A un sello** del premio. Pulsa **Abrir en WhatsApp**: se abre tu WhatsApp con el mensaje escrito; revísalo y envíalo tú. Marca **Ya lo envié** para sacarlo de la lista. Solo aparecen clientes que autorizaron el uso de sus datos; son mensajes uno a uno, nunca envíos masivos.

## Clientes y datos (administrador)
Pestaña **Clientes**:
- **Descargar todo:** un archivo .zip con la lista de clientes y la de sellos (abren en Excel).
- **Borrar un cliente (Ley 1581):** si un cliente pide que borren sus datos, escribe su celular, revisa su nombre y cuántos sellos y premios tiene, marca la casilla que confirma que lo pidió y pulsa **Borrar cliente**. Se borran el cliente, sus sellos y sus premios. No se puede deshacer. Las versiones anteriores del Excel siguen en el historial del repositorio de datos.

## Importante
- Los comprobantes de esta app **no son factura**; la factura electrónica sigue en el sistema del negocio.
- Cambiar la regla no borra los sellos anteriores.
- La dirección antigua `/Cliente` lleva a la página de inicio, así que los QR ya impresos siguen sirviendo.
