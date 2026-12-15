"""RetroTINK profile container (.rt4 / .rt6).

A profile is a 128-byte header followed by the settings body:

* bytes 0..11   magic ``RT4K Profile``
* bytes 32..33  CRC-16/XMODEM of the body, little-endian
* other header bytes are kept verbatim (they hold device scratch data)
* bytes 128..   the body; every setting offset in the settings map is relative to it

The 6X CE writes the same container as the RetroTINK-4K (both .rt4 and .rt6).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

HEADER_SIZE = 128
MAGIC = b"RT4K Profile"
CRC_OFFSET = 0x20
PROFILE_EXTENSIONS = (".rt4", ".rt6")


class ProfileError(ValueError):
    """Raised when bytes are not a RetroTINK profile."""


def crc16_xmodem(data: bytes) -> int:
    """CRC-16/XMODEM: poly 0x1021, init 0, no reflection, no final xor."""
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


@dataclass
class Profile:
    header: bytearray
    body: bytearray

    @classmethod
    def parse(cls, data: bytes) -> "Profile":
        if len(data) <= HEADER_SIZE or not data.startswith(MAGIC):
            raise ProfileError("not a RetroTINK profile (missing 'RT4K Profile' header)")
        return cls(bytearray(data[:HEADER_SIZE]), bytearray(data[HEADER_SIZE:]))

    @classmethod
    def load(cls, path: str | Path) -> "Profile":
        return cls.parse(Path(path).read_bytes())

    @property
    def stored_crc(self) -> int:
        return int.from_bytes(self.header[CRC_OFFSET:CRC_OFFSET + 2], "little")

    @property
    def computed_crc(self) -> int:
        return crc16_xmodem(self.body)

    @property
    def crc_ok(self) -> bool:
        return self.stored_crc == self.computed_crc

    def to_bytes(self) -> bytes:
        """Serialise with a freshly computed CRC; other header bytes are left as they came."""
        header = bytearray(self.header)
        header[CRC_OFFSET:CRC_OFFSET + 2] = self.computed_crc.to_bytes(2, "little")
        return bytes(header) + bytes(self.body)

    def copy(self) -> "Profile":
        return Profile(bytearray(self.header), bytearray(self.body))


def is_profile_path(path: str | Path) -> bool:
    p = Path(path)
    return p.suffix.lower() in PROFILE_EXTENSIONS and not p.name.startswith("._")
