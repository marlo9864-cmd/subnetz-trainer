"""Statistik: speichert Versuche und Prüfungen als JSON im Benutzerprofil.

Die Datei wird tolerant gelesen (kaputte oder fremde Inhalte legen die App nicht lahm)
und atomar geschrieben (kein Datenverlust bei Absturz mitten im Schreiben).
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections import defaultdict
from datetime import date, datetime

from PySide6.QtCore import QStandardPaths

from resources import APP_NAME, APP_ORG, portable_dir
from topics import registry


def _default_path() -> str:
    portable = portable_dir()
    if portable:
        return os.path.normpath(os.path.join(portable, "stats.json"))
    profile = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    if profile and APP_NAME not in profile:
        # Werkzeuge/Tests setzen keinen Anwendungsnamen – trotzdem in den eigenen Unterordner schreiben
        profile = os.path.join(profile, APP_ORG, APP_NAME)
    candidates = [
        profile,
        os.path.join(os.path.expanduser("~"), ".subnetz-trainer"),
        os.path.join(tempfile.gettempdir(), "subnetz-trainer"),
    ]
    for folder in candidates:
        if not folder:
            continue
        try:
            os.makedirs(folder, exist_ok=True)
            return os.path.normpath(os.path.join(folder, "stats.json"))
        except OSError:
            continue
    return os.path.normpath(os.path.join(os.getcwd(), "stats.json"))


def _clean_attempt(raw: object) -> dict | None:
    """Übernimmt nur Einträge mit brauchbaren Feldern."""
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    if kind not in registry.all_kinds():
        return None
    try:
        when = datetime.fromisoformat(str(raw.get("t"))).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return None
    try:
        seconds = float(raw.get("s", 0) or 0)
    except (TypeError, ValueError):
        seconds = 0.0
    topic = registry.topic_of_kind(kind)
    return {
        "t": when,
        "kind": kind,
        "topic": str(raw.get("topic") or (topic.key if topic else "")),
        "ok": bool(raw.get("ok", False)),
        "mode": str(raw.get("mode", "uebung")),
        "diff": str(raw.get("diff", "mittel")),
        "s": round(seconds, 1),
    }


def _clean_exam(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    try:
        when = datetime.fromisoformat(str(raw.get("t"))).isoformat(timespec="seconds")
        score = int(raw.get("score", 0))
        total = int(raw.get("total", 0))
        seconds = int(float(raw.get("s", 0) or 0))
    except (TypeError, ValueError):
        return None
    if total <= 0 or not 0 <= score <= total:
        return None
    return {"t": when, "score": score, "total": total, "s": seconds, "diff": str(raw.get("diff", "mittel")),
            "topic": str(raw.get("topic") or "")}


class Stats:
    """Einfache, dateibasierte Statistik."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or _default_path()
        self.attempts: list[dict] = []
        self.exams: list[dict] = []
        self.load()

    # ------------------------------------------------------------------ IO
    def load(self) -> None:
        self.attempts, self.exams = [], []
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            self._backup_broken()
            return
        if not isinstance(data, dict):
            self._backup_broken()
            return
        raw_attempts = data.get("attempts", [])
        raw_exams = data.get("exams", [])
        if isinstance(raw_attempts, list):
            self.attempts = [a for a in (_clean_attempt(x) for x in raw_attempts) if a]
        if isinstance(raw_exams, list):
            self.exams = [e for e in (_clean_exam(x) for x in raw_exams) if e]

    def _backup_broken(self) -> None:
        """Unlesbare Datei sichern, statt sie beim nächsten Speichern still zu überschreiben."""
        try:
            shutil.copyfile(self.path, self.path + ".bak")
        except OSError:
            pass

    def save(self) -> None:
        payload = {"attempts": self.attempts, "exams": self.exams}
        folder = os.path.dirname(self.path) or "."
        try:
            os.makedirs(folder, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix="stats-", suffix=".tmp", dir=folder)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)  # atomar: entweder alte oder neue Datei, nie halb
        except OSError:
            pass

    def reset(self) -> None:
        self.attempts, self.exams = [], []
        self.save()

    # ------------------------------------------------------------ Schreiben
    def record_attempt(self, kind: str, correct: bool, mode: str, difficulty: str, seconds: float = 0.0) -> None:
        topic = registry.topic_of_kind(kind)
        self.attempts.append({
            "t": datetime.now().isoformat(timespec="seconds"),
            "kind": kind,
            "topic": topic.key if topic else "",
            "ok": bool(correct),
            "mode": mode,
            "diff": difficulty,
            "s": round(seconds, 1),
        })
        self.save()

    def record_exam(self, score: int, total: int, seconds: float, difficulty: str, topic: str = "") -> None:
        self.exams.append({
            "t": datetime.now().isoformat(timespec="seconds"),
            "score": score,
            "total": total,
            "s": round(seconds),
            "diff": difficulty,
            "topic": topic,
        })
        self.save()

    # -------------------------------------------------------------- Lesen
    def totals(self) -> dict:
        total = len(self.attempts)
        correct = sum(1 for a in self.attempts if a["ok"])
        return {
            "total": total,
            "correct": correct,
            "accuracy": (correct / total * 100) if total else 0.0,
            "exams": len(self.exams),
            "streak": self.current_streak(),
            "best_streak": self.best_streak(),
            "avg_seconds": (sum(a.get("s", 0) for a in self.attempts) / total) if total else 0.0,
        }

    def current_streak(self) -> int:
        streak = 0
        for a in reversed(self.attempts):
            if a["ok"]:
                streak += 1
            else:
                break
        return streak

    def best_streak(self) -> int:
        best = run = 0
        for a in self.attempts:
            run = run + 1 if a["ok"] else 0
            best = max(best, run)
        return best

    def per_kind(self, topic: str | None = None) -> dict[str, tuple[int, int]]:
        """kind -> (richtig, gesamt) in Registry-Reihenfolge, optional auf ein Thema begrenzt."""
        counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for a in self.attempts:
            if topic and a.get("topic") != topic:
                continue
            counts[a["kind"]][1] += 1
            if a["ok"]:
                counts[a["kind"]][0] += 1
        return {k: tuple(counts[k]) for k in registry.all_kinds() if k in counts}

    def per_topic(self) -> dict[str, tuple[int, int]]:
        """topic -> (richtig, gesamt)"""
        counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for a in self.attempts:
            key = a.get("topic") or ""
            counts[key][1] += 1
            if a["ok"]:
                counts[key][0] += 1
        return {k: tuple(v) for k, v in counts.items()}

    def rolling_accuracy(self, window: int = 10) -> list[float]:
        """Trefferquote der jeweils letzten `window` Versuche, ein Wert pro Versuch."""
        values: list[float] = []
        oks = [1 if a["ok"] else 0 for a in self.attempts]
        for i in range(len(oks)):
            chunk = oks[max(0, i - window + 1): i + 1]
            values.append(sum(chunk) / len(chunk) * 100)
        return values

    def daily(self) -> list[tuple[date, int, int]]:
        """Pro Tag: (Datum, richtig, gesamt)."""
        per_day: dict[date, list[int]] = defaultdict(lambda: [0, 0])
        for a in self.attempts:
            d = datetime.fromisoformat(a["t"]).date()
            per_day[d][1] += 1
            if a["ok"]:
                per_day[d][0] += 1
        return [(d, v[0], v[1]) for d, v in sorted(per_day.items())]

    def recent_exams(self, n: int = 10) -> list[dict]:
        return self.exams[-n:]
