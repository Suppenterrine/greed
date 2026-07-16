# greed

> **G**ather **R**elevant **E**vidence for **E**xtended **D**ialogue

`greed` collects documentation from heterogeneous projects and dumps it into a single text file — perfect for feeding context into LLMs.

## Why?

You work across multiple projects. Each has docs scattered in `reference/`, `research/`, `docs/`, etc. Before asking an AI for help, you need to paste all that context. `greed` does it in one command.

## Install

Requires [uv](https://docs.astral.sh/uv/) and Python 3.10+.

```bash
git clone https://github.com/YOURNAME/greed.git
cd greed
uv sync
```

### Fish shell (recommended)
Add to `~/.config/fish/config.fish`:

```fish
set -gx GREED_REPO /absolute/path/to/greed
```

Then copy `~/.config/fish/functions/greed.fish` from the repo (or create it yourself calling `uv run --project $GREED_REPO ...`).

### Configure
```bash
mkdir -p ~/.config/greed
cp projects.yaml.example ~/.config/greed/projects.yaml
# Edit ~/.config/greed/projects.yaml to point to your projects

greed looks for config in this order:

    ~/.config/greed/projects.yaml (preferred, private, never committed)
    <greed_repo>/projects.yaml (fallback for development)
```

### Usage
```bash
greed --list          # Show configured projects
greed myproject       # Dump context to /tmp/context-myproject-*.txt
greed myproject -o out.txt
```

## How it works

    Reads ~/.config/greed/projects.yaml
    For the requested project, walks the root directory
    Collects all .md files (respecting exclude globs)
    Sorts by priority (declared files first, rest alphabetically)
    Writes a single text file with FILE: <name> headers

### Project YAML Format
```yaml
projects:
  myproject:
    root: /absolute/path/to/project/docs   # Required
    title: "Display Name"                  # Optional
    strategy: auto                         # auto = all *.md, manual = explicit include
    exclude:                             # Glob patterns to skip
      - archive/**
      - node_modules/**
    priority:                            # Order matters
      - NORTHSTAR.md
      - reference/*.md
      - research/*.md
```

### License
MIT

## 7. Deine persönliche Einrichtung (einmalig)

```bash
# 1. Config anlegen
mkdir -p ~/.config/greed
cp /home/lukas/Dokumente/Repos/greed/projects.yaml.example ~/.config/greed/projects.yaml

# 2. Anpassen (deine echten Pfade eintragen)
nano ~/.config/greed/projects.yaml

# 3. Fish-Funktion aktivieren
source ~/.config/fish/functions/greed.fish

# 4. Testen
greed --list
greed mcds