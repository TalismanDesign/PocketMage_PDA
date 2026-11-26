#!/usr/bin/env python3

import argparse
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

MAGIC = b"PMAS"
VERSION = 1
ALIGNMENT = 16
NAME_SIZE = 64
HEADER = struct.Struct("<4sHHIIIII")
ENTRY = struct.Struct("<64sIIHH")
KIND_FONT = 1
KIND_ICON = 2
KIND_I18N = 3
KIND_NAMES = {"font": KIND_FONT, "icon": KIND_ICON, "i18n": KIND_I18N}
MANIFEST_SCHEMA = 1


@dataclass(frozen=True)
class AssetInput:
    """One named payload to place in the assets image."""

    name: str
    data: bytes
    kind: int
    flags: int = 0


def _align_up(value: int) -> int:
    return value + (-value % ALIGNMENT)


def _encode_name(name: str) -> bytes:
    if not name:
        raise ValueError("asset name must not be empty")
    raw = name.encode("utf-8")
    if len(raw) >= NAME_SIZE:
        raise ValueError(f"asset name too long: {name}")
    if b"\0" in raw:
        raise ValueError(f"asset name contains NUL: {name}")
    return raw.ljust(NAME_SIZE, b"\0")


def _validate(entry: AssetInput) -> None:
    if not 0 <= entry.kind <= 0xFFFF:
        raise ValueError(f"asset kind out of range: {entry.kind}")
    if not 0 <= entry.flags <= 0xFFFF:
        raise ValueError(f"asset flags out of range: {entry.flags}")


def build_image(entries: list[AssetInput]) -> bytes:
    """Serialize entries into a raw assets image.

    Raises ValueError for duplicate names, invalid names, or out-of-range
    metadata. Payload offsets are absolute byte offsets inside the returned
    image so they can be used directly against a mapped partition.
    """
    encoded = []
    seen = set()
    for entry in entries:
        if entry.name in seen:
            raise ValueError(f"duplicate asset name: {entry.name}")
        seen.add(entry.name)
        _validate(entry)
        encoded.append((entry, _encode_name(entry.name)))

    data_offset = _align_up(HEADER.size + len(encoded) * ENTRY.size)
    image = bytearray(data_offset)
    payload = bytearray()

    for index, (entry, name) in enumerate(encoded):
        entry_offset = HEADER.size + index * ENTRY.size
        start = data_offset + len(payload)
        image[entry_offset:entry_offset + ENTRY.size] = ENTRY.pack(
            name, start, len(entry.data), entry.kind, entry.flags
        )
        payload.extend(entry.data)
        while (data_offset + len(payload)) % ALIGNMENT:
            payload.append(0)

    HEADER.pack_into(
        image,
        0,
        MAGIC,
        VERSION,
        HEADER.size,
        len(encoded),
        ENTRY.size,
        NAME_SIZE,
        data_offset,
        len(payload),
    )
    return bytes(image + payload)


def load_manifest(path: Path) -> list[AssetInput]:
    """Read a manifest and load its payloads relative to the manifest file."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != MANIFEST_SCHEMA:
        raise ValueError(f"unsupported manifest schema: {document.get('schema')}")

    entries = []
    for item in document.get("entries", []):
        name = item["name"]
        relative = Path(item["path"])
        kind_name = item["kind"]
        if relative.is_absolute():
            raise ValueError(f"asset path must be relative: {relative}")
        if kind_name not in KIND_NAMES:
            raise ValueError(f"unknown asset kind: {kind_name}")
        payload = (path.parent / relative).read_bytes()
        entries.append(AssetInput(name, payload, KIND_NAMES[kind_name],
                                  int(item.get("flags", 0))))
    return entries


def write_image(manifest_path: Path, out_path: Path) -> None:
    """Write the raw assets image described by a manifest."""
    out_path.write_bytes(build_image(load_manifest(manifest_path)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    write_image(args.manifest, args.out)
    print(f"gen_assets: wrote {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
