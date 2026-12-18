"""HTML for the visual stamp card (pure string builder, escapes all dynamic text)."""

from __future__ import annotations

from html import escape


def stamp_card_html(filled: int, total: int, color: str, reward: str) -> str:
    """Circles: filled vs empty, plus the reward label. Wraps nicely at 360 px."""
    filled = max(0, min(filled, total))
    circles = []
    for i in range(total):
        if i < filled:
            style = f"background:{escape(color)};border:2px solid {escape(color)};"
            mark = "✓"
        else:
            style = "background:transparent;border:2px dashed #4B5563;"
            mark = ""
        circles.append(f'<div class="sava-stamp" style="{style}">{mark}</div>')
    return (
        '<div class="sava-card">'
        f'<div class="sava-stamps">{"".join(circles)}</div>'
        f'<div class="sava-reward">🎁 {escape(reward)}</div>'
        "</div>"
    )
