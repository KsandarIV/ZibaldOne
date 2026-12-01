"""0.3.6.2: «Scarica» on Windows downloads the zip, checks it and hands the swap to a script."""

import asyncio
import hashlib
import zipfile
from pathlib import Path

import pytest

from zibaldone.cloud.updates import releases_from
from zibaldone.ui import win_update


def make_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr("ZibaldOne/ZibaldOne.exe", "exe")
        bundle.writestr("ZibaldOne/data/x.dll", "dll")


def test_download_checks_the_checksum_and_unpack_finds_the_exe(tmp_path: Path) -> None:
    source = tmp_path / "src.zip"
    make_zip(source)
    target = tmp_path / "got.zip"
    asyncio.run(win_update.download(source.as_uri(), target, hashlib.sha256(source.read_bytes()).hexdigest()))
    assert (win_update.unpack(target, tmp_path / "new") / "ZibaldOne.exe").is_file()
    with pytest.raises(RuntimeError):
        asyncio.run(win_update.download(source.as_uri(), target, "0" * 64))


def test_swap_script_waits_for_the_pid_then_copies_and_restarts(tmp_path: Path) -> None:
    text = win_update.swap_script(4321, tmp_path / "new", tmp_path / "app", tmp_path / "log.txt")
    assert "PID eq 4321" in text and f'robocopy "{tmp_path / "new"}" "{tmp_path / "app"}"' in text and "ZibaldOne.exe" in text and "@PID@" not in text and "@DST@" not in text


def test_releases_carry_the_windows_zip_and_its_digest() -> None:
    data = [{"tag_name": "zibaldone-v0.3.7", "assets": [{"name": "ZibaldOne-0.3.7-windows.zip", "browser_download_url": "https://x/w.zip", "digest": "sha256:abc"}]}]
    release = releases_from(data)[0]
    assert release.zip_url == "https://x/w.zip" and release.zip_sha256 == "abc"
