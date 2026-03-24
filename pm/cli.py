"""Typer CLI — all commands."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from . import models, storage

app = typer.Typer(help="ProjectManager — daily goals, tasks & timer.", invoke_without_command=True)
console = Console()


@app.callback()
def main(ctx: typer.Context):
    """ProjectManager — daily goals, tasks & timer."""
    if ctx.invoked_subcommand is None:
        from .board import run_board
        run_board()


# ── init / register ───────────────────────────────────────────

@app.command()
def init():
    """Initialize .pm/ in the current directory."""
    root = storage.init_project()
    console.print(f"[green]Initialized project at {root}[/green]")


@app.command()
def register(name: str = typer.Argument(None)):
    """Register the current project in global config."""
    root = Path.cwd().resolve()
    if not (root / storage.PM_DIR).is_dir():
        console.print("[red]Not a pm project. Run `pm init` first.[/red]")
        raise typer.Exit(1)
    proj_name = name or root.name
    cfg = storage.load_config()
    cfg.projects[proj_name] = str(root)
    storage.save_config(cfg)
    console.print(f"[green]Registered '{proj_name}' → {root}[/green]")


# ── goal / add / ls ──────────────────────────────────────────

@app.command()
def goal(description: str):
    """Set today's goal."""
    plan = storage.load_day()
    plan.goal = description
    storage.save_day(plan)
    console.print(f"[green]Goal set:[/green] {description}")


@app.command()
def add(title: str):
    """Add a task for today."""
    plan = storage.load_day()
    tid = plan.next_id()
    task = models.Task(id=tid, title=title)
    plan.tasks.append(task)
    storage.save_day(plan)
    console.print(f"[green]Added[/green] [{tid}] {title}")


@app.command()
def ls(all_days: bool = typer.Option(False, "--all", help="Show all days")):
    """List today's tasks."""
    if all_days:
        days = storage.load_all_days()
        for day_key in sorted(days.keys()):
            _print_day(day_key, days[day_key])
        return

    today = date.today().isoformat()
    plan = storage.load_day()
    _print_day(today, plan)


def _print_day(day_key: str, plan: models.DayPlan):
    if not plan.goal and not plan.tasks:
        console.print(f"[dim]{day_key}: no tasks[/dim]")
        return

    table = Table(title=f"📅 {day_key}", title_style="bold cyan")
    table.add_column("ID", style="bold")
    table.add_column("Status")
    table.add_column("Title")
    table.add_column("Time", justify="right")

    status_style = {
        "pending": "dim",
        "in_progress": "bold yellow",
        "done": "green",
        "blocked": "red",
    }

    for t in plan.tasks:
        mins = t.total_sec / 60
        time_str = f"{mins:.0f}m" if mins >= 1 else f"{t.total_sec:.0f}s"
        style = status_style.get(t.status.value, "")
        table.add_row(t.id, f"[{style}]{t.status.value}[/{style}]", t.title, time_str)

    if plan.goal:
        console.print(Panel(plan.goal, title="Goal", border_style="blue"))
    console.print(table)


# ── Placeholder commands (wired in later phases) ─────────────

@app.command()
def start(task_id: str):
    """Start a task and begin timing (Phase 2)."""
    from .timer import run_timer
    run_timer(task_id)


@app.command()
def pause():
    """Pause the active timer (Phase 2)."""
    from .timer import pause_timer
    pause_timer()


@app.command()
def resume():
    """Resume the paused timer (Phase 2)."""
    from .timer import resume_timer
    resume_timer()


@app.command()
def done(task_id: str = typer.Argument(None)):
    """Mark a task as done (Phase 2)."""
    from .timer import done_timer
    done_timer(task_id)


@app.command()
def undone(task_id: str):
    """Revert a done task back to pending."""
    plan = storage.load_day()
    for t in plan.tasks:
        if t.id == task_id:
            if t.status != models.TaskStatus.done:
                console.print(f"[red]Task {task_id} is not done (status: {t.status.value})[/red]")
                raise typer.Exit(1)
            t.status = models.TaskStatus.pending
            t.completed_at = None
            storage.save_day(plan)
            console.print(f"[yellow]Undone[/yellow] [{task_id}] {t.title}")
            return
    console.print(f"[red]Task {task_id} not found[/red]")
    raise typer.Exit(1)


@app.command()
def remove(task_id: str):
    """Remove a task from today's plan."""
    plan = storage.load_day()
    for t in plan.tasks:
        if t.id == task_id:
            plan.tasks.remove(t)
            storage.save_day(plan)
            console.print(f"[red]Removed[/red] [{task_id}] {t.title}")
            return
    console.print(f"[red]Task {task_id} not found[/red]")
    raise typer.Exit(1)


@app.command()
def unregister(name: str):
    """Unregister a project from global config."""
    cfg = storage.load_config()
    if name not in cfg.projects:
        console.print(f"[red]Project '{name}' not found. Registered:[/red]")
        for n in sorted(cfg.projects):
            console.print(f"  {n}")
        raise typer.Exit(1)
    del cfg.projects[name]
    storage.save_config(cfg)
    console.print(f"[yellow]Unregistered[/yellow] '{name}'")


@app.command()
def block(task_id: str, reason: str = typer.Argument("")):
    """Mark a task as blocked."""
    plan = storage.load_day()
    for t in plan.tasks:
        if t.id == task_id:
            if t.status == models.TaskStatus.in_progress:
                t.status = models.TaskStatus.blocked
            elif t.status == models.TaskStatus.pending:
                t.status = models.TaskStatus.blocked
            else:
                console.print(f"[red]Cannot block a {t.status.value} task[/red]")
                raise typer.Exit(1)
            t.blocked_reason = reason or None
            storage.save_day(plan)
            console.print(f"[red]Blocked[/red] [{task_id}] {t.title}" +
                          (f" — {reason}" if reason else ""))
            return
    console.print(f"[red]Task {task_id} not found[/red]")
    raise typer.Exit(1)


@app.command()
def plan():
    """Interactive daily planning (Phase 4)."""
    from .dashboard import interactive_plan
    interactive_plan()


@app.command()
def dashboard():
    """Show global dashboard across all projects (Phase 4)."""
    from .dashboard import show_dashboard
    show_dashboard()


@app.command()
def summary():
    """Today's summary (Phase 5)."""
    from .report import show_summary
    show_summary()


@app.command()
def report(week: bool = typer.Option(False, "--week"), month: bool = typer.Option(False, "--month")):
    """Period statistics (Phase 5)."""
    from .report import show_report
    period = "month" if month else "week"
    show_report(period)


@app.command()
def board():
    """Interactive kanban board across all projects."""
    from .board import run_board
    run_board()


@app.command()
def skin(name: str = typer.Argument(None)):
    """List or switch timer skin."""
    from .skins import list_skins, set_skin
    if name is None:
        list_skins()
    else:
        set_skin(name)
