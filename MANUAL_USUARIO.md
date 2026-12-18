# Manual de uso rápido

Todo se hace desde la app web; no hay que correr scripts.

## Primera vez (administrador)
1. Entra a **Admin** con el PIN de administración.
2. Pestaña **Negocio**: nombre, logo, color, WhatsApp, enlace de pago y URL de la política de datos. Guarda.
3. Pestaña **Regla**: elige "por visita" o "por compra", sellos necesarios, premio, horas mínimas entre sellos y vigencia. Mira cómo la verá tu cliente y guarda.
4. Pestaña **Enlaces**: la app detecta su dirección; descarga el **QR** (SVG) e imprímelo para el mostrador, o copia el enlace y envíalo por WhatsApp. Si usas NFC, también sale su QR.
5. Pestaña **Inicio**: la lista de pasos te dice qué falta (negocio, regla, enlace, primer sello).
6. (Solo para probar) pestaña **Datos** → "Cargar datos demo".

## Día a día (mostrador)
1. Entra a **Mostrador** con el PIN del personal.
2. Escribe tu nombre en "¿Quién atiende?" (queda en el registro).
3. Pestaña **1 · Sello**: escribe el celular y pulsa Enter; verás el nombre y los sellos del cliente. Si la regla es por compra, escribe el valor de la compra. Confirma con tu PIN y pulsa **Sumar sello**. Si el cliente es nuevo, usa **Registrar cliente nuevo**. Con 5 PIN equivocados seguidos, ese equipo se bloquea unos minutos (los demás siguen funcionando).
4. Pestaña **2 · Premio**: celular, tu PIN y **Entregar premio**. Si aún no completa los sellos, la app te dice cuántos le faltan. Se descuentan los sellos más antiguos.

## Seguimiento (administrador)
Entra desde **Admin** → **Recordatorios y clientes que vuelven** (pide el PIN de administración).
1. Pestaña **Recordatorios**: la app arma la lista de clientes a quienes vale la pena escribir hoy: **Premio listo**, **Sellos por vencer** (eliges si avisar con 3, 7, 15 o 30 días) y **A un sello** del premio. Pulsa **Abrir en WhatsApp**: se abre tu WhatsApp con el mensaje ya escrito para esa persona; revísalo y envíalo tú. Marca **Ya lo envié** para sacarlo de la lista mientras dure la sesión. Solo aparecen clientes que autorizaron el uso de sus datos. Son mensajes uno a uno, nunca envíos masivos.
2. Pestaña **Clientes que vuelven**: qué porcentaje de clientes volvió, cada cuántos días vuelven, gráfica mes a mes de clientes nuevos y que volvieron, quién dejó de venir (con botón para escribirle) y cuántos premios se han entregado o siguen sin reclamar.

## Cliente
Escribe su celular en **Cliente** (o en la página NFC) y pulsa **Ver mi tarjeta**. Si es nueva, escribe su nombre, acepta el tratamiento de datos y se crea la tarjeta. Para otro número: **Consultar otro número**.

## Importante
- Los comprobantes de esta app **no son factura**; la factura electrónica sigue en el sistema del negocio.
- Cambiar la regla crea una versión nueva y no borra sellos anteriores.

## Borrar un cliente (Ley 1581)
Si un cliente pide que borren sus datos:
1. Entra a **Admin** con el PIN de administración y abre la pestaña **Datos**.
2. En **Borrar un cliente**, escribe su celular. Verás su nombre y cuántos sellos y premios tiene.
3. Marca la casilla que confirma que el cliente lo pidió y pulsa **Borrar cliente**.

Se borran el cliente, sus sellos y sus premios. No se puede deshacer. Las versiones anteriores del Excel siguen en el historial del repositorio de datos.
