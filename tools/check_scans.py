#!/usr/bin/env python3
"""Check a private scan manifest against local files. Never download a missing image.

With --before, compare with a previous manifest. Use --numbers separately to check one numbered column.
Use --tally separately to test a count of people with unreadable column marks.
Use --allocations separately to find different ways to fill the same column counts.
Use --months separately to check date columns, month headings or the four groups in a wedding summary.
Use --ages separately to compare a written age with the dates of birth, baptism, death and burial.
Use --pairs separately to check one-to-one links and compare two sets of proposed pairs.
Use --catalogue separately to compare an independent list of sides with catalogue captions.
Use --folios separately to compare book order with page labels on each image.
Use --sections separately to compare a selection with a survey of the whole binding.
Use --references separately to check a citation against the numbered slots on the cited image.
Use --repeats separately to find rows that agree as you add columns across the register.
Use --partial-repeats to keep comparing legible fields after a gap in a later column.
Use --omit-one to test how much each step distinguishes rows on the same complete sample.
Use --rows separately to compare two readings by image, position and column.
"""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_tree import STYLES, SingleInput, day_number, loads_unique, month_end
else:
    from .check_tree import STYLES, SingleInput, day_number, loads_unique, month_end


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


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. The old locator still identifies the observation in earlier exports.
def current_locator(entry):
    """Return the accepted address from a validated entry without losing its original spelling."""
    amendments = entry.get("locator_corrections", [])
    return (amendments[-1]["value"] if amendments else entry["locator"]).strip()


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. One page can give the same number to two people in separate columns.
def select_entry(frame, locator=None):
    """Resolve a current label on a validated frame. Never choose the first of several rows."""
    entries = frame["entries"]
    if locator is None:
        if len(entries) != 1:
            raise ValueError("give the exact current locator")
        return entries[0]
    if not nonempty(locator):
        raise ValueError("give the exact current locator")
    matches = [e for e in entries if current_locator(e) == locator.strip()]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous current locator")
    return matches[0]


def locator_errors(entry, loc):
    amendments = entry.get("locator_corrections", [])
    if not isinstance(amendments, list):
        return [f"{loc}: locator_corrections must be a list"]
    if not amendments:
        return []
    if entry.get("status") == "unread":
        return [f"{loc}: read the entry before correcting its locator"]
    versions = entry.get("readings")
    if not isinstance(versions, list):
        return [f"{loc}: locator corrections require readings"]
    readings = {v["id"]: v for v in versions if isinstance(v, dict) and nonempty(v.get("id"))}
    last = entry["locator"].strip()
    for i, item in enumerate(amendments):
        pos = f"{loc}.locator_corrections[{i}]"
        if (not isinstance(item, dict) or set(item) != {"value", "reason", "reading_id"}
                or not all(map(nonempty, item.values()))):
            return [f"{pos}: require value, reason and reading_id"]
        if item["reading_id"] not in readings:
            return [f"{pos}: cite a reading in this entry"]
        if item["value"].strip() == last and not (
                i and readings[amendments[i - 1]["reading_id"]].get("withdrawn")
                and item["reading_id"] != amendments[i - 1]["reading_id"]):
            return [f"{pos}: locator did not change"]
        last = item["value"].strip()
    # A withdrawn reading can explain a past mistake. The last decision needs current support.
    if readings[amendments[-1]["reading_id"]].get("withdrawn"):
        return [f"{loc}: the current locator cites a withdrawn reading"]
    return []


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
        locators, current = set(), set()
        for j, entry in enumerate(entries):
            loc = f"{at}.entries[{j}]"
            required = ("locator", "independence_group", "coverage", "decision")
            if not isinstance(entry, dict) or not all(nonempty(entry.get(k)) for k in required):
                errors.append(f"{loc}: missing locator, origin, coverage or decision")
                continue
            duplicate = entry["locator"].strip() in locators
            if duplicate:
                errors.append(f"{loc}: duplicate locator, specify the column or section")
            locators.add(entry["locator"].strip())
            problems = locator_errors(entry, loc)
            if problems:
                errors.extend(problems)
            else:
                place = current_locator(entry)
                if place in current and not duplicate:
                    errors.append(f"{loc}: duplicate current locator on this frame")
                current.add(place)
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
                    if "expected_locator" in version and (
                            not nonempty(version["expected_locator"])
                            or version["expected_locator"].strip() != entry["locator"].strip()):
                        errors.append(f"{loc}: expected_locator must match the entry's original locator")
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
                prior = entry.get("locator_corrections", [])
                if now.get("locator_corrections", [])[:len(prior)] != prior:
                    errors.append(f"{loc}: locator correction history changed, append a correction instead")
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
                changed = [f for f in ("reader", "text", "supersedes", "correction", "expected_locator")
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
        "locator_corrections": sum(len(e.get("locator_corrections", [])) for e in reviewed),
        "reported_origins": len({e["independence_group"].strip() for e in reviewed}),
        "unread": len(entries) - len(reviewed),
        "partial": sum(e.get("status") == "partial" for e in reviewed),
        "conflicts": sum(e.get("status") == "conflict" for e in reviewed),
        "with_blind_read": sum(any(v["blind"] for v in group) for group in active),
        "multiple_readers": sum(len({v["reader"].strip() for v in group}) > 1 for group in active),
        "different_transcriptions": sum(len({v["text"].strip() for v in group}) > 1 for group in active),
    }


def numbering(data):
    """Check one uninterrupted sequence in page order. A matching total can hide two errors."""
    if not isinstance(data, dict) or not {"first", "last", "numbers"} <= data.keys() <= {
            "first", "last", "numbers", "total"}:
        raise ValueError("expected first, last, numbers and optional total")
    first, last, numbers = data["first"], data["last"], data["numbers"]
    if not isinstance(numbers, list) or any(type(n) is not int or n < 1 for n in (first, last)) or first > last:
        raise ValueError("expected a list and a positive range")
    if "total" in data and (type(data["total"]) is not int or data["total"] < 0):
        raise ValueError("omit total when unknown or give a nonnegative integer")
    rows, unknown, outside, backwards = {}, [], [], []
    previous = None
    for pos, n in enumerate(numbers, 1):
        if n is None:
            unknown.append(pos)
            continue
        if type(n) is not int or n < 1:
            raise ValueError("expected positive integers or null")
        if not first <= n <= last:
            outside.append(pos)
        if previous is not None and n < previous:
            backwards.append(pos)
        previous = n
        rows.setdefault(n, []).append(pos)

    # Walk the labels that actually occur. A misread last number must not allocate a huge range.
    gaps, start = [], first
    for n in sorted(n for n in rows if first <= n <= last):
        if n > start:
            gaps.append([start, n - 1])
        start = n + 1
    if start <= last:
        gaps.append([start, last])
    repeats = [{"number": n, "rows": hits} for n, hits in rows.items() if len(hits) > 1]
    matches = len(numbers) == data["total"] if "total" in data else None

    # 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Only a full set of rows fixes each label's position.
    misplaced = None
    if len(numbers) == last - first + 1:
        misplaced = [i for i, n in enumerate(numbers, 1) if n is not None and n != first + i - 1]
    return {
        "rows": len(numbers), "matches_total": matches, "missing_ranges": gaps, "repeats": repeats,
        "can_complete_in_order": misplaced is not None and not misplaced, "position_mismatch_at": misplaced,
        "unread_rows": unknown, "outside_rows": outside, "backwards_at": backwards,
        "review": bool(gaps or repeats or unknown or outside or backwards or matches is False),
    }


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Each unreadable mark can fill one column only, even if each figure fits alone.
def _bounds(known, missing, written, total):
    ceiling = [n + missing for n in known]
    matches = []
    for low, high, goal in zip(known, ceiling, written):
        if goal is None or (missing and low <= goal <= high):
            matches.append(None)
        else:
            matches.append(low == goal)
    size = sum(known) + missing
    total_matches = None if total is None else total == size
    possible = False not in matches and total_matches is not False
    if None not in written:
        possible = possible and sum(written) == size
    elif written == [None, None] and total is None:
        possible = None
    return {"minimum": known, "maximum": ceiling, "matches": matches,
            "total_matches": total_matches, "possible": possible}


def tally_counts(data):
    """Test the written figures for one complete set of people without filling any blanks."""
    if not isinstance(data, dict) or set(data) - {"total"} != {"written", "rows"}:
        raise ValueError("expected written, rows and an optional total")
    written, total, rows = data["written"], data.get("total"), data["rows"]
    if (not isinstance(written, list) or len(written) != 2 or
            any(n is not None and (type(n) is not int or n < 0) for n in (*written, total))):
        raise ValueError("expected two counts and an optional total, each a nonnegative integer or null")
    if not isinstance(rows, list) or any(x not in ("m", "f", None) for x in rows):
        raise ValueError("expected a list of m, f or null marks")
    unknown = [i for i, mark in enumerate(rows, 1) if mark is None]
    limits = _bounds([rows.count("m"), rows.count("f")], len(unknown), written, total)
    return {"written": written, "written_total": total, "rows": len(rows), "unknown_at": unknown,
            **limits, "review": bool(not rows or unknown or None in written or not limits["possible"])}


def extra_row_counts(data):
    """Set one row aside at a time in a single series. Keep even a unique fit open for review."""
    keys = {"first", "last", "numbers", "written", "rows"}
    if not isinstance(data, dict) or set(data) - {"total"} != keys:
        raise ValueError("expected first, last, numbers, written, rows and optional total")
    series = numbering({key: data[key] for key in ("first", "last", "numbers")})
    counts = tally_counts({key: data[key] for key in ("written", "rows", "total") if key in data})
    first, size = data["first"], len(data["numbers"])
    if size != data["last"] - first + 2 or size != counts["rows"]:
        raise ValueError("expected one row beyond the range and one mark per row")

    # 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A readable label must fit its original place
    # before the skipped row, or the preceding place after it. The skipped row can fail both.
    low, high = 1, size
    for i, label in enumerate(data["numbers"], 1):
        if label is None:
            continue
        if label != first + i - 1:
            high = min(high, i)
        if label != first + i - 2:
            low = i
    order = list(range(low, high + 1))

    by_counts = both = None
    written, total = counts["written"], counts["written_total"]
    if written != [None, None] or total is not None:
        m, f = counts["minimum"]
        unknown = len(counts["unknown_at"])
        # Only the mark on the skipped row can change the bounds.
        allowed = {mark for mark in ("m", "f", None) if mark in data["rows"] and _bounds(
            [m - (mark == "m"), f - (mark == "f")], unknown - (mark is None), written, total
        )["possible"]}
        by_counts = [i for i, mark in enumerate(data["rows"], 1) if mark in allowed]
        both = [i for i in by_counts if low <= i <= high]
    return {
        "rows": size, "unread_rows": series["unread_rows"], "unknown_at": counts["unknown_at"],
        "fits_order_at": order, "fits_counts_at": by_counts, "fits_both_at": both, "review": True,
    }


def _month(key):
    return (isinstance(key, str) and not key.startswith("0000") and
            re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", key) is not None)


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Some clerks give only a combined count. No group can be inferred from it.
def _written_counts(month, value, size):
    """Keep an unsplit total separate from any figures actually written by group."""
    if not _month(month):
        raise ValueError("expected YYYY-MM")
    if type(value) is int and value >= 0:
        return {"written": [None] * size, "written_total": value}
    if (not isinstance(value, list) or len(value) != size or
            any(n is not None and (type(n) is not int or n < 0) for n in value)):
        raise ValueError(f"expected a nonnegative total or {size} nonnegative counts or nulls")
    return {"written": value}


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A swap can preserve the number of weddings and each spouse column's totals.
def _wedding_counts(totals, rows):
    """Count pairs in the order FF, RF, FR, RR. Keep an unread status local to the possible groups."""
    groups = (("first", "first"), ("repeat", "first"), ("first", "repeat"), ("repeat", "repeat"))
    counts = {}
    for key, written in totals.items():
        counts[key] = {**_written_counts(key, written, 4), "pairs": 0, "groups": [0] * 4}

    unknown, outside = [], []
    uncertain = set()
    undated = False
    for i, row in enumerate(rows, 1):
        if (not isinstance(row, list) or len(row) != 3 or
                (row[0] is not None and not _month(row[0])) or
                any(x not in ("first", "repeat", None) for x in row[1:])):
            raise ValueError("expected month and two wedding statuses (first, repeat or null)")
        key, left, right = row
        if None in row:
            unknown.append(i)
        if key is None:
            undated = True
        elif key not in counts:
            outside.append(i)
            continue
        else:
            counts[key]["pairs"] += 1
        if None in row:
            for group, (a, b) in enumerate(groups):
                if left in (None, a) and right in (None, b):
                    uncertain.add((key, group))
        else:
            counts[key]["groups"][groups.index((left, right))] += 1

    review = bool(not rows or unknown or outside)
    for key, values in counts.items():
        written = values["written"]
        total = values.get("written_total") if None in written else sum(written)
        values["pairs_match"] = None if undated or total is None else values["pairs"] == total
        values["group_matches"] = [
            None if n is None or (key, i) in uncertain or (None, i) in uncertain else n == values["groups"][i]
            for i, n in enumerate(written)
        ]
        if not values["pairs_match"] or not all(values["group_matches"]):
            review = True
    return {"months": counts, "rows": len(rows), "unknown_at": unknown, "outside_at": outside, "review": review}


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. An impossible day does not erase the month that the clerk actually wrote.
def _register_date(value, style):
    """Return the written month, an optional day, and whether that day is impossible."""
    if value is None or _month(value):
        return value, None, False
    if style and isinstance(value, str) and _month(value[:7]) and re.fullmatch(r"-[0-9]{2}", value[7:]):
        year, month, day = map(int, value.split("-"))
        return value[:7], day, not 1 <= day <= month_end(year, month, style)
    raise ValueError("expected YYYY-MM or null, or YYYY-MM-DD with a stated calendar")


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Each anniversary starts from the original day, including after a short month.
def _age_at(start, end, style, unit):
    if start is None or end is None or end < start or unit is None:
        return None
    if unit in ("days", "weeks"):
        days = day_number(end, style) - day_number(start, style)
        return days if unit == "days" else days // 7
    years = end[0] - start[0]
    month = end[1] if unit == "months" else start[1]
    day = min(start[2], month_end(end[0], month, style))
    whole = years * 12 + month - start[1] if unit == "months" else years
    return whole - int(end[1:] < (month, day))


def age_counts(data):
    """Check each proposed pairing on the dates as written. Agreement cannot identify a person."""
    if (not isinstance(data, dict) or set(data) != {"calendar", "rows"}
            or data["calendar"] not in STYLES or not isinstance(data["rows"], list) or not data["rows"]):
        raise ValueError("supply a calendar (julian or gregorian) and a nonempty rows list")
    style = data["calendar"]
    required = {"birth", "death", "age", "unit"}
    variants = ("at_death", "from_baptism", "at_burial", "thirty_day_months")
    totals = {name: {"tested": 0, "matched": 0} for name in variants}
    results, review_at = [], []
    for i, row in enumerate(data["rows"], 1):
        if not isinstance(row, dict) or not required <= row.keys() <= required | {"baptism", "burial"}:
            raise ValueError("each row requires birth, death, age and unit, with optional baptism and burial")
        age, unit = row["age"], row["unit"]
        if (age is not None and (type(age) is not int or age < 0)) or unit not in (
                None, "days", "weeks", "months", "years"):
            raise ValueError("use a nonnegative whole age and days, weeks, months or years, or null for unknowns")
        dates = []
        for key in ("birth", "baptism", "death", "burial"):
            value = row.get(key)
            if value is None:
                dates.append(None)
                continue
            _, day, invalid = _register_date(value, style)
            if invalid or day is None:
                raise ValueError("each date must be a valid YYYY-MM-DD in the given calendar or null")
            dates.append(tuple(map(int, value.split("-"))))
        birth, baptism, death, burial = dates
        known = [d for d in dates if d is not None]
        disorder = sorted(known) != known
        days = day_number(death, style) - day_number(birth, style) if birth and death else None
        values = {
            "at_death": _age_at(birth, death, style, unit),
            "from_baptism": _age_at(baptism, death, style, unit),
            "at_burial": _age_at(birth, burial, style, unit),
            "thirty_day_months": days // 30 if unit == "months" and days is not None and days >= 0 else None,
        }
        differs = []
        for name, count in values.items():
            if count is None or age is None:
                continue
            totals[name]["tested"] += 1
            if count == age:
                totals[name]["matched"] += 1
            else:
                differs.append(name)
        missing = age is None or unit is None or birth is None or death is None
        if disorder or missing or differs:
            review_at.append(i)
        results.append({"row": i, "elapsed_days": days, "values": values, "differs": differs,
                        "missing": missing, "out_of_order": disorder})
    return {"rows": results, "totals": totals, "review_at": review_at, "review": bool(review_at)}


def _month_context(data, rows):
    """Keep the printed heading independent of both dates. A blank cell alone says nothing about a rite."""
    headings = data.get("headings", [])
    skipped = data.get("no_rite_at", [])
    if "headings" in data and (not isinstance(headings, list) or len(headings) != len(rows)
                               or any(m is not None and not _month(m) for m in headings)):
        raise ValueError("expected one month heading (YYYY-MM or null) for each row")
    if (not isinstance(skipped, list)
            or any(type(i) is not int or not 1 <= i <= len(rows) for i in skipped)
            or len(set(skipped)) != len(skipped)):
        raise ValueError("no_rite_at needs distinct row numbers starting at 1")
    return headings, set(skipped)


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Two independent monthly fits can spend the same row twice.
def _mixed_counts(counts, dates):
    """Use each row once. Report the date choices common to all fits, never a selected allocation."""
    gaps = [i for i, (_, months) in dates.items() if None in months]
    if gaps:
        return {"possible": None, "missing_month_at": gaps}

    # One bucket per printed count. All unconstrained choices share the remaining places.
    limits = {}
    for month, item in counts.items():
        if "written_total" in item:
            limits[month] = item["written_total"]
        for sex, n in zip(("m", "f"), item["written"]):
            if n is not None:
                limits[month, sex] = n
    limits[None] = len(dates) - sum(limits.values())
    if limits[None] < 0:
        return {"possible": False}

    def buckets(sex, month):
        if month in limits:
            return (month,)
        columns = (sex,) if sex else ("m", "f")
        return tuple((month, col) if (month, col) in limits else None for col in columns)

    choices = {i: [buckets(sex, m) for m in months] for i, (sex, months) in dates.items()}
    targets = {i: dict.fromkeys(key for group in groups for key in group) for i, groups in choices.items()}
    here, members = {}, {key: {} for key in limits}
    for i in sorted(targets, key=lambda k: len(targets[k])):
        # Follow earlier rows to their other buckets until we find a spare place.
        via = dict.fromkeys(targets[i], i)
        queue = sorted(via, key=lambda key: len(members[key]) >= limits[key])
        for key in queue:
            if len(members[key]) < limits[key]:
                while True:
                    row = via[key]
                    members[key][row] = True
                    if row == i:
                        here[row] = key
                        break
                    here[row], key = key, here[row]
                    del members[key][row]
                break
            for row in members[key]:
                for other in targets[row]:
                    if other not in via:
                        via[other] = row
                        queue.append(other)
        else:
            return {"possible": False}

    # All buckets are full. A change is possible exactly when other rows can close the cycle.
    moves = {key: set() for key in limits}
    for i, key in here.items():
        moves[key].update(targets[i])

    def can_return(start, end):
        seen, queue = {start}, [start]
        for key in queue:
            if key == end:
                return True
            for other in moves[key] - seen:
                seen.add(other)
                queue.append(other)
        return False

    result = {"possible": True, "event_required_at": [], "rite_required_at": [], "either_at": []}
    for i, groups in choices.items():
        if len(groups) == 2:
            first, second = (any(can_return(key, here[i]) for key in group) for group in groups)
            if first and second:
                result["either_at"].append(i)
            elif first:
                result["event_required_at"].append(i)
            else:
                result["rite_required_at"].append(i)
    return result


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. The clerk can count a child under a heading even when no baptism took place.
def monthly_counts(data):
    """Compare each column independently. An unreadable cell must not silently become zero."""
    events = {"births": ("birth", "baptism"), "deaths": ("death", "burial")}
    if not isinstance(data, dict) or set(data) - {"calendar", "headings", "no_rite_at", "mixed"} != {"section", "totals", "rows"}:
        raise ValueError("expected section, totals and rows")
    section, totals, rows = data["section"], data["totals"], data["rows"]
    if not isinstance(section, str) or section not in (*events, "weddings"):
        raise ValueError("expected births, deaths or weddings")
    if not isinstance(totals, dict) or not totals or not isinstance(rows, list):
        raise ValueError("expected monthly totals and a list of rows")

    mixed = data.get("mixed", False)
    if "mixed" in data and (type(mixed) is not bool or section == "weddings"):
        raise ValueError("mixed must be a boolean and applies only to births or deaths")
    style = data.get("calendar")
    if "calendar" in data and (style not in STYLES or section == "weddings"):
        raise ValueError("a calendar must be gregorian or julian and applies only to births or deaths")
    if section == "weddings":
        if "headings" in data or "no_rite_at" in data:
            raise ValueError("headings and no_rite_at apply only to births or deaths")
        return _wedding_counts(totals, rows)

    headings, skipped = _month_context(data, rows)
    fields = events[section] + (("heading",) if "headings" in data else ())
    counts = {}
    for key, pair in totals.items():
        counts[key] = {**_written_counts(key, pair, 2), **{field: [0, 0] for field in fields},
                       **{field + "_only_at": [] for field in events[section]}}
        if "written_total" in counts[key]:
            counts[key].update({field + "_total": 0 for field in fields})

    unknown, invalid, moved, backwards, outside = [], [], [], [], []
    different_headings = []
    dates = {}
    # A missing month affects only its own date column. A missing sex affects both counts for that month.
    uncertain = set()
    missing = {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, list) or len(row) != 3 or row[0] not in ("m", "f", None):
            raise ValueError("expected a column (m, f or null) and two date fields per row")
        sex = row[0]
        first, day1, bad1 = _register_date(row[1], style)
        second, day2, bad2 = _register_date(row[2], style)
        if i in skipped and second is not None:
            raise ValueError("a row in no_rite_at must have a null rite date")
        observed = dict(zip(events[section], (first, second)))
        if i in skipped:
            del observed[events[section][1]]
        if mixed:
            dates[i] = (sex, tuple(dict.fromkeys(observed.values())))
        if headings:
            heading = headings[i - 1]
            if heading and any(m and m != heading for m in observed.values()):
                different_headings.append(i)
            observed["heading"] = heading
        days_known = day1 is not None and (day2 is not None or i in skipped)
        if sex is None or None in observed.values() or (style and not days_known):
            unknown.append(i)
        if bad1 or bad2:
            invalid.append(i)
        if first and second:
            if first != second:
                moved.append(i)
                for field, key in zip(events[section], (first, second)):
                    if key in counts:
                        counts[key][field + "_only_at"].append(i)
                if first > second:
                    backwards.append(i)
            elif days_known and not (bad1 or bad2) and day1 > day2:
                backwards.append(i)
        if all(key and key not in counts for key in observed.values()):
            outside.append(i)
        for field, key in observed.items():
            # A known date counts towards the total even when the sex column is unreadable.
            if key in counts and "written_total" in counts[key]:
                counts[key][field + "_total"] += 1
            if sex is None and key in counts:
                missing[key, field] = missing.get((key, field), 0) + 1
            if sex is None or key is None:
                for col in (0, 1) if sex is None else (int(sex == "f"),):
                    uncertain.add((key, field, col))
            elif key in counts:
                counts[key][field][int(sex == "f")] += 1

    # 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. One row entering and one leaving can hide a change of people in equal totals.
    review = bool(not rows or unknown or invalid or moved or backwards or outside or skipped or different_headings)
    for key, values in counts.items():
        for field in fields:
            undated = any((None, field, col) in uncertain for col in (0, 1))
            values[field + "_possible"] = None if undated else _bounds(
                values[field], missing.get((key, field), 0), values["written"], values.get("written_total")
            )["possible"]
            if "written_total" in values:
                values[field + "_total_matches"] = (
                    None if undated else values[field + "_total"] == values["written_total"]
                )
            matches = []
            for col, written in enumerate(values["written"]):
                unclear = (key, field, col) in uncertain or (None, field, col) in uncertain
                matches.append(None if unclear or written is None else written == values[field][col])
            values[field + "_matches"] = matches
            if not all(matches):
                review = True
    result = {"months": counts, "rows": len(rows), "unknown_at": unknown, "invalid_days_at": invalid,
              "different_months_at": moved, "backwards_at": backwards, "outside_at": outside, "review": review}
    if "headings" in data:
        result["different_headings_at"] = different_headings
    if "no_rite_at" in data:
        result["no_rite_at"] = sorted(skipped)
    if mixed:
        result["mixed"] = _mixed_counts(counts, dates)
        if result["mixed"]["possible"] is not True:
            result["review"] = True
    return result


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A child can fit each of two death entries separately, but cannot fill both.
def _fill(options, limits=None):
    """Maximise placements without creating a separate slot for each written person."""
    match, holders = {}, {}

    def augment(start):
        queue, via = [start], {}
        for left in queue:
            for right in options[left]:
                if right in via:
                    continue
                via[right] = left
                held = holders.setdefault(right, set())
                capacity = 1 if limits is None else limits[right - 1]
                if len(held) == capacity:
                    queue.extend(held)
                    continue
                while right is not None:
                    left = via[right]
                    old = match.get(left)
                    if old is not None:
                        holders[old].remove(left)
                    holders[right].add(left)
                    match[left], right = right, old
                return

    ceiling = sum(limits) if limits is not None else len(options)
    for start in options:
        if len(match) == ceiling:
            break
        augment(start)
    return match, holders


def _maximum_pairs(options):
    match, holders = _fill(options)
    return match, {col: next(iter(rows)) for col, rows in holders.items()}


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A row can move to another full column only along a closed sequence of exchanges.
def _exchange_groups(options, match):
    """Find mutually reachable columns without recursion or a table of every possible assignment."""
    graph, back = {}, {}
    for row, chosen in match.items():
        for col in options[row]:
            graph.setdefault(chosen, set()).add(col)
            back.setdefault(col, set()).add(chosen)
    seen, order = set(), []
    for first in graph:
        stack = [(first, False)]
        while stack:
            node, finished = stack.pop()
            if finished:
                order.append(node)
            elif node not in seen:
                seen.add(node)
                stack.append((node, True))
                stack.extend((other, False) for other in graph.get(node, ()) if other not in seen)
    groups = {}
    for first in reversed(order):
        if first not in groups:
            groups[first] = first
            queue = [first]
            for node in queue:
                for other in back.get(node, ()):
                    if other not in groups:
                        groups[other] = first
                        queue.append(other)
    return groups


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Follow displacements backwards from free places. A full column can free a place if one occupant can move.
def _spare_columns(options, written, match, holders):
    incoming = {}
    for row, chosen in match.items():
        for col in options[row]:
            incoming.setdefault(col, set()).add(chosen)
    queue = [c for c, limit in enumerate(written, 1) if len(holders.get(c, ())) < limit]
    seen = set(queue)
    for col in queue:
        for prev in incoming.get(col, ()):
            if prev not in seen:
                seen.add(prev)
                queue.append(prev)
    return sorted(seen)


def allocation_counts(data):
    """Can independent choices of column for each person reproduce all the figures at once?"""
    if not isinstance(data, dict) or set(data) != {"written", "rows"}:
        raise ValueError("expected written and rows")
    written, rows = data["written"], data["rows"]
    if (not isinstance(written, list) or not written
            or any(type(n) is not int or n < 0 for n in written)):
        raise ValueError("expected a nonempty list of nonnegative column counts")
    if not isinstance(rows, list):
        raise ValueError("expected a list of rows")
    for row in rows:
        if (not isinstance(row, list)
                or any(type(x) is not int or not 1 <= x <= len(written) for x in row)
                or len(set(row)) != len(row)):
            raise ValueError("expected distinct column positions for each row, starting at 1")
    options = dict(enumerate(rows, 1))
    match, holders = _fill(options, written)
    possible = len(match) == len(rows) == sum(written)
    report = dict(rows=len(rows), written=written.copy(), max_placed=len(match), possible=possible,
                  multiple=None, review=not possible or not rows or any(len(row) != 1 for row in rows))
    if possible:
        groups = _exchange_groups(options, match)
        choices = []
        for i, row in options.items():
            if len(row) > 1:
                allowed = sorted(c for c in row if groups[c] == groups[match[i]])
                choices.append(dict(row=i, columns=allowed))
        report.update(choices=choices, multiple=any(len(c["columns"]) > 1 for c in choices))
    elif len(match) < len(rows):
        # Every column reachable from an unplaced row is full. Its occupants must be counted too.
        blocked = [i for i in options if i not in match]
        cols = set()
        for i in blocked:
            for col in options[i]:
                if col not in cols:
                    cols.add(col)
                    blocked.extend(holders.get(col, ()))
        report["shortage"] = dict(rows=sorted(blocked), columns=sorted(cols),
                                  places=sum(written[c - 1] for c in cols))
        if len(match) + 1 == len(rows) == sum(written):
            # Each way to place one more person must cross from a blocked row to a column
            # that can free a place. These searches cannot overlap in a maximum placement.
            spare = _spare_columns(options, written, match, holders)
            report["one_more"] = dict(rows=sorted(blocked), columns=spare, options=len(blocked) * len(spare))
    return report


def _has_alternative(options, incoming, match, owner):
    # A non-isolated free row can take a neighbour's place. Otherwise an alternative
    # of the same size exists exactly when a cycle lets matched rows trade places.
    if len(options) > len(match) or len(incoming) > len(owner):
        return True
    indegree = {left: incoming[right] - 1 for left, right in match.items()}
    queue = [left for left in match if indegree[left] == 0]
    for left in queue:
        for right in options[left]:
            if right != match[left]:
                neighbour = owner[right]
                indegree[neighbour] -= 1
                if not indegree[neighbour]:
                    queue.append(neighbour)
    return len(queue) < len(match)


def _validate_pair(pair, left_rows, right_rows):
    if (not isinstance(pair, list) or len(pair) != 2 or
            any(type(x) is not int or not 1 <= x <= n for x, n in zip(pair, (left_rows, right_rows)))):
        raise ValueError("expected two row positions within the lists, starting at 1")


def _pair_trial(options, pair, maximum):
    # 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Reserving both rows consumes one pair. Excluding it leaves both rows available.
    a, b = pair
    if b not in options.get(a, ()):
        return {"pair": pair.copy(), "max_with": None, "max_without": maximum}
    other_rows = {i: choices - {b} for i, choices in options.items() if i != a}
    without_pair = options.copy()
    without_pair[a] = options[a] - {b}
    return {"pair": pair.copy(), "max_with": 1 + len(_maximum_pairs(other_rows)[0]),
            "max_without": len(_maximum_pairs(without_pair)[0])}


def _pair_bounds(left_rows, right_rows, candidates, test_pair=None):
    if not isinstance(candidates, list):
        raise ValueError("expected a list of candidate pairs")
    options, incoming = {}, {}
    for pair in candidates:
        _validate_pair(pair, left_rows, right_rows)
        left, right = pair
        choices = options.setdefault(left, set())
        if right in choices:
            raise ValueError("duplicate candidate pair")
        choices.add(right)
        incoming[right] = incoming.get(right, 0) + 1
    match, owner = _maximum_pairs(options)
    n = len(match)
    report = {
        "left_rows": left_rows, "right_rows": right_rows, "candidate_pairs": len(candidates),
        "max_pairs": n, "multiple_maxima": _has_alternative(options, incoming, match, owner),
        "min_unpaired_left": left_rows - n, "min_unpaired_right": right_rows - n,
        "left_without_candidate": left_rows - len(options), "right_without_candidate": right_rows - len(incoming),
        "left_multiple_at": sorted(i for i, choices in options.items() if len(choices) > 1),
        "right_multiple_at": sorted(i for i, count in incoming.items() if count > 1),
        "review": not (0 < n == left_rows == right_rows == len(candidates)),
    }
    if test_pair is not None:
        report["test_pair"] = _pair_trial(options, test_pair, n)
    return report


def pair_counts(data):
    """Bounds given the proposed candidates only. Never infer a link from a maximum."""
    keys = {"left_rows", "right_rows", "candidates"}
    if not isinstance(data, dict) or not keys <= data.keys() <= keys | {"second_candidates", "test_pair"}:
        raise ValueError("expected left_rows, right_rows, candidates and optionally second_candidates and test_pair")
    sizes = data["left_rows"], data["right_rows"]
    if any(type(n) is not int or n < 0 for n in sizes):
        raise ValueError("row counts must be nonnegative integers")
    test = data.get("test_pair")
    if "test_pair" in data:
        _validate_pair(test, *sizes)
    report = _pair_bounds(*sizes, data["candidates"], test)
    if "second_candidates" in data:
        # 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Two perfect counts can cover entirely different pairs.
        # Compare the proposals on the same fixed rows, never an arbitrary maximum matching.
        report["second"] = _pair_bounds(*sizes, data["second_candidates"], test)
        a, b = (set(map(tuple, data[key])) for key in ("candidates", "second_candidates"))
        report["only_first"] = [list(p) for p in sorted(a - b)]
        report["only_second"] = [list(p) for p in sorted(b - a)]
        report["shared"] = _pair_bounds(*sizes, [list(p) for p in a & b], test)
        report["review"] = report["review"] or a != b
    if test is not None and test not in data["candidates"] and test not in data.get("second_candidates", []):
        raise ValueError("test_pair must occur in at least one candidate list")
    return report


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A missing row shifts the rest of one image. Never align it by a clerk's repeated number.
# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Two unknown values cannot link records. Keep editorial marks visible even when the literal strings agree.
def _marked(cell):
    return re.search(r"[?\[\]…\ufffd]|\.{3}", cell) is not None


def repeat_counts(data):
    """Refine groups in register order. Report positions only, even for uncertain readings."""
    steps, rows, missing, uncertain = _repeat_input(data)
    results = _repeat_steps(steps, rows)
    return {"rows": len(rows), "steps": results, "missing_at": missing, "uncertain_at": uncertain,
            "review": bool(results[0]["pairs"] or missing or uncertain)}


def _repeat_input(data):
    if not isinstance(data, dict) or set(data) != {"steps", "rows"}:
        raise ValueError("expected steps and rows")
    steps, rows = data["steps"], data["rows"]
    if (not isinstance(steps, list) or not steps
            or not all(isinstance(step, list) and step and all(map(nonempty, step)) for step in steps)):
        raise ValueError("each step needs a nonempty list of column names")
    columns = [name.strip() for step in steps for name in step]
    if len(set(columns)) != len(columns):
        raise ValueError("use each column only once")
    if not isinstance(rows, list) or not rows:
        raise ValueError("give at least one row")
    missing, uncertain = [], []
    for i, row in enumerate(rows, 1):
        if not isinstance(row, list) or len(row) != len(columns):
            raise ValueError("each row needs one cell for every column")
        for j, cell in enumerate(row, 1):
            if cell is None:
                missing.append([i, j])
            elif not nonempty(cell):
                raise ValueError("each cell needs a literal string or null")
            elif _marked(cell):
                uncertain.append([i, j])
    return steps, rows, missing, uncertain


def _repeat_steps(steps, rows):
    # The previous group and just the new cells suffice. Never build a list of all pairs.
    previous = {i: 0 for i in range(1, len(rows) + 1)}
    previous_pairs = len(rows) * (len(rows) - 1) // 2
    start, results, marked = 0, [], set()
    for step in steps:
        stop = start + len(step)
        partitions, eligible, clean, updated = {}, {}, {}, {}
        comparable_pairs = pairs = unmarked_pairs = 0
        for i, group in previous.items():
            cells = tuple(rows[i - 1][start:stop])
            if None in cells:
                continue
            if any(map(_marked, cells)):
                marked.add(i)
            earlier = eligible.get(group, 0)
            comparable_pairs += earlier
            eligible[group] = earlier + 1
            members = partitions.setdefault((group, cells), [])
            pairs += len(members)
            members.append(i)
            updated[i] = members[0]
            if i not in marked:
                count = clean.get(members[0], 0)
                unmarked_pairs += count
                clean[members[0]] = count + 1
        results.append({
            "columns": stop, "complete_rows": len(updated), "unmarked_rows": sum(clean.values()),
            "pairs": pairs, "unmarked_pairs": unmarked_pairs,
            "lost_to_missing": previous_pairs - comparable_pairs,
            "different": comparable_pairs - pairs,
            "groups": [v for v in partitions.values() if len(v) > 1],
        })
        previous, previous_pairs, start = updated, pairs, stop
    return results


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. "No readable difference" is not transitive. Project each pair of patterns onto their shared columns.
def _open_repeats(rows, anchors, start, stop):
    """Count only pairs with a gap. Never build a list of pairs or combine overlapping sets of hits."""
    def index(positions, columns):
        buckets = {}
        for i in positions:
            key = tuple(rows[i - 1][j] for j in columns)
            buckets.setdefault(key, []).append(i)
        return buckets

    pending, affected = 0, set()
    for group in anchors:
        patterns = {}
        for i in group:
            fields = tuple(j for j in range(start, stop) if rows[i - 1][j] is not None)
            patterns.setdefault(fields, []).append(i)
        for fields, positions in patterns.items():
            if len(fields) == stop - start:
                continue
            for hits in index(positions, fields).values():
                if len(hits) > 1:
                    pending += len(hits) * (len(hits) - 1) // 2
                    affected.update(hits)
        for (left, a), (right, b) in combinations(patterns.items(), 2):
            shared = sorted(set(left).intersection(right))
            first = index(a, shared)
            for key, hits in index(b, shared).items():
                if key in first:
                    pending += len(first[key]) * len(hits)
                    affected.update(first[key])
                    affected.update(hits)
    return pending, sorted(affected)


def partial_repeat_counts(data):
    """Start with a clear key. Keep checking later fields even when one is missing or marked."""
    steps, rows, missing, uncertain = _repeat_input(data)
    rows = [r.copy() for r in rows]
    for i, j in uncertain:
        rows[i - 1][j - 1] = None
    counts = _repeat_steps(steps, rows)
    start = counts[0]["columns"]
    excluded = sorted({i for i, j in missing + uncertain if j <= start})
    anchors = counts[0]["groups"]
    results, pending = [], 0
    for step in counts:
        stop, groups = step["columns"], step["groups"]
        at_risk = sum(map(len, groups))
        # Each pair with a gap either stayed open or separated on a column both rows supplied.
        # A gap in the first key excludes a row from the start. It cannot open any pair.
        now, positions = _open_repeats(rows, anchors, start, stop) if stop > start else (0, [])
        separated = pending + step["lost_to_missing"] - now if stop > start else 0
        results.append({
            "columns": stop, "complete_rows": step["complete_rows"],
            "pairs": step["pairs"], "groups": groups, "at_risk": at_risk,
            "would_discard": at_risk - len(groups),
            "open_pairs": now, "open_at": positions,
            "different": step["different"] + separated, "different_with_gaps": separated,
        })
        pending = now
    return {"rows": len(rows), "steps": results, "missing_at": missing, "uncertain_at": uncertain,
            "excluded_at": excluded, "review": bool(anchors or missing or uncertain)}


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Assign equal halves equal integers. Match a prefix and suffix without copying every other field on every pass.
def _extend_keys(previous, rows, start, end):
    classes = {}
    return [classes.setdefault((key, tuple(row[start:end])), len(classes))
            for key, row in zip(previous, rows)]


def omit_one_counts(data):
    """Which pairs rely on a single step, and which readings create every such difference?"""
    steps, rows, missing, uncertain = _repeat_input(data)
    excluded = {i for i, j in missing + uncertain}
    positions = [i for i in range(1, len(rows) + 1) if i not in excluded]
    clear = [rows[i - 1] for i in positions]
    size = len(clear)
    ranges, start = [], 0
    for step in steps:
        ranges.append((start, start + len(step)))
        start += len(step)
    suffixes = [[0] * size]
    for start, end in reversed(ranges):
        suffixes.append(_extend_keys(suffixes[-1], clear, start, end))
    full = suffixes.pop()
    groups = {}
    for i, key in zip(positions, full):
        groups.setdefault(key, []).append(i)
    same = sum(len(g) * (len(g) - 1) // 2 for g in groups.values())
    prefix, checks, single = [0] * size, [], 0
    for j, (start, end) in enumerate(ranges, 1):
        keys = list(zip(prefix, suffixes.pop()))
        counts = {}
        for key in keys:
            counts[key] = counts.get(key, 0) + 1
        # A row gains all neighbours in its wider group except those already identical.
        gains = [counts[key] - len(groups[k]) for key, k in zip(keys, full)]
        extra = sum(gains) // 2
        single += extra
        checks.append({
            "step": j, "pairs_without": same + extra, "only_difference": extra,
            "affected_at": [i for i, gain in zip(positions, gains) if gain],
            "depends_on": [i for i, gain in zip(positions, gains) if gain and gain == extra],
        })
        prefix = _extend_keys(prefix, clear, start, end)
    pairs = size * (size - 1) // 2
    return {
        "rows": len(rows), "compared": size, "excluded_at": sorted(excluded),
        "missing_at": missing, "uncertain_at": uncertain,
        "pairs": pairs, "same": same, "one_step": single, "several_steps": pairs - same - single,
        "groups": [g for g in groups.values() if len(g) > 1], "steps": checks,
        "review": bool(excluded or same or single),
    }


def compare_rows(data):
    """Compare only complete frames, in the order fixed before transcription. Print positions only."""
    if not isinstance(data, dict) or set(data) != {"columns", "expected", "first", "second"}:
        raise ValueError("expected columns, expected, first and second")
    columns = data["columns"]
    if (not isinstance(columns, list) or not columns or not all(map(nonempty, columns))
            or len({c.strip() for c in columns}) != len(columns)):
        raise ValueError("give distinct column names in reading order")
    frames = data["expected"]
    if not isinstance(frames, list) or not frames:
        raise ValueError("expected a nonempty list of images")
    counts = {}
    for frame in frames:
        if (not isinstance(frame, dict) or set(frame) != {"sha256", "rows"}
                or not isinstance(frame["sha256"], str) or not re.fullmatch("[a-f0-9]{64}", frame["sha256"])
                or type(frame["rows"]) is not int or frame["rows"] < 0 or frame["sha256"] in counts):
            raise ValueError("each image needs a unique lowercase SHA-256 and a nonnegative row count")
        counts[frame["sha256"]] = frame["rows"]
    readings = data["first"], data["second"]
    for reading in readings:
        if not isinstance(reading, dict) or not reading.keys() <= counts.keys():
            raise ValueError("key each reading by the original image hashes in expected")
        for rows in reading.values():
            if not isinstance(rows, list):
                raise ValueError("each image needs a list of rows")
            for row in rows:
                if (not isinstance(row, list) or len(row) != len(columns)
                        or any(cell is not None and not nonempty(cell) for cell in row)):
                    raise ValueError("give one literal string or null per column")

    unaligned, uncertain, different, repeats = [], [], [], []
    compared = 0
    for position, (key, count) in enumerate(counts.items(), 1):
        sizes = [len(r[key]) if key in r else None for r in readings]
        if sizes != [count, count]:
            unaligned.append({"image": position, "expected": count, "first": sizes[0], "second": sizes[1]})
            continue
        compared += count
        seen = {}
        for i, (left, right) in enumerate(zip(data["first"][key], data["second"][key]), 1):
            for side, row in enumerate((left, right), 1):
                first = seen.setdefault((side, tuple(row)), i)
                if first != i:
                    repeats.append({"image": position, "reading": side, "rows": [first, i]})
            for j, (a, b) in enumerate(zip(left, right), 1):
                if any(s is None or _marked(s) for s in (a, b)):
                    uncertain.append([position, i, j])
                elif a != b:
                    different.append([position, i, j])
    return {
        "images": len(frames), "expected_rows": sum(counts.values()), "compared_rows": compared,
        "unaligned": unaligned, "uncertain_at": uncertain, "different_at": different,
        "repeats": repeats, "review": not compared or bool(unaligned or uncertain or different or repeats),
    }


def _legible_label(value):
    return (nonempty(value) and value == value.strip() and value.isprintable()
            and not any(mark in value for mark in ("?", "[", "]", "...", "…", "\ufffd")))


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A catalogue can misplace an inserted leaf even if every file passes its checksum.
def check_folios(data):
    """Compare the sides seen on each image with an independently ordered list."""
    if not isinstance(data, dict) or set(data) != {"expected", "frames"}:
        raise ValueError("expected an ordered page list and frames")
    expected, frames = data["expected"], data["frames"]

    if not isinstance(frames, list):
        raise ValueError("give a list of frames")
    groups, copies = [], {}
    for image, frame in enumerate(frames, 1):
        if not isinstance(frame, dict) or set(frame) != {"sha256", "pages"}:
            raise ValueError("each frame needs sha256 and pages")
        key = frame["sha256"]
        if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("expected a lowercase SHA-256 digest")
        copies.setdefault(key, []).append(image)
        groups.append(frame["pages"])
    report = _side_positions(expected, groups)
    reused = [positions for positions in copies.values() if len(positions) > 1]
    report.update(images=len(groups), reused_images=reused, review=report["review"] or bool(reused))
    return report


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A repeat can hide a gap in equal totals.
# Each unread slot can cover at most one missing side, at any position if order is ignored.
def catalogue_counts(data):
    """Test the captions before inspecting the images. Never invent a checksum for an unseen scan."""
    if not isinstance(data, dict) or set(data) != {"expected", "captions"}:
        raise ValueError("expected an ordered side list and catalogue captions")
    expected, captions = data["expected"], data["captions"]
    if not isinstance(captions, list):
        raise ValueError("give a list of captions")
    report = _side_positions(expected, captions)
    listed = sum(map(len, captions))
    in_order = listed == len(expected) and all(
        value is None or value == known
        for value, known in zip((side for group in captions for side in group), expected)
    )
    report.update(
        captions=len(captions), listed=listed, fits_order=in_order,
        minimum_missing=max(0, len(report["missing"]) - len(report["unread_at"])),
    )
    return report


def _side_positions(expected, groups):
    if not isinstance(expected, list) or not expected or not all(map(_legible_label, expected)):
        raise ValueError("give distinct legible page labels without outer spaces")
    order = {key: index for index, key in enumerate(expected, 1)}
    if len(order) != len(expected):
        raise ValueError("give unique expected labels")

    seen = {}
    unread, outside, backwards = [], [], []
    previous = None
    for image, pages in enumerate(groups, 1):
        if not isinstance(pages, list) or not pages:
            raise ValueError("give page labels or null for each unreadable side")
        for side, name in enumerate(pages, 1):
            loc = [image, side]
            if name is None:
                unread.append(loc)
                continue
            if not _legible_label(name):
                raise ValueError("use a page label or null")
            if name not in order:
                outside.append(loc)
                continue
            index = order[name]
            seen.setdefault(index, []).append(loc)
            if previous is not None and index < previous:
                backwards.append(loc)
            previous = index

    gaps = [index for index in order.values() if index not in seen]
    repeats = [positions for positions in seen.values() if len(positions) > 1]
    return {
        "expected": len(order), "seen": len(seen),
        "missing": gaps, "repeated_at": repeats,
        "unread_at": unread, "outside_at": outside, "backwards_at": backwards,
        "review": bool(gaps or repeats or unread or outside or backwards),
    }


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A new title can share an image with the end of a previous section.
def _section(value, *, target=False):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("give place, year and section in that order")
    for i, field in enumerate(value):
        if field is None and not target:
            continue
        if i == 1:
            if type(field) is not int or not 1 <= field <= 9999:
                raise ValueError("use a year from 1 through 9999")
        elif not _legible_label(field):
            raise ValueError("give clear labels or null for an unknown field")


def check_sections(data):
    """Compare a selection with a separate survey of the headings in reading order."""
    if not isinstance(data, dict) or set(data) != {"target", "frames", "selected"}:
        raise ValueError("expected target, frames and selected")
    target, frames, selected = data["target"], data["frames"], data["selected"]
    _section(target, target=True)
    if not isinstance(frames, list) or not frames or not all(isinstance(f, list) and f for f in frames):
        raise ValueError("give at least one observation per image")
    if not isinstance(selected, list):
        raise ValueError("give a list of selected positions")
    chosen = set()
    for pos in selected:
        if (not isinstance(pos, list) or len(pos) != 2 or not all(type(v) is int for v in pos)
                or not 1 <= pos[0] <= len(frames) or not 1 <= pos[1] <= len(frames[pos[0] - 1])):
            raise ValueError("use image and observation numbers starting at one")
        chosen.add(tuple(pos))
    if len(chosen) != len(selected):
        raise ValueError("a position was selected twice")

    runs, resumed, missed, outside = [], [], [], []
    unknown_in, unknown_out = [], []
    total = matched = 0
    adjacent = different = False
    for image, frame in enumerate(frames, 1):
        for part, seen in enumerate(frame, 1):
            _section(seen)
            total += 1
            pos = [image, part]
            included = (image, part) in chosen
            if any(v is not None and v != t for v, t in zip(seen, target)):
                if included:
                    outside.append(pos)
                adjacent = False
                different = True
            elif None in seen:
                (unknown_in if included else unknown_out).append(pos)
                adjacent = False
            else:
                matched += 1
                if not included:
                    missed.append(pos)
                if adjacent:
                    runs[-1][1] = pos
                else:
                    if runs and different:
                        resumed.append(pos)
                    runs.append([pos, pos])
                adjacent = True
                different = False

    return {
        "images": len(frames), "observations": total, "selected": len(chosen), "matched": matched,
        "runs": runs, "resumed_at": resumed, "missed_at": missed, "outside_at": outside,
        "unknown_in": unknown_in, "unknown_out": unknown_out,
        "review": not matched or bool(missed or outside or unknown_in or unknown_out),
    }


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. The same number on the same page can refer to someone in a different column.
def check_references(data):
    """Check citations against an independent list of numbered slots. Return citation positions only."""
    if not isinstance(data, dict) or set(data) != {"images", "references"}:
        raise ValueError("expected images and references")
    images, refs = data["images"], data["references"]
    if not isinstance(images, dict) or not images or not isinstance(refs, list) or not refs:
        raise ValueError("give an image index and a nonempty list of references")

    def image_key(key):
        return isinstance(key, str) and re.fullmatch("[a-f0-9]{64}", key)

    def positive(value):
        return type(value) is int and value > 0

    def column(value):
        return nonempty(value) and value == value.strip()

    for key, image in images.items():
        if (not image_key(key) or not isinstance(image, dict) or set(image) != {"complete", "rows"}
                or type(image["complete"]) is not bool or not isinstance(image["rows"], list)):
            raise ValueError("each image needs a lowercase SHA-256 key, a complete flag and rows")
        for row in image["rows"]:
            if (not isinstance(row, list) or len(row) != 2
                    or row[0] is not None and not column(row[0])
                    or row[1] is not None and not positive(row[1])):
                raise ValueError("give a column and a positive integer per slot, with null for unreadable cells")

    flags = {name: [] for name in ("unknown_image", "incomplete", "uncertain", "absent",
                                    "other_column", "wrong_row", "ambiguous")}
    for index, ref in enumerate(refs, 1):
        if (not isinstance(ref, dict) or set(ref) - {"sha256", "column", "number", "row"}
                or not image_key(ref.get("sha256")) or not column(ref.get("column"))
                or not positive(ref.get("number")) or "row" in ref and not positive(ref["row"])):
            raise ValueError("cite the original hash, column, positive number and optional positive row")
        image = images.get(ref["sha256"])
        if image is None:
            flags["unknown_image"].append(index)
            continue
        if not image["complete"]:
            flags["incomplete"].append(index)
            continue
        rows = image["rows"]
        col, number, pos = ref["column"], ref["number"], ref.get("row")
        if pos is not None and pos > len(rows):
            flags["wrong_row"].append(index)
            continue
        scope = rows if pos is None else [rows[pos - 1]]
        if scope.count([col, number]) > 1:
            flags["ambiguous"].append(index)
        elif any(None in row and row[0] in (col, None) and row[1] in (number, None) for row in scope):
            flags["uncertain"].append(index)
        elif [col, number] not in scope:
            if pos is not None and [col, number] in rows:
                flags["wrong_row"].append(index)
            elif any(n == number for _, n in scope):
                flags["other_column"].append(index)
            else:
                flags["absent"].append(index)
    review = sum(map(len, flags.values()))
    return {"references": len(refs), "matched": len(refs) - review, "review": bool(review), **flags}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("manifest", type=Path, nargs="?")
    checks = {
        "numbers": (numbering, "one numbered column in book order, in a separate JSON file"),
        "extra_row": (extra_row_counts, "test one surplus row against order and written figures"),
        "tally": (tally_counts, "written figures and one column mark per person"),
        "allocations": (allocation_counts, "written totals and possible columns for each person"),
        "months": (monthly_counts, "monthly totals and event rows in a separate JSON file"),
        "ages": (age_counts, "ages and dates in a separate JSON file"),
        "pairs": (pair_counts, "row counts, candidates and an optional test_pair in JSON"),
        "sections": (check_sections, "compare the selected positions with a separate survey of headings"),
        "catalogue": (catalogue_counts, "compare catalogue captions with expected sides before download"),
        "folios": (check_folios, "expected page order and sides seen on each image"),
        "references": (check_references, "image index and citations to check"),
        "omit_one": (omit_one_counts, "omit each step on the same clear rows and count pairs that depend on it"),
        "repeats": (repeat_counts, "one reading with ordered groups of columns"),
        "partial_repeats": (partial_repeat_counts, "a clear first key followed by possibly incomplete fields"),
        "rows": (compare_rows, "two readings by image in a separate JSON file"),
    }
    for name, (_, description) in checks.items():
        inputs.add_argument("--" + name.replace("_", "-"), type=Path, action=SingleInput, help=description)
    parser.add_argument("--root", type=Path, action=SingleInput, help="image directory, defaults to the manifest directory")
    parser.add_argument("--before", type=Path, action=SingleInput, help="previous manifest, its images are not needed")
    args = parser.parse_args(argv)
    if args.manifest is None:
        if args.before or args.root:
            parser.error("--before and --root require a scan manifest")
        name = next(key for key in checks if getattr(args, key) is not None)
        path, evaluate = getattr(args, name), checks[name][0]
        try:
            column = loads_unique(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, RecursionError):
            parser.error("cannot read the input file as UTF-8 JSON with unique keys")
        try:
            result = evaluate(column)
        except ValueError as error:
            # Only fixed messages from the checks are safe to print. JSON errors may contain private data.
            parser.error(str(error))
        print(json.dumps(result))
        return int(result["review"])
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
