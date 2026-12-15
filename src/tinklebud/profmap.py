"""Remote-button profile map: ``profile/prof.map`` on the SD card.

13 fixed slots of 1040 bytes, each a NUL-padded UTF-8 path relative to ``profile/``:

* slots 0..11  - the remote's numbered profile buttons 1..12
* slot 12      - the profile loaded at power-on

An empty slot is all zeros. Bytes after a path's NUL may hold leftovers from a longer path
written earlier; the device ignores them, and this module zero-fills slots it writes.
"""

from __future__ import annotations

from pathlib import Path

SLOT_SIZE = 1040
SLOTS = 13
BUTTONS = 12
POWER_ON = 12
MAP_SIZE = SLOT_SIZE * SLOTS


class ProfMapError(ValueError):
    pass


class ProfMap:
    def __init__(self, data: bytes | None = None):
        if data is None:
            data = bytes(MAP_SIZE)
        if len(data) != MAP_SIZE:
            raise ProfMapError(f"prof.map should be {MAP_SIZE} bytes, got {len(data)}")
        self.data = bytearray(data)

    @classmethod
    def load(cls, path: str | Path) -> "ProfMap":
        return cls(Path(path).read_bytes())

    def get(self, slot: int) -> str:
        self._check(slot)
        raw = bytes(self.data[slot * SLOT_SIZE:(slot + 1) * SLOT_SIZE])
        return raw.split(b"\0", 1)[0].decode("utf-8", "replace")

    def set(self, slot: int, path: str) -> None:
        self._check(slot)
        encoded = path.replace("\\", "/").encode("utf-8")
        if len(encoded) >= SLOT_SIZE:
            raise ProfMapError(f"path too long for a slot ({len(encoded)} bytes, max {SLOT_SIZE - 1})")
        if b"\0" in encoded:
            raise ProfMapError("path contains a NUL byte")
        self.data[slot * SLOT_SIZE:(slot + 1) * SLOT_SIZE] = encoded + bytes(SLOT_SIZE - len(encoded))

    def clear(self, slot: int) -> None:
        self.set(slot, "")

    def entries(self) -> list:
        """[(label, path)] for buttons 1..12 then power-on."""
        out = [(f"button {i + 1}", self.get(i)) for i in range(BUTTONS)]
        out.append(("power-on", self.get(POWER_ON)))
        return out

    def to_bytes(self) -> bytes:
        return bytes(self.data)

    @staticmethod
    def _check(slot: int) -> None:
        if not 0 <= slot < SLOTS:
            raise ProfMapError(f"slot {slot} out of range 0..{SLOTS - 1}")


def slot_for(name: str) -> int:
    """'1'..'12' -> button slot, 'power-on' -> 12."""
    if name.lower() in ("power-on", "poweron", "boot"):
        return POWER_ON
    try:
        n = int(name)
    except ValueError:
        raise ProfMapError(f"'{name}' is not a button number (1-12) or 'power-on'") from None
    if not 1 <= n <= BUTTONS:
        raise ProfMapError(f"button {n} out of range 1..{BUTTONS}")
    return n - 1
