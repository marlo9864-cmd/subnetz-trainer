"""Baut die Web-App (PWA) im Ordner web/ aus der Desktop-Fachlogik.

  python tools/build_web.py            kompletter Build (kopieren, bündeln, Manifest, Service-Worker-Liste)
  python tools/build_web.py --icons    App-Icons aus assets/icon.png neu erzeugen
  python tools/build_web.py --serve    zusätzlich einen lokalen Testserver für web/ starten

Was passiert:
  1. Die Qt-freien Logikmodule (taskmodel, generator, solver, topics/*) werden UNVERÄNDERT nach
     web/py/ kopiert – die Module im Projektordner bleiben die einzige Quelle.
  2. Logik + Brücke (web/py/bridge.py) werden zu web/py/logic.zip gebündelt; das lädt der Browser
     in Pyodide (Python via WebAssembly).
  3. Fehlt die Pyodide-Laufzeit in web/vendor/pyodide/, wird sie einmalig heruntergeladen
     (Version und Prüfsumme sind hier festgelegt). Zur Laufzeit gibt es keine CDN-Abhängigkeit.
  4. Schriften aus assets/fonts werden nach web/fonts kopiert, Icons nach web/icons erzeugt.
  5. web/js/build-info.js (Version, Dateigrößen für den Ladebalken) und web/precache-manifest.js
     (Dateiliste, Hash je Datei, Versionsstempel und App-Version für den Service Worker) werden
     geschrieben; der Versionsstempel landet zusätzlich in web/sw.js (BUILD_STAMP), damit jeder Browser
     ein Update schon am geänderten sw.js erkennt. Ein Update lädt nur Dateien mit neuem Hash.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
sys.path.insert(0, ROOT)

from resources import APP_VERSION  # noqa: E402

LOGIC_FILES = [
    "taskmodel.py",
    "generator.py",
    "solver.py",
    "topics/__init__.py",
    "topics/base.py",
    "topics/subnetting.py",
    "topics/zahlensysteme.py",
    "topics/ipv6.py",
    "topics/ports.py",
]

PYODIDE_VERSION = "314.0.7"
PYODIDE_URL = f"https://github.com/pyodide/pyodide/releases/download/{PYODIDE_VERSION}/pyodide-core-{PYODIDE_VERSION}.tar.bz2"
PYODIDE_SHA256 = "2abdcc2e35208af406e07724cffa85bc582ced97e9028383ecf5462541393f95"
PYODIDE_FILES = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"]
VENDOR = os.path.join(WEB, "vendor", "pyodide")

FONT_FILES = [
    "Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf", "Inter-Bold.ttf",
    "JetBrainsMono-Regular.ttf", "JetBrainsMono-Medium.ttf", "JetBrainsMono-Bold.ttf",
    "LICENSE-Inter.txt", "LICENSE-JetBrainsMono.txt",
]

ICON_SIZES = [32, 180, 192, 512]

# Dateien, die der Service Worker vorab in den Cache legt (alles, was die App zur Laufzeit lädt)
PRECACHE_EXT = {".html", ".css", ".js", ".mjs", ".wasm", ".json", ".zip", ".png", ".svg", ".webmanifest", ".ttf", ".ico"}
PRECACHE_SKIP = {"sw.js", "precache-manifest.js"}


def rel(path: str) -> str:
    return os.path.relpath(path, ROOT).replace("\\", "/")


# ----------------------------------------------------------------------------
# 1. Logik kopieren + 2. bündeln
# ----------------------------------------------------------------------------

def copy_logic() -> None:
    for name in LOGIC_FILES:
        src = os.path.join(ROOT, name)
        dst = os.path.join(WEB, "py", name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
    readme = os.path.join(WEB, "py", "README.txt")
    with open(readme, "w", encoding="utf-8") as fh:
        fh.write(
            "Automatisch erzeugte Kopien der Fachlogik (tools/build_web.py).\n"
            "Nicht hier bearbeiten – die Originale liegen im Projektordner (taskmodel.py, generator.py,\n"
            "solver.py, topics/). Nur bridge.py ist die Quelle für die Web-Brücke.\n"
            "logic.zip enthält alle Module und wird im Browser in Pyodide entpackt.\n"
        )
    print(f"kopiert: {len(LOGIC_FILES)} Logikmodule nach web/py/")


def bundle_logic() -> str:
    target = os.path.join(WEB, "py", "logic.zip")
    names = LOGIC_FILES + ["bridge.py"]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(names):
            with open(os.path.join(WEB, "py", name), "rb") as fh:
                data = fh.read()
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))  # reproduzierbar
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    print(f"gebündelt: web/py/logic.zip ({os.path.getsize(target) / 1024:.0f} KB)")
    return target


def check_bundle(bundle: str) -> None:
    """Das Bündel muss für sich allein laufen (so wie später im Browser)."""
    tmp = tempfile.mkdtemp(prefix="subnetz-web-check-")
    with zipfile.ZipFile(bundle) as zf:
        zf.extractall(tmp)
    code = (
        "import json, bridge\n"
        "t = json.loads(bridge.topics_json())\n"
        "for topic in t['topics']:\n"
        "    for kind in topic['kinds']:\n"
        "        task = bridge.generate_kind_json(topic['key'], kind['key'], 'mittel')\n"
        "        sol = json.loads(bridge.solve_json(task))\n"
        "        assert len(sol['steps']) == 5, kind\n"
        "        assert json.loads(bridge.verify_json(task)) is True, kind\n"
        "print('Bündel geprüft:', sum(len(x['kinds']) for x in t['topics']), 'Aufgabentypen')\n"
    )
    env = dict(os.environ, PYTHONPATH=tmp, PYTHONDONTWRITEBYTECODE="1")
    subprocess.run([sys.executable, "-c", code], cwd=tmp, env=env, check=True)
    shutil.rmtree(tmp, ignore_errors=True)


# ----------------------------------------------------------------------------
# 3. Pyodide
# ----------------------------------------------------------------------------

def ensure_pyodide() -> None:
    missing = [f for f in PYODIDE_FILES if not os.path.exists(os.path.join(VENDOR, f))]
    if not missing:
        print(f"Pyodide {PYODIDE_VERSION} vorhanden (web/vendor/pyodide)")
        return
    print(f"Lade Pyodide {PYODIDE_VERSION} herunter … ({PYODIDE_URL})")
    with urllib.request.urlopen(PYODIDE_URL, timeout=120) as resp:
        data = resp.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != PYODIDE_SHA256:
        raise SystemExit(f"Prüfsumme von Pyodide stimmt nicht: {digest} (erwartet {PYODIDE_SHA256})")
    os.makedirs(VENDOR, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:bz2") as tar:
        for member in tar.getmembers():
            base = os.path.basename(member.name)
            if member.isfile() and base in PYODIDE_FILES:
                with tar.extractfile(member) as src, open(os.path.join(VENDOR, base), "wb") as dst:  # type: ignore[union-attr]
                    shutil.copyfileobj(src, dst)
    print("Pyodide entpackt nach web/vendor/pyodide")


# ----------------------------------------------------------------------------
# 4. Schriften + Icons
# ----------------------------------------------------------------------------

def copy_fonts() -> None:
    target = os.path.join(WEB, "fonts")
    os.makedirs(target, exist_ok=True)
    for name in FONT_FILES:
        shutil.copyfile(os.path.join(ROOT, "assets", "fonts", name), os.path.join(target, name))
    print(f"kopiert: {len(FONT_FILES)} Schriftdateien nach web/fonts/")


def make_icons(force: bool = False) -> None:
    target = os.path.join(WEB, "icons")
    os.makedirs(target, exist_ok=True)
    wanted = [os.path.join(target, f"icon-{s}.png") for s in ICON_SIZES] + [os.path.join(target, "maskable-512.png")]
    if not force and all(os.path.exists(p) for p in wanted):
        print("Icons vorhanden (web/icons)")
        return
    try:
        _icons_with_qt(target)
        print("Icons mit Qt gezeichnet (web/icons)")
        return
    except Exception as exc:  # noqa: BLE001 – Qt ist beim Web-Build optional
        print(f"Qt nicht verfügbar ({exc.__class__.__name__}), skaliere assets/icon.png mit Pillow")
    try:
        _icons_with_pillow(target)
        print("Icons mit Pillow erzeugt (web/icons)")
    except ImportError:
        if all(os.path.exists(p) for p in wanted):
            print("Weder Qt noch Pillow – vorhandene Icons bleiben")
        else:
            raise SystemExit("Icons fehlen und weder PySide6 noch Pillow sind installiert (pip install pillow).")


def _icons_with_qt(target: str) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath

    import make_icon

    QGuiApplication.instance() or QGuiApplication([])
    for size in ICON_SIZES:
        make_icon.render(size).save(os.path.join(target, f"icon-{size}.png"))
    # maskable: Motiv verkleinert auf vollflächigem Verlauf (Android schneidet den Rand ab)
    size = 512
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(QPointF(0, 0), QPointF(size, size))
    grad.setColorAt(0.0, QColor("#8F73FF"))
    grad.setColorAt(1.0, QColor("#5B3FE0"))
    path = QPainterPath()
    path.addRect(QRectF(0, 0, size, size))
    p.fillPath(path, grad)
    inner = make_icon.render(400)
    p.drawImage(QPointF(56, 56), inner)
    p.end()
    img.save(os.path.join(target, "maskable-512.png"))


def _icons_with_pillow(target: str) -> None:
    from PIL import Image

    src = Image.open(os.path.join(ROOT, "assets", "icon.png")).convert("RGBA")
    for size in ICON_SIZES:
        src.resize((size, size), Image.LANCZOS).save(os.path.join(target, f"icon-{size}.png"))
    canvas = Image.new("RGBA", (512, 512), "#6E52F0")
    inner = src.resize((400, 400), Image.LANCZOS)
    canvas.alpha_composite(inner, (56, 56))
    canvas.save(os.path.join(target, "maskable-512.png"))


# ----------------------------------------------------------------------------
# 5. Versionsstempel, Ladebalken-Größen, Service-Worker-Liste
# ----------------------------------------------------------------------------

def precache_files() -> list[str]:
    files = []
    for folder, dirs, names in os.walk(WEB):
        dirs.sort()
        for name in sorted(names):
            path = os.path.join(folder, name)
            relative = os.path.relpath(path, WEB).replace("\\", "/")
            ext = os.path.splitext(name)[1].lower()
            if name in PRECACHE_SKIP or ext not in PRECACHE_EXT:
                continue
            if relative.startswith("py/") and ext == ".py":
                continue
            files.append(relative)
    return files


TEXT_EXT = {".html", ".css", ".js", ".mjs", ".json", ".webmanifest", ".svg"}


def file_bytes(relative: str) -> bytes:
    """Inhalt einer Datei aus web/ – Textdateien mit LF-Zeilenenden, damit Hashes nicht davon abhängen,
    ob die Arbeitskopie CRLF oder LF hat (Windows-PC, GitHub-Runner, frischer Klon)."""
    with open(os.path.join(WEB, relative), "rb") as fh:
        data = fh.read()
    if os.path.splitext(relative)[1].lower() in TEXT_EXT:
        data = data.replace(b"\r\n", b"\n")
    return data


def file_hash(relative: str) -> str:
    return hashlib.sha256(file_bytes(relative)).hexdigest()[:16]


def content_hash(files: list[str]) -> str:
    h = hashlib.sha256()
    # build-info.js steckt selbst nicht im Hash (enthält ihn ja) – deshalb zählen App- und Pyodide-Version hier
    # direkt mit: Eine neue Versionsnummer allein ergibt so schon einen neuen Stempel, ein neues sw.js und
    # einen eigenen Cache (sonst schriebe das Update in den Cache der laufenden Version)
    h.update(f"app={APP_VERSION}|pyodide={PYODIDE_VERSION}|".encode("utf-8"))
    for relative in files:
        if relative in ("js/build-info.js",):
            continue
        h.update(relative.encode("utf-8"))
        h.update(file_bytes(relative))
    return h.hexdigest()[:12]


def manifest_text(version: str, files: list[str], hashes: dict[str, str]) -> str:
    """precache-manifest.js: JSON-taugliches Objekt (lässt sich auch in Python mit json lesen)."""
    data = {
        "version": version,
        "appVersion": APP_VERSION,
        "pyodide": PYODIDE_VERSION,
        "files": ["./"] + [f"./{f}" for f in files],
        "hashes": {"./": hashes["index.html"], **{f"./{f}": hashes[f] for f in files}},
    }
    return ("// Automatisch erzeugt von tools/build_web.py – nicht bearbeiten.\n"
            "// hashes: Inhalts-Hash je Datei – ein Update lädt nur Dateien neu, deren Hash sich geändert hat.\n"
            f"self.__PRECACHE = {json.dumps(data, indent=1, ensure_ascii=False)};\n")


SW_STAMP = re.compile(r"^const BUILD_STAMP = '[^']*';", re.MULTILINE)


def stamp_service_worker(version: str) -> None:
    """Versionsstempel in web/sw.js eintragen: geänderte sw.js = Update für jeden Browser."""
    path = os.path.join(WEB, "sw.js")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if not SW_STAMP.search(text):
        raise SystemExit("web/sw.js: Zeile „const BUILD_STAMP = '…';“ fehlt")
    new = SW_STAMP.sub(f"const BUILD_STAMP = '{version}';", text, count=1)
    if new != text:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(new)


def write_manifests() -> str:
    files = precache_files()
    version = content_hash(files)
    sizes = {f: os.path.getsize(os.path.join(WEB, f)) for f in files if f.startswith("vendor/") or f == "py/logic.zip"}
    build_info = (
        "// Automatisch erzeugt von tools/build_web.py – nicht bearbeiten.\n"
        "export const BUILD = {\n"
        f'  version: "{version}",\n'
        f'  appVersion: "{APP_VERSION}",\n'
        f'  pyodide: "{PYODIDE_VERSION}",\n'
        "  sizes: {\n" + "".join(f'    "{k}": {v},\n' for k, v in sizes.items()) + "  },\n"
        "};\n"
    )
    with open(os.path.join(WEB, "js", "build-info.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(build_info)
    files = precache_files()  # build-info.js ist jetzt aktuell
    hashes = {f: file_hash(f) for f in files}
    with open(os.path.join(WEB, "precache-manifest.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(manifest_text(version, files, hashes))
    stamp_service_worker(version)
    total = sum(os.path.getsize(os.path.join(WEB, f)) for f in files)
    print(f"Version {version}: {len(files)} Dateien im Precache ({total / 1024 / 1024:.1f} MB)")
    return version


# ----------------------------------------------------------------------------

def serve(port: int) -> None:
    import http.server
    import mimetypes

    mimetypes.add_type("application/wasm", ".wasm")
    mimetypes.add_type("application/manifest+json", ".webmanifest")
    mimetypes.add_type("text/javascript", ".mjs")

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=WEB, **kw)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, fmt, *args):  # ruhiger
            pass

    print(f"Testserver: http://localhost:{port}/  (Strg+C beendet)")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--icons", action="store_true", help="App-Icons neu erzeugen")
    ap.add_argument("--serve", action="store_true", help="nach dem Build einen lokalen Testserver starten")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()

    copy_logic()
    bundle = bundle_logic()
    check_bundle(bundle)
    ensure_pyodide()
    copy_fonts()
    make_icons(force=args.icons)
    write_manifests()
    print("Web-App gebaut: web/")
    if args.serve:
        serve(args.port)


if __name__ == "__main__":
    main()
