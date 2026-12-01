"""«Scarica» on Windows: the new zip is downloaded, unpacked, and a small script swaps the files once the app has closed
and starts it again (0.3.6.2). Nothing is installed elsewhere; the person's data lives in AppData and is never touched.

Only the packaged app (a folder with ZibaldOne.exe) qualifies. From source, or when the folder cannot be written,
the caller opens the release page, as before.
"""

import asyncio
import hashlib
import inspect
import logging
import os
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

EXE = "ZibaldOne.exe"
CHUNK = 1 << 20
WAIT_SECONDS = 120  # the script gives up waiting for the app to close after this long

# shortcut: no rollback, files are copied over the old ones; upgrade if a half-copied update ever shows up.
SCRIPT = """@echo off
set /a n=0
:wait
tasklist /FI "PID eq @PID@" 2>nul | find "@PID@" >nul || goto swap
set /a n+=1
if %n% GTR @WAIT@ exit /b 1
timeout /t 1 /nobreak >nul
goto wait
:swap
robocopy "@SRC@" "@DST@" /E /IS /IT /R:5 /W:2 >"@LOG@"
start "" "@DST@\\@EXE@"
"""


def install_dir() -> Optional[Path]:
    """The folder of the packaged app, or None (from source, or not Windows)."""
    if not sys.platform.startswith("win"):
        return None
    folder = Path(sys.executable).resolve().parent
    return folder if (folder / EXE).is_file() else None


def available(release: Any) -> bool:
    return bool(getattr(release, "zip_url", None)) and install_dir() is not None


def writable(folder: Path) -> bool:
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def swap_script(pid: int, source: Path, target: Path, log: Path) -> str:
    return (
        SCRIPT.replace("@PID@", str(pid)).replace("@WAIT@", str(WAIT_SECONDS)).replace("@SRC@", str(source))
        .replace("@DST@", str(target)).replace("@LOG@", str(log)).replace("@EXE@", EXE)
    )


async def download(url: str, target: Path, sha256: str = "", on_percent: Optional[Callable[[int], Any]] = None) -> None:
    """Stream `url` to `target`; check GitHub's checksum when there is one. Raises RuntimeError."""
    digest = hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": "ZibaldOne-updater"})
    response = await asyncio.to_thread(urllib.request.urlopen, request, None, 30)
    with response, target.open("wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        last = -1
        while True:
            chunk = await asyncio.to_thread(response.read, CHUNK)
            if not chunk:
                break
            out.write(chunk)
            digest.update(chunk)
            done += len(chunk)
            if on_percent and total and done * 100 // total // 20 != last:
                last = done * 100 // total // 20
                on_percent(done * 100 // total)
    if sha256 and digest.hexdigest() != sha256.lower():
        raise RuntimeError("il file scaricato non corrisponde all'impronta di GitHub")


def unpack(archive: Path, folder: Path) -> Path:
    """Unzip and return the folder that holds the exe (the zip has one top folder, `ZibaldOne`)."""
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(folder)
    for candidate in (folder, *(p for p in folder.iterdir() if p.is_dir())):
        if (candidate / EXE).is_file():
            return candidate
    raise RuntimeError(f"nello zip manca {EXE}")


def launch(script: Path) -> None:
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=flags, close_fds=True)


async def close_window(ctx: Any) -> None:
    result = ctx.page.window.destroy()
    if inspect.isawaitable(result):
        await result


def fetch(ctx: Any, release: Any) -> None:
    target = install_dir()
    if ctx.memory.get("win_update"):
        ctx.toast("Sto già scaricando l'aggiornamento.")
        return
    if ctx.page is None or target is None or not writable(target):
        ctx.toast("Non posso aggiornare questa cartella da sola: apro la pagina della versione.", error=True)
        ctx.open_url(release.page_url)
        return

    async def task() -> None:
        stage = "download"
        try:
            work = Path(tempfile.mkdtemp(prefix="zibaldone-update-"))
            ctx.toast(f"Scarico ZibaldOne {release.version}…")
            ctx.update()
            archive = work / "update.zip"
            await download(release.zip_url, archive, release.zip_sha256, lambda pct: (ctx.toast(f"Scarico ZibaldOne {release.version}… {pct}%"), ctx.update()))
            stage = "apertura dello zip"
            source = await asyncio.to_thread(unpack, archive, work / "new")
            stage = "avvio dell'aggiornamento"
            script = work / "update.bat"
            script.write_text(swap_script(os.getpid(), source, target, work / "update.log"), encoding="utf-8")
            launch(script)
            ctx.toast("Aggiornamento pronto: l'app si chiude e si riapre da sola.")
            ctx.update()
            await asyncio.sleep(1.5)
            await close_window(ctx)
        except Exception as error:
            logger.info("windows update failed", exc_info=True)
            ctx.toast(f"Non riesco ad aggiornare dall'app ({stage}: {type(error).__name__}: {error}): apro la pagina della versione.", error=True)
            ctx.open_url(release.page_url)
            ctx.update()
        finally:
            ctx.memory.pop("win_update", None)

    ctx.memory["win_update"] = True
    ctx.page.run_task(task)
