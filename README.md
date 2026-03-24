# pm — Terminal Project Manager

A keyboard-driven CLI for daily task planning, time tracking, and multi-project management — all inside your terminal.

```
┌──────────── Board - 2026-03-24 ─────────────────────────────────────────┐
│ ┌─── my-api ───┐  ┌── frontend ──┐  ┌── docs ──────┐                   │
│ │ Goal: ship v2 │  │ Goal: dark   │  │ Goal: update │                   │
│ │               │  │   mode       │  │   guides     │                   │
│ │ > t1 ● auth   │  │   t1 ○ nav   │  │   t1 ✓ intro │                   │
│ │   t2 ○ tests  │  │   t2 ○ theme │  │   t2 ○ api   │                   │
│ │   t3 ✗ deploy │  │              │  │              │                   │
│ │   1/3 done    │  │   0/2 done   │  │   1/2 done   │                   │
│ └───────────────┘  └──────────────┘  └──────────────┘                   │
└─────────────────────────────────────────────────────────────────────────┘
  [hjkl] navigate  [HJKL] move  [a]dd  [d]one  [s]tart  [q]uit
```

## Features

- **Interactive Kanban Board** — Navigate across projects and tasks with vim-style keys
- **Real-time Timer** — Start a focus timer on any task with pause/resume and live display
- **Multiple Timer Skins** — ASCII clock, analog clock, progress bar, or minimal spinner
- **Daily Planning** — Set goals and organize tasks each day
- **Time Tracking** — Automatic per-task time logging with pause/resume support
- **Reports & Dashboard** — Weekly/monthly summaries, completion rates, and cross-project overview
- **Reorderable** — Move tasks up/down and projects left/right with `HJKL`
- **Zero Config** — JSON-based storage, no database needed

## Install

```bash
pip install -e .
```

Requires Python 3.10+.

## Quick Start

```bash
# Initialize in your project directory
pm init
pm register my-project

# Plan your day
pm goal "Ship authentication module"
pm add "Write login endpoint"
pm add "Add JWT middleware"
pm add "Write integration tests"

# Start working
pm start t1          # launches a focus timer
pm done t1           # mark complete

# View everything
pm board             # interactive kanban (or just `pm`)
pm summary           # today's progress
pm report --week     # weekly stats
```

## Board Shortcuts

| Key | Action |
|-----|--------|
| `h` `j` `k` `l` / arrows | Navigate projects & tasks |
| `H` `J` `K` `L` | Move (reorder) projects & tasks |
| `a` | Add task |
| `g` | Set/edit goal |
| `d` | Mark done |
| `u` | Undo done |
| `s` | Start timer |
| `b` | Block task |
| `r` | Restore blocked |
| `x` | Delete task |
| `X` | Unregister project |
| `n` | New project |
| `q` | Quit |

## Timer Shortcuts

| Key | Action |
|-----|--------|
| `p` | Pause |
| `r` | Resume |
| `d` | Done & exit |
| `q` | Quit |

## Timer Skins

Switch skins with `pm skin <name>`:

| Skin | Description |
|------|-------------|
| `ascii_clock` | Large pyfiglet digits (default) |
| `analog_clock` | ASCII circular clock with rotating hands |
| `progress_bar` | Progress bar with ETA |
| `minimal` | Animated spinner + digital time |

## Commands

| Command | Description |
|---------|-------------|
| `pm` / `pm board` | Interactive kanban board |
| `pm plan` | Guided daily planning |
| `pm init` | Initialize project in current directory |
| `pm register [name]` | Register project globally |
| `pm add "title"` | Add a task |
| `pm goal "text"` | Set today's goal |
| `pm ls [--all]` | List tasks |
| `pm start <id>` | Start focus timer |
| `pm done [id]` | Mark task done |
| `pm pause` / `pm resume` | Pause/resume timer |
| `pm summary` | Today's summary |
| `pm report [--week\|--month]` | Period report |
| `pm dashboard` | Cross-project overview |
| `pm skin [name]` | List or switch timer skins |

## How It Works

Each project stores tasks in `.pm/tasks.json` (keyed by date). A global config at `~/.pm/config.json` tracks registered projects. Everything is plain JSON — easy to back up, sync, or inspect.

## Tech Stack

[Typer](https://typer.tiangolo.com/) + [Rich](https://rich.readthedocs.io/) + [Pydantic](https://docs.pydantic.dev/) + [pyfiglet](https://github.com/pwaller/pyfiglet)

## License

MIT
