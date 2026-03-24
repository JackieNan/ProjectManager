"""Dashboard — global view across all projects + interactive planning."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt

from . import models, storage

console = Console()


def interactive_plan():
    """Interactive daily planning: set goal then add tasks one by one."""
    plan = storage.load_day()

    if plan.goal:
        console.print(f"[dim]Current goal:[/dim] {plan.goal}")
        change = Prompt.ask("Change goal?", choices=["y", "n"], default="n")
        if change == "y":
            plan.goal = Prompt.ask("Today's goal")
    else:
        plan.goal = Prompt.ask("🎯 Today's goal")

    storage.save_day(plan)
    console.print(f"[green]Goal:[/green] {plan.goal}\n")

    console.print("[dim]Add tasks (empty line to finish):[/dim]")
    while True:
        title = Prompt.ask("  Task", default="")
        if not title:
            break
        tid = plan.next_id()
        task = models.Task(id=tid, title=title)
        plan.tasks.append(task)
        storage.save_day(plan)
        console.print(f"  [green]+[/green] [{tid}] {title}")

    console.print(f"\n[bold]Planned {len(plan.tasks)} task(s) for today.[/bold]")


def show_dashboard():
    """Show all registered projects with today's status."""
    cfg = storage.load_config()
    if not cfg.projects:
        console.print("[dim]No registered projects. Use `pm register` in each project.[/dim]")
        return

    today = date.today().isoformat()

    table = Table(title=f"🌐 Dashboard — {today}", title_style="bold cyan")
    table.add_column("Project", style="bold")
    table.add_column("Goal")
    table.add_column("Tasks", justify="center")
    table.add_column("Done", justify="center")
    table.add_column("In Progress", justify="center")
    table.add_column("Blocked", justify="center")
    table.add_column("Time", justify="right")

    for name, path_str in sorted(cfg.projects.items()):
        root = Path(path_str)
        if not (root / storage.PM_DIR).is_dir():
            table.add_row(name, "[red]not initialized[/red]", "", "", "", "", "")
            continue

        try:
            plan = storage.load_day(root=root)
        except Exception:
            table.add_row(name, "[red]error[/red]", "", "", "", "", "")
            continue

        total = len(plan.tasks)
        done = sum(1 for t in plan.tasks if t.status == models.TaskStatus.done)
        in_prog = sum(1 for t in plan.tasks if t.status == models.TaskStatus.in_progress)
        blocked = sum(1 for t in plan.tasks if t.status == models.TaskStatus.blocked)
        total_sec = sum(t.total_sec for t in plan.tasks)
        mins = total_sec / 60

        goal_str = plan.goal or "[dim]—[/dim]"
        done_str = f"[green]{done}[/green]/{total}" if total else "—"
        ip_str = f"[yellow]{in_prog}[/yellow]" if in_prog else "0"
        bl_str = f"[red]{blocked}[/red]" if blocked else "0"
        time_str = f"{mins:.0f}m"

        table.add_row(name, goal_str, str(total), done_str, ip_str, bl_str, time_str)

    console.print(table)
