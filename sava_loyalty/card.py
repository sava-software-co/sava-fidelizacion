"""HTML for the visual stamp card (pure string builder, escapes all dynamic text)."""

from __future__ import annotations

from html import escape

from .colors import ink_for, readable_accent, rgb_triplet

SEAL_TITLE = "Tarjeta de fidelización de SAVA Software"


def seal_html() -> str:
    """Small "SAVA" mark that signs every card (text only, no image request)."""
    return (
        f'<span class="sava-seal" title="{SEAL_TITLE}" aria-label="{SEAL_TITLE}">'
        '<span class="sava-seal-dot" aria-hidden="true"></span>SAVA</span>'
    )


def stamp_card_html(
    filled: int,
    total: int,
    color: str,
    reward: str,
    *,
    title: str = "",
    holder: str = "",
) -> str:
    """A loyalty card: stamps (filled vs empty), progress meter and the reward label.

    Light card with a band in the business color. The color goes through
    ``readable_accent`` so white text and filled stamps stay readable on a white page (a white
    or pastel business color falls back to SAVA blue). Animation is pure CSS (stamps pop in
    one after another, the next stamp pulses); every dynamic piece of text is escaped.
    """
    total = max(total, 1)
    filled = max(0, min(filled, total))
    accent = readable_accent(color)
    r, g, b = rgb_triplet(accent)
    first_empty = filled if filled < total else -1
    stamps = []
    for i in range(total):
        state = "filled" if i < filled else "empty"
        nxt = ' data-next="1"' if i == first_empty else ""
        mark = "✓" if state == "filled" else str(i + 1)
        stamps.append(
            f'<div class="sava-stamp" data-state="{state}"{nxt} style="--i:{i}">{mark}</div>'
        )
    pct = round(filled * 100 / total)
    head_title = escape(title) if title else "Tarjeta de fidelización"
    holder_html = f'<span class="sava-card-holder">{escape(holder)}</span>' if holder else ""
    size = 54 if total <= 10 else 42 if total <= 20 else 32
    style = f"--accent:{accent};--accent-rgb:{r}, {g}, {b};--accent-ink:{ink_for(accent)};--sz:{size}px;"
    return (
        f'<div class="sava-card" style="{style}">'
        '<div class="sava-card-band">'
        '<div class="sava-card-shine"></div>'
        f'<div class="sava-card-head"><span class="sava-card-title">{head_title}</span>'
        f"{holder_html}</div>"
        f'<span class="sava-card-count">{filled}/{total}</span>'
        "</div>"
        '<div class="sava-card-body">'
        f'<div class="sava-stamps">{"".join(stamps)}</div>'
        f'<div class="sava-meter" role="progressbar" aria-valuemin="0" aria-valuemax="{total}" '
        f'aria-valuenow="{filled}"><span style="--pct:{pct}%"></span></div>'
        '<div class="sava-card-foot">'
        f'<span class="sava-reward">🎁 {escape(reward)}</span>{seal_html()}'
        "</div>"
        "</div>"
        "</div>"
    )
