"""Minimal skin — spinner + digital time."""

from rich.text import Text
from rich.table import Table

from . import BaseSkin


class MinimalSkin(BaseSkin):
    name = "minimal"
    description = "Spinner + digital time, lightest weight"

    _frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def render(self, elapsed_sec: float, status: str, task_title: str):
        h = int(elapsed_sec) // 3600
        m = (int(elapsed_sec) % 3600) // 60
        s = int(elapsed_sec) % 60
        time_str = f"{h:02d}:{m:02d}:{s:02d}"

        idx = int(elapsed_sec * 4) % len(self._frames)
        spinner = self._frames[idx] if status == "running" else "⏸" if status == "paused" else "✓"

        tbl = Table.grid(padding=(0, 2))
        tbl.add_row(
            Text(spinner, style="bold cyan"),
            Text(time_str, style="bold white"),
            Text(f"[{status}]", style="dim"),
        )
        tbl.add_row("", Text(task_title, style="italic"), "")
        return tbl
