"""Show the risk check stopping `rm -rf ~`, using the real commands.

    python tools/demo.py              print the transcript
    python tools/demo.py --gif PATH   also render it as an animated GIF (needs Pillow, a development tool)

Every output line comes from running `pharaohs` in this checkout when the script runs. The edits: the assess
output is cut after its reasons, comment lines (starting with #) are added between the steps, and the hook's JSON
answer is shown as its `permissionDecision` and `permissionDecisionReason` only (`hookEventName` is dropped).
Any command that exits non-zero stops the script, so a crash is never shown as an allowed command.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "site" / "src" / "og" / "geist-mono-wght400.ttf"

# Colours from site/DESIGN.md (dark theme). Red is kept for critical risk and a refusal, as on the site.
GROUND = (20, 19, 16)
INK = (239, 233, 221)
INK_2 = (170, 161, 147)
RED = (238, 147, 120)


def run(args: list[str], stdin: str = "") -> str:
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "pharaohs", *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=ROOT,
        check=False,
    )
    if done.returncode != 0:
        raise SystemExit(f"pharaohs {' '.join(args)} exited {done.returncode}: {done.stderr.strip()}")
    return done.stdout


def steps() -> list[tuple[str, list[str]]]:
    """Each step is a command line and the output lines to show under it."""
    assess = run(["assess", "--text", "rm -rf ~", "--human"]).splitlines()
    cut = assess.index("Required controls:")
    controls = len(assess) - cut - 1
    assess = [*assess[:cut], f"Required controls: {controls} (list cut here)"]

    def hook(command: str) -> list[str]:
        payload = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}})
        out = run(["hook", "claude-code", "pre-tool-use"], payload).strip()
        if not out:
            return ["# no output: the command is allowed"]
        answer = json.loads(out)["hookSpecificOutput"]
        reason = answer["permissionDecisionReason"]
        return [
            f'"permissionDecision": "{answer["permissionDecision"]}"',
            '"permissionDecisionReason":',
            f'  "{reason}"',
        ]

    pipe = "| pharaohs hook claude-code pre-tool-use"
    return [
        ('pharaohs assess --text "rm -rf ~" --human', assess),
        ("# the agent tries it; Claude Code asks the Pharaohs hook first", []),
        (f'echo \'{{..."command":"rm -rf ~"}}\' {pipe}', hook("rm -rf ~")),
        (f'echo \'{{..."command":"ls -la"}}\' {pipe}', hook("ls -la")),
    ]


def colour(line: str) -> tuple[int, int, int]:
    if line.startswith("#"):
        return INK_2
    if "CRITICAL" in line or '"deny"' in line:
        return RED
    return INK


def wrap(line: str, width: int) -> list[str]:
    out = []
    while len(line) > width:
        cut = line.rfind(" ", 0, width)
        cut = cut if cut > width // 2 else width
        out.append(line[:cut])
        line = "  " + line[cut:].lstrip()
    return [*out, line]


def render_gif(path: Path) -> None:
    # Pillow is a development tool only; the package stays dependency-free. Loaded by name so that type checking
    # does not need it installed.
    Image = importlib.import_module("PIL.Image")
    ImageDraw = importlib.import_module("PIL.ImageDraw")
    ImageFont = importlib.import_module("PIL.ImageFont")

    size, pad, cols, rows = 17, 28, 84, 21
    font = ImageFont.truetype(str(FONT), size)
    cell_w = font.getlength("M")
    line_h = int(size * 1.5)
    width, height = int(pad * 2 + cell_w * cols), pad * 2 + line_h * rows

    screen: list[tuple[str, tuple[int, int, int]]] = []
    frames: list[Any] = []
    durations: list[int] = []

    def snap(ms: int, typing: str | None = None) -> None:
        image = Image.new("RGB", (width, height), GROUND)
        draw = ImageDraw.Draw(image)
        lines = [*screen, *([(typing, INK)] if typing is not None else [])][-rows:]
        for i, (text, fill) in enumerate(lines):
            draw.text((pad, pad + i * line_h), text, font=font, fill=fill)
        frames.append(image.quantize(colors=16, method=Image.Quantize.MEDIANCUT))
        durations.append(ms)

    snap(600)
    for command, output in steps():
        prompt = "$ " if not command.startswith("#") else ""
        typed = prompt + command
        if command.startswith("#"):
            screen.extend((part, INK_2) for part in wrap(typed, cols))
            snap(900)
            continue
        for end in range(len(prompt), len(typed) + 1, 4):
            snap(35, typed[:end])
        screen.extend((part, INK) for part in wrap(typed, cols))
        snap(350)
        for line in output:
            screen.extend((part, colour(line)) for part in wrap(line, cols))
        screen.append(("", INK))
        snap(1800)
    durations[-1] = 4000
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gif", type=Path, help="write an animated GIF to this path")
    args = parser.parse_args(argv)
    for command, output in steps():
        print(command if command.startswith("#") else f"$ {command}")
        for line in output:
            print(line)
        print()
    if args.gif:
        render_gif(args.gif)
        print(f"demo: wrote {args.gif} ({args.gif.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
