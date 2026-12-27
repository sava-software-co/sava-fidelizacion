"""HTML for the visual stamp card (pure string builder, escapes all dynamic text)."""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from .colors import ink_for, rgb_triplet, safe_color


def stamp_card_html(
    filled: int,
    total: int,
    color: str,
    reward: str,
    *,
    title: str = "",
    holder: str = "",
    new_index: int | None = None,
    logo: str | None = None,
    partial: int = 0,
    count: str = "",
    note: str = "",
) -> str:
    """A loyalty card: stamps (filled vs empty), progress meter and the reward label.

    Animation is pure CSS (stamps pop in one after another, the next stamp pulses); every
    dynamic piece of text is escaped. ``color`` is the business accent color and ``logo`` its image
    (the card carries only the business brand; SAVA signs the page footer).

    Stamps worth the purchase value use the extras: ``partial`` (0-99) fills that share of the next
    stamp, ``count`` replaces the "filled/total" label ("1,75/3") and ``note`` goes under the stamps.
    """
    total = max(total, 1)
    filled = max(0, min(filled, total))
    accent = safe_color(color)
    r, g, b = rgb_triplet(accent)
    first_empty = filled if filled < total else -1
    partial = max(0, min(int(partial), 99)) if filled < total else 0
    stamps = []
    for i in range(total):
        state = "filled" if i < filled else "empty"
        nxt = ' data-next="1"' if i == first_empty else ""
        if i == first_empty and partial:
            stamps.append(
                f'<div class="sava-stamp" data-state="partial" data-next="1" '
                f'style="--i:{i};--fill:{partial}%">{i + 1}</div>'
            )
            continue
        if i == new_index and state == "filled":
            nxt = ' data-new="1"'  # the stamp the customer just earned: bounces in with a glow
        mark = "✓" if state == "filled" else str(i + 1)
        stamps.append(
            f'<div class="sava-stamp" data-state="{state}"{nxt} style="--i:{i}">{mark}</div>'
        )
    pct = min(100, round((filled * 100 + partial) / total))
    head_title = escape(title) if title else "Tarjeta de fidelización"
    holder_html = f'<span class="sava-card-holder">{escape(holder)}</span>' if holder else ""
    logo_html = f'<img class="sava-card-logo" src="{escape(logo)}" alt="">' if logo else ""
    size = 54 if total <= 10 else 42 if total <= 20 else 32
    style = f"--accent:{accent};--accent-rgb:{r}, {g}, {b};--accent-ink:{ink_for(accent)};--sz:{size}px;"
    return (
        f'<div class="sava-card" style="{style}">'
        '<div class="sava-card-shine"></div>'
        '<div class="sava-card-head">'
        f'<span class="sava-card-title">{logo_html}{head_title}</span>'
        f'<span class="sava-card-count">{escape(count) if count else f"{filled}/{total}"}</span>'
        "</div>"
        f'<div class="sava-stamps">{"".join(stamps)}</div>'
        + (f'<p class="sava-card-note">{escape(note)}</p>' if note else "")
        + f'<div class="sava-meter" role="progressbar" aria-valuemin="0" aria-valuemax="{total}" '
        f'aria-valuenow="{filled}"><span style="--pct:{pct}%"></span></div>'
        '<div class="sava-card-foot">'
        f'<span class="sava-reward">🎁 {escape(reward)}</span>'
        f'<span class="sava-card-sign">{holder_html}</span>'
        "</div>"
        "</div>"
    )


def points_card_html(
    points: int,
    tiers: Sequence[tuple[int, str]],
    color: str,
    *,
    title: str = "",
    holder: str = "",
    logo: str | None = None,
) -> str:
    """Points card: the balance in big numbers and one progress bar per reward tier.

    ``tiers`` are ``(points, reward)`` from the cheapest to the most expensive. Every dynamic piece
    of text is escaped.
    """
    points = max(0, int(points))
    accent = safe_color(color)
    r, g, b = rgb_triplet(accent)
    rows = []
    for cost, reward in tiers:
        cost = max(1, int(cost))
        missing = max(cost - points, 0)
        pct = min(100, round(points * 100 / cost))
        state = "¡Listo para canjear!" if missing == 0 else f"Te faltan {missing}"
        rows.append(
            f'<div class="sava-tier" data-ready="{1 if missing == 0 else 0}">'
            f'<div class="sava-tier-row"><b>🎁 {escape(reward)} · {cost} pts</b>'
            f"<span>{escape(state)}</span></div>"
            f'<div class="sava-meter" role="progressbar" aria-valuemin="0" aria-valuemax="{cost}" '
            f'aria-valuenow="{min(points, cost)}"><span style="--pct:{pct}%"></span></div></div>'
        )
    head_title = escape(title) if title else "Tarjeta de puntos"
    holder_html = f'<span class="sava-card-holder">{escape(holder)}</span>' if holder else ""
    logo_html = f'<img class="sava-card-logo" src="{escape(logo)}" alt="">' if logo else ""
    style = f"--accent:{accent};--accent-rgb:{r}, {g}, {b};--accent-ink:{ink_for(accent)};"
    return (
        f'<div class="sava-card" style="{style}">'
        '<div class="sava-card-shine"></div>'
        '<div class="sava-card-head">'
        f'<span class="sava-card-title">{logo_html}{head_title}</span>'
        "</div>"
        f'<div class="sava-points">{points}<small>puntos</small></div>'
        f'<div class="sava-tiers">{"".join(rows)}</div>'
        f'<div class="sava-card-foot"><span></span><span class="sava-card-sign">{holder_html}</span>'
        "</div>"
        "</div>"
    )
