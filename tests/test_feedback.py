"""Words of the «Cambio guardado» notices and of failed saves (sava_loyalty.feedback)."""

from __future__ import annotations

from sava_loyalty import feedback
from sava_loyalty import html_blocks as blocks
from sava_loyalty.github_store import ConflictError, GitHubError, TransientGitHubError
from sava_loyalty.tenants import StoreConflictError


def test_saved_notices_use_plain_words() -> None:
    assert feedback.saved() == feedback.Notice("Cambio guardado", feedback.SAVED_ICON, True)
    assert feedback.saved("stamp").text == "Sello guardado"
    assert feedback.saved("redeem").text == "Premio entregado y guardado"
    assert feedback.saved("nada-que-ver").text == feedback.SAVED
    assert all(len(text) <= 40 for text in feedback.MESSAGES.values())  # small notices


def test_failed_saves_never_look_saved() -> None:
    for exc in (
        ConflictError("x"),
        StoreConflictError("x"),
        GitHubError("GitHub respondió 418."),
        TransientGitHubError(""),
        OSError("disk"),
    ):
        notice = feedback.save_error(exc)
        assert not notice.ok and notice.icon == feedback.ERROR_ICON
        assert "NO se guardó" in notice.text
    assert feedback.save_error(ConflictError("x")).text == feedback.CONFLICT
    assert feedback.save_error(GitHubError("GitHub respondió 418.")).text.startswith(
        "GitHub respondió 418."
    )
    assert feedback.save_error(GitHubError("")).text == feedback.OFFLINE
    assert "disk" not in feedback.save_error(OSError("/ruta/secreta disk")).text


def test_only_store_errors_are_explained() -> None:
    assert feedback.is_save_error(GitHubError("x"))
    assert feedback.is_save_error(StoreConflictError("x"))
    assert feedback.is_save_error(OSError("x"))
    assert not feedback.is_save_error(KeyError("bug"))  # bugs still surface
    assert not feedback.is_save_error(ValueError("dato"))


def test_step_head_and_status_blocks_escape() -> None:
    head = blocks.step_head_html(2, "Busca <al> cliente", "Por su <celular>")
    assert 'data-done="0"' in head and '<i aria-hidden="true">2</i>' in head
    assert "Busca &lt;al&gt; cliente" in head and "Por su &lt;celular&gt;" in head
    done = blocks.step_head_html(1, "Listo", done=True)
    assert 'data-done="1"' in done and "✓" in done and "<span>" not in done
    ok = blocks.status_html("Activo <x>", "detalle", ok=True)
    assert 'data-state="ok"' in ok and "Activo &lt;x&gt;" in ok and 'role="status"' in ok
    assert 'data-state="wait"' in blocks.status_html("a", "b", ok=False)


def test_compact_quick_actions_keep_accessible_names() -> None:
    row = blocks.quick_actions_html(
        [
            ("tarjeta", "Tarjeta", "Tus <sellos>", "#mi-tarjeta"),
            ("pagar", "Pagar", "", "https://a.co"),
        ],
        compact=True,
    )
    assert 'data-layout="row" style="--n:2"' in row and 'role="navigation"' in row
    assert 'aria-label="Tarjeta: Tus &lt;sellos&gt;"' in row and 'aria-label="Pagar"' in row
    assert "<small>" not in row  # the detail goes to the accessible name, not the screen
    assert "data-layout" not in blocks.quick_actions_html([("a", "A", "d", "#x")])
