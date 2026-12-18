"""Small HTML snippets for the UI (pure string builders; every dynamic value is escaped).

Each builder returns a single line without blank lines so Streamlit's Markdown renderer never
splits the block. Styling lives in ``theme.py``.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

_CONFETTI_COLORS = ("#FBBF24", "#60A5FA", "#F472B6", "#34D399", "#FFFFFF", "#A78BFA")
_CHECK_OK = '<path d="M20 33 l9 9 l17 -19"/>'
_CHECK_BAD = '<path d="M22 22 l20 20 M42 22 l-20 20"/>'


def confetti_html(pieces: int = 18) -> str:
    """Falling confetti (CSS only) to place inside a ``position: relative`` banner."""
    bits = "".join(
        f'<i style="--x:{(i * 100) // max(pieces, 1)};--c:{_CONFETTI_COLORS[i % len(_CONFETTI_COLORS)]}"></i>'
        for i in range(pieces)
    )
    return f'<div class="sava-confetti" aria-hidden="true">{bits}</div>'


def reward_banner_html(reward: str, hint: str = "Pídelo en el mostrador.") -> str:
    return (
        '<div class="sava-banner">'
        f"{confetti_html()}"
        f"🎉 ¡Tienes tu premio: {escape(reward)}!"
        f"<small>{escape(hint)}</small>"
        "</div>"
    )


def steps_html(labels: Sequence[str]) -> str:
    """Numbered pills ("1 · Escribe tu celular", ...)."""
    items = "".join(
        f'<div class="sava-step" style="--d:{i}"><b>{i + 1}</b>{escape(label)}</div>'
        for i, label in enumerate(labels)
    )
    return f'<div class="sava-steps">{items}</div>'


def initials(name: str) -> str:
    """Up to two capital letters for an avatar."""
    letters = "".join(part[0] for part in name.split()[:2])
    return letters.upper() or "?"


def person_html(name: str, detail: str, chip: str = "") -> str:
    """Customer preview row: avatar, name, short detail and an optional chip."""
    tag = f'<span class="sava-chip">{escape(chip)}</span>' if chip else ""
    return (
        '<div class="sava-person">'
        f'<div class="sava-avatar">{escape(initials(name))}</div>'
        f"<div><b>{escape(name)}</b><span>{escape(detail)}</span></div>{tag}"
        "</div>"
    )


def result_html(title: str, detail: str = "", *, ok: bool = True) -> str:
    """Big animated success / failure panel."""
    mark = _CHECK_OK if ok else _CHECK_BAD
    cls = "sava-result" if ok else "sava-result bad"
    sub = f"<p>{escape(detail)}</p>" if detail else ""
    return (
        f'<div class="{cls}" role="status">'
        f'<svg class="sava-check" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="30"/>'
        f"{mark}</svg>"
        f"<h3>{escape(title)}</h3>{sub}</div>"
    )


def format_code(code: str) -> str:
    """``482913`` -> ``482 913`` (readable aloud). Other lengths are split in groups of 3."""
    code = code.strip()
    return " ".join(code[i : i + 3] for i in range(0, len(code), 3))


def code_html(code: str, seconds_left: int, total_seconds: int) -> str:
    """The one-time code, large, with a countdown bar that turns warm in the last minute."""
    total = max(total_seconds, 1)
    seconds_left = max(0, min(seconds_left, total))
    pct = round(seconds_left * 100 / total)
    low = " low" if seconds_left <= 60 else ""
    return (
        '<div class="sava-code-wrap">'
        '<div class="sava-code-label">Código de un solo uso</div>'
        f'<div class="sava-code">{escape(format_code(code))}</div>'
        f'<div class="sava-ttl{low}"><span style="--pct:{pct}%"></span></div>'
        f'<div class="sava-ttl-text">Vence en {seconds_left // 60}:{seconds_left % 60:02d}</div>'
        "</div>"
    )


def kpis_html(items: Sequence[tuple[str, str]]) -> str:
    """Grid of KPI cards from ``(value, label)`` pairs."""
    cards = "".join(
        f'<div class="sava-kpi" style="--d:{i}"><b>{escape(value)}</b><span>{escape(label)}</span></div>'
        for i, (value, label) in enumerate(items)
    )
    return f'<div class="sava-kpis">{cards}</div>'


def checklist_html(items: Sequence[tuple[str, str, bool]]) -> str:
    """Setup checklist from ``(title, hint, done)``; the first pending item is highlighted."""
    first_todo = next((i for i, (_, _, done) in enumerate(items) if not done), -1)
    rows = []
    for i, (title, hint, done) in enumerate(items):
        state = "done" if done else ("todo" if i == first_todo else "")
        mark = "✓" if done else str(i + 1)
        rows.append(
            f'<div class="sava-check-item {state}"><i>{mark}</i>'
            f"<div><b>{escape(title)}</b><span>{escape(hint)}</span></div></div>"
        )
    return f'<div class="sava-checklist">{"".join(rows)}</div>'


def qr_html(svg: str, url: str) -> str:
    """A printable QR tile with its link underneath. ``svg`` must come from ``qr.qr_svg``."""
    if not svg.lstrip().startswith("<svg"):
        raise ValueError("Se esperaba un SVG.")
    return f'<div class="sava-qr">{svg}</div><div class="sava-link">{escape(url)}</div>'


def progress_panel_html(
    first_name: str, valid: int, required: int, remaining: int, *, reward_ready: bool
) -> str:
    """Greeting, three mini counters (sellos / faltan / meta) and the one next step."""
    required = max(required, 1)
    valid = max(0, valid)
    remaining = 0 if reward_ready else max(0, remaining)
    if reward_ready:
        icon, step, hint = "🎁", "Reclama tu premio", "Muestra esta pantalla en el mostrador."
    else:
        word = "sello" if remaining == 1 else "sellos"
        icon, step = "📍", f"Te {'falta' if remaining == 1 else 'faltan'} {remaining} {word}"
        hint = "En tu próxima visita da tu celular en el mostrador y suma otro sello."
    stats = ((valid, "Sellos"), (remaining, "Faltan"), (required, "Meta"))
    mini = "".join(f"<div><b>{value}</b><span>{label}</span></div>" for value, label in stats)
    return (
        '<div class="sava-panel">'
        f'<div class="sava-h">Hola, {escape(first_name)} 👋</div>'
        f'<div class="sava-mini">{mini}</div>'
        f'<div class="sava-next-step"><i aria-hidden="true">{icon}</i>'
        f"<div><b>{escape(step)}</b>{escape(hint)}</div></div>"
        "</div>"
    )
