# SAVA Fidelización: reglas del repositorio

- `sava_loyalty/` es lógica pura: **cero imports de Streamlit**. `app.py`, `pages/` y `ui/` solo renderizan y llaman a `LoyaltyService`.
- Dinero: `int` COP, formato `$50.000` solo con `money.format_cop`. Nunca `float`.
- Tiempo: `America/Bogota`; se guarda ISO-8601 UTC con offset; nunca `datetime.now()` fuera de `clock.py` (el reloj se inyecta).
- Secretos solo en `st.secrets` (`.streamlit/secrets.toml`, ignorado por git). Sin PIN, tokens ni IDs en el código.
- Texto libre pasa por `sanitize.clean_text`; los CSV por `sanitize.csv_safe`.
- Interfaz en español (Colombia); código, docstrings y commits en inglés.
- SAVA no emite factura DIAN: todo comprobante dice "Comprobante de fidelización, no es factura."
- No mostrar precios de SAVA ni el eslogan "Software + IA para pymes".
- Antes de entregar: `ruff check .`, `ruff format --check .`, `pytest` (cobertura ≥ 90 % en `sava_loyalty/`).

## Varios negocios, un solo repositorio de código

- Un cliente nuevo es una fila en el registro (se crea en SAVA Master), nunca un repositorio de código ni un token nuevo.
  Máximo 3 negocios por repositorio de datos; más negocios = otro repositorio de datos y otra app con el mismo código.
- Cada negocio escribe solo en su archivo (`<data_dir>/negocios/<enlace>.xlsx`) o carpeta (`.../<enlace>/`).
- Todo cliente de GitHub nuevo se crea con el `WriteMeter` de `ui/bootstrap.py`; así todas las escrituras
  quedan contadas.
- La partición por mes (`github_partitioned`) es opcional, nunca toca al negocio principal y no se apaga una vez activada.
- Una base que no se pudo leer nunca se trata como vacía: se levanta `GitHubError` y no se guarda encima.
- Dos clientes no deben parecerse: cambiar solo color y logo no basta. Cada uno puede tener su estilo (`Business.style`):
  se agrega a `STYLES` en `models.py`, su hoja en `ui/style_<nombre>.py` y se registra en `theme._STYLES`. Un estilo
  nunca cambia a los demás negocios (hay prueba) y no lleva nombres de clientes en el código.
- Pasos exactos y cifras medidas: `docs/ARQUITECTURA_MULTINEGOCIO.md`.

| Cuando Joseph diga… | Qué hacer |
|---|---|
| «Crea el negocio X» | SAVA Master, «Crear». No editar código. Entregar enlace y PIN una sola vez. |
| «¿Cuánto llevamos?» | Commits de la última hora del repositorio de datos + `python scripts/measure_storage.py` (receta 5). |
| «Ya son más de 3 negocios» / «este negocio es muy ocupado» | Receta 6: otro repositorio de datos y otra app, mismo código. |
| «Ahorra espacio» | Receta 7 (`github_partitioned`). |
| «Entrega al cliente (mes 6)» | Receta 8. |

