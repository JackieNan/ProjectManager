"""Interactive kanban board — full-screen TUI with keyboard navigation."""

from __future__ import annotations

import os
import sys
import time
import select
import signal
from datetime import date
from pathlib import Path

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.columns import Columns
from rich.layout import Layout

from . import models, storage

console = Console()

STATUS_ICON = {
    "pending": "○",
    "in_progress": "●",
    "done": "✓",
    "blocked": "✗",
}

STATUS_STYLE = {
    "pending": "dim",
    "in_progress": "bold yellow",
    "done": "green",
    "blocked": "red",
}


class ProjectData:
    """Holds loaded data for one registered project."""

    def __init__(self, name: str, root: Path, plan: models.DayPlan):
        self.name = name
        self.root = root
        self.plan = plan


class BoardState:
    """Mutable state for the interactive board."""

    def __init__(self):
        self.projects: list[ProjectData] = []
        self.proj_idx: int = 0
        self.task_idx: int = 0
        # Input mode: None | "add" | "goal" | "new_project_name" | "new_project_path"
        self.input_mode: str | None = None
        self.input_buf: str = ""
        self.message: str = ""
        self.running: bool = True
        # For start action: signals caller to launch timer
        self.start_task: tuple[Path, str] | None = None  # (project_root, task_id)
        # For new project creation (two-step input)
        self._new_project_name: str = ""

    def cur_project(self) -> ProjectData | None:
        if not self.projects:
            return None
        return self.projects[self.proj_idx]

    def cur_task(self) -> models.Task | None:
        p = self.cur_project()
        if p is None or not p.plan.tasks:
            return None
        if self.task_idx >= len(p.plan.tasks):
            self.task_idx = len(p.plan.tasks) - 1
        if self.task_idx < 0:
            self.task_idx = 0
        return p.plan.tasks[self.task_idx]

    def clamp_task_idx(self):
        p = self.cur_project()
        if p is None or not p.plan.tasks:
            self.task_idx = 0
        else:
            self.task_idx = max(0, min(self.task_idx, len(p.plan.tasks) - 1))


def load_projects() -> list[ProjectData]:
    """Load all registered projects and today's plan for each."""
    cfg = storage.load_config()
    # Build ordered list: project_order first, then any remaining sorted
    ordered_names: list[str] = []
    for name in cfg.project_order:
        if name in cfg.projects:
            ordered_names.append(name)
    for name in sorted(cfg.projects):
        if name not in ordered_names:
            ordered_names.append(name)
    result = []
    for name in ordered_names:
        path_str = cfg.projects[name]
        root = Path(path_str)
        if not (root / storage.PM_DIR).is_dir():
            continue
        try:
            plan = storage.load_day(root=root)
        except Exception:
            plan = models.DayPlan()
        result.append(ProjectData(name, root, plan))
    return result


def _get_project_order(cfg: models.GlobalConfig) -> list[str]:
    """Return the canonical project order list (ordered names from config + any extras sorted)."""
    ordered: list[str] = []
    for name in cfg.project_order:
        if name in cfg.projects:
            ordered.append(name)
    for name in sorted(cfg.projects):
        if name not in ordered:
            ordered.append(name)
    return ordered


def _render_project_panel(proj: ProjectData, is_selected: bool,
                          selected_task_idx: int) -> Panel:
    """Render a single project as a Rich Panel."""
    lines: list[Text] = []

    # Goal
    if proj.plan.goal:
        lines.append(Text(f"Goal: {proj.plan.goal}", style="italic cyan"))
    else:
        lines.append(Text("Goal: (none)", style="dim"))
    lines.append(Text(""))

    # Tasks
    if not proj.plan.tasks:
        lines.append(Text("  (no tasks)", style="dim"))
    else:
        for i, task in enumerate(proj.plan.tasks):
            icon = STATUS_ICON.get(task.status.value, "?")
            style = STATUS_STYLE.get(task.status.value, "")

            prefix = " > " if (is_selected and i == selected_task_idx) else "   "
            line = Text()
            if is_selected and i == selected_task_idx:
                line.append(prefix, style="bold white on blue")
                line.append(f"{task.id} {icon} {task.title}", style=f"{style}")
            else:
                line.append(prefix, style="dim")
                line.append(f"{task.id} {icon} {task.title}", style=style)

            # Time
            if task.total_sec > 0:
                mins = task.total_sec / 60
                line.append(f"  {mins:.0f}m", style="dim")

            lines.append(line)

    # Stats footer
    total = len(proj.plan.tasks)
    done = sum(1 for t in proj.plan.tasks if t.status == models.TaskStatus.done)
    lines.append(Text(""))
    lines.append(Text(f"{done}/{total} done", style="dim"))

    border = "bold cyan" if is_selected else "dim"
    title_style = "bold white" if is_selected else "dim"

    return Panel(
        Group(*lines),
        title=f"[{title_style}]{proj.name}[/{title_style}]",
        border_style=border,
        width=32,
        height=max(10, len(proj.plan.tasks) + 7),
    )


def render_board(state: BoardState) -> Layout:
    """Render the full board layout."""
    today = date.today().isoformat()

    # Project panels
    panels = []
    for i, proj in enumerate(state.projects):
        is_sel = (i == state.proj_idx)
        tidx = state.task_idx if is_sel else -1
        panels.append(_render_project_panel(proj, is_sel, tidx))

    if not panels:
        board_content = Text("No registered projects. Use `pm register` in each project.",
                             style="dim")
    else:
        board_content = Columns(panels, padding=(0, 1), expand=False)

    # Bottom bar
    if state.input_mode == "add":
        bottom = Text(f"  Add task: {state.input_buf}_", style="bold")
    elif state.input_mode == "goal":
        bottom = Text(f"  Set goal: {state.input_buf}_", style="bold")
    elif state.input_mode == "new_project_name":
        bottom = Text(f"  New project name: {state.input_buf}_", style="bold")
    elif state.input_mode == "new_project_path":
        bottom = Text(f"  Project path for '{state._new_project_name}': {state.input_buf}_", style="bold")
    elif state.message:
        bottom = Text(f"  {state.message}", style="bold green")
    else:
        bottom = Text(
            "  [hjkl] navigate  [HJKL] move  [a]dd  [g]oal  [d]one  [u]ndone  "
            "[s]tart  [b]lock  [r]estore  [x]del  [X]del proj  "
            "[n]ew  [q]uit",
            style="dim",
        )

    layout = Layout()
    layout.split_column(
        Layout(
            Panel(board_content, title=f"Board - {today}", border_style="blue"),
            name="board",
        ),
        Layout(bottom, name="bar", size=1),
    )
    return layout


def _save_project(proj: ProjectData):
    storage.save_day(proj.plan, root=proj.root)


def _read_key(fd: int) -> str:
    """Read a single keypress from raw fd, handling escape sequences and UTF-8."""
    if not select.select([fd], [], [], 0.0)[0]:
        return ""
    b = os.read(fd, 1)
    if not b:
        return ""
    if b == b"\x1b":
        # Escape sequence — read remaining bytes via raw fd
        if select.select([fd], [], [], 0.1)[0]:
            b2 = os.read(fd, 1)
            if b2 == b"[" and select.select([fd], [], [], 0.1)[0]:
                b3 = os.read(fd, 1)
                return {
                    b"A": "UP", b"B": "DOWN",
                    b"C": "RIGHT", b"D": "LEFT",
                }.get(b3, "")
        return "ESC"
    # UTF-8 multi-byte: determine how many continuation bytes to read
    first = b[0]
    if first < 0x80:
        remaining = 0      # ASCII
    elif first & 0xE0 == 0xC0:
        remaining = 1      # 2-byte (e.g. accented chars)
    elif first & 0xF0 == 0xE0:
        remaining = 2      # 3-byte (CJK characters)
    elif first & 0xF8 == 0xF0:
        remaining = 3      # 4-byte (emoji etc.)
    else:
        return ""           # invalid start byte
    for _ in range(remaining):
        if select.select([fd], [], [], 0.1)[0]:
            b += os.read(fd, 1)
        else:
            return ""       # incomplete sequence
    return b.decode("utf-8", errors="ignore")


def handle_key(key: str, state: BoardState):
    """Process a single keypress (already resolved, e.g. 'UP', 'LEFT', or a char)."""

    # ── Input mode ─────────────────────────────────────
    if state.input_mode is not None:
        if key in ("ESC", "UP", "DOWN", "LEFT", "RIGHT"):
            return  # ignore in input mode
        elif key in ("\r", "\n"):  # Enter
            text = state.input_buf.strip()
            proj = state.cur_project()
            if state.input_mode == "new_project_name":
                if text:
                    state._new_project_name = text
                    state.input_mode = "new_project_path"
                    state.input_buf = ""
                else:
                    state.input_mode = None
                    state.input_buf = ""
                    state.message = "Cancelled"
                return
            elif state.input_mode == "new_project_path":
                if text:
                    path = Path(text).expanduser().resolve()
                    name = state._new_project_name
                    # Init + register
                    pm_d = path / storage.PM_DIR
                    pm_d.mkdir(parents=True, exist_ok=True)
                    tf = pm_d / storage.TASKS_FILE
                    if not tf.exists():
                        tf.write_text("{}")
                    cfg = storage.load_config()
                    cfg.projects[name] = str(path)
                    storage.save_config(cfg)
                    # Reload
                    state.projects = load_projects()
                    # Select the new project
                    for i, p in enumerate(state.projects):
                        if p.name == name:
                            state.proj_idx = i
                            break
                    state.clamp_task_idx()
                    state.message = f"Created project: {name}"
                state.input_mode = None
                state.input_buf = ""
                return
            if text and proj:
                if state.input_mode == "add":
                    tid = proj.plan.next_id()
                    task = models.Task(id=tid, title=text)
                    proj.plan.tasks.append(task)
                    _save_project(proj)
                    state.task_idx = len(proj.plan.tasks) - 1
                    state.message = f"Added [{tid}] {text}"
                elif state.input_mode == "goal":
                    proj.plan.goal = text
                    _save_project(proj)
                    state.message = f"Goal set: {text}"
            state.input_mode = None
            state.input_buf = ""
        elif key in ("\x7f", "\x08"):  # Backspace
            state.input_buf = state.input_buf[:-1]
        elif len(key) == 1 and key.isprintable():
            state.input_buf += key
        return

    # ── Navigation ─────────────────────────────────────
    state.message = ""

    if key in ("RIGHT", "l"):
        if state.projects:
            state.proj_idx = (state.proj_idx + 1) % len(state.projects)
            state.clamp_task_idx()
    elif key in ("LEFT", "h"):
        if state.projects:
            state.proj_idx = (state.proj_idx - 1) % len(state.projects)
            state.clamp_task_idx()
    elif key in ("DOWN", "j"):
        proj = state.cur_project()
        if proj and proj.plan.tasks:
            state.task_idx = min(state.task_idx + 1, len(proj.plan.tasks) - 1)
    elif key in ("UP", "k"):
        state.task_idx = max(state.task_idx - 1, 0)

    # ── Actions ────────────────────────────────────────
    elif key == "a":
        if state.cur_project():
            state.input_mode = "add"
            state.input_buf = ""
    elif key == "g":
        if state.cur_project():
            state.input_mode = "goal"
            state.input_buf = state.cur_project().plan.goal or ""
    elif key == "d":
        task = state.cur_task()
        proj = state.cur_project()
        if task and proj and task.status != models.TaskStatus.done:
            task.status = models.TaskStatus.done
            from datetime import datetime
            task.completed_at = datetime.now()
            active = task.active_log()
            if active:
                active.end = datetime.now()
                active.duration_sec = (active.end - active.start).total_seconds()
                task.recalc_total()
            _save_project(proj)
            state.message = f"Done: {task.title}"
    elif key == "b":
        task = state.cur_task()
        proj = state.cur_project()
        if task and proj and task.status in (models.TaskStatus.pending, models.TaskStatus.in_progress):
            task.status = models.TaskStatus.blocked
            _save_project(proj)
            state.message = f"Blocked: {task.title}"
    elif key == "u":
        task = state.cur_task()
        proj = state.cur_project()
        if task and proj and task.status == models.TaskStatus.done:
            task.status = models.TaskStatus.pending
            task.completed_at = None
            _save_project(proj)
            state.message = f"Undone: {task.title}"
    elif key == "r":
        task = state.cur_task()
        proj = state.cur_project()
        if task and proj and task.status == models.TaskStatus.blocked:
            task.status = models.TaskStatus.pending
            _save_project(proj)
            state.message = f"Restored: {task.title}"
    elif key == "x":
        # Delete task
        task = state.cur_task()
        proj = state.cur_project()
        if task and proj:
            proj.plan.tasks.remove(task)
            _save_project(proj)
            state.clamp_task_idx()
            state.message = f"Removed: {task.title}"
    elif key == "s":
        # Start timer for selected task
        task = state.cur_task()
        proj = state.cur_project()
        if task and proj and task.status in (models.TaskStatus.pending, models.TaskStatus.in_progress):
            state.start_task = (proj.root, task.id)
            state.running = False
    elif key == "n":
        # New project (two-step: name then path)
        state.input_mode = "new_project_name"
        state.input_buf = ""
        state._new_project_name = ""
    elif key == "K":
        # Move task UP
        proj = state.cur_project()
        if proj and proj.plan.tasks and state.task_idx > 0:
            i = state.task_idx
            proj.plan.tasks[i], proj.plan.tasks[i - 1] = proj.plan.tasks[i - 1], proj.plan.tasks[i]
            state.task_idx -= 1
            _save_project(proj)
            state.message = "Moved task up"
    elif key == "J":
        # Move task DOWN
        proj = state.cur_project()
        if proj and proj.plan.tasks and state.task_idx < len(proj.plan.tasks) - 1:
            i = state.task_idx
            proj.plan.tasks[i], proj.plan.tasks[i + 1] = proj.plan.tasks[i + 1], proj.plan.tasks[i]
            state.task_idx += 1
            _save_project(proj)
            state.message = "Moved task down"
    elif key == "H":
        # Move project LEFT
        if state.projects and state.proj_idx > 0:
            cfg = storage.load_config()
            order = _get_project_order(cfg)
            oi = order.index(state.projects[state.proj_idx].name)
            if oi > 0:
                order[oi], order[oi - 1] = order[oi - 1], order[oi]
                cfg.project_order = order
                storage.save_config(cfg)
                state.projects[state.proj_idx], state.projects[state.proj_idx - 1] = (
                    state.projects[state.proj_idx - 1], state.projects[state.proj_idx])
                state.proj_idx -= 1
                state.message = "Moved project left"
    elif key == "L":
        # Move project RIGHT
        if state.projects and state.proj_idx < len(state.projects) - 1:
            cfg = storage.load_config()
            order = _get_project_order(cfg)
            oi = order.index(state.projects[state.proj_idx].name)
            if oi < len(order) - 1:
                order[oi], order[oi + 1] = order[oi + 1], order[oi]
                cfg.project_order = order
                storage.save_config(cfg)
                state.projects[state.proj_idx], state.projects[state.proj_idx + 1] = (
                    state.projects[state.proj_idx + 1], state.projects[state.proj_idx])
                state.proj_idx += 1
                state.message = "Moved project right"
    elif key == "X":
        # Delete (unregister) current project
        proj = state.cur_project()
        if proj:
            cfg = storage.load_config()
            cfg.projects.pop(proj.name, None)
            storage.save_config(cfg)
            state.message = f"Unregistered: {proj.name}"
            state.projects = load_projects()
            if state.proj_idx >= len(state.projects):
                state.proj_idx = max(0, len(state.projects) - 1)
            state.clamp_task_idx()
    elif key == "q":
        state.running = False
    elif key == "\x11":  # Ctrl+Q
        state.running = False


def run_board():
    """Main entry: full-screen interactive board."""
    import tty
    import termios

    while True:
        state = _run_board_loop()
        if state is None or state.start_task is None:
            break
        # Launch timer for the selected task, then return to board
        proj_root, task_id = state.start_task
        from .timer import run_timer
        run_timer(task_id, root=proj_root)


def _run_board_loop() -> BoardState | None:
    """Single board session. Returns state (check start_task)."""
    import tty
    import termios

    state = BoardState()
    state.projects = load_projects()

    if not state.projects:
        console.print("No registered projects. Use `pm register` in each project directory.")
        return None

    old_settings = termios.tcgetattr(sys.stdin)

    def _restore():
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)

    signal.signal(signal.SIGINT, lambda *_: None)

    try:
        tty.setcbreak(sys.stdin.fileno())
        fd = sys.stdin.fileno()

        with Live(console=console, refresh_per_second=8, transient=True,
                  screen=True) as live:
            while state.running:
                key = _read_key(fd)
                if key:
                    handle_key(key, state)

                live.update(render_board(state))
                time.sleep(0.05)
    finally:
        _restore()

    return state
