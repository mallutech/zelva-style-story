#!/usr/bin/env python3
"""Create projects/<slug>/ from the templates.

  python scripts/new_project.py my_story
"""
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    p = KIT / "projects" / sys.argv[1]
    if p.exists():
        sys.exit(f"{p} already exists")
    for d in ("images", "keyed", "audio/lines", "build", "prompts"):
        (p / d).mkdir(parents=True, exist_ok=True)
    t = KIT / "templates"
    for name in ("script.md", "script_by_character.md", "storyboard.md", "voices.yaml"):
        shutil.copy(t / name, p / name)
    print(f"created {p}\nnext: write script.md (rules/script_formula.md), then script_by_character.md")


if __name__ == "__main__":
    main()
