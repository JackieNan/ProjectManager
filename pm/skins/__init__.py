"""Timer skin base class and registry."""

from __future__ import annotations

import abc
from typing import TYPE_CHECKING

from rich.console import Console

if TYPE_CHECKING:
    from rich.console import RenderableType

from .. import storage

_REGISTRY: dict[str, type[BaseSkin]] = {}


class BaseSkin(abc.ABC):
    """Abstract base for timer skins."""

    name: str = ""
    description: str = ""

    @abc.abstractmethod
    def render(self, elapsed_sec: float, status: str, task_title: str) -> "RenderableType":
        ...

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        if cls.name:
            _REGISTRY[cls.name] = cls


def get_skin(name: str | None = None) -> BaseSkin:
    if name is None:
        cfg = storage.load_config()
        name = cfg.default_skin
    # Ensure all built-in skins are imported so they register
    from . import minimal, ascii_clock, analog_clock, progress_bar  # noqa: F401
    cls = _REGISTRY.get(name)
    if cls is None:
        # Fallback to minimal
        cls = _REGISTRY.get("minimal")
    if cls is None:
        raise RuntimeError("No skins available")
    return cls()


def list_skins():
    from . import minimal, ascii_clock, analog_clock, progress_bar  # noqa: F401
    console = Console()
    cfg = storage.load_config()
    for name, cls in sorted(_REGISTRY.items()):
        marker = " (active)" if name == cfg.default_skin else ""
        console.print(f"  [bold]{name}[/bold]{marker} — {cls.description}")


def set_skin(name: str):
    from . import minimal, ascii_clock, analog_clock, progress_bar  # noqa: F401
    console = Console()
    if name not in _REGISTRY:
        console.print(f"[red]Unknown skin '{name}'. Available:[/red]")
        list_skins()
        return
    cfg = storage.load_config()
    cfg.default_skin = name
    storage.save_config(cfg)
    console.print(f"[green]Skin set to '{name}'[/green]")
