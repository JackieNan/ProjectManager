"""Analog clock skin — ASCII circular clock face with rotating hand."""

import math
from rich.text import Text
from rich.panel import Panel

from . import BaseSkin

RADIUS = 8
SIZE = RADIUS * 2 + 1


class AnalogClockSkin(BaseSkin):
    name = "analog_clock"
    description = "ASCII circular clock with rotating second hand"

    def render(self, elapsed_sec: float, status: str, task_title: str):
        grid = [[" " for _ in range(SIZE * 2)] for _ in range(SIZE)]

        # Draw circle
        for angle_deg in range(360):
            a = math.radians(angle_deg)
            y = RADIUS - int(round(RADIUS * math.cos(a)))
            x = RADIUS + int(round(RADIUS * math.sin(a)))
            grid[y][x * 2] = "·"

        # 12 hour markers
        for h in range(12):
            a = math.radians(h * 30)
            y = RADIUS - int(round((RADIUS - 1) * math.cos(a)))
            x = RADIUS + int(round((RADIUS - 1) * math.sin(a)))
            grid[y][x * 2] = "●"

        # Center
        grid[RADIUS][RADIUS * 2] = "+"

        # Second hand
        sec_angle = math.radians((elapsed_sec % 60) * 6)
        for r in range(1, RADIUS - 1):
            y = RADIUS - int(round(r * math.cos(sec_angle)))
            x = RADIUS + int(round(r * math.sin(sec_angle)))
            if 0 <= y < SIZE and 0 <= x * 2 < SIZE * 2:
                grid[y][x * 2] = "•"

        # Minute hand (shorter)
        min_angle = math.radians((elapsed_sec / 60 % 60) * 6)
        for r in range(1, RADIUS - 3):
            y = RADIUS - int(round(r * math.cos(min_angle)))
            x = RADIUS + int(round(r * math.sin(min_angle)))
            if 0 <= y < SIZE and 0 <= x * 2 < SIZE * 2:
                grid[y][x * 2] = "█"

        clock_str = "\n".join("".join(row) for row in grid)

        h = int(elapsed_sec) // 3600
        m = (int(elapsed_sec) % 3600) // 60
        s = int(elapsed_sec) % 60
        digital = f"{h:02d}:{m:02d}:{s:02d}"

        status_color = {"running": "green", "paused": "yellow", "stopped": "red"}.get(status, "white")
        title = f"[{status_color}]{status.upper()}[/{status_color}]  {task_title}"

        body = Text(clock_str + f"\n\n        {digital}", style="cyan")
        return Panel(body, title=title, border_style=status_color)
