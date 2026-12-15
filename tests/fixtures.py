"""Synthetic profiles built in code, so no real profile files ship with the repo."""

from tinklebud.profile import HEADER_SIZE, MAGIC, Profile

BODY_SIZE = 22876  # body size written by current RT4K / 6X CE firmware


def make_profile(body_size: int = BODY_SIZE, fill: int = 0) -> Profile:
    header = bytearray(HEADER_SIZE)
    header[: len(MAGIC)] = MAGIC
    p = Profile(header, bytearray([fill]) * body_size)
    return Profile.parse(p.to_bytes())
