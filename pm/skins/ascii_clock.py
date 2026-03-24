"""ASCII clock skin — large pyfiglet digits."""

import pyfiglet
from rich.text import Text
from rich.panel import Panel

from . import BaseSkin


class AsciiClockSkin(BaseSkin):
    name = "ascii_clock"
    description = "Large pyfiglet digits (default)"

    def render(self, elapsed_sec: float, status: str, task_title: str):
        h = int(elapsed_sec) // 3600
        m = (int(elapsed_sec) % 3600) // 60
        s = int(elapsed_sec) % 60
        time_str = f"{h:02d}:{m:02d}:{s:02d}"

        big = pyfiglet.figlet_format(time_str, font="big")

        status_color = {"running": "green", "paused": "yellow", "stopped": "red"}.get(status, "white")
        title = f"[{status_color}]{status.upper()}[/{status_color}]  {task_title}"

        return Panel(
            Text(big.rstrip(), style="bold cyan"),
            title=title,
            border_style=status_color,
        )
