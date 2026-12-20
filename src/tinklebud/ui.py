"""Small terminal UI for the wizard: menus, questions, colour. Standard library only.

Everything goes through a UI object whose input and output can be swapped, so the wizard is
tested with scripted answers.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BANNER = r"""
 _____   ___   _  _   _  __  _         ___   _   _   ___
|_   _| |_ _| | \| | | |/ / | |  ___  | _ ) | | | | |   \
  | |    | |  | .` | | ' <  | | / -_) | _ \ | |_| | | |) |
  |_|   |___| |_|\_| |_|\_\ |_| \___| |___/  \___/  |___/
"""


class Quit(Exception):
    """The user chose to quit."""


class UI:
    def __init__(self, answers=None, out=None, color=None):
        self._answers = iter(answers) if answers is not None else None
        self.out = out or sys.stdout
        if color is None:
            color = (self._answers is None and hasattr(self.out, "isatty") and self.out.isatty()
                     and not os.environ.get("NO_COLOR"))
        self.color = color

    # --- output ---------------------------------------------------------------------------

    def _c(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.color else text

    def say(self, text: str = "") -> None:
        print(text, file=self.out)

    def heading(self, text: str) -> None:
        self.say()
        self.say(self._c("1;36", f"== {text} =="))

    def ok(self, text: str) -> None:
        self.say(self._c("32", f"  ✓ {text}"))

    def warn(self, text: str) -> None:
        self.say(self._c("33", f"  ! {text}"))

    def note(self, text: str) -> None:
        self.say(self._c("2", f"  {text}"))

    def banner(self, subtitle: str = "") -> None:
        self.say(self._c("1;35", BANNER.rstrip("\n")))
        if subtitle:
            self.say(self._c("2", f"  {subtitle}"))

    # --- input ----------------------------------------------------------------------------

    def ask(self, prompt: str) -> str:
        if self._answers is not None:
            try:
                answer = next(self._answers)
            except StopIteration:
                raise Quit("ran out of scripted answers") from None
            self.say(f"{prompt}{answer}")
            return answer
        try:
            return input(prompt)
        except EOFError:
            raise Quit() from None

    def menu(self, title: str, options: list, default: int = 1) -> int:
        """Numbered choice; returns the 0-based index. Enter = default, q = quit.

        ``options`` are labels, or (label, description) pairs.
        """
        self.say()
        self.say(self._c("1", title))
        for i, opt in enumerate(options, 1):
            label, desc = (opt if isinstance(opt, tuple) else (opt, ""))
            mark = self._c("1;32", "›") if i == default else " "
            self.say(f" {mark} {i}. {label}")
            if desc:
                self.note(f"     {desc}")
        while True:
            raw = self.ask(f"  choose [1-{len(options)}, Enter = {default}, q = quit]: ").strip().lower()
            if raw in ("q", "quit", "exit"):
                raise Quit()
            if not raw:
                return default - 1
            if raw.isdigit() and 1 <= int(raw) <= len(options):
                return int(raw) - 1
            self.warn("pick one of the numbers")

    def yes_no(self, question: str, default: bool = True) -> bool:
        hint = "Y/n" if default else "y/N"
        while True:
            raw = self.ask(f"{question} [{hint}]: ").strip().lower()
            if raw in ("q", "quit"):
                raise Quit()
            if not raw:
                return default
            if raw in ("y", "yes"):
                return True
            if raw in ("n", "no"):
                return False
            self.warn("answer y or n")

    def text(self, question: str, default: str | None = None, required: bool = True) -> str:
        hint = f" [{default}]" if default else ""
        while True:
            raw = self.ask(f"{question}{hint}: ").strip()
            if raw.lower() in ("q", "quit") and not default:
                raise Quit()
            if raw:
                return raw
            if default is not None:
                return default
            if not required:
                return ""
            self.warn("please type an answer")

    def path(self, question: str, must_exist: bool = True) -> Path:
        _enable_path_completion(self)
        while True:
            raw = self.text(question)
            p = Path(raw.strip("'\"")).expanduser()
            if not must_exist or p.exists():
                return p
            self.warn(f"{p} doesn't exist")


def _enable_path_completion(ui: UI) -> None:
    """Tab completion of file paths, when typing at a real terminal with readline."""
    if ui._answers is not None:
        return
    try:
        import glob
        import readline
    except ImportError:
        return

    def complete(text, state):
        hits = [h + ("/" if os.path.isdir(h) else "") for h in glob.glob(os.path.expanduser(text) + "*")]
        return hits[state] if state < len(hits) else None

    readline.set_completer_delims(" \t\n;")
    readline.set_completer(complete)
    readline.parse_and_bind("tab: complete")
