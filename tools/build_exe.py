"""Builds a copy of the game that runs on a PC that has no Python (or any dev tools) installed.

    python tools\\build_exe.py                 # on Windows -> %USERPROFILE%\\1572-build\\1572-TheLostExpedition-windows.zip
    python tools\\build_exe.py --out D:\\builds

It uses PyInstaller (pip install -r requirements-dev.txt).  PyInstaller cannot cross-compile: run this on Windows to get a
Windows program.  The result is a *folder* (the game, Python and Qt bundled together) rather than one big .exe, because
that starts much faster and is far less likely to be flagged by antivirus software.  The folder is zipped for easy copying.
The build is written outside the project folder (thousands of files: keep it out of OneDrive), then checked by running
the packaged program with --selftest.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_NAME = "1572 The Lost Expedition"
ZIP_NAME = "1572-TheLostExpedition-" + ("windows" if sys.platform == "win32" else sys.platform)
UNUSED_QT = ["QtWebEngineCore", "QtWebEngineWidgets", "QtWebEngineQuick", "Qt3DCore", "Qt3DRender", "QtQuick", "QtQml",
             "QtQuick3D", "QtMultimedia", "QtMultimediaWidgets", "QtPdf", "QtPdfWidgets", "QtCharts", "QtDataVisualization",
             "QtBluetooth", "QtNfc", "QtSensors", "QtSerialPort", "QtSql", "QtTest", "QtDesigner", "QtHelp", "QtNetwork",
             "QtOpenGL", "QtOpenGLWidgets", "QtPositioning", "QtRemoteObjects", "QtScxml", "QtStateMachine", "QtTextToSpeech",
             "QtWebChannel", "QtWebSockets", "QtXml"]


def _rmtree(path: Path, tries: int = 5) -> bool:
    """Delete a folder, retrying: on Windows, antivirus or a still-running copy of the game can hold files for a moment."""
    for i in range(tries):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return True
        time.sleep(1.5)
    return False


def _run_logged(cmd, cwd: Path, log: Path, timeout=None) -> int:
    """Run a command, showing its output live AND saving it to `log`, so a failure can be read afterwards."""
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8", errors="replace") as f:
        f.write("\n$ " + " ".join(map(str, cmd)) + "\n")
        f.flush()
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace")
        start = time.time()
        for line in proc.stdout:
            sys.stdout.write(line)
            f.write(line)
            if timeout and time.time() - start > timeout:
                proc.kill()
                f.write("\n[timed out]\n")
                return 124
        return proc.wait()


def build(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=Path.home() / "1572-build", help="where to build (default: ~/1572-build)")
    ap.add_argument("--no-zip", action="store_true", help="skip making the .zip")
    ap.add_argument("--skip-check", action="store_true", help="don't run the packaged program's --selftest afterwards")
    args = ap.parse_args(argv)

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller is not installed.  Run:  python -m pip install -r requirements-dev.txt")
        return 2

    out: Path = args.out.resolve()
    if ROOT in out.parents or out == ROOT:
        print(f"Please build outside the project folder ({out} is inside {ROOT}).")
        return 2
    dist, work = out / "dist", out / "work"
    out.mkdir(parents=True, exist_ok=True)
    log = out / "logs" / "build.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(f"Build started {time.strftime('%Y-%m-%d %H:%M:%S')}\nPython {sys.version}\n", encoding="utf-8")
    for d in (dist / APP_NAME, work):
        if not _rmtree(d):
            print(f"Could not delete the old build folder {d}.\n"
                  "Close any running copy of the game (and Explorer windows showing that folder), pause antivirus/OneDrive "
                  "scanning of it, then run this again.")
            return 1

    sep = os.pathsep
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", APP_NAME,
           "--distpath", str(dist), "--workpath", str(work), "--specpath", str(out),
           "--add-data", f"{ROOT / 'lost_expedition' / 'data'}{sep}lost_expedition/data",
           "--add-data", f"{ROOT / 'lost_expedition' / 'gui' / 'assets'}{sep}lost_expedition/gui/assets"]
    icon = ROOT / "lost_expedition" / "gui" / "assets" / "app_icon.ico"
    if icon.is_file():
        cmd += ["--icon", str(icon)]
    for m in ["tkinter", "pytest"] + [f"PySide6.{q}" for q in UNUSED_QT]:
        cmd += ["--exclude-module", m]
    cmd.append(str(ROOT / "run_1572.py"))
    print("Running PyInstaller (a few minutes) ...")
    if _run_logged(cmd, out, log) != 0:
        print(f"PyInstaller failed - see the messages above, or the log: {log}")
        return 1

    folder = dist / APP_NAME
    exe = folder / (APP_NAME + (".exe" if sys.platform == "win32" else ""))
    if not exe.is_file():
        print(f"Build finished but {exe} is missing.")
        return 1
    if not args.skip_check:
        print("Checking the packaged program ...")
        ok = False
        for attempt in (1, 2):                       # the first start of a brand-new .exe can be slow (antivirus scan)
            try:
                r = subprocess.run([str(exe), "--selftest"], timeout=300, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
            except subprocess.TimeoutExpired:
                print(f"  self-test attempt {attempt} timed out after 5 minutes")
                continue
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"\n[self-test attempt {attempt}: exit code {r.returncode}]\n{r.stdout}\n{r.stderr}\n")
            if r.returncode == 0:
                ok = True
                break
            print(f"  self-test attempt {attempt} failed (exit code {r.returncode}):\n{(r.stdout + r.stderr).strip()[-1500:]}")
            if r.returncode != 0 and not (r.stdout + r.stderr).strip():
                print("  (the windowed program printed nothing; try running it by hand with --selftest, or double-click it)")
        if not ok:
            print(f"The packaged program failed its self-test.  The program is in {folder}; log: {log}")
            return 1
        print("Self-test passed.")
    size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e6
    print(f"\nProgram folder ({size:.0f} MB): {folder}")
    if not args.no_zip:
        z = shutil.make_archive(str(out / ZIP_NAME), "zip", dist, APP_NAME)
        print(f"Zip to copy to the other PC ({Path(z).stat().st_size / 1e6:.0f} MB): {z}")
    return 0


def main(argv=None) -> int:
    try:
        return build(argv)
    except Exception:                                # show the full reason instead of a bare traceback
        text = traceback.format_exc()
        print("\nBUILD ERROR:\n" + text)
        try:
            out = Path.home() / "1572-build" / "logs"
            for i, a in enumerate(argv or sys.argv[1:]):
                if a == "--out" and i + 1 < len(argv or sys.argv[1:]):
                    out = Path((argv or sys.argv[1:])[i + 1]) / "logs"
            out.mkdir(parents=True, exist_ok=True)
            with open(out / "build.log", "a", encoding="utf-8") as f:
                f.write("\n" + text)
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
