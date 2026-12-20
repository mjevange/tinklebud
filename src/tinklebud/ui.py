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

    def step(self, text: str) -> None:
        """A bright line for something slow that's happening now."""
        self.say(self._c("1;36", f"  ⬇ {text}"))

    def download(self, label: str):
        """A progress callback for firmware.fetch: '⬇ label  2.3 / 4.9 MB' updating in place."""
        live = self.color  # only redraw in place at a real terminal
        last = [-1.0]

        def show(done: int, total: int, finished: bool) -> None:
            mb = done / 1e6
            if not finished and live and mb - last[0] < 0.2:
                return
            last[0] = mb
            amount = f"{mb:.1f} / {total / 1e6:.1f} MB" if total else f"{mb:.1f} MB"
            line = self._c("1;36", f"  ⬇ {label}  {amount}") + (self._c("32", "  ✓") if finished else "")
            if live:
                self.out.write("\r\033[K" + line + ("\n" if finished else ""))
                self.out.flush()
            elif finished:
                self.say(line)
        return show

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
            import readline  # noqa: F401  (arrow keys and editing in typed answers)
        except ImportError:
            pass
        try:
            return input(prompt)
        except EOFError:
            raise Quit() from None
        except KeyboardInterrupt:
            self.say()
            raise Quit() from None

    def menu(self, title: str, options: list, default: int = 1) -> int:
        """Numbered choice; returns the 0-based index. Arrow keys where possible.

        ``options`` are labels, or (label, description) pairs.
        """
        if self._answers is None and _can_use_keys():
            try:
                return self._key_menu(title, options, default)
            except (OSError, ValueError):
                pass  # not a usable terminal after all: fall back to typing a number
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

    def _key_menu(self, title: str, options: list, default: int) -> int:
        items = [(o if isinstance(o, tuple) else (o, "")) for o in options]
        cur = default - 1
        self.say()
        self.say(self._c("1", title))

        drawn = [0]  # rows drawn last time, so a redraw moves back exactly that far

        def draw(first: bool) -> None:
            rows = menu_rows(items, cur, _term_width())
            styled = []
            for kind, text in rows:
                style = {"current": "1;32", "desc": "2", "hint": "2"}.get(kind)
                styled.append(self._c(style, text) if style else text)
            if not first and drawn[0]:
                self.out.write(f"\033[{drawn[0]}A")
            self.out.write("\r\033[J")            # clear from here down, then redraw
            for line in styled:
                self.out.write(line + "\n")
            self.out.flush()
            drawn[0] = len(styled)

        draw(True)
        with _raw_terminal() as read_key:
            while True:
                key = read_key()
                action, cur = menu_key(key, cur, len(items))
                if action == "quit":
                    raise Quit()
                if action == "choose":
                    draw(False)
                    return cur
                draw(False)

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


def _term_width() -> int:
    import shutil as _sh
    return max(20, _sh.get_terminal_size((80, 24)).columns)


def menu_rows(items: list, cur: int, width: int) -> list:
    """[(kind, text)] screen rows for an arrow menu, wrapped so no row is wider than the
    terminal: the redraw relies on one list entry being exactly one screen row."""
    import textwrap
    rows = []
    for i, (label, desc) in enumerate(items):
        head = f" › {i + 1}. " if i == cur else f"   {i + 1}. "
        wrapped = textwrap.wrap(label, width - len(head) - 1) or [""]
        rows.append(("current" if i == cur else "label", head + wrapped[0]))
        rows += [("current" if i == cur else "label", " " * len(head) + w) for w in wrapped[1:]]
        if desc:
            rows += [("desc", "       " + w) for w in textwrap.wrap(desc, width - 8)]
    hint = "↑/↓ to move, Enter to choose, a number to jump, q to quit"
    rows += [("hint", "   " + w) for w in textwrap.wrap(hint, width - 4)]
    return rows


def menu_key(key: str, cur: int, n: int) -> tuple:
    """(action, new index) for a key in an arrow menu: action is move, choose or quit."""
    if key in ("\x1b[A", "k"):
        return "move", (cur - 1) % n
    if key in ("\x1b[B", "j"):
        return "move", (cur + 1) % n
    if key in ("\r", "\n"):
        return "choose", cur
    if key in ("q", "Q", "\x03", "\x04"):
        return "quit", cur
    if key.isdigit() and 1 <= int(key) <= n:
        return ("choose" if n <= 9 else "move"), int(key) - 1
    return "move", cur


def _can_use_keys() -> bool:
    if os.environ.get("TINKLEBUD_NO_ARROWS"):
        return False
    try:
        import termios  # noqa: F401
        import tty  # noqa: F401
    except ImportError:
        return False
    return sys.stdin.isatty() and sys.stdout.isatty()


class _raw_terminal:
    """Context manager: read single keypresses (arrow keys as escape sequences)."""

    def __enter__(self):
        import termios
        import tty
        self.fd = sys.stdin.fileno()
        self.saved = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        print("\033[?25l", end="", flush=True)  # hide the cursor

        def read_key() -> str:
            ch = os.read(self.fd, 1).decode(errors="ignore")
            if ch == "\x1b":
                ch += os.read(self.fd, 2).decode(errors="ignore")
            return ch
        return read_key

    def __exit__(self, *exc):
        import termios
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)
        print("\033[?25h", end="", flush=True)  # show the cursor again
        return False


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
