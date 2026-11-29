"""Web-Build für Updates: precache-manifest.js (Hash je Datei, App-Version) und der Stempel in sw.js.

Ausführen mit:  python tests/test_web_build.py
Schlägt fehl, wenn etwas in web/ geändert, aber `python tools/build_web.py` nicht ausgeführt wurde –
dann würde das Update auf den Geräten veraltete Dateien behalten.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from resources import APP_VERSION  # noqa: E402

_spec = importlib.util.spec_from_file_location("build_web", os.path.join(ROOT, "tools", "build_web.py"))
build_web = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_web)  # type: ignore[union-attr]

WEB = os.path.join(ROOT, "web")


def read(relative: str) -> str:
    with open(os.path.join(WEB, relative), encoding="utf-8") as fh:
        return fh.read()


def parse_manifest(text: str) -> dict:
    start = text.index("self.__PRECACHE = ") + len("self.__PRECACHE = ")
    return json.loads(text[start:text.rindex(";")])


def test_manifest_lists_every_file_with_current_hash():
    data = parse_manifest(read("precache-manifest.js"))
    files = build_web.precache_files()
    assert data["files"] == ["./"] + [f"./{f}" for f in files]
    assert set(data["hashes"]) == set(data["files"])
    for f in files:
        assert data["hashes"][f"./{f}"] == build_web.file_hash(f), f"{f}: Hash veraltet – python tools/build_web.py ausführen"
    assert data["hashes"]["./"] == data["hashes"]["./index.html"]  # „./“ liefert index.html


def test_versions_and_service_worker_stamp():
    data = parse_manifest(read("precache-manifest.js"))
    assert data["appVersion"] == APP_VERSION and data["pyodide"] == build_web.PYODIDE_VERSION
    assert data["version"] == build_web.content_hash(build_web.precache_files())
    build_info = read("js/build-info.js")
    assert f'version: "{data["version"]}"' in build_info and f'appVersion: "{APP_VERSION}"' in build_info
    # jede Version stempelt sw.js – so erkennt jeder Browser das Update schon am Service Worker selbst
    assert f"const BUILD_STAMP = '{data['version']}';" in read("sw.js")
    assert "sw.js" not in [f.rsplit("/", 1)[-1] for f in data["files"]]  # sw.js selbst nie im Cache


def test_new_app_version_gives_new_stamp():
    """Nur die Versionsnummer erhöht → trotzdem neuer Stempel (neues sw.js, eigener Cache fürs Update)."""
    files = build_web.precache_files()
    old = build_web.APP_VERSION
    try:
        before = build_web.content_hash(files)
        build_web.APP_VERSION = old + "-test"
        assert build_web.content_hash(files) != before
    finally:
        build_web.APP_VERSION = old


def test_hashes_ignore_line_endings():
    """CRLF oder LF in Textdateien ändert den Hash nicht (Windows-PC, GitHub-Runner, frischer Klon)."""
    old_web = build_web.WEB
    with tempfile.TemporaryDirectory() as tmp:
        try:
            build_web.WEB = tmp
            with open(os.path.join(tmp, "a.js"), "wb") as fh:
                fh.write(b"const a = 1;\r\nconst b = 2;\r\n")
            with open(os.path.join(tmp, "b.js"), "wb") as fh:
                fh.write(b"const a = 1;\nconst b = 2;\n")
            with open(os.path.join(tmp, "c.zip"), "wb") as fh:
                fh.write(b"PK\r\n")
            with open(os.path.join(tmp, "d.zip"), "wb") as fh:
                fh.write(b"PK\n")
            assert build_web.file_hash("a.js") == build_web.file_hash("b.js")
            assert build_web.file_hash("c.zip") != build_web.file_hash("d.zip")  # Binärdateien unverändert
        finally:
            build_web.WEB = old_web


def test_manifest_text_is_json():
    text = build_web.manifest_text("abc123", ["index.html", "js/app.js"], {"index.html": "h1", "js/app.js": "h2"})
    data = parse_manifest(text)
    assert data == {
        "version": "abc123", "appVersion": APP_VERSION, "pyodide": build_web.PYODIDE_VERSION,
        "files": ["./", "./index.html", "./js/app.js"],
        "hashes": {"./": "h1", "./index.html": "h1", "./js/app.js": "h2"},
    }


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Web-Build-Tests bestanden.")
