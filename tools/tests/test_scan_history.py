"""Edit a synthetic scan inventory the way a tired researcher would, and see whether the first reading survives."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_scans

QUOTE = "Vera, daughter of Maria Sokolova"
OTHER = "Varvara, daughter of Maria Sokolova"


def page(name):
    return f"synthetic page {name}".encode()


def reading(uid, reader, text=QUOTE, blind=True, **more):
    return dict(id=uid, reader=reader, text=text, blind=blind, **more)


def frame(uid, number, group, readings, locator="female column, No. 7", **more):
    entry = dict(locator=locator, independence_group=group, coverage="whole row", status="read",
                 decision="compare the letters", readings=readings)
    entry.update(more)
    return dict(id=uid, file=uid + ".pgm", archive="parish book 1916", frame=number,
                sha256=sha256(page(uid)).hexdigest(), entries=[entry])


class ScanHistory(unittest.TestCase):
    def setUp(self):
        self.old = dict(expected=["f1", "f2"], frames=[
            frame("f1", "41", "act-a", [reading("r1", "one", OTHER), reading("r2", "two")], status="conflict"),
            frame("f2", "42", "act-b", [reading("r3", "one", "Anna, daughter of Olga Petrova")])])
        self.new = deepcopy(self.old)
        self.images = {uid + ".pgm": page(uid) for uid in ("f1", "f2")}
        self.first, self.second = self.new["frames"]
        self.entry = self.first["entries"][0]

    def run_cli(self, before=True, new=None, old=None):
        """Only the new images exist. The files of the earlier manifest may be long gone."""
        with TemporaryDirectory() as td:
            folder = Path(td)
            (folder / "images").mkdir()
            for name, data in self.images.items():
                (folder / "images" / name).write_bytes(data)
            (folder / "new.json").write_text(json.dumps(new or self.new), encoding="utf-8")
            (folder / "old.json").write_text(json.dumps(old or self.old), encoding="utf-8")
            command = [sys.executable, str(ROOT / "tools/check_scans.py"), "new.json", "--root", "images"]
            result = subprocess.run(command + ["--before", "old.json"] * before, cwd=folder,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        for private in ("Vera", "Varvara", "Anna", "Sokolova", "parish", "act-", "No. 7", ".pgm"):
            self.assertNotIn(private, result.stdout + result.stderr)
        return result.returncode, result.stdout

    def lost(self, *messages):
        """The new file alone looks valid. Only the comparison shows the loss."""
        self.assertEqual(self.run_cli(before=False)[0], 0)
        code, out = self.run_cli()
        self.assertEqual(code, 1, out)
        errors = json.loads(out)["errors"]
        for message in messages:
            self.assertTrue(any(message in e for e in errors), (message, errors))
        return errors

    def kept(self):
        code, out = self.run_cli()
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out), check_scans.report(self.new))

    def add(self, item):
        self.new["frames"].append(item)
        self.new["expected"].append(item["id"])
        self.images[item["file"]] = page(item["id"])

    # --- losses
    def test_replaced_image_with_a_new_checksum(self):
        self.images["f1.pgm"] = page("another leaf")
        self.assertEqual(self.run_cli()[0], 1)
        self.first["sha256"] = sha256(self.images["f1.pgm"]).hexdigest()
        self.assertEqual(len(self.lost("before.frames[0]: another image")), 1)

    def test_images_swapped_between_frames(self):
        for key in ("file", "sha256"):
            self.first[key], self.second[key] = self.second[key], self.first[key]
        self.assertEqual(len(self.lost("before.frames[0]: another", "before.frames[1]: another")), 2)

    def test_changed_coordinates_locator_or_origin(self):
        for target, key in ((self.first, "archive"), (self.first, "frame"),
                            (self.entry, "locator"), (self.entry, "independence_group")):
            with self.subTest(key):
                kept, target[key] = target[key], "elsewhere"
                self.assertEqual(len(self.lost("before.frames[0]")), 1)
                target[key] = kept

    def test_locator_change_does_not_hide_a_changed_text(self):
        self.entry["locator"] = "male column, No. 7"
        self.entry["readings"][0]["text"] = QUOTE
        self.lost("entries[0]: the locator", "readings[0]: changed in place (text)")

    def test_first_reading_deleted_or_replaced_under_a_new_id(self):
        first = self.entry["readings"].pop(0)
        self.entry["status"] = "read"
        self.lost("readings[0]: the reading disappeared")
        self.entry["readings"].append(dict(first, id="r9"))
        self.lost("readings[0]: the reading disappeared")

    def test_reading_dropped_by_marking_the_entry_unread(self):
        self.entry.update(status="unread", readings=[])
        self.lost("readings[0]: the reading disappeared", "readings[1]: the reading disappeared")

    def test_reading_moved_to_another_entry(self):
        self.second["entries"][0]["readings"].append(self.entry["readings"].pop())
        self.lost("before.frames[0].entries[0].readings[1]: the reading moved")

    def test_words_reader_or_blind_flag_rewritten_in_place(self):
        self.old["frames"][0]["entries"][0]["readings"][1]["blind"] = False
        self.entry["readings"][1]["blind"] = False
        for k, key, value in ((0, "text", QUOTE), (0, "reader", "three"), (1, "blind", True), (0, "blind", False)):
            with self.subTest(key=key, value=value):
                version = self.entry["readings"][k]
                kept, version[key] = version[key], value
                self.assertEqual(len(self.lost(f"readings[{k}]: changed in place ({key})")), 1)
                version[key] = kept

    def test_withdrawal_cannot_be_undone_or_its_reason_rewritten(self):
        self.correct()
        self.old = deepcopy(self.new)
        self.entry["readings"][-1]["correction"] = "another reason"
        self.lost("readings[2]: changed in place (correction)")
        self.entry["readings"][0].pop("withdrawn")
        for key in ("supersedes", "correction"):
            self.entry["readings"][-1].pop(key)
        self.lost("readings[0]: changed in place (withdrawn)", "readings[2]: changed in place (supersedes")

    def test_existing_reading_cannot_become_the_correction(self):
        for data in (self.old, self.new):
            data["frames"][0]["entries"][0]["readings"][1]["blind"] = False
        self.entry["readings"][0]["withdrawn"] = True
        self.entry["readings"][1].update(supersedes="r1", correction="the first name differs")
        self.lost("readings[1]: changed in place (supersedes, correction)")

    def test_frame_removed_from_both_lists(self):
        self.new["frames"].pop(0)
        self.assertEqual(self.run_cli(before=False)[0], 1)
        self.new["expected"].remove("f1")
        self.lost("before.frames[0]: the frame disappeared")

    def test_conflict_or_coverage_settled_without_a_word(self):
        self.entry["status"] = "read"
        self.lost("entries[0]: coverage or status changed")
        self.entry.update(status="conflict", coverage="whole book")
        self.lost("entries[0]: coverage or status changed")
        self.entry.update(status="read", coverage="whole row", decision="one name in two spellings")
        self.kept()

    def test_unread_entry_dropped(self):
        unread = dict(self.entry, locator="No. 8", status="unread", readings=[], independence_group="unknown")
        self.old["frames"][0]["entries"].append(unread)
        self.lost("entries[1]: an unread entry disappeared")
        self.first["entries"].append(dict(unread, locator="male column, No. 8", status="read",
                                          independence_group="act-c", readings=[reading("r9", "one", "Ivan")]))
        self.kept()

    # --- ordinary work
    def test_unchanged_and_reordered(self):
        self.kept()
        self.entry["readings"].reverse()
        self.new["frames"].reverse()
        self.new["expected"].reverse()
        self.kept()

    def test_file_renamed_with_the_same_bytes(self):
        self.images["renamed"] = self.images.pop("f1.pgm")
        self.first["file"] = "renamed"
        self.kept()

    def test_new_images_entries_and_readings(self):
        self.add(frame("f3", "41, crop", "act-a", [reading("r4", "one", OTHER, blind=False)]))
        self.add(frame("f4", "43", "act-d", [reading("r5", "one", "Pavel, son of Ivan")]))
        self.first["entries"].append(dict(self.entry, locator="No. 8", readings=[reading("r6", "one", "Oleg")]))
        self.entry["readings"].append(reading("r7", "three"))
        self.entry.update(status="read", coverage="row and margin")
        self.kept()

    def correct(self, **more):
        self.entry["readings"][0]["withdrawn"] = True
        self.entry["readings"].append(reading("r8", "one", blind=False, supersedes="r1",
                                              correction="the first name differs"))
        self.entry["readings"][-1].update(more)

    def test_withdrawal_with_a_correction(self):
        self.correct()
        self.entry["status"] = "read"
        self.kept()
        self.assertEqual(check_scans.report(self.new)["withdrawn"], 1)

    # --- blind readings
    def test_correction_is_never_blind(self):
        for reader in ("one", "three"):
            with self.subTest(reader):
                self.new = deepcopy(self.old)
                self.entry = self.new["frames"][0]["entries"][0]
                self.correct(reader=reader, blind=True)
                self.assertEqual(self.run_cli(before=False)[0], 1)
                self.entry["readings"][-1]["blind"] = False
                self.assertEqual(self.run_cli(before=False)[0], 0)

    def test_same_reader_repeating_one_act_on_another_image(self):
        self.add(frame("f3", "41, crop", "act-a", [reading("r4", "one", OTHER.replace(" ", "  "))]))
        repeat = self.new["frames"][-1]["entries"][0]
        for turn in (1, 2):    # the order of frames does not matter
            self.assertEqual(self.run_cli(before=False)[0], 1)
            self.new["frames"].reverse()
        for change in ({"blind": False}, {"reader": "three"}, {"text": "Witness: Pavel Orlov"}):
            kept = dict(repeat["readings"][0])
            repeat["readings"][0].update(change)
            self.assertEqual(self.run_cli(before=False)[0], 0, change)
            repeat["readings"][0] = kept
        repeat["independence_group"] = "act-c"
        self.assertEqual(self.run_cli(before=False)[0], 0)

    def test_one_word_note_may_recur_on_two_images(self):
        self.entry["readings"][0]["text"] = "unclear"
        self.add(frame("f3", "41, crop", "act-a", [reading("r4", "one", "unclear")]))
        self.assertEqual(self.run_cli(before=False)[0], 0)

    def test_false_blind_flag_from_an_older_manifest_can_be_repaired(self):
        self.correct(blind=True)
        self.entry["readings"][-1]["reader"] = "three"
        self.add(frame("f3", "41, crop", "act-a", [reading("r4", "two")]))
        self.old = deepcopy(self.new)
        self.assertEqual(self.run_cli()[0], 1)
        self.entry["readings"][-1]["blind"] = False
        self.new["frames"][-1]["entries"][0]["readings"][0]["blind"] = False
        self.kept()
        self.entry["readings"][0]["blind"] = False
        self.lost("readings[0]: changed in place (blind)")

    # --- the earlier manifest itself
    def test_earlier_manifest_must_be_valid_but_needs_no_images(self):
        for change in (lambda d: d["frames"].pop(), lambda d: d["frames"][0].update(sha256="0"),
                       lambda d: d["frames"][0].update(file="../f1"), lambda d: d["frames"][0].update(entries=[]),
                       lambda d: d["frames"][0]["entries"][0]["readings"][0].pop("text"),
                       lambda d: d.update(frames=None)):
            old = deepcopy(self.old)
            change(old)
            code, out = self.run_cli(old=old)
            self.assertEqual(code, 1)
            self.assertTrue(all(e.startswith("before: ") for e in json.loads(out)["errors"]), out)
        old = deepcopy(self.old)
        old["frames"][0]["file"] = "gone.pgm"
        self.assertEqual(self.run_cli(old=old)[0], 0)
        self.assertEqual(self.run_cli(old=[1])[0], 1)

    def test_unreadable_earlier_manifest(self):
        with TemporaryDirectory() as td:
            (Path(td) / "f1.pgm").write_bytes(page("f1"))
            data = dict(expected=["f1"], frames=[self.first])
            (Path(td) / "new.json").write_text(json.dumps(data), encoding="utf-8")
            (Path(td) / "twice.json").write_text('{"frames": [], "frames": []}', encoding="utf-8")
            for name in ("missing.json", "twice.json"):
                result = subprocess.run([sys.executable, str(ROOT / "tools/check_scans.py"), "new.json",
                                         "--before", name], cwd=td, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual(result.returncode, 2)

    def test_untyped_correction_does_not_crash(self):
        for data in (self.old, self.new):
            data["frames"][0]["entries"][0]["readings"][0]["correction"] = [1]
        self.kept()


if __name__ == "__main__":
    unittest.main()
