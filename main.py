#!/usr/bin/env python3
"""
greed — Gather Relevant Evidence for Extended Dialogue
Collects project documentation into a single context file for LLMs.
"""

import argparse
import fnmatch
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Error: PyYAML not installed. Run: uv add pyyaml", file=sys.stderr)
    sys.exit(1)


def get_repo_root() -> Path:
    """Directory where greed itself is installed."""
    return Path(__file__).resolve().parent


def find_config() -> Path:
    """
    Resolution order:
      1. ~/.config/greed/projects.yaml   (user config, preferred, never in git)
      2. <greed_repo>/projects.yaml      (local fallback for dev)
    """
    user_config = Path.home() / ".config/greed/projects.yaml"
    if user_config.exists():
        return user_config

    repo_config = get_repo_root() / "projects.yaml"
    if repo_config.exists():
        return repo_config

    print("Error: No projects.yaml found.", file=sys.stderr)
    print("", file=sys.stderr)
    print("Searched:", file=sys.stderr)
    print(f"  1. {user_config}", file=sys.stderr)
    print(f"  2. {repo_config}", file=sys.stderr)
    print("", file=sys.stderr)
    print("To get started:", file=sys.stderr)
    print("  mkdir -p ~/.config/greed", file=sys.stderr)
    print("  cp projects.yaml.example ~/.config/greed/projects.yaml", file=sys.stderr)
    print("  # Edit the file to match your machine's paths", file=sys.stderr)
    sys.exit(1)


def load_config(path: Path):
    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f)
    except yaml.YAMLError as e:
        print(f"Error parsing {path}: {e}", file=sys.stderr)
        sys.exit(1)


def is_excluded(path: Path, patterns: list, root: Path) -> bool:
    rel = path.relative_to(root).as_posix()
    for pat in patterns:
        if pat.endswith("/**"):
            prefix = pat[:-3]
            if rel == prefix or rel.startswith(prefix + "/"):
                return True
        elif pat.startswith("**/"):
            if pat[3:] in rel.split("/"):
                return True
        elif fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(path.name, pat):
            return True
    return False


def collect_files(cfg: dict):
    root_raw = cfg.get("root")
    if not root_raw:
        print("Error: Project config missing 'root' field.", file=sys.stderr)
        sys.exit(1)

    root = Path(root_raw).expanduser().resolve()

    if not root.exists():
        print(f"Error: Project root does not exist:\n  {root}", file=sys.stderr)
        sys.exit(1)
    if not root.is_dir():
        print(f"Error: Project root is not a directory:\n  {root}", file=sys.stderr)
        sys.exit(1)

    strategy = cfg.get("strategy", "auto")
    exclude = cfg.get("exclude", [])
    priority = cfg.get("priority", [])

    files = []
    if strategy == "auto":
        files = [
            f for f in root.rglob("*.md")
            if f.is_file() and not is_excluded(f, exclude, root)
        ]
    else:
        for pat in cfg.get("include", []):
            for f in root.glob(pat):
                if f.is_file() and not is_excluded(f, exclude, root):
                    files.append(f)

    # Deduplicate
    seen = set()
    unique = []
    for f in files:
        if f not in seen:
            seen.add(f)
            unique.append(f)

    def sort_key(f: Path):
        rel = f.relative_to(root).as_posix()
        for i, pat in enumerate(priority):
            if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(f.name, pat):
                return (i, rel)
        return (9999, rel)

    unique.sort(key=sort_key)
    return unique, root


def dump(files: list[Path], root: Path, title: str, out_path: Path):
    with open(out_path, "w", encoding="utf-8") as out:
        out.write(f"=== {title} ===\n")
        out.write(f"Generated: {datetime.now().isoformat()}\n")
        out.write(f"Source: {root}\n")
        out.write(f"Files: {len(files)}\n")
        out.write("=================================\n")

        for f in files:
            rel = f.relative_to(root).as_posix()
            out.write(f"\n\n========================================\n")
            out.write(f"FILE: {rel}\n")
            out.write("========================================\n")
            try:
                out.write(f.read_text(encoding="utf-8"))
            except Exception as e:
                out.write(f"[Error reading file: {e}]\n")

        out.write("\n\n=== END OF CONTEXT DUMP ===\n")

    size = out_path.stat().st_size
    lines = sum(1 for _ in open(out_path, encoding="utf-8"))
    human = f"{size/1024:.1f} KB" if size >= 1024 else f"{size} B"

    print(f"✓ {title}")
    print(f"  Files: {len(files)}")
    print(f"  Lines: {lines}")
    print(f"  Size:  {human}")
    print(f"  Output: {out_path}")

    # Clipboard
    try:
        path_str = str(out_path)
        if os.environ.get("WAYLAND_DISPLAY"):
            subprocess.run(["wl-copy"], input=path_str.encode(), check=False)
        elif os.environ.get("DISPLAY"):
            subprocess.run(["xclip", "-selection", "clipboard"], input=path_str.encode(), check=False)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=path_str.encode(), check=False)
    except Exception:
        pass


def list_projects(config: dict):
    projects = config.get("projects", {})
    if not projects:
        print("No projects configured.")
        return
    print("Available projects:")
    for k, v in projects.items():
        title = v.get("title", k)
        root = v.get("root", "?")
        print(f"  {k:<15} → {title:<20}  {root}")


def main():
    parser = argparse.ArgumentParser(
        description="greed — Gather project context for LLM consumption",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  greed mcds              Dump context for 'mcds' project
  greed oschip -o out.txt Dump to specific file
  greed --list            List all configured projects
        """
    )
    parser.add_argument("project", nargs="?", help="Project name from config")
    parser.add_argument("-o", "--output", help="Output file path")
    parser.add_argument("-l", "--list", action="store_true", help="List configured projects")
    parser.add_argument("-c", "--config", help="Path to custom projects.yaml")
    args = parser.parse_args()

    if args.config:
        config_path = Path(args.config).expanduser().resolve()
        if not config_path.exists():
            print(f"Error: Config not found: {config_path}", file=sys.stderr)
            sys.exit(1)
    else:
        config_path = find_config()

    config = load_config(config_path)

    if args.list or not args.project:
        list_projects(config)
        return

    projects = config.get("projects", {})
    if args.project not in projects:
        print(f"Error: Unknown project: '{args.project}'", file=sys.stderr)
        print()
        list_projects(config)
        sys.exit(1)

    proj = projects[args.project]
    out = Path(args.output).expanduser().resolve() if args.output else Path(
        f"/tmp/context-{args.project}-{datetime.now():%Y%m%d-%H%M%S}.txt"
    )

    files, root = collect_files(proj)
    if not files:
        print(f"Warning: No files collected for '{args.project}'.", file=sys.stderr)
        print(f"  Root: {root}", file=sys.stderr)
        print("  Check your exclude patterns and root path.", file=sys.stderr)
        sys.exit(1)

    dump(files, root, proj.get("title", args.project), out)


if __name__ == "__main__":
    main()