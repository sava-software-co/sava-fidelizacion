"""Small HTML snippets for the UI (pure string builders; every dynamic value is escaped).

Each builder returns a single line without blank lines so Streamlit's Markdown renderer never
splits the block. Styling lives in ``theme.py``.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

_CONFETTI_COLORS = ("#FBBF24", "#1D4ED8", "#F472B6", "#34D399", "#FFFFFF", "#A78BFA")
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


def code_html(code: str, seconds_left: int, total_seconds: int, expires_label: str = "") -> str:
    """The one-time code, large, with a bar that empties by itself (CSS, no page refresh).

    The bar starts at the share of time left and drains in ``seconds_left`` seconds, so the
    page does not have to re-run every second. ``expires_label`` is the local clock time.
    """
    total = max(total_seconds, 1)
    seconds_left = max(0, min(seconds_left, total))
    pct = round(seconds_left * 100 / total)
    low = " low" if seconds_left <= 60 else ""
    text = (
        f"Vence a las {escape(expires_label)}"
        if expires_label
        else f"Vence en {seconds_left // 60}:{seconds_left % 60:02d}"
    )
    return (
        '<div class="sava-code-wrap">'
        '<div class="sava-code-label">Código de un solo uso</div>'
        f'<div class="sava-code">{escape(format_code(code))}</div>'
        f'<div class="sava-ttl{low}"><span style="--pct:{pct}%;--left:{seconds_left}s"></span></div>'
        f'<div class="sava-ttl-text">{text}</div>'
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


def facts_html(items: Sequence[tuple[str, str]]) -> str:
    """Label / value rows ("Premio", "Corte gratis") for the side panels."""
    rows = "".join(
        f'<div class="sava-fact"><span>{escape(label)}</span><b>{escape(value)}</b></div>'
        for label, value in items
    )
    return f'<div class="sava-facts">{rows}</div>'


def ranking_html(items: Sequence[tuple[str, str, str]]) -> str:
    """Ranked cards from ``(name, detail, value)``; replaces tables on phones and computers."""
    rows = "".join(
        f'<div class="sava-rank-item"><i>{i + 1}</i>'
        f"<div><b>{escape(name)}</b><span>{escape(detail)}</span></div><em>{escape(value)}</em></div>"
        for i, (name, detail, value) in enumerate(items)
    )
    return f'<div class="sava-rank">{rows}</div>'


_QA_ICONS = {
    "pagar": '<path d="M3 7h18v10H3z"/><path d="M3 11h18M7 15h3"/>',
    "whatsapp": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
}


def quick_actions_html(actions: Sequence[tuple[str, str, str, str]]) -> str:
    """Big tappable tiles: ``(key, title, detail, url)``. Links open outside the app."""
    tiles = "".join(
        f'<a class="sava-qa" data-k="{escape(key)}" href="{escape(url)}" target="_blank" '
        f'rel="noopener noreferrer"><i><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{_QA_ICONS.get(key, '')}</svg></i><span><b>{escape(title)}</b>"
        f"<small>{escape(detail)}</small></span></a>"
        for key, title, detail, url in actions
    )
    return f'<div class="sava-quick">{tiles}</div>' if tiles else ""


def bullets_html(items: Sequence[str]) -> str:
    lis = "".join(f"<li>{escape(i)}</li>" for i in items)
    return f'<ul class="sava-bullets">{lis}</ul>'
