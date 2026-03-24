"""JSON file I/O, project discovery, and global config management."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .models import DayPlan, GlobalConfig

PM_DIR = ".pm"
TASKS_FILE = "tasks.json"
GLOBAL_DIR = Path.home() / ".pm"
CONFIG_FILE = GLOBAL_DIR / "config.json"


def project_root(start: Path | None = None) -> Path | None:
    """Walk up from *start* looking for a .pm directory."""
    p = (start or Path.cwd()).resolve()
    while True:
        if (p / PM_DIR).is_dir():
            return p
        if p.parent == p:
            return None
        p = p.parent


def pm_dir(root: Path | None = None) -> Path:
    r = root or project_root()
    if r is None:
        raise SystemExit("Not inside a pm project. Run `pm init` first.")
    return r / PM_DIR


def tasks_path(root: Path | None = None) -> Path:
    return pm_dir(root) / TASKS_FILE


# ── Day plan I/O ──────────────────────────────────────────────

def _load_all(root: Path | None = None) -> dict:
    p = tasks_path(root)
    if not p.exists():
        return {}
    return json.loads(p.read_text())


def _save_all(data: dict, root: Path | None = None) -> None:
    p = tasks_path(root)
    p.write_text(json.dumps(data, indent=2, default=str, ensure_ascii=False))


def load_day(day: date | None = None, root: Path | None = None) -> DayPlan:
    key = (day or date.today()).isoformat()
    raw = _load_all(root)
    if key not in raw:
        return DayPlan()
    return DayPlan.model_validate(raw[key])


def save_day(plan: DayPlan, day: date | None = None, root: Path | None = None) -> None:
    key = (day or date.today()).isoformat()
    raw = _load_all(root)
    raw[key] = json.loads(plan.model_dump_json())
    _save_all(raw, root)


def load_all_days(root: Path | None = None) -> dict[str, DayPlan]:
    raw = _load_all(root)
    return {k: DayPlan.model_validate(v) for k, v in raw.items()}


# ── Global config ─────────────────────────────────────────────

def load_config() -> GlobalConfig:
    if not CONFIG_FILE.exists():
        return GlobalConfig()
    return GlobalConfig.model_validate(json.loads(CONFIG_FILE.read_text()))


def save_config(cfg: GlobalConfig) -> None:
    GLOBAL_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(
        json.loads(cfg.model_dump_json()), indent=2, ensure_ascii=False
    ))


# ── Init helpers ──────────────────────────────────────────────

def init_project(path: Path | None = None) -> Path:
    root = (path or Path.cwd()).resolve()
    d = root / PM_DIR
    d.mkdir(parents=True, exist_ok=True)
    tf = d / TASKS_FILE
    if not tf.exists():
        tf.write_text("{}")
    return root
