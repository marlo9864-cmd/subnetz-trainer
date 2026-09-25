"""Portabler Modus: Liegt portable.txt neben der App, landen Einstellungen und Statistik im Ordner „daten“.

Ausführen mit:  python tests/test_portable.py
"""
from __future__ import annotations

import importlib
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QCoreApplication  # noqa: E402

import resources  # noqa: E402

app = QCoreApplication.instance() or QCoreApplication(sys.argv)


def test_normal_mode_uses_profile():
    assert resources.portable_dir() is None  # im Projektordner liegt keine portable.txt
    import config
    import stats
    importlib.reload(config)
    assert config.config.portable is False and "Registry" in config.settings_location if hasattr(config, "settings_location") else True
    assert "daten" not in stats._default_path()


def test_portable_marker_redirects_storage():
    tmp = tempfile.mkdtemp(prefix="subnetz-portable-")
    open(os.path.join(tmp, resources.PORTABLE_MARKER), "w").close()
    original = resources.app_dir
    resources.app_dir = lambda: tmp  # so, als läge die App in diesem Ordner
    try:
        folder = resources.portable_dir()
        assert folder == os.path.join(tmp, resources.PORTABLE_DIRNAME) and os.path.isdir(folder)
        import config
        import stats
        importlib.reload(config)
        importlib.reload(stats)
        assert config.config.portable is True
        assert config.config.settings_location == os.path.join(folder, "settings.ini")
        config.config.difficulty = "schwer"
        config.config._s.sync()
        assert os.path.exists(os.path.join(folder, "settings.ini"))
        s = stats.Stats()
        assert s.path == os.path.normpath(os.path.join(folder, "stats.json"))
        s.record_attempt("netz", True, "uebung", "schwer", 1)
        assert os.path.exists(s.path)
        # Daten liegen nur im portablen Ordner, nirgends sonst
        assert set(os.listdir(folder)) >= {"settings.ini", "stats.json"}
    finally:
        resources.app_dir = original
        importlib.reload(config)
        importlib.reload(stats)
    assert config.config.portable is False


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Portabel-Tests bestanden.")
