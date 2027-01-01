# Arquitectura multinegocio de SAVA Fidelización

Manual para Joseph y para cualquier agente que trabaje en este repo. Cuando llegue una instrucción de la lista de
recetas (sección 4), se hace tal cual está escrito. Si no cabe en ninguna receta, se cuenta y se pregunta antes de
inventar.

## 1. La idea

| Pieza | Regla |
|---|---|
| Código | **Un solo repositorio** (`sava-fidelizacion`). Nunca uno por cliente. |
| Datos | Un repositorio **privado** de datos con **como máximo 3 negocios**. Si hay más, otro repositorio de datos, no otro de código. |
| Un negocio | Una fila en `negocios.json` y su base: `<data_dir>/negocios/<enlace>.xlsx`, o con la partición por mes activada `<data_dir>/negocios/<enlace>/catalogo.xlsx` + `operacion/AAAA-MM.xlsx`. |
| Entrada | `https://<app>.streamlit.app/?n=<enlace>` (el mismo enlace va en el chip NFC y en el QR). Sin `?n=` es el negocio principal (`data/loyalty.xlsx`). |
| Personalización | Es **dato, no código**: nombre, logo, colores y regla se cambian en Admin; los PIN, en SAVA Master. El logo también se puede subir al crear el negocio en Master: queda en `<enlace>-logo.png` y Admin lo toma al guardar el negocio por primera vez. |
| Token | **Un token por repositorio de datos**, no uno por cliente. Cada negocio solo escribe en su archivo o carpeta. |
| Claves | PIN de mostrador y de administración por negocio, con hash PBKDF2; SAVA los cambia desde SAVA Master. Nada de PIN en el código. |

## 2. Cifras medidas

Aquí cada sello es un guardado (un commit) y el Excel se reescribe completo, así que cada guardado pesa lo que pesa
todo el historial. Medido con el código real (`python scripts/measure_storage.py`, sin red):

| Caso | Un libro: escrito al repo / un guardado al final | Partido por mes: escrito al repo / un guardado al final | Veces menos |
|---|---|---|---|
| 40 sellos al día, 6 meses (7.240 guardados) | 2.073 MB / 561 KB | 657 MB / 162 KB | 3,2 |
| 10 sellos al día, 12 meses (3.650 guardados) | 546 MB / 290 KB | 162 MB / 73 KB | 3,4 |

Lo que significa:
- Sin partir, el peso de cada guardado crece con cada sello que se haya dado alguna vez (≈ 0,08 KB por sello con el
  flujo de PIN; más si el negocio usa códigos de un solo uso, que dejan una fila cada uno). El total escrito crece
  con el cuadrado del historial.
- Partido por mes, un sello reescribe solo el archivo del mes; el catálogo (negocio, regla y clientes) se reescribe
  solo cuando entra un cliente nuevo. La simulación guarda clientes nuevos junto con los sellos de cada día, así que
  la columna «partido» es un **tope**: lo real sale menor.
- El primer mes casi no hay diferencia; la ventaja aparece con los meses.
- **Aun partido, un negocio con 40 sellos al día escribe más de 1,3 GB al año.** Para ese negocio, el repositorio
  compartido no alcanza: va a un repositorio de datos propio (receta 6) o a Postgres (receta 9). Un negocio de
  10 sellos al día escribe unos 160 MB al año.

Límites del lado de GitHub (documentación oficial; revisarlos antes de prometer algo a un cliente):
- API autenticada: 5.000 solicitudes por hora por token. Las lecturas que GitHub contesta con «no cambió» (304) no
  gastan de ese cupo; por eso el cliente guarda el ETag.
- Límite secundario: cerca de 500 solicitudes que crean contenido por hora (y 80 por minuto). GitHub no aclara si se
  cuenta por token, por repositorio o por usuario: se deja margen.
- Repositorio: recomendado por debajo de 1 GB, y 5 GB como tope fuerte.

## 3. Presupuesto de capacidad

- Los guardados salen en el momento en que el personal suma un sello, **sin tope ni agrupación**: no se pueden
  juntar porque cada uno se confirma en el mostrador. Por eso la capacidad se vigila, no se limita.
- **Medidor de la última hora** (`sava_loyalty/write_meter.py`, sin pantalla desde la 0.15.0): cuenta los guardados por
  repositorio y por archivo. Aviso desde 300 por hora, tope recomendado de 400 (GitHub frena cerca de 500).
  Cuenta solo lo que guarda esta app y se reinicia cuando la app se reinicia.
- Cuentas: con 100 a 150 guardados por hora por negocio, tres negocios en la hora pico pueden pasar de 400. Si el
  medidor llega al aviso, se mueve el negocio más ocupado (receta 6).
- Crecimiento: ver las cifras de la sección 2. Revisar el tamaño del repositorio cada trimestre (receta 5).

## 4. Recetas (pasos exactos)

**1. Crear un negocio.** SAVA Master → «Crear» → Fidelización: nombre, enlace y PIN automáticos o escritos. Entregar el
enlace y los PIN: se muestran una sola vez. No se toca código ni se crea ningún repo.

**2. Cambiar los PIN.** SAVA Master → «PIN y claves» → el negocio.

**3. Pausar un negocio.** SAVA Master → «Clientes» → «Administrar» → «Estado». Los datos no se tocan.

**4. Personalizar para un cliente.** Nombre, logo, colores, regla y premio: Admin del propio negocio. Lo que no se pueda
con esos campos no se hace aquí sin hablarlo antes: este programa es una plantilla igual para todos.

**5. Medir capacidad.**
1. Ver los guardados de la última hora en los commits del repositorio de datos.
2. Tamaño del repositorio de datos: `gh api repos/<dueño>/<datos> --jq .size` (KB).
3. Proyección: `python scripts/measure_storage.py --months 12 --stamps-per-day <N>`.
4. Si el repositorio pasa de 500 MB, o la proyección dice que pasa de 1 GB en menos de 12 meses → receta 6 o 9.

**6. Más de 3 negocios, o uno muy ocupado.** Crear otro repositorio **privado** de datos, un token fine-grained solo sobre
él (Contents: read & write) y una **segunda app de Streamlit con el mismo código** cuyos secrets apunten a ese
repositorio (`github_repo`, `github_token`). Para mover un negocio ya creado: receta 8 y subir su libro al repositorio
nuevo.

**7. Activar la partición por mes.** Secret `github_partitioned = true` en la app. Solo afecta a los negocios creados en
SAVA Master; el principal nunca se parte. Un negocio que ya tenía su archivo único se lee igual y **su primer guardado lo
reparte**; el archivo viejo queda en el repositorio como respaldo (borrarlo a mano cuando se confirme que todo está bien).
**No se apaga después de activarla**: sin la bandera la app volvería a leer el archivo viejo, que ya no tiene los sellos
nuevos. Si hubiera que volver atrás, primero receta 8 y reconstruir el archivo único.

**8. Exportar o entregar un negocio (copia de seguridad, mes 6).**
`GITHUB_TOKEN=<token> python scripts/export_business.py --repo <dueño>/<datos> --path data/negocios/<enlace>.xlsx --out libro.xlsx`.
Solo lee. Junta todos los meses en un solo libro. Para entregarlo: crear el repositorio privado del cliente, subir el libro
como `data/loyalty.xlsx` y apuntar los secrets de su app a ese repositorio. SAVA Care cubre 6 meses; después el mantenimiento
es por solicitud.

**9. Cuándo pasar a Postgres (Neon gratis).** No antes de necesitarlo. Señales: un negocio con más de ~40 sellos al día,
repositorio sobre 500 MB, o el medidor en aviso de forma sostenida. Neon gratis: 100 CU-hora al mes y 1 GB por proyecto
(verificar en neon.com/pricing antes de decidir). Se implementa como un `Repository` nuevo (el protocolo ya existe: ver
`sava_loyalty/repository.py`); las pantallas y el servicio no cambian. Es un trabajo aparte, con pruebas.

**10. GitHub responde 403 o 429.** Es el límite secundario. No reintentar en bucle: esperar, mirar el medidor y mover el
negocio más ocupado (receta 6).

**11. Recuperar una versión anterior.** Cada guardado es un commit del repositorio de datos: abrir el archivo en GitHub →
«History» → la versión buena → descargar y volver a subirla con el mismo nombre. Hacerlo con el negocio en pausa.

### Qué pasa si algo falla

| Riesgo | Qué hace el programa |
|---|---|
| Dos negocios guardan al tiempo (GitHub responde 409) | Reintenta hasta 5 veces con espera al azar, siempre sobre la versión más nueva |
| Token vencido o sin permiso, repositorio fuera de alcance | Se detiene y lo dice; nunca crea una base vacía encima |
| Un mes no se puede leer (partición activa) | Se detiene; no guarda un historial incompleto |
| Prueban PIN al azar | 5 fallos en 5 minutos bloquean ese navegador; 60 por hora como tope total |

El enlace `?n=` no es un secreto: lo que protege es el PIN.

## 5. Reglas que no se rompen

Ver `CLAUDE.md`. Las que más importan aquí: cada negocio escribe solo en lo suyo; un token por repositorio de datos; nunca
un repositorio de código por cliente; todo cliente de GitHub nuevo recibe el medidor para que cuente sus escrituras; la
partición es opcional y nunca toca al negocio principal.

## 6. Mapa del código

- `sava_loyalty/tenants.py`: negocio, registro `negocios.json`, PIN con hash.
- `sava_loyalty/github_store.py`: `HttpGitHubClient` (ETag, bloqueo optimista por sha, cuenta cada escritura) y `GitHubRepository`.
- `sava_loyalty/partitioned_store.py`: `PartitionedClient` (catálogo + un archivo por mes, escribe solo lo que cambió) y `HttpFileStore`.
- `sava_loyalty/write_meter.py`: medidor de guardados por hora. `ui/bootstrap.py` lo crea y lo entrega a los clientes.
- SAVA Master (`sava-software-co/sava-master`): crea negocios, cambia PIN y pausa, sobre `data/negocios.json`.
- `scripts/measure_storage.py`, `scripts/export_business.py`: medir y exportar.
