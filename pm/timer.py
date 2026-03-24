"""Real-time timer with Rich Live rendering and keyboard control."""

from __future__ import annotations

import sys
import time
import signal
from datetime import datetime
from pathlib import Path

import typer
from rich.console import Console
from rich.live import Live
from rich.text import Text
from rich.panel import Panel
from rich.layout import Layout

from . import models, storage
from .skins import get_skin

console = Console()

# ── Shared state file for cross-process pause/resume/done ─────
# We use a simple approach: the timer runs in foreground with keyboard input.
# pause/resume/done commands modify the task JSON directly.

HELP_TEXT = "[dim]Keys: [bold]p[/bold]=pause  [bold]r[/bold]=resume  [bold]d[/bold]=done  [bold]q[/bold]=quit[/dim]"


_timer_root: Path | None = None


def _find_task(task_id: str) -> tuple[models.DayPlan, models.Task]:
    plan = storage.load_day(root=_timer_root)
    for t in plan.tasks:
        if t.id == task_id:
            return plan, t
    console.print(f"[red]Task {task_id} not found[/red]")
    raise typer.Exit(1)


def _save(plan):
    storage.save_day(plan, root=_timer_root)


def run_timer(task_id: str, root: "Path | None" = None):
    """Start a task and run the live timer in foreground."""
    global _timer_root
    _timer_root = root

    plan, task = _find_task(task_id)

    if task.status == models.TaskStatus.done:
        console.print(f"[red]Task {task_id} is already done[/red]")
        raise typer.Exit(1)

    # Transition to in_progress
    task.status = models.TaskStatus.in_progress
    log = models.TimeLog(start=datetime.now())
    task.time_logs.append(log)
    _save(plan)

    console.print(f"[green]Started[/green] [{task_id}] {task.title}")
    console.print(HELP_TEXT)

    skin = get_skin()
    status = "running"
    paused_elapsed = 0.0
    start_time = time.monotonic()
    prior_total = task.total_sec

    # Set terminal to raw mode for key detection
    import tty
    import termios

    old_settings = termios.tcgetattr(sys.stdin)

    def _restore():
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)

    signal.signal(signal.SIGINT, lambda *_: None)  # Ignore Ctrl+C, use 'q'

    try:
        tty.setcbreak(sys.stdin.fileno())

        with Live(console=console, refresh_per_second=4, transient=True) as live:
            while True:
                # Non-blocking key read
                import select
                if select.select([sys.stdin], [], [], 0.0)[0]:
                    ch = sys.stdin.read(1)
                    if ch == "p" and status == "running":
                        status = "paused"
                        paused_elapsed += time.monotonic() - start_time
                        # Close the time log
                        plan, task = _find_task(task_id)
                        active = task.active_log()
                        if active:
                            active.end = datetime.now()
                            active.duration_sec = (active.end - active.start).total_seconds()
                        task.recalc_total()
                        _save(plan)
                        prior_total = task.total_sec
                    elif ch == "r" and status == "paused":
                        status = "running"
                        start_time = time.monotonic()
                        # Open new time log
                        plan, task = _find_task(task_id)
                        new_log = models.TimeLog(start=datetime.now())
                        task.time_logs.append(new_log)
                        _save(plan)
                    elif ch in ("d", "q"):
                        # Done or quit
                        if status == "running":
                            paused_elapsed += time.monotonic() - start_time
                        plan, task = _find_task(task_id)
                        active = task.active_log()
                        if active:
                            active.end = datetime.now()
                            active.duration_sec = (active.end - active.start).total_seconds()
                        task.recalc_total()
                        if ch == "d":
                            task.status = models.TaskStatus.done
                            task.completed_at = datetime.now()
                        else:
                            # 'q' — keep in_progress but stop the timer
                            pass
                        _save(plan)
                        break

                if status == "running":
                    elapsed = prior_total + (time.monotonic() - start_time)
                else:
                    elapsed = prior_total

                renderable = skin.render(elapsed, status, task.title)
                layout = Layout()
                layout.split_column(
                    Layout(renderable, name="timer"),
                    Layout(Text.from_markup(HELP_TEXT), name="help", size=1),
                )
                live.update(layout)
                time.sleep(0.05)

    finally:
        _restore()

    plan, task = _find_task(task_id)
    total_min = task.total_sec / 60
    if task.status == models.TaskStatus.done:
        console.print(f"\n[green]Done![/green] [{task_id}] {task.title} — {total_min:.1f}m")
    else:
        console.print(f"\n[yellow]Timer stopped[/yellow] [{task_id}] {task.title} — {total_min:.1f}m")


def pause_timer():
    """CLI shortcut: pause the currently in_progress task."""
    plan = storage.load_day()
    for t in plan.tasks:
        if t.status == models.TaskStatus.in_progress:
            active = t.active_log()
            if active:
                active.end = datetime.now()
                active.duration_sec = (active.end - active.start).total_seconds()
            t.recalc_total()
            console.print(f"[yellow]Paused[/yellow] [{t.id}] {t.title}")
            _save(plan)
            return
    console.print("[dim]No active task to pause[/dim]")


def resume_timer():
    """CLI shortcut: resume (adds a new time log)."""
    plan = storage.load_day()
    for t in plan.tasks:
        if t.status == models.TaskStatus.in_progress:
            new_log = models.TimeLog(start=datetime.now())
            t.time_logs.append(new_log)
            _save(plan)
            console.print(f"[green]Resumed[/green] [{t.id}] {t.title}")
            return
    console.print("[dim]No in-progress task to resume[/dim]")


def done_timer(task_id: str | None = None):
    """Mark a task done."""
    plan = storage.load_day()
    for t in plan.tasks:
        if task_id and t.id != task_id:
            continue
        if t.status == models.TaskStatus.in_progress or (task_id and t.status == models.TaskStatus.pending):
            active = t.active_log()
            if active:
                active.end = datetime.now()
                active.duration_sec = (active.end - active.start).total_seconds()
            t.recalc_total()
            t.status = models.TaskStatus.done
            t.completed_at = datetime.now()
            _save(plan)
            console.print(f"[green]Done![/green] [{t.id}] {t.title} — {t.total_sec/60:.1f}m")
            return
    console.print("[dim]No matching in-progress task to complete[/dim]")
