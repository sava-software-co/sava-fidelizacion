"""One screen for everybody: a selector at the top switches between Cliente, Mostrador and
Administración without leaving the page. Each route only picks the view that opens first."""

from __future__ import annotations

from ui import view_admin, view_cliente, view_mostrador
from ui.bootstrap import one_screen_setup, render_footer, require_role


def render(default_view: str) -> None:
    ctx, business, view = one_screen_setup(default_view)
    if view == "mostrador":
        require_role(ctx, "staff", "Mostrador")
        view_mostrador.render(ctx, business)
    elif view == "admin":
        require_role(ctx, "admin", "Administración")
        view_admin.render(ctx, business)
    else:
        view_cliente.render(ctx, business)
    render_footer()
