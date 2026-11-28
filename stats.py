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


# Schwachstellen: je Typ/Unterkategorie die letzten 20 Versuche, erst ab 5 Versuchen
WEAK_WINDOW = 20
WEAK_MIN_ATTEMPTS = 5
WEAK_PRACTICE = 3  # „Schwächen üben“ nimmt die drei schwächsten Einträge
# Lernstand: Ein Eintrag (Statistikfeld „item“, z. B. ein Port) gilt als sicher, wenn die letzten
# MASTERY_STREAK Antworten dazu richtig waren
MASTERY_STREAK = 3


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
    result = {
        "t": when,
        "kind": kind,
        "topic": str(raw.get("topic") or (topic.key if topic else "")),
        "ok": bool(raw.get("ok", False)),
        "mode": str(raw.get("mode", "uebung")),
        "diff": str(raw.get("diff", "mittel")),
        "s": round(seconds, 1),
    }
    variant = raw.get("variant")  # optional (Unterkategorie) – übernehmen, nicht verwerfen
    if isinstance(variant, str) and variant.strip():
        result["variant"] = variant.strip()[:40]
    item = raw.get("item")  # optional (Lernstand-Eintrag, z. B. ein Port) – ebenso übernehmen
    if isinstance(item, str) and item.strip():
        result["item"] = item.strip()[:40]
    return result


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


def _entry_order(kind: str, variant: str) -> tuple[int, int]:
    """Sortierschlüssel: Reihenfolge der Typen in der Registry, darin die der Unterkategorien."""
    kinds = registry.all_kinds()
    topic = registry.topic_of_kind(kind)
    variants = list(topic.kind_variants(kind)) if topic else []
    return (kinds.index(kind) if kind in kinds else len(kinds),
            variants.index(variant) + 1 if variant in variants else 0)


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
    def record_attempt(self, kind: str, correct: bool, mode: str, difficulty: str, seconds: float = 0.0,
                       variant: str = "", item: str = "") -> None:
        topic = registry.topic_of_kind(kind)
        entry = {
            "t": datetime.now().isoformat(timespec="seconds"),
            "kind": kind,
            "topic": topic.key if topic else "",
            "ok": bool(correct),
            "mode": mode,
            "diff": difficulty,
            "s": round(seconds, 1),
        }
        if variant:  # nur wenn vorhanden – alte Leser und Dateien bleiben gültig
            entry["variant"] = variant
        if item:
            entry["item"] = item
        self.attempts.append(entry)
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

    def per_variant(self, topic: str | None = None) -> list[dict]:
        """Trefferquote je Typ und Unterkategorie: [{kind, variant, ok, total}] in Themen-Reihenfolge.

        Versuche ohne Unterkategorie (alte Daten, Typen ohne Unterkategorien) zählen unter variant "".
        """
        counts: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
        for a in self.attempts:
            if topic and a.get("topic") != topic:
                continue
            c = counts[(a["kind"], a.get("variant", ""))]
            c[1] += 1
            if a["ok"]:
                c[0] += 1
        return [{"kind": k, "variant": v, "ok": c[0], "total": c[1]}
                for (k, v), c in sorted(counts.items(), key=lambda item: _entry_order(*item[0]))]

    def weaknesses(self, topic: str | None = None, window: int = WEAK_WINDOW,
                   min_attempts: int = WEAK_MIN_ATTEMPTS) -> list[dict]:
        """Schwachstellen je Typ/Unterkategorie: gewertet über die letzten `window` Versuche, erst ab
        `min_attempts` Versuchen, nur mit Fehlern; schwächste zuerst (bei Gleichstand mehr Fehler zuerst)."""
        groups: dict[tuple[str, str, str], list[bool]] = defaultdict(list)
        for a in self.attempts:
            if topic and a.get("topic") != topic:
                continue
            groups[(a.get("topic", ""), a["kind"], a.get("variant", ""))].append(a["ok"])
        result = []
        for (topic_key, kind, variant), oks in groups.items():
            recent = oks[-window:]
            ok = sum(1 for x in recent if x)
            if len(recent) < min_attempts or ok == len(recent):
                continue
            result.append({"topic": topic_key, "kind": kind, "variant": variant, "ok": ok, "total": len(recent)})
        result.sort(key=lambda e: (e["ok"] / e["total"], -(e["total"] - e["ok"]), _entry_order(e["kind"], e["variant"])))
        return result

    def mastered_items(self, topic: str, streak: int = MASTERY_STREAK) -> set[str]:
        """Einträge eines Themas, deren letzte `streak` Antworten alle richtig waren."""
        history: dict[str, list[bool]] = defaultdict(list)
        for a in self.attempts:
            if a.get("topic") == topic and a.get("item"):
                history[a["item"]].append(a["ok"])
        return {item for item, oks in history.items() if len(oks) >= streak and all(oks[-streak:])}

    def item_progress(self, topic: str, streak: int = MASTERY_STREAK) -> list[dict]:
        """Lernstand je Gruppe (Topic.item_groups): [{group, title, sure, total}] in Themen-Reihenfolge;
        leer bei Themen ohne Gruppen."""
        t = registry.get(topic)
        groups = getattr(t, "item_groups", None) or {}
        if not groups or t.key != topic:
            return []
        sure = self.mastered_items(topic, streak)
        titles = getattr(t, "item_group_titles", {}) or {}
        return [{"group": g, "title": titles.get(g, g), "sure": sum(1 for i in items if i in sure),
                 "total": len(items)} for g, items in groups.items()]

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


# ----------------------------------------------------------------------------
# Lernstand: Zeile auf Übungsseite und Spickzettel, Knopf „weiter mit …“ (gleiche Logik in web/js/store.js)
# ----------------------------------------------------------------------------

def group_short(title: str) -> str:
    """„Stufe 1 – Top 10“ → „Stufe 1“."""
    return title.split(" – ")[0]


def progress_text(progress: list[dict]) -> str:
    """z. B. „Stufe 1: 7 von 10 sicher · Stufe 2: 0 von 10 sicher“."""
    return " · ".join(f"{group_short(g['title'])}: {g['sure']} von {g['total']} sicher" for g in progress)


DIFFICULTY_ORDER = ("leicht", "mittel", "schwer")


def stage_advice(topic, progress: list[dict], kinds: list[str], variants: dict[str, list[str]],
                 difficulty: str) -> dict | None:
    """Ist eine Gruppe komplett sicher und die nächste noch nicht, ein Vorschlag:
    {"text": "Stufe 1 sitzt – weiter mit Stufe 2", "variants": {...}} (Unterkategorien der nächsten
    Gruppe für alle Typen, die sie haben) bzw. {"text": …, "difficulty": "mittel"} ohne Unterkategorien.
    None, wenn nichts zu tun ist oder die Auswahl schon dort steht."""
    if not progress:
        return None
    index = next((i for i, g in enumerate(progress) if g["sure"] < g["total"]), None)
    if index is None or index == 0:
        return None
    done, nxt = progress[index - 1], progress[index]
    text = f"{group_short(done['title'])} sitzt – weiter mit {group_short(nxt['title'])}"
    order = [g["group"] for g in progress]
    group_kinds = [k for k in topic.kinds if nxt["group"] in topic.kind_variants(k)]
    if group_kinds:
        # schon dort (oder weiter), wenn jeder gewählte Typ nur Gruppen ab der nächsten übt
        chosen = [variants.get(k) for k in group_kinds if k in kinds]
        if chosen and all(c and min(order.index(v) for v in c if v in order) >= index for c in chosen):
            return None
        target = dict(variants)
        target.update({k: [nxt["group"]] for k in group_kinds})
        return {"text": text, "variants": target}
    position = DIFFICULTY_ORDER.index(difficulty) if difficulty in DIFFICULTY_ORDER else 0
    if position + 1 >= len(DIFFICULTY_ORDER):
        return None
    return {"text": text, "difficulty": DIFFICULTY_ORDER[position + 1]}
