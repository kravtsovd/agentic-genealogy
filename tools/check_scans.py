#!/usr/bin/env python3
"""Check a private scan manifest against local files. Never download a missing image."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_tree import loads_unique
else:
    from .check_tree import loads_unique


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def digest(path):
    checksum = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def check(manifest, root):
    """One frame may hold many entries. Additional readings never count as new frames."""
    root = Path(root).resolve(strict=True)
    frames = manifest.get("frames") if isinstance(manifest, dict) else None
    if not isinstance(frames, list) or not frames or not root.is_dir():
        return ["expected a nonempty frames list and an image directory"]
    errors, ids, hashes, files, readings = [], set(), set(), set(), set()
    coordinates = set()
    expected = manifest.get("expected")
    if (not isinstance(expected, list) or not all(map(nonempty, expected))
            or len(set(expected)) != len(expected) or not expected):
        return ["expected must list unique frame ids fixed before reading"]
    for i, frame in enumerate(frames):
        at = f"frames[{i}]"
        fields = ("id", "file", "archive", "frame", "sha256")
        if not isinstance(frame, dict) or not all(nonempty(frame.get(f)) for f in fields):
            errors.append(f"{at}: require id, file, archive, frame and sha256")
            continue
        fid = frame["id"]
        if fid in ids:
            errors.append(f"{at}: duplicate frame id")
        ids.add(fid)
        position = (frame["archive"].strip(), frame["frame"].strip())
        if position in coordinates:
            errors.append(f"{at}: duplicate archive and frame, attach all entries to one image")
        coordinates.add(position)
        if not re.fullmatch("[a-f0-9]{64}", frame["sha256"]):
            errors.append(f"{at}: invalid sha256")
        entries = frame.get("entries")
        if not isinstance(entries, list) or not entries:
            errors.append(f"{at}: missing entries")
            entries = []
        locators = set()
        for j, entry in enumerate(entries):
            loc = f"{at}.entries[{j}]"
            required = ("locator", "independence_group", "coverage", "decision")
            if not isinstance(entry, dict) or not all(nonempty(entry.get(k)) for k in required):
                errors.append(f"{loc}: missing locator, origin, coverage or decision")
                continue
            if entry["locator"].strip() in locators:
                errors.append(f"{loc}: duplicate locator, specify the column or section")
            locators.add(entry["locator"].strip())
            if entry.get("status", "read") not in ("read", "partial", "unread", "conflict"):
                errors.append(f"{loc}: invalid reading status")
            versions = entry.get("readings")
            if entry.get("status") == "unread":
                if versions:
                    errors.append(f"{loc}: unread entry cannot have readings")
                continue
            if not isinstance(versions, list) or not versions:
                errors.append(f"{loc}: missing reading")
                continue
            previous, withdrawn, replaced, readers = set(), set(), set(), set()
            for version in versions:
                if (not isinstance(version, dict)
                        or not all(nonempty(version.get(k)) for k in ("id", "reader", "text"))
                        or type(version.get("blind")) is not bool):
                    errors.append(f"{loc}: require a reading id, reader, blind flag and text")
                elif version["id"] in readings:
                    errors.append(f"{loc}: duplicate reading id")
                else:
                    readings.add(version["id"])
                    reader = version["reader"].strip()
                    if version["blind"] and reader in readers:
                        errors.append(f"{loc}: a repeat by the same reader cannot be blind")
                    readers.add(reader)
                    if type(version.get("withdrawn", False)) is not bool:
                        errors.append(f"{loc}: withdrawn must be a boolean")
                    if "supersedes" in version:
                        prior = version["supersedes"]
                        if (not nonempty(prior) or prior not in previous or prior not in withdrawn
                                or prior in replaced or not nonempty(version.get("correction"))):
                            errors.append(f"{loc}: explain the correction and cite an earlier withdrawn reading here")
                        else:
                            replaced.add(prior)
                    previous.add(version["id"])
                    if version.get("withdrawn"):
                        withdrawn.add(version["id"])
            if withdrawn != replaced:
                errors.append(f"{loc}: keep each withdrawn reading and append a replacement with a reason")
        try:
            name = Path(frame["file"])
            if name.is_absolute() or ".." in name.parts:
                raise ValueError
            file = (root / name).resolve(strict=True)
            file.relative_to(root)
            if not file.is_file() or not file.stat().st_size:
                raise ValueError
            if file in files:
                errors.append(f"{at}: duplicate file")
            files.add(file)
            actual = digest(file)
        except (OSError, ValueError, RuntimeError):
            errors.append(f"{at}: missing, empty or outside the image directory")
            continue
        if actual != frame["sha256"]:
            errors.append(f"{at}: changed bytes, recheck the readings")
        if actual in hashes:
            errors.append(f"{at}: duplicate image content")
        hashes.add(actual)
    if set(expected) != ids:
        errors.append(f"inventory: missing {len(set(expected) - ids)}, unexpected {len(ids - set(expected))}")
    return errors


def report(data):
    entries = [entry for frame in data["frames"] for entry in frame["entries"]]
    reviewed = [e for e in entries if e.get("status") != "unread"]
    active = [[v for v in e["readings"] if not v.get("withdrawn")] for e in reviewed]
    total = sum(len(e["readings"]) for e in reviewed)
    return {
        "frames": len(data["frames"]), "entries": len(entries),
        "readings": total, "withdrawn": total - sum(map(len, active)),
        "reported_origins": len({e["independence_group"].strip() for e in reviewed}),
        "unread": len(entries) - len(reviewed),
        "partial": sum(e.get("status") == "partial" for e in reviewed),
        "conflicts": sum(e.get("status") == "conflict" for e in reviewed),
        "with_blind_read": sum(any(v["blind"] for v in group) for group in active),
        "multiple_readers": sum(len({v["reader"].strip() for v in group}) > 1 for group in active),
        "different_transcriptions": sum(len({v["text"].strip() for v in group}) > 1 for group in active),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--root", type=Path, help="image directory, defaults to the manifest directory")
    args = parser.parse_args(argv)
    try:
        data = loads_unique(args.manifest.read_text(encoding="utf-8"))
        errors = check(data, args.root or args.manifest.parent)
    except (OSError, ValueError, RecursionError, RuntimeError):
        parser.error("cannot read manifest or image directory")
    if errors:
        print(json.dumps({"errors": errors}, indent=2))
        return 1
    print(json.dumps(report(data)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
