"""Settings map and codecs: read and write individual settings in a profile body.

The decoding/encoding rules are a Python port of the profile editor in Cruller
(margaale/Cruller, src/web/editor.js, GPL-3.0): a setting is either

* a **number** - raw = a * value + b, where raw is a little-endian int (signed or not)
  or a float32, fitted from the values the map sampled;
* a **list** - one of the sampled (shown value, hex bytes) pairs;
* **raw** - bytes the map knows the place of but not the meaning.

Settings kept per input mode (``each.by == "mode"``) have one copy per mode at a fixed
stride; with sample-rate detection locked, some are kept per detected rate instead
(``each.srd``: 32 slots). All offsets are relative to the profile body.
"""

from __future__ import annotations

import json
import math
import re
import struct
from dataclasses import dataclass
from functools import cached_property
from importlib import resources
from typing import Any

# The scaler factors (body 0xca8..0xcc4 on 1.92/1.93) are derived from other settings, so a
# list that was sampled with them (Scaling Mode) is matched and written without them.
_DERIVED = (0xCA8, 0xCC4)

# Unmapped bytes that change on every save without any setting changing: the derived scaler
# factors above, and measurements of the input taken at save time (refresh rate, audio rate…)
# near the end of the body. diff hides these unless asked.
SAVE_TIME_FROM = 22500


def is_save_noise(offset: int) -> bool:
    return _DERIVED[0] <= offset < _DERIVED[1] or offset >= SAVE_TIME_FROM


_NUM_RE = re.compile(r"^([+-]?\d+(?:\.\d+)?)\s*[a-z%/]*(?:\s*\(.*\))?$", re.I)


def as_number(shown: str) -> float:
    """A shown value as a number ('+3', '-0.50', '1.000 (Rmax: 30)', '+-100'), else NaN."""
    text = str(shown).strip()
    if text.startswith("+-"):
        text = "-" + text[2:]
    m = _NUM_RE.match(text)
    return float(m.group(1)) if m else math.nan


def _js_round(x: float) -> int:
    return math.floor(x + 0.5)


def _decimals(step: float) -> int:
    if float(step).is_integer():
        return 0
    text = repr(float(step))
    return len(text.split(".")[1]) if "." in text and "e" not in text else 6


def read_raw(body: bytes, off: int, length: int, kind: str) -> float:
    chunk = bytes(body[off:off + length])
    if kind == "f32":
        return struct.unpack("<f", chunk)[0]
    return int.from_bytes(chunk, "little", signed=(kind == "int"))


def write_raw(body: bytearray, off: int, length: int, kind: str, raw: float) -> None:
    if kind == "f32":
        body[off:off + 4] = struct.pack("<f", raw)
        return
    n = _js_round(raw) % (1 << (8 * length))
    body[off:off + length] = n.to_bytes(length, "little")


def _raw_of_hex(hexstr: str, kind: str) -> float:
    b = bytes.fromhex(hexstr)
    return read_raw(b, 0, len(b), kind)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("•", "")).strip("-")


@dataclass
class Fit:
    kind: str  # "int", "uint" or "f32"
    a: float
    b: float


@dataclass
class Codec:
    type: str  # "number", "list" or "raw"
    fit: Fit | None = None
    min: float | None = None
    max: float | None = None
    step: float | None = None
    values: list | None = None
    parts: list | None = None
    match: list | None = None
    readonly: bool = False


def fit_number(s: dict) -> Fit | None:
    if s.get("min") is None or not s.get("bytes") or len(s["bytes"]) != 1:
        return None
    length = s["bytes"][0][1]
    pts = []
    for shown, hexstr in s.get("values") or []:
        v = as_number(shown)
        if not math.isnan(v) and re.fullmatch(r"[0-9a-f]+", hexstr) and len(hexstr) == length * 2:
            pts.append((v, hexstr))
    if len(pts) < 2:
        return None
    lo = min(pts, key=lambda p: p[0])
    hi = max(pts, key=lambda p: p[0])
    if lo[0] == hi[0]:
        return None
    for kind in (("int", "uint", "f32") if length == 4 else ("int", "uint")):
        r1, r2 = _raw_of_hex(lo[1], kind), _raw_of_hex(hi[1], kind)
        a = (r2 - r1) / (hi[0] - lo[0])
        b = r1 - a * lo[0]
        if not a or not math.isfinite(a):
            continue
        if kind == "f32":  # the RT4K's floats drift as it steps them
            a = float(f"{a:.6g}")
            unit = s["step"] * abs(a)
            b = _js_round(b / unit) * unit
            tol = lambda r: 1e-3 * max(1.0, abs(r))  # noqa: E731
        else:
            tol = lambda r: 0.5  # noqa: E731
        if all(abs(a * v + b - _raw_of_hex(h, kind)) <= tol(_raw_of_hex(h, kind)) for v, h in pts):
            return Fit(kind, a, b)
    return None


def _derived(byte_range) -> bool:
    off, length = byte_range
    return off < _DERIVED[1] and off + length > _DERIVED[0]


def _pick(hexstr: str, parts: list) -> str:
    p = hexstr.split("|")
    return "|".join(p[k] for k in parts)


@dataclass
class Setting:
    key: str
    raw: dict
    codec: Codec

    @property
    def label(self) -> str:
        return self.raw["label"]

    @property
    def menu(self) -> str:
        return self.raw["path"].split(" › ")[-1]

    @property
    def per_mode(self) -> bool:
        return bool(self.raw.get("each")) and self.raw["each"].get("by") == "mode"

    def bytes_at(self, el: int = 0, slot: int = -1) -> list:
        """The (offset, length) ranges for input mode/port ``el`` or detected-rate ``slot``."""
        e = self.raw.get("each")
        rate = bool(e) and e.get("srd") is not None and slot >= 0
        ranges = [tuple(r) for r in self.raw["bytes"]]
        if not rate and (not e or not el):
            return ranges
        first_off, first_len = ranges[0]
        first = (e["srd"] + slot * e["stride"]) if rate else (first_off + el * e["stride"])
        return [(first, first_len)] + ranges[1:]

    def hex_at(self, body: bytes, el: int = 0, slot: int = -1) -> str:
        return "|".join(bytes(body[o:o + n]).hex() for o, n in self.bytes_at(el, slot))

    def decode(self, body: bytes, el: int = 0, slot: int = -1) -> Any:
        """The value as the OSD shows it (number or list text), or None if unknown."""
        c = self.codec
        if c.type == "number":
            off, length = self.bytes_at(el, slot)[0]
            v = (read_raw(body, off, length, c.fit.kind) - c.fit.b) / c.fit.a
            d = _decimals(c.step)
            v = round(v, d)
            return int(v) if d == 0 else v
        if c.type == "list":
            mine = _pick(self.hex_at(body, el, slot), c.match)
            for shown, hexstr in c.values:
                if _pick(hexstr, c.match) == mine:
                    return shown
        return None

    def encode(self, body: bytearray, value: Any, el: int = 0, slot: int = -1) -> None:
        """Write ``value`` (a number, or a list value exactly as shown). Raises ValueError."""
        c = self.codec
        if c.readonly:
            raise ValueError(f"{self.key} is read-only")
        ranges = self.bytes_at(el, slot)
        if c.type == "number":
            try:
                v = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"{self.key} needs a number between {c.min} and {c.max}") from None
            v = min(c.max, max(c.min, v))
            if c.fit.kind == "f32":
                v = round(c.min + _js_round((v - c.min) / c.step) * c.step, _decimals(c.step))
            off, length = ranges[0]
            write_raw(body, off, length, c.fit.kind, c.fit.a * v + c.fit.b)
            return
        if c.type == "list":
            for shown, hexstr in c.values:
                if shown == value:
                    parts = hexstr.split("|")
                    for i in c.parts:
                        off, length = ranges[i]
                        body[off:off + length] = bytes.fromhex(parts[i])[:length]
                    return
            raise ValueError(f"{self.key}: '{value}' is not one of: {', '.join(v for v, _ in c.values)}")
        raise ValueError(f"{self.key}: the map doesn't know how to write this setting")

    def describe_values(self) -> str:
        c = self.codec
        if c.type == "number":
            return f"number {c.min:g}..{c.max:g} step {c.step:g}"
        if c.type == "list":
            shown = [v for v, _ in c.values]
            return " | ".join(shown) if len(shown) <= 12 else " | ".join(shown[:12]) + " | …"
        return "raw bytes"


class TextSetting(Setting):
    """A NUL-terminated string field (not in Cruller's map), e.g. the mask image path."""

    def __init__(self, key, offset, max_len, path, label, note):
        raw = {"path": path, "label": label, "bytes": [[offset, max_len + 1]], "note": note}
        super().__init__(key, raw, Codec("text"))
        self.offset, self.max_len = offset, max_len

    def decode(self, body, el=0, slot=-1):
        raw = bytes(body[self.offset:self.offset + self.max_len + 1])
        return raw.split(b"\0", 1)[0].decode("utf-8", "replace")

    def encode(self, body, value, el=0, slot=-1):
        data = str(value).replace("\\", "/").encode("utf-8")
        if len(data) > self.max_len or b"\0" in data:
            raise ValueError(f"{self.key}: must be at most {self.max_len} bytes")
        old_end = bytes(body[self.offset:self.offset + self.max_len + 1]).find(b"\0")
        old_end = self.max_len + 1 if old_end < 0 else old_end
        # clear the old string (but not stale bytes beyond its NUL), then write the new one
        end = max(old_end, len(data)) + 1
        body[self.offset:self.offset + end] = data + bytes(end - len(data))

    def describe_values(self) -> str:
        return f"text, up to {self.max_len} bytes"


class DeviceSetting(Setting):
    """An On/Off switch stored at a different byte on different RetroTINK models."""

    def __init__(self, key, offset, path, label, note):
        raw = {"path": path, "label": label, "bytes": [[offset, 1]], "note": note}
        super().__init__(key, raw, Codec("list", values=[["Off", "00"], ["On", "01"]],
                                         parts=[0], match=[0]))


class SettingsMap:
    def __init__(self, doc: dict, firmware: str | None = None, model=None):
        maps = doc.get("maps") or []
        if not maps:
            raise ValueError("settings map has no maps")
        chosen = next((m for m in maps if m.get("firmware") == firmware), None)
        self.map = chosen or sorted(maps, key=lambda m: [int(x) for x in m["firmware"].split(".")])[-1]
        self.settings = self._build(self.map["settings"])
        self.model = model
        if model is not None:
            self.settings += self._virtual(model)
        self.by_key = {s.key: s for s in self.settings}

    @classmethod
    def bundled(cls, model=None) -> "SettingsMap":
        """The vendored map; with a devices.Model, plus that model's extra settings."""
        text = resources.files("tinklebud").joinpath("data/rt4k_settings.json").read_text("utf-8")
        return cls(json.loads(text), model=model)

    @staticmethod
    def _virtual(model) -> list:
        return [
            DeviceSetting(
                "bfi", model.bfi_offset, "TINKleBUD › Black Frame Insertion", "BFI",
                f"BFI on/off as {model.name} stores it (body {model.bfi_offset})"),
            TextSetting(
                "mask-file", 16, 255, "TINKleBUD › Processing/Effects › Mask", "Mask file",
                "image under mask/, as Load from File writes it; empty = none"),
        ]

    @property
    def firmware(self) -> str:
        return self.map["firmware"]

    @staticmethod
    def _menu_slug(s: dict) -> str:
        menu = _slug(s["path"].split(" › ")[-1])
        return re.sub(r"^retrotink-[a-z0-9-]*?main-menu$", "main-menu", menu)

    def _build(self, raw_settings: list) -> list:
        fits = [fit_number(s) for s in raw_settings]
        # A label used more than once anywhere in the map (Enable, Function, Strength…) is
        # named with its section heading too, e.g. processing-effects-setup.mask.enable.
        counts: dict = {}
        for s in raw_settings:
            k = _slug(s["label"])
            counts[k] = counts.get(k, 0) + 1
        out, seen = [], {}
        for i, s in enumerate(raw_settings):
            codec = self._codec(s, i, raw_settings, fits)
            codec.readonly = bool(s.get("readonly"))
            menu, label = self._menu_slug(s), _slug(s["label"])
            heading = _slug(s.get("section") or s.get("heading") or "")
            key = f"{menu}.{label}"
            if counts[label] > 1 and heading and heading != label:
                key = f"{menu}.{heading}.{label}"
            n, base = 2, key
            while key in seen:
                key, n = f"{base}-{n}", n + 1
            seen[key] = True
            out.append(Setting(key, s, codec))
        return out

    @staticmethod
    def _codec(s, i, settings, fits) -> Codec:
        fit = fits[i]
        if fit is None and s.get("min") is not None and s.get("bytes") and len(s["bytes"]) == 1:
            def like(o):
                return (o.get("min") == s["min"] and o.get("max") == s["max"]
                        and o.get("step") == s["step"] and o["bytes"][0][1] == s["bytes"][0][1])
            for how in (lambda o: o["bytes"][0][0] == s["bytes"][0][0],
                        lambda o: o["path"] == s["path"] and o.get("section") == s.get("section")):
                j = next((k for k, o in enumerate(settings) if fits[k] and like(o) and how(o)), None)
                if j is not None:
                    fit = fits[j]
                    break
        if fit:
            return Codec("number", fit=fit, min=s["min"], max=s["max"], step=s["step"])
        if s.get("values"):
            all_parts = list(range(len(s["bytes"])))
            own = [k for k in all_parts if not _derived(s["bytes"][k])]
            parts = own or all_parts
            return Codec("list", values=s["values"], parts=parts, match=s.get("match") or parts)
        return Codec("raw")

    def get(self, key: str) -> Setting:
        try:
            return self.by_key[key]
        except KeyError:
            hits = self.search(key)
            hint = f" Did you mean: {', '.join(h.key for h in hits[:5])}?" if hits else ""
            raise KeyError(f"unknown setting '{key}'.{hint}") from None

    def search(self, text: str) -> list:
        t = text.lower()
        return [s for s in self.settings
                if t in s.key or t in s.label.lower() or t in s.raw["path"].lower()]

    def modes_used(self, body: bytes) -> list:
        """Input modes that have any per-mode setting stored (non-zero)."""
        used = set()
        for s in self.settings:
            if not s.per_mode:
                continue
            for k in range(s.raw["each"]["count"]):
                if k in used:
                    continue
                off, length = s.bytes_at(k)[0]
                if any(body[off:off + length]):
                    used.add(k)
        return sorted(used)

    def covered(self) -> set:
        """Body offsets the map knows (every mode/slot copy included)."""
        out = set()
        for s in self.settings:
            e = s.raw.get("each")
            els = range(e["count"]) if e and e.get("by") == "mode" else [0]
            for el in els:
                for off, length in s.bytes_at(el):
                    out.update(range(off, off + length))
            if e and e.get("srd") is not None:
                for slot in range(32):
                    off, length = s.bytes_at(0, slot)[0]
                    out.update(range(off, off + length))
        return out
