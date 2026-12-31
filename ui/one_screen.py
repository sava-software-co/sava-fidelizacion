"""One screen for everybody: a selector at the top switches between Cliente, Mostrador and
Administración without leaving the page. Each route only picks the view that opens first."""

from __future__ import annotations

from sava_loyalty.github_store import GitHubError
from ui import view_admin, view_cliente, view_mostrador
from ui.bootstrap import one_screen_setup, render_footer, require_role, store_unavailable
from ui.stay import keep_typed, set_tab_param


def render(default_view: str, *, followup: bool = False) -> None:
    try:
        _render(default_view, followup)
    except GitHubError as exc:  # the data could not be read: say so and offer to try again
        store_unavailable(exc)


def _render(default_view: str, followup: bool) -> None:
    keep_typed()
    ctx, business, view = one_screen_setup(default_view)
    if view == "mostrador":
        require_role(ctx, "staff", "Mostrador")
        view_mostrador.render(ctx, business)
    elif view == "admin":
        require_role(ctx, "admin", "Administración")
        view_admin.render(ctx, business, followup=followup)
    else:
        set_tab_param(None)
        view_cliente.render(ctx, business)
    render_footer()
