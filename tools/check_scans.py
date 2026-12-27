#!/usr/bin/env python3
"""Check a private scan manifest against local files. Never download a missing image.

With --before, also compare it with the previous manifest: an image, place or first reading must not change silently.
"""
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
    return inspect(manifest, Path(root).resolve(strict=True))[0]


def inspect(manifest, root=None):
    """Return errors and the reading ids whose blind flag is false by its own evidence.

    Without a root the images are not opened. This is for an earlier manifest: its files may be gone,
    and it may predate the rules on blind corrections and repeats, so those are returned but are not errors.
    """
    frames = manifest.get("frames") if isinstance(manifest, dict) else None
    if not isinstance(frames, list) or not frames or (root and not root.is_dir()):
        return ["expected a nonempty frames list and an image directory"], set()
    errors, ids, hashes, files, readings = [], set(), set(), set(), set()
    coordinates, blind_texts, not_blind = set(), {}, set()
    expected = manifest.get("expected")
    if (not isinstance(expected, list) or not all(map(nonempty, expected))
            or len(set(expected)) != len(expected) or not expected):
        return ["expected must list unique frame ids fixed before reading"], set()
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
            errors.append(f"{at}: duplicate archive and frame, combine entries or add the scan version to frame")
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
                    if version["blind"] and "supersedes" in version:
                        not_blind.add(version["id"])
                        if root:
                            errors.append(f"{loc}: a correction of an earlier reading cannot be blind")
                    words = version["text"].split()
                    # One word, such as "unclear", may honestly recur on two images of one act.
                    if version["blind"] and len(words) > 1:
                        identity = (entry["independence_group"].strip(), reader, " ".join(words))
                        first = blind_texts.setdefault(identity, version["id"])
                        if first != version["id"]:
                            not_blind.update((first, version["id"]))
                            if root:
                                errors.append(f"{loc}: the same reader repeats this text of one act "
                                              "in another entry, so both cannot be blind")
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
            file = (root / name).resolve(strict=True) if root else name
            if root:
                file.relative_to(root)
                if not file.is_file() or not file.stat().st_size:
                    raise ValueError
            if file in files:
                errors.append(f"{at}: duplicate file")
            files.add(file)
            actual = digest(file) if root else frame["sha256"]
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
    return errors, not_blind


def compare(before, after):
    """List what an earlier manifest loses in a later one. Both must be valid.

    Additions, order and file names do not matter. Positions refer to the earlier manifest, never to its text.
    """
    errors, not_blind = [], inspect(before)[1]
    frames = {f["id"]: f for f in after["frames"]}
    places = {v["id"]: (f["id"], e["locator"].strip(), v)
              for f in after["frames"] for e in f["entries"] for v in e.get("readings") or []}
    for i, old in enumerate(before["frames"]):
        at = f"before.frames[{i}]"
        new, entries = frames.get(old["id"]), {}
        if new is None:
            errors.append(f"{at}: the frame disappeared")
        else:
            entries = {e["locator"].strip(): e for e in new["entries"]}
            if new["sha256"] != old["sha256"]:
                errors.append(f"{at}: another image, add it as a new frame and read it again")
            if any(new[k].strip() != old[k].strip() for k in ("archive", "frame")):
                errors.append(f"{at}: the archive or frame changed")
        added = set(entries) - {e["locator"].strip() for e in old["entries"]}
        for j, entry in enumerate(old["entries"]):
            loc = f"{at}.entries[{j}]"
            place = entry["locator"].strip()
            now, versions = entries.get(place), entry.get("readings") or []
            if new and not now:
                # Adding a column to "No. 8" is a refinement. Reading "No. 80" does not cover it.
                if versions:
                    errors.append(f"{loc}: the locator of an earlier reading changed or disappeared")
                else:
                    matches = [n for n in added if entries[n].get("readings")
                               and re.search(r"(?<!\w)" + re.escape(place) + r"(?!\w)", n)]
                    if len(matches) == 1:
                        added.remove(matches[0])
                    else:
                        errors.append(f"{loc}: an unread entry disappeared")
            if now and versions:
                if now["independence_group"].strip() != entry["independence_group"].strip():
                    errors.append(f"{loc}: earlier readings were attached to another origin")
                status, later = entry.get("status", "read"), now.get("status", "read")
                settled = status != later and status != "read" and later != "conflict"
                fresh = {v["id"] for v in now.get("readings") or []} - {v["id"] for v in versions}
                if ((settled or now["coverage"].strip() != entry["coverage"].strip())
                        and not fresh and now["decision"].strip() == entry["decision"].strip()):
                    errors.append(f"{loc}: coverage or status changed without a new reading or decision")
            for k, version in enumerate(versions):
                spot = f"{loc}.readings[{k}]"
                if version["id"] not in places:
                    errors.append(f"{spot}: the reading disappeared, keep it and mark it withdrawn")
                    continue
                frame_id, locator, current = places[version["id"]]
                if now and (frame_id, locator) != (old["id"], place):
                    errors.append(f"{spot}: the reading moved to another entry")
                changed = [f for f in ("reader", "text", "supersedes", "correction")
                           if str(current.get(f, "")).strip() != str(version.get(f, "")).strip()]
                # The only flag to repair in place is one that this manifest itself disproves.
                if current["blind"] != version["blind"] and (current["blind"] or version["id"] not in not_blind):
                    changed.append("blind")
                if version.get("withdrawn") and not current.get("withdrawn"):
                    changed.append("withdrawn")
                if changed:
                    errors.append(f"{spot}: changed in place ({', '.join(changed)}), append a correction instead")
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
    parser.add_argument("--before", type=Path, help="previous manifest, its images are not needed")
    args = parser.parse_args(argv)
    try:
        data = loads_unique(args.manifest.read_text(encoding="utf-8"))
        errors = check(data, args.root or args.manifest.parent)
    except (OSError, ValueError, RecursionError, RuntimeError):
        parser.error("cannot read manifest or image directory")
    if args.before:
        try:
            old = loads_unique(args.before.read_text(encoding="utf-8"))
            invalid = [f"before: {error}" for error in inspect(old)[0]]
        except (OSError, ValueError, RecursionError, RuntimeError):
            parser.error("cannot read the previous manifest")
        # A comparison needs two valid manifests. Until then the errors above come first.
        errors += invalid or ([] if errors else compare(old, data))
    if errors:
        print(json.dumps({"errors": errors}, indent=2))
        return 1
    print(json.dumps(report(data)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
