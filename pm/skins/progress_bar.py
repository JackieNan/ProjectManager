"""Progress bar skin — Rich progress bar + digital time."""

from rich.text import Text
from rich.panel import Panel
from rich.progress_bar import ProgressBar
from rich.table import Table

from . import BaseSkin


class ProgressBarSkin(BaseSkin):
    name = "progress_bar"
    description = "Progress bar + digital time (uses estimated duration)"

    def render(self, elapsed_sec: float, status: str, task_title: str,
               estimated_sec: float = 3600):
        h = int(elapsed_sec) // 3600
        m = (int(elapsed_sec) % 3600) // 60
        s = int(elapsed_sec) % 60
        time_str = f"{h:02d}:{m:02d}:{s:02d}"

        pct = min(elapsed_sec / max(estimated_sec, 1), 1.0)
        bar = ProgressBar(total=100, completed=pct * 100, width=40)

        est_h = int(estimated_sec) // 3600
        est_m = (int(estimated_sec) % 3600) // 60
        est_s = int(estimated_sec) % 60
        est_str = f"{est_h:02d}:{est_m:02d}:{est_s:02d}"

        tbl = Table.grid(padding=(1, 2))
        tbl.add_row(Text(time_str, style="bold white on blue"), Text(f" / {est_str}", style="dim"))
        tbl.add_row(bar)
        tbl.add_row(Text(f"{pct*100:.0f}%", style="bold"))

        status_color = {"running": "green", "paused": "yellow", "stopped": "red"}.get(status, "white")
        title = f"[{status_color}]{status.upper()}[/{status_color}]  {task_title}"
        return Panel(tbl, title=title, border_style=status_color)
