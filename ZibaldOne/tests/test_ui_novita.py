import json
from pathlib import Path
from types import SimpleNamespace

import flet as ft

from zibaldone.ui import novita, sparkles
from zibaldone.ui.app import Shell
from tests.test_ui_views import FakePage, folder, ready, texts, walk  # noqa: F401,F811


def test_releases_are_read_newest_first_and_a_broken_file_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "novita"
    folder.mkdir()
    for version in ("0.2.9", "0.2.10", "0.2.2"):
        (folder / f"{version}.json").write_text(json.dumps({"versione": version, "data": "2026-10-24", "titolo": "T", "voci": [{"tipo": "nuovo", "testo": "x"}]}), encoding="utf-8")
    (folder / "rotto.json").write_text("{", encoding="utf-8")
    assert [release.version for release in novita.load_releases(tmp_path)] == ["0.2.10", "0.2.9", "0.2.2"]
    assert novita.load_releases(tmp_path / "niente") == []


def test_the_real_notes_load_and_the_button_stays_lit_until_they_are_opened(ready: Path) -> None:
    releases = novita.load_releases()
    assert releases and releases[0].items
    assert novita.has_unseen(ready, releases)
    shell = Shell(FakePage(), ready)
    shell.start("/oggi")
    assert any(item.tooltip == "Novità" for item in walk(shell.body.content) if isinstance(item, ft.Container))
    shell.navigate("/novita")
    assert releases[0].version in " ".join(texts(shell.body.content))
    assert not novita.has_unseen(ready, releases)


def test_novita_shows_only_the_latest_patch_note(ready: Path) -> None:
    releases = novita.load_releases()
    assert len(releases) > 1
    shell = Shell(FakePage(), ready)
    shell.start("/oggi")
    shell.navigate("/novita")
    shown = " ".join(texts(shell.body.content))
    assert releases[0].version in shown
    assert not [older.version for older in releases[1:] if f"{older.version} ·" in shown]


def test_the_sparkles_are_dimmer_once_seen_and_on_a_wide_screen() -> None:
    lit = sparkles.sparkle_button(lambda _: None, unseen=True, wide=False)
    seen = sparkles.sparkle_button(lambda _: None, unseen=False, wide=False)
    wide = sparkles.sparkle_button(lambda _: None, unseen=True, wide=True)
    assert lit.data["level"] > seen.data["level"] and lit.data["level"] > wide.data["level"]


def test_the_label_is_only_decoration_and_the_star_is_the_button() -> None:
    row = sparkles.sparkle_button(lambda _: None, unseen=True, wide=False)
    label, star_stack = row.controls
    assert label.content.value == "Novità" and label.on_click is None
    assert star_stack.controls[0].on_click is not None


def test_graphics_notice_waits_for_the_notes_or_an_hour_and_stops_at_0_4_0(ready: Path) -> None:
    assert not novita.graphics_notice_due(ready, "0.3.6.3", now=1000.0)  # first start: the hour begins
    assert not novita.graphics_notice_due(ready, "0.3.6.3", now=1000.0 + 3599)
    assert novita.graphics_notice_due(ready, "0.3.6.3", now=1000.0 + 3600)
    assert not novita.graphics_notice_due(ready, "0.4.0", now=1000.0 + 9999)
    novita.set_graphics_notice_small(ready, True)
    assert novita.graphics_notice_small(ready)


def test_graphics_notice_shows_after_the_notes_and_never_while_writing(ready: Path) -> None:
    shell = Shell(FakePage(), ready)
    shell.start("/oggi")
    assert not shell.notice.visible
    shell.navigate("/novita")
    shell.navigate("/oggi")
    assert shell.notice.visible and "Nuova grafica in arrivo" in " ".join(texts(shell.notice.content))
    shell.notice.content.content.controls[-1].on_click(None)  # the cross: shrinks to the pill
    assert novita.graphics_notice_small(ready) and "In arrivo" in " ".join(texts(shell.notice.content))
    shell.navigate("/scrivi/pensiero")
    assert not shell.notice.visible
