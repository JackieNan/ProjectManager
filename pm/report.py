"""Report — daily summary + period statistics."""

from __future__ import annotations

from datetime import date, timedelta

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from . import models, storage

console = Console()


def show_summary():
    """Print today's summary: goal, tasks, time breakdown."""
    today = date.today()
    plan = storage.load_day(today)

    if not plan.tasks and not plan.goal:
        console.print("[dim]No data for today. Use `pm plan` or `pm add` first.[/dim]")
        return

    total = len(plan.tasks)
    done = [t for t in plan.tasks if t.status == models.TaskStatus.done]
    in_prog = [t for t in plan.tasks if t.status == models.TaskStatus.in_progress]
    blocked = [t for t in plan.tasks if t.status == models.TaskStatus.blocked]
    pending = [t for t in plan.tasks if t.status == models.TaskStatus.pending]

    total_sec = sum(t.total_sec for t in plan.tasks)
    done_sec = sum(t.total_sec for t in done)

    pct = (len(done) / total * 100) if total else 0

    # Header
    console.print(Panel(
        f"[bold]{plan.goal or '(no goal set)'}[/bold]",
        title=f"📊 Summary — {today.isoformat()}",
        border_style="cyan",
    ))

    # Completion bar
    bar_len = 30
    filled = int(bar_len * pct / 100)
    bar = "█" * filled + "░" * (bar_len - filled)
    console.print(f"  Completion: [{bar}] {pct:.0f}%  ({len(done)}/{total})\n")

    # Stats table
    table = Table.grid(padding=(0, 3))
    table.add_row("[green]Done[/green]", str(len(done)), _fmt_sec(done_sec))
    if in_prog:
        ip_sec = sum(t.total_sec for t in in_prog)
        table.add_row("[yellow]In progress[/yellow]", str(len(in_prog)), _fmt_sec(ip_sec))
    if blocked:
        table.add_row("[red]Blocked[/red]", str(len(blocked)), "")
    if pending:
        table.add_row("[dim]Pending[/dim]", str(len(pending)), "")
    table.add_row("[bold]Total time[/bold]", "", f"[bold]{_fmt_sec(total_sec)}[/bold]")
    console.print(table)

    # Task details
    if done:
        console.print("\n[green bold]Completed:[/green bold]")
        for t in done:
            console.print(f"  ✓ {t.title}  [dim]{_fmt_sec(t.total_sec)}[/dim]")


def show_report(period: str = "week"):
    """Weekly or monthly aggregate report across days."""
    today = date.today()

    if period == "month":
        start = today.replace(day=1)
        title = f"📈 Monthly Report — {today.strftime('%Y-%m')}"
    else:
        start = today - timedelta(days=today.weekday())  # Monday
        title = f"📈 Weekly Report — {start.isoformat()} to {today.isoformat()}"

    all_days = storage.load_all_days()

    # Filter to period
    period_days: dict[str, models.DayPlan] = {}
    d = start
    while d <= today:
        key = d.isoformat()
        if key in all_days:
            period_days[key] = all_days[key]
        d += timedelta(days=1)

    if not period_days:
        console.print(f"[dim]No data for this {period}.[/dim]")
        return

    console.print(Panel(title, border_style="cyan"))

    # Day-by-day table
    table = Table(title="Day-by-Day Breakdown")
    table.add_column("Date", style="bold")
    table.add_column("Goal")
    table.add_column("Tasks", justify="center")
    table.add_column("Done", justify="center")
    table.add_column("Rate", justify="center")
    table.add_column("Time", justify="right")

    total_tasks = 0
    total_done = 0
    total_sec = 0.0

    for day_key in sorted(period_days.keys()):
        plan = period_days[day_key]
        n_tasks = len(plan.tasks)
        n_done = sum(1 for t in plan.tasks if t.status == models.TaskStatus.done)
        day_sec = sum(t.total_sec for t in plan.tasks)

        total_tasks += n_tasks
        total_done += n_done
        total_sec += day_sec

        rate = f"{n_done/n_tasks*100:.0f}%" if n_tasks else "—"
        goal_str = (plan.goal[:30] + "…") if len(plan.goal) > 30 else plan.goal or "—"

        table.add_row(day_key, goal_str, str(n_tasks), str(n_done), rate, _fmt_sec(day_sec))

    console.print(table)

    # Summary
    overall_rate = (total_done / total_tasks * 100) if total_tasks else 0
    console.print(f"\n  [bold]Period totals:[/bold]")
    console.print(f"    Days active: {len(period_days)}")
    console.print(f"    Tasks: {total_done}/{total_tasks} done ({overall_rate:.0f}%)")
    console.print(f"    Total time: {_fmt_sec(total_sec)}")


def _fmt_sec(sec: float) -> str:
    h = int(sec) // 3600
    m = (int(sec) % 3600) // 60
    if h:
        return f"{h}h{m:02d}m"
    return f"{m}m"
