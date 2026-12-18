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
