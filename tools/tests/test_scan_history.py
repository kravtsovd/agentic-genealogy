"""Edit a synthetic scan inventory the way a tired researcher would, and see whether the first reading survives."""
from copy import deepcopy
from datetime import date
from hashlib import sha256
from itertools import combinations, product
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


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Keep equal totals from obscuring a substitution between two rows.
class Ages(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(birth="2023-02-01", death="2023-04-01", age=2, unit="months"),
                     dict(birth="2023-07-01", death="2023-08-30", age=2, unit="months")]
        self.data = dict(calendar="gregorian", rows=self.rows)

    def cli(self, raw, *extra):
        with TemporaryDirectory() as td:
            source = Path(td) / "cases.json"
            source.write_text(raw, encoding="utf-8")
            command = [sys.executable, str(ROOT / "tools/check_scans.py"), "--ages", "cases.json", *extra]
            p = subprocess.run(command, cwd=td, capture_output=True, text=True)
            for private in ("2023", "Sokolova", "private-note"):
                self.assertNotIn(private, p.stdout + p.stderr)
            return p.returncode, p.stdout

    def test_equal_totals_different_rows(self):
        code, raw = self.cli(json.dumps(self.data))
        self.assertEqual(code, 1)
        result = json.loads(raw)
        for name in ("at_death", "thirty_day_months"):
            self.assertEqual(result["totals"][name], dict(tested=2, matched=1))
        self.assertEqual(result["totals"]["at_burial"], dict(tested=0, matched=0))
        self.assertEqual(result["review_at"], [1, 2])
        self.assertEqual([r["differs"] for r in result["rows"]], [["thirty_day_months"], ["at_death"]])
        self.assertEqual([r["elapsed_days"] for r in result["rows"]], [59, 60])

    def test_events_can_shift_the_result(self):
        self.rows[0].update(baptism="2023-02-03", burial="2023-04-04")
        self.rows[1].update(age=1, burial="2023-09-01")
        result = check_scans.age_counts(self.data)
        self.assertEqual(result["totals"]["at_death"], dict(tested=2, matched=2))
        self.assertEqual(result["totals"]["from_baptism"], dict(tested=1, matched=0))
        self.assertEqual(result["totals"]["at_burial"], dict(tested=2, matched=1))
        self.assertEqual(result["review_at"], [1, 2])

    def test_whole_units_at_day_zero_and_week_boundary(self):
        self.rows[:] = [dict(birth="2024-02-28", death=f"2024-03-0{d}", age=a, unit=u)
                        for d, a, u in ((1, 2, "days"), (5, 0, "weeks"), (6, 1, "weeks"))]
        self.rows.append(dict(birth=date.min.isoformat(), death=date.min.isoformat(), age=0, unit="days"))
        self.rows.append(dict(birth=date.max.isoformat(), death=date.max.isoformat(), age=0, unit="years"))
        code, text = self.cli(json.dumps(self.data))
        self.assertEqual(code, 0, text)
        result = json.loads(text)
        self.assertEqual(result["review_at"], [])
        self.assertEqual([r["values"]["at_death"] for r in result["rows"]], [2, 0, 1, 0, 0])
        self.assertTrue(all(r["values"]["thirty_day_months"] is None for r in result["rows"]))

    def test_short_month_does_not_move_the_next_anniversary(self):
        self.rows[:] = [dict(birth="2023-01-31", death=end, age=1, unit="months")
                        for end in ("2023-02-28", "2023-03-30", "2023-03-31")]
        self.rows.append(dict(birth="2024-02-29", death="2025-02-28", age=1, unit="years"))
        result = check_scans.age_counts(self.data)
        self.assertEqual([r["values"]["at_death"] for r in result["rows"]], [1, 1, 2, 1])

    def test_calendar_must_allow_the_whole_day(self):
        century = "19" + "00"
        self.rows[0].update(birth=century + "-02-29", death=century + "-03-01", age=1, unit="days")
        with self.assertRaises(ValueError):
            check_scans.age_counts(self.data)
        self.data["calendar"] = "julian"
        self.assertEqual(check_scans.age_counts(self.data)["rows"][0]["elapsed_days"], 1)
        self.rows[0]["birth"] = century + "-02-30"
        with self.assertRaises(ValueError):
            check_scans.age_counts(self.data)

    def test_blank_and_reversed_dates_stay_visible(self):
        self.rows[:] = [dict(self.rows[0], **change) for change in (
            {"age": None}, {"death": None}, {"unit": None}, {"birth": None},
            {"death": "2023-01-01"}, {"baptism": "2023-04-02"}, {"burial": "2023-03-20"},
            {"birth": None, "death": None, "baptism": "2023-05-01", "burial": "2023-04-01"})]
        result = check_scans.age_counts(self.data)
        self.assertEqual(result["review_at"], list(range(1, 9)))
        self.assertEqual(result["totals"]["at_death"]["tested"], 2)
        self.assertIsNone(result["rows"][2]["values"]["at_death"])
        self.assertIsNone(result["rows"][4]["values"]["at_death"])
        self.assertEqual(result["rows"][4]["elapsed_days"], -31)
        self.assertEqual([r["out_of_order"] for r in result["rows"]], [False] * 4 + [True] * 4)

    def test_bad_shape_and_format_do_not_print_input(self):
        for obj in (None, [], {}, dict(rows=self.rows), dict(self.data, rows=[]),
                    dict(self.data, calendar=[]), dict(self.data, extra=True),
                    dict(self.data, rows=[None]), dict(self.data, rows=[{}])):
            with self.assertRaises(ValueError):
                check_scans.age_counts(obj)
        for change in (dict(age=True), dict(age=1.0), dict(age=-1), dict(age="1"), dict(unit="day"),
                       dict(unit=[]), dict(birth=True), dict(birth=f"{date.min.year - 1:04d}-01-01"), dict(birth="2023-04"),
                       dict(death="2023-01-32"), dict(burial=0), dict(baptism={}), dict(name="private-note")):
            with self.assertRaises(ValueError):
                check_scans.age_counts(dict(self.data, rows=[dict(self.rows[0], **change)]))
        raw = json.dumps(self.data)
        for args in (("--root", "."), ("--before", "cases.json"), ("--ages", "cases.json"),
                     ("--rows", "cases.json"), ("cases.json",)):
            self.assertEqual(self.cli(raw, *args)[0], 2)
        for broken in (raw.replace('"age":', '"age": 0, "age":'), raw.replace("2023-02-01", "Sokolova"),
                       raw.replace('"unit":', '"private-note":')):
            self.assertEqual(self.cli(broken)[0], 2)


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

    def test_select_a_column_before_adding_a_reading(self):
        choose = check_scans.select_entry
        self.assertIs(choose(self.first), self.entry)
        male = frame("other", "41", "act-c", [reading("r4", "three")], "male column, No. 7")["entries"][0]
        self.first["entries"].insert(0, male)
        for address in (None, "", "   ", "No. 7", "No. 70", False):
            with self.assertRaises(ValueError):
                choose(self.first, address)
        self.assertIs(choose(self.first, " female column, No. 7 "), self.entry)
        self.assertIs(choose(self.first, male["locator"]), male)
        self.kept()
        self.first["entries"].append(deepcopy(male))
        with self.assertRaises(ValueError):
            choose(self.first, male["locator"])

    def test_bind_a_reading_to_the_original_key_when_the_display_label_changes(self):
        self.entry["locator_corrections"] = [dict(value="female column, No. 8", reason="new scan", reading_id="r2")]
        self.first["entries"].append(frame("f1", "41", "act-c", [reading("r4", "three")],
                                           "male column, No. 8")["entries"][0])
        with self.assertRaises(ValueError):
            check_scans.select_entry(self.first, self.entry["locator"])
        target = check_scans.select_entry(self.first, "female column, No. 8")
        new = reading("r5", "four", expected_locator=target["locator"])
        target["readings"].append(new)
        self.kept()
        self.old = deepcopy(self.new)
        del new["expected_locator"]
        self.lost("expected_locator")
        for wrong in (False, " ", None, {}, "male column, No. 8", "female column, No. 8"):
            new["expected_locator"] = wrong
            code, out = self.run_cli(before=False)
            self.assertEqual(code, 1, out)
            self.assertIn("expected_locator", out)

    def test_cannot_add_a_claim_about_the_original_target_retroactively(self):
        self.entry["readings"][0]["expected_locator"] = self.entry["locator"]
        self.lost("expected_locator")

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

    @staticmethod
    def address(value="female column, No. 17", ref="r2"):
        return dict(value=value, reason="Vera follows the sixteenth line", reading_id=ref)

    def test_correct_address_without_moving_or_recounting_the_reading(self):
        before = check_scans.report(self.old)
        self.assertEqual(check_scans.current_locator(self.entry), self.entry["locator"])
        self.entry["locator_corrections"] = [self.address()]
        self.kept()
        self.assertEqual(check_scans.current_locator(self.entry), "female column, No. 17")
        self.assertEqual(check_scans.report(self.new), dict(before, locator_corrections=1))
        self.assertEqual(self.entry["locator"], self.old["frames"][0]["entries"][0]["locator"])
        self.assertEqual(self.entry["readings"], self.old["frames"][0]["entries"][0]["readings"])

    def test_restore_original_address_with_a_second_decision(self):
        self.entry["locator_corrections"] = [self.address()]
        self.old = deepcopy(self.new)
        self.entry["locator_corrections"].append(dict(self.address(self.entry["locator"], "r1"),
                                                       reason="the column restarts here"))
        self.kept()
        self.assertEqual(check_scans.current_locator(self.entry), self.entry["locator"])
        self.assertEqual(check_scans.report(self.new)["locator_corrections"], 2)

    def test_lost_or_changed_address_decision(self):
        self.old["frames"][0]["entries"][0]["locator_corrections"] = [self.address()]
        self.lost("locator correction history changed")
        for patch in (dict(value="No. 42"), dict(reading_id="r1"), dict(reason="another reason")):
            with self.subTest(patch=patch):
                self.entry["locator_corrections"] = [dict(self.address(), **patch)]
                self.lost("locator correction history changed")

    def test_address_requires_a_reading_here(self):
        for ref in ("r3", "unknown", "r2 ", " ", None, ["r1"]):
            with self.subTest(ref=ref):
                self.entry["locator_corrections"] = [self.address(ref=ref)]
                self.assertEqual(self.run_cli()[0], 1)

    def test_unread_entries_cannot_have_locator_corrections(self):
        self.entry.update(status="unread", readings=[], locator_corrections=[self.address()])
        self.assertEqual(self.run_cli(before=False)[0], 1)

    def test_invalid_locator_corrections(self):
        valid = self.address()
        bad_items = [None, [], "x", {}, {"value": "new"}, dict(valid, extra=2),
                     dict(valid, reason=" "), dict(valid, value=3), self.address(self.entry["locator"] + " ")]
        for value in [None, {}, False, valid, [valid, valid]] + [[x] for x in bad_items]:
            with self.subTest(value=value):
                self.entry["locator_corrections"] = value
                self.assertEqual(self.run_cli()[0], 1)

    def test_current_address_needs_support_after_a_withdrawal(self):
        self.entry["locator_corrections"] = [self.address(ref="r1")]
        self.old = deepcopy(self.new)
        self.correct()
        self.assertEqual(self.run_cli()[0], 1)
        self.entry["locator_corrections"].append(dict(self.address(ref="r8"),
                                                       reason="the name changed, the number still matches"))
        self.kept()
        self.assertEqual(check_scans.report(self.new)["withdrawn"], 1)

    def test_duplicate_current_address_in_either_order(self):
        self.entry["locator_corrections"] = [self.address()]
        second = frame("extra", "41", "act-c", [reading("r9", "two")], locator="female column, No. 17 ")
        self.first["entries"].append(second["entries"][0])
        for _ in range(2):
            self.first["entries"].reverse()
            self.assertIn("duplicate current locator", self.run_cli()[1])
        second["entries"][0]["locator_corrections"] = [self.address("male column, No. 17", "r9")]
        self.kept()

    def test_address_correction_cannot_excuse_replacing_original_key(self):
        self.entry["locator_corrections"] = [self.address()]
        self.entry["locator"] = "female column, No. 9"
        self.lost("locator of an earlier reading changed")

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


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Enumerate readings independently of the arithmetic used to test the written figures.
class TallyCounts(unittest.TestCase):
    def test_count_already_excludes_the_written_figures(self):
        data = dict(written=[3, 1], total=4, rows=["f", "f", "m", None])
        old = deepcopy(data)
        result = check_scans.tally_counts(data)
        self.assertEqual(data, old)
        self.assertEqual(result["minimum"], [1, 2])
        self.assertEqual(result["maximum"], [2, 3])
        self.assertEqual(result["unknown_at"], [4])
        self.assertEqual(result["matches"], [False, False])
        self.assertTrue(result["total_matches"])
        self.assertFalse(result["possible"])

    def test_one_unclear_mark_cannot_supply_two_shortfalls(self):
        out = check_scans.tally_counts(dict(written=[2, 2], rows=["f", None, "m"]))
        self.assertEqual(out["matches"], [None, None])
        self.assertIs(out["possible"], False)
        self.assertTrue(out["review"])

    def test_unreadable_figures_and_empty_input_never_pass(self):
        result = check_scans.tally_counts(dict(written=[None, None], rows=["m"]))
        self.assertIsNone(result["possible"])
        self.assertTrue(result["review"])
        self.assertTrue(check_scans.tally_counts(dict(written=[0, 0], rows=[]))["review"])
        out = check_scans.tally_counts(dict(written=[None, 0], total=1, rows=["m"]))
        self.assertTrue(out["possible"])
        self.assertTrue(out["review"])
        self.assertEqual(out["written"], [None, 0])

    def test_each_small_tally_against_every_completion(self):
        for size in range(5):
            choices = [None, *range(size + 2)]
            for rows in product(("m", "f", None), repeat=size):
                outcomes = set()
                for fill in product(("m", "f"), repeat=rows.count(None)):
                    remaining = iter(fill)
                    whole = [x or next(remaining) for x in rows]
                    outcomes.add((whole.count("m"), whole.count("f")))
                for a, b in product(choices, repeat=2):
                    totals = [None, size, size + 1]
                    for total in totals:
                        data = dict(written=[a, b], total=total, rows=list(rows))
                        actual = check_scans.tally_counts(data)
                        expected = any(a in (None, m) and b in (None, f) and total in (None, m + f)
                                       for m, f in outcomes)
                        if a is b is total is None:
                            expected = None
                        self.assertIs(actual["possible"], expected)
                        clean = bool(rows and None not in rows and None not in (a, b) and expected)
                        self.assertIs(actual["review"], not clean)

    def test_month_checks_use_only_their_own_date_column(self):
        month, other = "1901-01", "1901-02"
        data = dict(section="deaths", totals={month: [1, 1]},
                    rows=[["m", month, month], ["f", month, other], [None, month, month]])
        out = check_scans.monthly_counts(data)["months"][month]
        self.assertFalse(out["death_possible"])
        self.assertTrue(out["burial_possible"])
        self.assertEqual(out["burial_matches"], [None, None])
        data["rows"][1][2] = None
        out = check_scans.monthly_counts(data)["months"][month]
        self.assertIsNone(out["burial_possible"])
        self.assertFalse(out["death_possible"])

    def test_malformed_inputs(self):
        valid = dict(written=[1, 0], rows=["m"])
        for patch in (dict(total=True), dict(total=-1), dict(written=1), dict(written=[1]),
                      dict(written=[1, 0, 0]), dict(written=[1.0, 0]), dict(written=[0, False]),
                      dict(written=[-1, 1]), dict(rows="m"), dict(rows=[{}]), dict(rows=["M"]),
                      dict(extra="private")):
            with self.assertRaises(ValueError):
                check_scans.tally_counts({**valid, **patch})
        for bad in (None, {}, [], dict(rows=[]), dict(written=[1, 0])):
            with self.assertRaises(ValueError):
                check_scans.tally_counts(bad)

    def test_tally_cli_is_separate_and_keeps_bad_inputs_private(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "counts.json"
            def invoke(source, *extra):
                path.write_text(source, encoding="utf-8-sig")
                return subprocess.run([sys.executable, str(ROOT / "tools/check_scans.py"),
                                       "--tally", str(path), *extra], text=True, capture_output=True)
            valid = '{"written":[0,1],"rows":["f"]}'
            self.assertEqual(invoke(valid).returncode, 0)
            result = invoke('{"written":[0,1],"rows":[null]}')
            self.assertEqual(result.returncode, 1)
            self.assertTrue(json.loads(result.stdout)["possible"])
            for source in ('{"written":[1,0],"rows":["secret_text"]}',
                           '{"written":[1,0],"rows":[],"rows":["secret_text"]}'):
                result = invoke(source)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("secret_text", result.stdout + result.stderr)
            for option in ("--months", "--rows", "--tally", "--numbers", "--pairs", "--references", "--folios", "--root", "--before"):
                self.assertEqual(invoke(valid, option, str(path)).returncode, 2)


class MonthlyCounts(unittest.TestCase):
    def setUp(self):
        self.data = dict(section="deaths", totals={"1901-01": [1, 1]},
                         rows=[["m", "1901-01", "1901-01"], ["f", "1901-01", "1901-01"]])

    def run_months(self, text, *extra):
        with TemporaryDirectory() as td:
            (Path(td) / "list.json").write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, str(ROOT / "tools/check_scans.py"),
                                   "--months", "list.json", *extra], cwd=td, capture_output=True, text=True)

    # 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Check every date that could fit, not the first fit found.
    def test_only_a_mix_can_fit_the_two_months(self):
        a, b = "1901-01", "1901-02"
        data = dict(section="deaths", totals={a: [1, 1], b: [0, 1]},
                    rows=[["m", a, b], ["f", a, b], ["f", a, a]], headings=[b, a, None])
        pure = check_scans.monthly_counts(data)
        self.assertNotIn("mixed", pure)
        self.assertEqual(check_scans.monthly_counts(dict(data, mixed=False)), pure)
        data["mixed"] = True
        saved = deepcopy(data)
        process = self.run_months(json.dumps(data))
        self.assertEqual(process.returncode, 1)
        result = check_scans.monthly_counts(data)
        self.assertEqual(data, saved)
        self.assertEqual(json.loads(process.stdout), result)
        self.assertEqual(result.pop("mixed"), dict(possible=True, event_required_at=[1],
                                                  rite_required_at=[2], either_at=[]))
        self.assertEqual(result, pure)

    def test_a_single_crossing_cannot_fill_two_places(self):
        a, b, c = "1901-01", "1901-02", "1901-03"
        data = dict(section="births", totals={a: 1, b: 1}, mixed=True,
                    rows=[["m", a, b], ["f", c, c]], headings=[a, b])
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["months"][a]["birth_possible"])
        self.assertTrue(result["months"][b]["baptism_possible"])
        self.assertEqual(result["mixed"], {"possible": False})
        self.assertTrue(result["review"])

    def test_missing_month_is_not_evidence_of_no_rite(self):
        a, b = "1901-01", "1901-02"
        data = dict(section="births", totals={a: 1, b: 1}, mixed=True,
                    rows=[["m", a, b], [None, a, None]])
        self.assertEqual(check_scans.monthly_counts(data)["mixed"], {"possible": None, "missing_month_at": [2]})
        data["no_rite_at"] = [2]
        self.assertEqual(check_scans.monthly_counts(data)["mixed"]["rite_required_at"], [1])
        data["rows"][1][1] = None
        self.assertIsNone(check_scans.monthly_counts(data)["mixed"]["possible"])

    def test_mixed_works_on_months_without_repairing_the_days(self):
        data = dict(section="deaths", calendar="julian", mixed=True,
                    rows=[["m", "1901-02-31", "1901-01"], ["f", "1900-11", "1900-12"]],
                    totals={"1901-02": [1, None]})
        result = check_scans.monthly_counts(data)
        self.assertEqual(result["invalid_days_at"], [1])
        self.assertEqual(result["backwards_at"], [1])
        self.assertEqual(result["mixed"]["event_required_at"], [1])
        self.assertEqual(result["mixed"]["either_at"], [2])
        self.assertTrue(result["review"])

    def test_mixed_requires_a_boolean_and_two_date_columns(self):
        for value in (1, 0, None, "true", [], {}):
            with self.assertRaises(ValueError):
                check_scans.monthly_counts(dict(self.data, mixed=value))
        with self.assertRaises(ValueError):
            check_scans.monthly_counts(dict(section="weddings", totals={"1901-01": 0}, rows=[], mixed=True))

    def test_mixed_limits_and_empty_input(self):
        for n in (0, 1, 10**40):
            result = check_scans.monthly_counts(dict(section="deaths", totals={"1901-01": n}, rows=[], mixed=True))
            self.assertTrue(result["review"])
            self.assertEqual(result["mixed"]["possible"], n == 0)

    def test_many_transfers_are_not_enumerated(self):
        a, b = "1900-12", "1901-01"
        data = dict(section="births", totals={a: 500, b: 500}, rows=[[None, a, b]] * 1000, mixed=True)
        result = check_scans.monthly_counts(data)["mixed"]
        self.assertEqual(result["either_at"], list(range(1, 1001)))

    def test_mixed_against_every_choice_for_two_rows(self):
        a, b = "1901-01", "1901-02"
        totals = (0, 1, 2, [0, 0], [1, 1], [0, 1], [1, None], [None, 0])
        for sexes in product(("m", "f", None), repeat=2):
            rows = [[sex, a, b] for sex in sexes]
            options = [list(product((a, b), (s,) if s else ("m", "f"))) for s in sexes]
            for figures in product(totals, repeat=2):
                written = dict(zip((a, b), figures))

                def fits(pair):
                    for month, n in written.items():
                        columns = [sex for m, sex in pair if m == month]
                        if isinstance(n, int):
                            if n != len(columns):
                                return False
                        elif any(k is not None and columns.count(s) != k for s, k in zip(("m", "f"), n)):
                            return False
                    return True

                matches = [p for p in product(*options) if fits(p)]
                data = dict(section="deaths", totals=written, rows=rows, mixed=True)
                result = check_scans.monthly_counts(data)["mixed"]
                self.assertEqual(result["possible"], bool(matches), data)
                if matches:
                    for i in range(2):
                        months = {p[i][0] for p in matches}
                        self.assertEqual(i + 1 in result["either_at"], len(months) == 2, data)
                        self.assertEqual(i + 1 in result["event_required_at"], months == {a}, data)
                        self.assertEqual(i + 1 in result["rite_required_at"], months == {b}, data)

    def test_same_heading_does_not_force_same_event_month(self):
        data = dict(section="births", totals={"1901-01": [1, 1], "1901-02": [0, 0]},
                    rows=[["f", "1900-12", "1901-01"], ["m", "1901-01", "1901-02"]],
                    headings=["1901-01", "1901-01"])
        saved = deepcopy(data)
        process = self.run_months(json.dumps(data))
        self.assertEqual(process.returncode, 1)
        result = check_scans.monthly_counts(data)
        self.assertEqual(data, saved)
        self.assertEqual(json.loads(process.stdout), result)
        self.assertEqual(result["different_headings_at"], [1, 2])
        jan = result["months"]["1901-01"]
        self.assertEqual(jan["heading_matches"], [True, True])
        self.assertEqual(jan["birth_matches"], [True, False])
        self.assertEqual(jan["baptism_matches"], [False, True])
        self.assertEqual(jan["birth_only_at"], [2])
        self.assertEqual(jan["baptism_only_at"], [1])

    def test_heading_swap_stays_visible_despite_perfect_totals(self):
        data = dict(section="deaths", totals={"1901-01": [0, 1], "1901-02": [0, 1]},
                    rows=[["f", "1901-01", "1901-01"], ["f", "1901-02", "1901-02"]],
                    headings=["1901-02", "1901-01"])
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["review"])
        self.assertEqual(result["different_months_at"], [])
        self.assertEqual(result["different_headings_at"], [1, 2])
        self.assertTrue(all(v["heading_matches"] == [True, True] for v in result["months"].values()))
        data["headings"].reverse()
        self.assertFalse(check_scans.monthly_counts(data)["review"])

    def test_no_rite_keeps_child_in_the_register(self):
        data = dict(section="births", calendar="gregorian", totals={"1901-01": [0, 1], "1901-02": [1, 0]},
                    rows=[["f", "1901-01-31", None], ["m", "1901-02-01", "1901-02-02"]],
                    headings=["1901-01", "1901-02"])
        ordinary = check_scans.monthly_counts(data)
        self.assertEqual(ordinary["unknown_at"], [1])
        self.assertIsNone(ordinary["months"]["1901-02"]["baptism_possible"])
        result = check_scans.monthly_counts(dict(data, no_rite_at=[1]))
        self.assertEqual(result["unknown_at"], [])
        self.assertEqual(result["no_rite_at"], [1])
        self.assertTrue(result["review"])
        jan, feb = result["months"].values()
        self.assertEqual(jan["birth"], jan["heading"])
        self.assertEqual(jan["baptism"], [0, 0])
        self.assertIs(jan["baptism_possible"], False)
        self.assertIs(feb["baptism_possible"], True)

    def test_no_rite_cannot_hide_missing_information(self):
        data = dict(section="deaths", calendar="julian", totals={"1901-01": 1},
                    rows=[["f", "1901-01", None], [None, "1901-02-29", None],
                          ["m", None, None], ["f", "1901-02-02", None]],
                    headings=["1901-01", "1901-02", None, "1901-02"], no_rite_at=[4, 1, 2])
        result = check_scans.monthly_counts(data)
        self.assertEqual(result["unknown_at"], [1, 2, 3])
        self.assertEqual(result["invalid_days_at"], [2])
        self.assertEqual(result["outside_at"], [2, 4])
        self.assertEqual(result["no_rite_at"], [1, 2, 4])
        month = result["months"]["1901-01"]
        self.assertIsNone(month["heading_total_matches"])
        self.assertIsNone(month["burial_total_matches"])

    def test_heading_only_row_is_in_scope_without_inventing_dates(self):
        data = dict(section="deaths", totals={"1901-01": 1}, headings=["1901-01"],
                    rows=[[None, "1900-12", "1900-12"]])
        result = check_scans.monthly_counts(data)
        self.assertEqual(result["outside_at"], [])
        self.assertEqual(result["unknown_at"], [1])
        self.assertEqual(result["different_headings_at"], [1])
        month = result["months"]["1901-01"]
        self.assertTrue(month["heading_total_matches"])
        self.assertEqual(month["heading_matches"], [None, None])
        self.assertFalse(month["burial_total_matches"])
        self.assertFalse(month["death_total_matches"])

    def test_missing_heading_does_not_erase_readable_dates(self):
        result = check_scans.monthly_counts(dict(self.data, headings=[None, "1901-01"]))
        self.assertEqual(result["unknown_at"], [1])
        self.assertEqual(result["different_headings_at"], [])
        jan = result["months"]["1901-01"]
        self.assertEqual(jan["heading_matches"], [None, True])
        self.assertEqual(jan["burial_matches"], [True, True])
        self.assertTrue(jan["death_possible"])

    def test_month_context_must_align_with_each_original_row(self):
        for h in (None, 0, {}, [], ["1901-01"], [None] * 3, ["1901-02-01", None], [False, None]):
            with self.subTest(headings=h), self.assertRaises(ValueError):
                check_scans.monthly_counts(dict(self.data, headings=h))
        self.data["rows"][0][2] = None
        for ids in (None, 0, {}, [False], [True], [1.0], [0], [-1], [3], [1, 1], [[]], [2]):
            with self.subTest(no_rite_at=ids), self.assertRaises(ValueError):
                check_scans.monthly_counts(dict(self.data, no_rite_at=ids))
        for key in ("headings", "no_rite_at"):
            with self.assertRaises(ValueError):
                check_scans.monthly_counts({"section": "weddings", "totals": {"1901-01": 0},
                                            "rows": [], key: []})

    def test_wedding_total_cannot_certify_the_four_groups(self):
        data = dict(section="weddings", totals={"1901-01": 1, "1901-02": 2, "1901-03": 0},
                    rows=[["1901-01", "repeat", "first"], ["1901-02", None, "repeat"]])
        process = self.run_months(json.dumps(data))
        self.assertEqual(process.returncode, 1)
        result = json.loads(process.stdout)
        self.assertTrue(result["review"])
        self.assertEqual(result["unknown_at"], [2])
        jan, feb, mar = (result["months"][m] for m in data["totals"])
        self.assertEqual(jan["groups"], [0, 1, 0, 0])
        self.assertEqual(jan["written"], [None] * 4)
        self.assertEqual(jan["group_matches"], [None] * 4)
        self.assertTrue(jan["pairs_match"])
        self.assertEqual(feb["written_total"], 2)
        self.assertEqual(feb["pairs"], 1)
        self.assertIs(feb["pairs_match"], False)
        self.assertTrue(mar["pairs_match"])

    def test_wedding_total_and_split_months_can_share_one_file(self):
        data = dict(section="weddings", totals={"1901-01": 1, "1901-02": [0, 0, 1, 0]},
                    rows=[["1901-01", "repeat", "first"], ["1901-02", "first", "repeat"]])
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["review"])
        self.assertTrue(result["months"]["1901-01"]["pairs_match"])
        self.assertEqual(result["months"]["1901-02"]["group_matches"], [True] * 4)
        data["rows"][1][0] = None
        for item in check_scans.monthly_counts(data)["months"].values():
            self.assertIsNone(item["pairs_match"])

    def test_unknown_sex_counts_once_for_each_known_date(self):
        for section, first, second in (("births", "birth", "baptism"), ("deaths", "death", "burial")):
            data = dict(section=section, totals={"1901-01": 1, "1901-02": 1},
                        rows=[[None, "1901-01", "1901-02"], ["m", "1901-02", "1901-02"]])
            process = self.run_months(json.dumps(data))
            self.assertEqual(process.returncode, 1)
            result = json.loads(process.stdout)
            jan, feb = (result["months"][m] for m in data["totals"])
            self.assertEqual(result["different_months_at"], [1])
            self.assertEqual(jan[first], [0, 0])
            self.assertEqual(jan[first + "_total"], 1)
            self.assertTrue(jan[first + "_total_matches"])
            self.assertEqual(jan[second + "_total"], 0)
            self.assertIs(jan[second + "_total_matches"], False)
            self.assertEqual(feb[second + "_total"], 2)
            self.assertIs(feb[second + "_total_matches"], False)
            self.assertEqual(feb[first + "_matches"], [None, None])

    def test_missing_date_only_obscures_its_own_total(self):
        data = dict(section="deaths", totals={"1901-01": 1, "1901-02": 0, "1901-03": [1, 0]},
                    rows=[["f", None, "1901-01"], ["m", "1901-03", "1901-03"]])
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["review"])
        for key in ("1901-01", "1901-02"):
            self.assertIsNone(result["months"][key]["death_total_matches"])
            self.assertTrue(result["months"][key]["burial_total_matches"])
        march = result["months"]["1901-03"]
        self.assertNotIn("written_total", march)
        self.assertEqual(march["death_matches"], [True, None])

    def test_unsplit_totals_always_need_review(self):
        for role in ("births", "deaths", "weddings"):
            row = ["1901-01", "first", "first"] if role == "weddings" else ["f", "1901-01", "1901-01"]
            data = dict(section=role, totals={"1901-01": 1}, rows=[row])
            self.assertTrue(check_scans.monthly_counts(data)["review"])
            for bad in (-1, True, False, 1.0, None, "private", {}, [1]):
                with self.subTest(section=role, value=bad), self.assertRaises(ValueError):
                    check_scans.monthly_counts(dict(data, totals={"1901-01": bad}))
            with self.assertRaises(ValueError):
                check_scans.monthly_counts(dict(data, totals={"1901-13": 0}))

    def test_weddings_can_match_both_margins_but_not_the_pairs(self):
        data = dict(section="weddings", totals={"1901-03": [1, 0, 0, 1]},
                    rows=[["1901-03", "first", "repeat"], ["1901-03", "repeat", "first"]])
        process = self.run_months(json.dumps(data))
        self.assertEqual(process.returncode, 1)
        month = json.loads(process.stdout)["months"]["1901-03"]
        self.assertTrue(month["pairs_match"])
        self.assertEqual(month["groups"], [0, 1, 1, 0])
        self.assertEqual(month["group_matches"], [False] * 4)
        data["totals"]["1901-03"] = [0, 1, 1, 0]
        self.assertEqual(self.run_months(json.dumps(data)).returncode, 0)

    def test_weddings_keep_spouse_order_across_months(self):
        data = dict(section="weddings", totals={"1900-12": [0, 1, 0, 0], "1901-01": [0, 0, 1, 0]},
                    rows=[["1901-01", "first", "repeat"], ["1900-12", "repeat", "first"]])
        self.assertFalse(check_scans.monthly_counts(data)["review"])
        data["rows"][0][0] = "1900-12"
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["review"])
        for item in result["months"].values():
            self.assertFalse(item["pairs_match"])

    def test_a_missing_wedding_status_leaves_the_pair_count_intact(self):
        data = dict(section="weddings", totals={"1901-01": [0, 1, 0, 0], "1901-02": [0, 0, 0, 0]},
                    rows=[["1901-01", "repeat", None]])
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["review"])
        self.assertEqual(result["unknown_at"], [1])
        self.assertEqual(result["months"]["1901-01"]["groups"], [0] * 4)
        self.assertTrue(result["months"]["1901-01"]["pairs_match"])
        self.assertEqual(result["months"]["1901-01"]["group_matches"], [True, None, True, None])
        self.assertEqual(result["months"]["1901-02"]["group_matches"], [True] * 4)

    def test_unknown_wedding_month_only_affects_possible_groups(self):
        data = dict(section="weddings", totals={"1901-01": [0, 0, 0, 0], "1901-02": [0, 0, 0, 0]},
                    rows=[[None, None, "first"], ["1900-12", None, "repeat"]])
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["review"])
        self.assertEqual(result["unknown_at"], [1, 2])
        self.assertEqual(result["outside_at"], [2])
        for item in result["months"].values():
            self.assertIsNone(item["pairs_match"])
            self.assertEqual(item["group_matches"], [None, None, True, True])

    def test_weddings_never_certify_empty_or_unreadable_input(self):
        data = dict(section="weddings", totals={"1901-01": [0, 0, 0, 0]}, rows=[])
        self.assertTrue(check_scans.monthly_counts(data)["review"])
        data["rows"].append(["1901-01", None, None])
        month = check_scans.monthly_counts(data)["months"]["1901-01"]
        self.assertEqual(month["group_matches"], [None] * 4)
        self.assertFalse(month["pairs_match"])
        data["rows"][0][1:] = ["first", "first"]
        data["totals"]["1901-01"][0] = None
        result = check_scans.monthly_counts(data)
        self.assertTrue(result["review"])
        self.assertIsNone(result["months"]["1901-01"]["pairs_match"])
        self.assertEqual(result["months"]["1901-01"]["group_matches"], [None, True, True, True])

    def test_invalid_wedding_rows_do_not_leak_transcriptions(self):
        data = dict(section="weddings", totals={"1901-01": [0, 0, 0, 0]}, rows=[])
        for bad in (["1901-01", "first", "repeat", "private"], ["1901-13", "first", "repeat"],
                    ["1901-01", "private", "first"], ["1901-01", False, 2], [None, [], {}], "private"):
            result = self.run_months(json.dumps(dict(data, rows=[bad])))
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("private", result.stdout + result.stderr)
        for bad in ([1, 2], [1, 0, -1, 0], [1, 0, True, 0], [1, 0, 1.0, 0], "0000"):
            with self.assertRaises(ValueError):
                check_scans.monthly_counts(dict(data, totals={"1901-01": bad}))

    def test_separate_columns_can_disagree_when_the_total_is_right(self):
        self.data["totals"]["1901-01"] = [2, 0]
        result = self.run_months(json.dumps(self.data))
        self.assertEqual(result.returncode, 1)
        record = json.loads(result.stdout)["months"]["1901-01"]
        self.assertEqual(record["burial_matches"], [False, False])
        self.assertEqual(sum(record["burial"]), sum(record["written"]))

    def test_turn_of_year(self):
        self.data["rows"][1][1] = "1900-12"
        self.data["totals"]["1900-12"] = [0, 1]
        result = check_scans.monthly_counts(self.data)
        self.assertTrue(result["review"])
        self.assertEqual(result["different_months_at"], [2])
        self.assertEqual(result["backwards_at"], [])
        year_end, new_year = (result["months"][key] for key in ("1900-12", "1901-01"))
        self.assertEqual(year_end["burial"], [0, 0])
        self.assertEqual(year_end["death_matches"], [True, True])
        self.assertEqual(new_year["death"], [1, 0])
        self.assertEqual(new_year["burial_matches"], [True, True])

    def test_births_and_baptisms(self):
        self.data["section"] = "births"
        result = self.run_months("\ufeff" + json.dumps(self.data))
        self.assertEqual(result.returncode, 0)
        item = json.loads(result.stdout)["months"]["1901-01"]
        self.assertEqual(item["birth"], [1, 1])
        self.assertEqual(item["baptism"], [1, 1])
        self.assertNotIn("death", item)

    def test_unknown_month_preserves_other_count(self):
        self.data["rows"][0][2] = None
        self.data["totals"]["1901-01"] = [0, 1]
        result = check_scans.monthly_counts(self.data)
        self.assertEqual(result["unknown_at"], [1])
        self.assertTrue(result["review"])
        item = result["months"]["1901-01"]
        self.assertEqual(item["death_matches"], [False, True])
        self.assertEqual(item["burial_matches"], [None, True])

    def test_unknown_column_does_not_affect_other_months(self):
        self.data["totals"]["1901-02"] = [0, None]
        self.data["rows"][0][0] = None
        item = check_scans.monthly_counts(self.data)["months"]
        self.assertEqual(item["1901-01"]["burial_matches"], [None, None])
        self.assertEqual(item["1901-02"]["burial_matches"], [True, None])

    def test_two_opposite_errors_cannot_cancel(self):
        self.data["rows"] = [["m", "1901-01", "1901-02"], ["m", "1901-02", "1901-01"]]
        self.data["totals"] = {"1901-01": [1, 0], "1901-02": [1, 0]}
        item = check_scans.monthly_counts(self.data)
        self.assertTrue(item["review"])
        self.assertEqual(item["different_months_at"], [1, 2])
        self.assertEqual(item["backwards_at"], [2])

    def test_different_people_can_give_two_matching_counts_with_dates_in_order(self):
        for section, event, rite in [("deaths", "death", "burial"), ("births", "birth", "baptism")]:
            with self.subTest(section=section):
                rows = [["f", "1900-12", "1901-01"], ["f", "1901-01", "1901-02"]]
                data = dict(section=section, rows=rows, totals={"1901-01": [0, 1]})
                result = self.run_months(json.dumps(data))
                self.assertEqual(result.returncode, 1)
                report = json.loads(result.stdout)
                self.assertEqual(report["different_months_at"], [1, 2])
                self.assertEqual(report["backwards_at"], [])
                month = report["months"]["1901-01"]
                for which, row in ((event, 2), (rite, 1)):
                    self.assertEqual(month[which + "_matches"], [True, True])
                    self.assertEqual(month[which + "_only_at"], [row])

    def test_reversed_days_within_one_month(self):
        self.data.update(calendar="gregorian", rows=[["m", "1901-01-26", "1901-01-25"],
                                                     ["f", "1901-01-20", "1901-01-20"]])
        report = check_scans.monthly_counts(self.data)
        self.assertTrue(report["review"])
        self.assertEqual(report["backwards_at"], [1])
        self.assertEqual(report["different_months_at"], [])
        self.assertEqual(report["months"]["1901-01"]["burial_matches"], [True, True])
        self.data["rows"][0] = ["m", "1901-01-25", "1901-01-26"]
        self.assertFalse(check_scans.monthly_counts(self.data)["review"])

    def test_calendar_changes_day_validity_but_never_the_written_month(self):
        data = dict(section="births", calendar="julian", totals={"1900-02": [1, 0]},
                    rows=[["m", "1900-02-28", "1900-02-29"]])
        report = check_scans.monthly_counts(data)
        self.assertFalse(report["review"])
        self.assertEqual(report["invalid_days_at"], [])
        data["calendar"] = "gregorian"
        result = self.run_months(json.dumps(data))
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["invalid_days_at"], [1])
        self.assertEqual(report["months"]["1900-02"]["baptism_matches"], [True, True])

    def test_unreadable_day_retains_the_month_and_unknown_month_stays_unknown(self):
        self.data.update(calendar="julian", rows=[["m", "1901-01-06", "1901-01"], ["f", None, "1901-01-07"]])
        report = check_scans.monthly_counts(self.data)
        self.assertEqual(report["unknown_at"], [1, 2])
        self.assertEqual(report["invalid_days_at"], [])
        self.assertEqual(report["backwards_at"], [])
        month = report["months"]["1901-01"]
        self.assertEqual(month["death_matches"], [True, None])
        self.assertEqual(month["burial_matches"], [True, True])
        self.assertEqual(month["burial_only_at"], [])
        self.assertTrue(report["review"])

    def test_unreadable_column_and_bad_days_do_not_hide_a_crossing(self):
        self.data.update(calendar="gregorian", rows=[[None, "1901-01-00", "1900-12-32"]])
        report = check_scans.monthly_counts(self.data)
        for key in ("unknown_at", "invalid_days_at", "different_months_at", "backwards_at"):
            self.assertEqual(report[key], [1])
        self.assertEqual(report["months"]["1901-01"]["death_only_at"], [1])

    def test_dates_require_a_single_known_calendar_and_a_valid_month(self):
        for field in (None, "", [], True, "other"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_scans.monthly_counts(dict(self.data, calendar=field))
        with self.assertRaises(ValueError):
            check_scans.monthly_counts(dict(self.data, section="weddings", calendar="julian",
                                            totals={"1901-01": [1, 0, 0, 0]}, rows=[["1901-01", "first", "first"]]))
        for value in ("1900-02-01", [], "1901-01-7", "1901-00-02", "0000-02-01", "1901-01-09 extra"):
            data = dict(self.data, rows=[["f", value, "1901-01"]])
            if value != "1900-02-01":
                data["calendar"] = "gregorian"
            with self.subTest(value=value), self.assertRaises(ValueError):
                check_scans.monthly_counts(data)

    def test_empty_input_outside_or_missing_total_needs_review(self):
        self.data["totals"] = {"1901-02": [0, 0]}
        item = check_scans.monthly_counts(self.data)
        self.assertTrue(item["review"])
        self.assertEqual(item["outside_at"], [1, 2])
        self.assertTrue(check_scans.monthly_counts(dict(self.data, rows=[]))["review"])
        self.assertTrue(check_scans.monthly_counts(dict(self.data, totals={"1901-01": [1, None]}))["review"])

    def test_malformed_periods_and_rows(self):
        for patch in (dict(section=[]), dict(section="marriages"), dict(extra=None), dict(totals={}), dict(rows=True),
                      dict(rows=[{}]), dict(rows=[["m", "1901-01"]]), dict(rows=[[{}, None, None]]),
                      dict(rows=[["f", 1901, None]]), dict(rows=[["m", None, "1900-1"]]),
                      dict(rows=[["m", "1900-00", None]]), dict(totals={"1901-13": [0, 0]}),
                      dict(totals={"0000-01": [0, 0]}), dict(totals={"1901-01": [True, 1]}),
                      dict(totals={"1901-01": [0, -1]}), dict(totals={"1901-01": [1]})):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check_scans.monthly_counts(dict(self.data, **patch))

    def test_cli_hides_input_and_enforces_mode(self):
        for value in ('{"private":1,"private":2}', '{"section":"private","totals":{},"rows":[]}'):
            result = self.run_months(value)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("private", result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        for extra in (("manifest.json",), ("--numbers", "list.json"), ("--months", "list.json"),
                      ("--root", "."), ("--before", "previous.json")):
            self.assertEqual(self.run_months(json.dumps(self.data), *extra).returncode, 2)


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Earlier guesses must be movable. A unique maximum can still hide a rival.
class PairCounts(unittest.TestCase):
    # 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A disputed edge can reduce coverage even when every row has an option.
    def test_one_question_can_have_three_answers_in_two_readings(self):
        first = [[1, 1], [1, 2], [2, 1]]
        case = dict(left_rows=2, right_rows=2, candidates=first, test_pair=[1, 1],
                    second_candidates=[[1, 1], [1, 2], [2, 1], [2, 2]])
        before = deepcopy(case)
        result = check_scans.pair_counts(case)
        self.assertEqual(result["test_pair"], {"pair": [1, 1], "max_with": 1, "max_without": 2})
        self.assertEqual(result["second"]["test_pair"], {"pair": [1, 1], "max_with": 2, "max_without": 2})
        self.assertEqual(result["shared"]["test_pair"], result["test_pair"])
        other = check_scans.pair_counts(dict(case, second_candidates=[[1, 1], [2, 2]]))
        self.assertEqual(other["second"]["test_pair"], {"pair": [1, 1], "max_with": 2, "max_without": 1})
        self.assertTrue(other["review"])
        self.assertEqual(case, before)

    def test_pair_in_one_reading_only_is_never_added_to_the_other(self):
        for a, b in (([], [[3, 2]]), ([[3, 2]], [])):
            d = dict(left_rows=10**16, right_rows=2, candidates=a, second_candidates=b, test_pair=[3, 2])
            result = check_scans.pair_counts(d)
            for source, view in ((a, result), (b, result["second"]), ([], result["shared"])):
                self.assertEqual(view["test_pair"], {"pair": [3, 2], "max_with": 1 if source else None, "max_without": 0})
        single = check_scans.pair_counts(dict(left_rows=1, right_rows=1, candidates=[[1, 1]], test_pair=[1, 1]))
        self.assertFalse(single["review"])
        self.assertEqual(single["test_pair"]["max_without"], 0)
        self.assertNotIn("test_pair", self.check(1, 1, [1, 1]))

    def test_disputed_pair_must_be_a_real_candidate(self):
        for bad in (None, {}, 3, [], [1], [1, 1, 1], [1, 0], [1, 2], [2, 1], [1, True], [1.0, 1], ["1", 1]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_scans.pair_counts(dict(left_rows=2, right_rows=1, candidates=[[1, 1]], test_pair=bad))
        with self.assertRaises(ValueError):
            check_scans.pair_counts(dict(left_rows=2, right_rows=1, candidates=[], second_candidates=[], test_pair=[1, 1]))

    def test_disputed_pair_against_every_matching_on_small_lists(self):
        cells = [[i, j] for i, j in product(range(1, 4), repeat=2)]
        for mask in range(1, 1 << len(cells)):
            edges = [edge for i, edge in enumerate(cells) if mask & (1 << i)]
            fits = [group for n in range(4) for group in combinations(edges, n)
                    if all(len(set(side)) == n for side in zip(*group))]
            for edge in edges:
                result = check_scans.pair_counts(dict(left_rows=3, right_rows=3, candidates=edges, test_pair=edge))
                trial = result["test_pair"]
                self.assertEqual(trial["max_with"], max(len(g) for g in fits if edge in g))
                self.assertEqual(trial["max_without"], max(len(g) for g in fits if edge not in g))

    def test_pair_trial_cli(self):
        with TemporaryDirectory() as td:
            file = Path(td) / "pairs.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--pairs", file.name]
            for pair, code in (([2, 2], 1), ([2, 1], 2), (["private name", 1], 2)):
                file.write_text(json.dumps(dict(left_rows=2, right_rows=2, candidates=[[1, 1], [1, 2], [2, 2]],
                                                test_pair=pair)), encoding="utf-8")
                proc = subprocess.run(cmd, cwd=td, capture_output=True, text=True)
                self.assertEqual(proc.returncode, code, proc.stderr)
                self.assertNotIn("private name", proc.stdout + proc.stderr)
                if code == 1:
                    self.assertEqual(json.loads(proc.stdout)["test_pair"]["max_without"], 1)

    @staticmethod
    def check(left, right, *pairs):
        return check_scans.pair_counts(dict(left_rows=left, right_rows=right, candidates=list(pairs)))

    def test_no_shared_event(self):
        result = self.check(1, 2, [1, 1], [1, 2])
        self.assertEqual((result["max_pairs"], result["min_unpaired_right"]), (1, 1))
        self.assertEqual(result["right_without_candidate"], 0)
        self.assertEqual(result["left_multiple_at"], [1])
        self.assertTrue(result["multiple_maxima"])
        self.assertTrue(result["review"])
        self.assertTrue(self.check(2, 1, [1, 1], [2, 1])["multiple_maxima"])

    def test_swapping_twins_is_invisible_in_the_count(self):
        result = self.check(2, 2, [1, 1], [2, 2], [2, 1], [1, 2])
        self.assertEqual(result["max_pairs"], 2)
        self.assertEqual(result["right_multiple_at"], [1, 2])
        self.assertEqual(result["min_unpaired_left"], 0)
        self.assertTrue(result["multiple_maxima"])
        self.assertTrue(result["review"])

    def test_full_pairing_with_a_competing_candidate_still_needs_review(self):
        edges = [[1, 1], [1, 2], [2, 1]]
        result = self.check(2, 2, *edges)
        self.assertEqual(self.check(2, 2, *reversed(edges)), result)
        self.assertEqual(result["max_pairs"], 2)
        self.assertFalse(result["multiple_maxima"])
        self.assertTrue(result["review"])
        self.assertFalse(self.check(2, 2, [1, 2], [2, 1])["review"])

    def test_missing_rows_without_any_candidate(self):
        result = self.check(10**16, 3, [4, 2])
        self.assertFalse(result["multiple_maxima"])
        self.assertEqual(result["left_without_candidate"], 10**16 - 1)
        self.assertEqual(result["right_without_candidate"], 2)
        self.assertTrue(result["review"])
        self.assertTrue(self.check(0, 0)["review"])
        self.assertTrue(self.check(1, 0)["review"])

    def test_every_row_has_an_option_but_two_rows_need_the_same_partner(self):
        result = self.check(3, 3, [3, 3], [2, 1], [1, 1], [3, 2])
        self.assertEqual((result["max_pairs"], result["min_unpaired_left"], result["min_unpaired_right"]), (2, 1, 1))
        self.assertEqual((result["left_without_candidate"], result["right_without_candidate"]), (0, 0))
        self.assertTrue(result["multiple_maxima"])

    def test_long_chain_does_not_depend_on_recursion_depth(self):
        n = 1500
        edges = [[i, j] for i in range(1, n) for j in (i, i + 1)]
        result = self.check(n, n, *edges, [n, 1])
        self.assertEqual(result["max_pairs"], n)
        self.assertFalse(result["multiple_maxima"])
        self.assertTrue(self.check(n, n, *edges, [n, 1], [n, n])["multiple_maxima"])

    def test_two_counts_against_direct_enumeration(self):
        for rows, cols in product(range(4), repeat=2):
            cells = [[a + 1, b + 1] for a in range(rows) for b in range(cols)]
            for mask in range(1 << len(cells)):
                options = [pair for bit, pair in enumerate(cells) if mask & (1 << bit)]
                result = self.check(rows, cols, *options)
                for n in range(min(rows, cols), -1, -1):
                    count = sum(all(len(set(side)) == n for side in zip(*pairs))
                                for pairs in combinations(options, n))
                    if count:
                        self.assertEqual((result["max_pairs"], result["multiple_maxima"]), (n, count > 1))
                        break

    def test_compare_perfect_counts_on_different_pairs(self):
        first = [[2, 2], [3, 3], [1, 1]]
        second = [[3, 2], [2, 3], [1, 1]]
        report = check_scans.pair_counts(dict(left_rows=3, right_rows=3, candidates=first,
                                               second_candidates=second))
        self.assertTrue(report["review"])
        self.assertEqual((report["max_pairs"], report["second"]["max_pairs"]), (3, 3))
        self.assertEqual(report["only_first"], [[2, 2], [3, 3]])
        self.assertEqual(report["only_second"], [[2, 3], [3, 2]])
        self.assertEqual(report["shared"], self.check(3, 3, [1, 1]))

    def test_an_extra_candidate_is_still_a_difference(self):
        data = dict(left_rows=2, right_rows=2, candidates=[[2, 2], [1, 1]])
        second = [[1, 1], [2, 2]]
        same = check_scans.pair_counts(dict(data, second_candidates=second))
        self.assertFalse(same["review"])
        self.assertEqual(same["only_first"] + same["only_second"], [])
        self.assertEqual(same["shared"], check_scans.pair_counts(data))
        extra = check_scans.pair_counts(dict(data, second_candidates=second + [[1, 2]]))
        self.assertTrue(extra["review"])
        self.assertEqual(extra["only_second"], [[1, 2]])
        self.assertFalse(extra["shared"]["review"])
        self.assertFalse(extra["second"]["multiple_maxima"])
        self.assertEqual(data["candidates"], [[2, 2], [1, 1]])

    def test_shared_ambiguity_and_empty_list(self):
        choices = [[1, 1], [1, 2], [2, 1], [2, 2]]
        data = dict(left_rows=2, right_rows=2, candidates=choices)
        equal = check_scans.pair_counts(dict(data, second_candidates=choices))
        self.assertTrue(equal["review"])
        self.assertTrue(equal["shared"]["multiple_maxima"])
        missing = check_scans.pair_counts(dict(data, second_candidates=[]))
        self.assertEqual(missing["shared"], self.check(2, 2))
        self.assertEqual(missing["only_first"], choices)
        other = check_scans.pair_counts(dict(data, second_candidates=choices[2:]))
        self.assertEqual(other["shared"]["max_pairs"], 1)
        self.assertEqual(other["shared"]["left_without_candidate"], 1)

    def test_one_extra_group_in_the_middle_changes_the_rest(self):
        data = dict(left_rows=4, right_rows=5, candidates=[[1, 1], [2, 2], [3, 3], [4, 4]],
                    second_candidates=[[1, 1], [2, 2], [3, 4], [4, 5]])
        result = check_scans.pair_counts(data)
        self.assertEqual(result["only_first"], [[3, 3], [4, 4]])
        self.assertEqual(result["only_second"], [[3, 4], [4, 5]])
        self.assertEqual(result["shared"]["max_pairs"], 2)
        self.assertEqual(result["shared"]["min_unpaired_right"], 3)
        self.assertTrue(result["review"])

    def test_reject_bad_second_list_before_comparing(self):
        data = dict(left_rows=2, right_rows=1, candidates=[[1, 1]])
        for bad in (False, None, 0, {}, [1], [[1, 1], [1, 1]], [[1, 2]], [[True, 1]],
                    [[1, 1.0]], [[0, 1]], [[1, []]], [[1, 1, 1]]):
            with self.assertRaises(ValueError):
                check_scans.pair_counts(dict(data, second_candidates=bad))
        with self.assertRaises(ValueError):
            check_scans.pair_counts(dict(left_rows=2, right_rows=1, second_candidates=[]))

    def test_reject_malformed_pairs(self):
        valid = dict(left_rows=1, right_rows=1, candidates=[[1, 1]])
        for bad in (None, [], {}, dict(valid, note="x"), dict(valid, candidates=None),
                    dict(valid, left_rows=True), dict(valid, right_rows=1.0), dict(valid, left_rows=-1)):
            with self.assertRaises(ValueError):
                check_scans.pair_counts(bad)
        for pair in (None, {}, 1, [], [1], [1, 1, 1], [0, 1], [1, 2], [True, 1], [1, 1.0], ["1", 1]):
            with self.assertRaises(ValueError):
                self.check(1, 1, pair)
        with self.assertRaises(ValueError):
            self.check(1, 1, [1, 1], [1, 1])

    def test_cli_shows_row_counts_only_and_rejects_mixed_modes(self):
        with TemporaryDirectory() as td:
            p = Path(td) / "rows.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--pairs", p.name]

            def run(*extra):
                return subprocess.run([*cmd, *extra], cwd=td, capture_output=True, text=True)

            for choices, code in (([[1, 1]], 0), ([], 1), ([["private name", 1]], 2)):
                p.write_text(json.dumps(dict(left_rows=1, right_rows=1, candidates=choices)), encoding="utf-8-sig")
                result = run()
                self.assertEqual(result.returncode, code)
                self.assertNotIn("private name", result.stdout + result.stderr)
                if code != 2:
                    self.assertEqual(json.loads(result.stdout)["max_pairs"], len(choices))
            for other, code in (([[1, 1]], 0), ([], 1), ([["private name", 1]], 2)):
                p.write_text(json.dumps(dict(left_rows=1, right_rows=1, candidates=[[1, 1]],
                                              second_candidates=other)), encoding="utf-8")
                result = run()
                self.assertEqual(result.returncode, code)
                self.assertNotIn("private name", result.stdout + result.stderr)
                if code != 2:
                    self.assertEqual(json.loads(result.stdout)["shared"]["max_pairs"], len(other))
            p.write_text('{"left_rows":1,"left_rows":2,"right_rows":0,"candidates":[]}', encoding="utf-8")
            self.assertEqual(run().returncode, 2)
            p.write_text('{"left_rows":1,"right_rows":1,"candidates":[[1,1]]}', encoding="utf-8")
            for extra in (("other.json",), ("--before", "old"), ("--root", "."), ("--months", "file"),
                          ("--numbers", "other"), ("--pairs", p.name)):
                self.assertEqual(run(*extra).returncode, 2)


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Compare sets of attainable columns, never one solver's choice.
class AllocationCounts(unittest.TestCase):
    def test_fixed_rows_and_an_exchange(self):
        data = dict(written=[2, 1, 1], rows=[[1], [1], [3, 2], [1, 2, 3]])
        old = deepcopy(data)
        report = check_scans.allocation_counts(data)
        self.assertEqual(data, old)
        self.assertEqual(report, dict(rows=4, written=[2, 1, 1], max_placed=4, possible=True,
                                      multiple=True, review=True,
                                      choices=[dict(row=3, columns=[2, 3]), dict(row=4, columns=[2, 3])]))
        self.assertEqual(report, check_scans.allocation_counts(dict(data, rows=[sorted(r) for r in data["rows"]])))

    def test_two_people_in_one_column_do_not_mean_two_solutions(self):
        report = check_scans.allocation_counts(dict(written=[2, 0], rows=[[1, 2], [1]]))
        self.assertEqual(report["choices"], [dict(row=1, columns=[1])])
        self.assertFalse(report["multiple"])
        self.assertTrue(report["review"])
        self.assertFalse(check_scans.allocation_counts(dict(written=[2], rows=[[1], [1]]))["review"])

    def test_one_extra_option_can_trigger_exchanges_in_both_directions(self):
        rows = [[1], [1, 2], [2], [3, 4], [4, 5]]
        report = check_scans.allocation_counts(dict(written=[1]*5, rows=rows))
        self.assertEqual(report["one_more"], dict(rows=[1, 2, 3], columns=[3, 4, 5], options=9))
        self.assertFalse(report["possible"])
        self.assertTrue(report["review"])
        self.assertEqual(rows, [[1], [1, 2], [2], [3, 4], [4, 5]])

    def test_one_extra_option_requires_one_gap_and_equal_totals(self):
        for written, rows in [([2], [[1]]), ([1], [[1], [1]]), ([0, 2], [[1], [1]]),
                              ([10**20, 0], [[2]]), ([1, 1], [[1, 2], [2]])]:
            self.assertNotIn("one_more", check_scans.allocation_counts(dict(written=written, rows=rows)))
        report = check_scans.allocation_counts(dict(written=[0, 1], rows=[[]]))
        self.assertEqual(report["one_more"], dict(rows=[1], columns=[2], options=1))

    def test_every_column_looks_possible_but_the_rows_compete(self):
        rows = [[1, 2]] * 3 + [[3, 4]]
        report = check_scans.allocation_counts(dict(written=[1] * 4, rows=rows))
        self.assertFalse(report["possible"])
        self.assertIsNone(report["multiple"])
        self.assertEqual(report["max_placed"], 3)
        self.assertNotIn("choices", report)
        self.assertEqual(report["shortage"], dict(rows=[1, 2, 3], columns=[1, 2], places=2))

    def test_missing_reading_and_incomplete_book(self):
        gap = check_scans.allocation_counts(dict(written=[1], rows=[[]]))
        self.assertEqual(gap["shortage"], dict(rows=[1], columns=[], places=0))
        huge = check_scans.allocation_counts(dict(written=[10**30], rows=[[1]]))
        self.assertFalse(huge["possible"])
        self.assertNotIn("shortage", huge)
        empty = check_scans.allocation_counts(dict(written=[0], rows=[]))
        self.assertTrue(empty["review"])
        self.assertFalse(empty["multiple"])

    def test_all_small_inputs_against_direct_enumeration(self):
        for size in range(4):
            for rows in product([[], [1], [2], [2, 1]], repeat=size):
                for totals in product(range(4), repeat=2):
                    data = dict(written=list(totals), rows=list(rows))
                    all_ways = [p for p in product(*[[0] + r for r in rows])
                                if all(p.count(c) <= totals[c-1] for c in (1, 2))]
                    exact = [p for p in all_ways if 0 not in p and size == sum(totals)]
                    result = check_scans.allocation_counts(data)
                    self.assertEqual(result["max_placed"], size - min(p.count(0) for p in all_ways))
                    self.assertEqual(result["possible"], bool(exact))
                    self.assertEqual(result["multiple"], len(exact) > 1 if exact else None)
                    if exact:
                        self.assertEqual(result["choices"], [
                            dict(row=i+1, columns=sorted({p[i] for p in exact}))
                            for i, r in enumerate(rows) if len(r) > 1
                        ])
                    if not exact and sum(totals) == size:
                        # Enumerate even forbidden placements, retaining those with just one exception.
                        missing = set()
                        for way in product((1, 2), repeat=size):
                            if way.count(1) == totals[0]:
                                errors = [(i, c) for i, c in enumerate(way, 1) if c not in rows[i-1]]
                                if len(errors) == 1:
                                    missing.add(errors[0])
                        if missing:
                            extra = result["one_more"]
                            self.assertEqual(extra["options"], len(missing))
                            self.assertEqual(set(product(extra["rows"], extra["columns"])), missing)
                        else:
                            self.assertNotIn("one_more", result)
                    else:
                        self.assertNotIn("one_more", result)
                    if result["max_placed"] < size:
                        shortage = result["shortage"]
                        cols = {c for i in shortage["rows"] for c in rows[i-1]}
                        self.assertEqual(shortage["columns"], sorted(cols))
                        self.assertEqual(len(shortage["rows"]) - sum(totals[c-1] for c in cols),
                                         size - result["max_placed"])

    def test_long_chains_and_cycles(self):
        n = 2200
        chain = [[i, i+1] for i in range(1, n)]
        forced = check_scans.allocation_counts(dict(written=[1]*n, rows=chain + [[1]]))
        self.assertEqual(forced["choices"][-1], dict(row=n-1, columns=[n]))
        self.assertFalse(forced["multiple"])
        cycle = check_scans.allocation_counts(dict(written=[1]*n, rows=chain + [[1, n]]))
        self.assertTrue(cycle["multiple"])
        self.assertEqual(len(cycle["choices"]), n)
        self.assertTrue(all(len(r["columns"]) == 2 for r in cycle["choices"]))

    def test_bad_inputs(self):
        base = dict(written=[1], rows=[[1]])
        cases = [[], None, {}, dict(base, extra=True), dict(rows=[])]
        cases.extend(dict(base, written=x) for x in (True, None, [], [None], [False], [-1], [0.0], ["1"]))
        cases.extend(dict(base, rows=x) for x in (
            None, True, [False], [0], [None], ["1"], [[0]], [[-1]], [[True]], [[1.0]], [[1, 1]], [[2]], [[{}]]))
        for item in cases:
            with self.assertRaises(ValueError):
                check_scans.allocation_counts(item)

    def test_command_privacy_and_status(self):
        with TemporaryDirectory() as td:
            p = Path(td) / "book.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--allocations", str(p)]
            def run(raw, code, *extra):
                p.write_text(raw, encoding="utf-8-sig")
                res = subprocess.run(cmd + list(extra), capture_output=True, text=True)
                self.assertEqual(res.returncode, code, res.stderr)
                self.assertNotIn("private", res.stdout + res.stderr)
                return res.stdout

            ok = '{"written":[1],"rows":[[1]]}'
            self.assertFalse(json.loads(run(ok, 0))["review"])
            self.assertTrue(json.loads(run('{"written":[1,1],"rows":[[1,2],[1,2]]}', 1))["multiple"])
            self.assertFalse(json.loads(run('{"written":[1],"rows":[]}', 1))["possible"])
            run('{"written":[1],"rows":[["private"]]}', 2)
            run('{"written":[1],"rows":[],"rows":[[1]]}', 2)
            for flag in ("--root", "--before", "--tally", "--allocations", "--pairs"):
                run(ok, 2, flag, str(p))


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A missing field can hide a competing pair even if the final groups look unique.
# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Cover the case where a later difference is the only way to separate two incomplete rows.
class PartialRepeats(unittest.TestCase):
    def test_one_blank_cannot_join_two_different_places(self):
        data = dict(steps=[["child", "day"], ["place"], ["parent"]],
                    rows=[["A", "2", "Mill", "P"], ["A", "2", "Mill", "Q"],
                          ["A", "2", "Hill", "P"], ["A", "2", None, "P"]])
        before = deepcopy(data)
        report = check_scans.partial_repeat_counts(data)
        self.assertEqual(data, before)
        first, middle, last = report["steps"]
        self.assertEqual(first["groups"], [[1, 2, 3, 4]])
        self.assertEqual((first["pairs"], first["at_risk"], first["would_discard"]), (6, 4, 3))
        self.assertEqual((middle["pairs"], middle["open_pairs"], middle["different"]), (1, 3, 2))
        self.assertEqual(last["groups"], [])
        self.assertEqual((last["open_pairs"], last["open_at"]), (2, [1, 3, 4]))
        self.assertEqual((last["different"], last["different_with_gaps"]), (2, 1))
        self.assertTrue(report["review"])

    def test_only_later_gaps_are_carried(self):
        data = dict(steps=[["a", "b"], ["c", "d"]], rows=[
            ["X", "[u]", "C", "M"], ["X", None, "C", "M"], ["X", "u", "[C]", "M"],
            ["X", "u", "C", "N"], ["X", "v", "C", "M"], ["X", "u", None, "M"],
        ])
        report = check_scans.partial_repeat_counts(data)
        self.assertEqual(report["excluded_at"], [1, 2])
        self.assertEqual(report["uncertain_at"], [[1, 2], [3, 3]])
        self.assertEqual(report["missing_at"], [[2, 2], [6, 3]])
        first, last = report["steps"]
        self.assertEqual((first["pairs"], first["different"]), (3, 3))
        self.assertEqual((last["open_at"], last["different_with_gaps"]), ([3, 6], 2))
        self.assertEqual(last["complete_rows"], 2)
        self.assertEqual(last["pairs"], 0)
        self.assertEqual(last["would_discard"], 0)
        self.assertEqual(data["rows"][2][2], "[C]")

    def test_pairwise_oracle(self):
        for cells in product((None, "A", "B", "A…"), repeat=6):
            rows = [["key", *cells[i:i+2]] for i in (0, 2, 4)]
            got = check_scans.partial_repeat_counts(dict(steps=[["a"], ["b"], ["c"]], rows=rows))
            live = set(combinations(range(3), 2))
            for width, step in enumerate(got["steps"], 1):
                same, diff, gaps = set(), set(), set()
                for i, j in live:
                    cols = list(zip(rows[i][:width], rows[j][:width]))
                    known = [(x, y) for x, y in cols if x not in (None, "A…") and y not in (None, "A…")]
                    if len(known) < width:
                        gaps.add((i, j))
                    if any(x != y for x, y in known):
                        diff.add((i, j))
                    elif len(known) == width:
                        same.add((i, j))
                opened = gaps - diff
                self.assertEqual(step["pairs"], len(same))
                self.assertEqual(step["open_pairs"], len(opened))
                self.assertEqual(step["open_at"], sorted({i + 1 for p in opened for i in p}))
                self.assertEqual(step["different"], len(diff))
                self.assertEqual(step["different_with_gaps"], len(diff & gaps))
                live -= diff

    def test_one_step_empty_keys_or_large_blocks(self):
        for value in (None, "X…", "X?", "X...", "[X]", "\ufffd"):
            got = check_scans.partial_repeat_counts(dict(steps=[["a"]], rows=[[value], [value]]))
            self.assertEqual(got["excluded_at"], [1, 2])
            self.assertEqual(got["steps"][0]["open_pairs"], 0)
            self.assertTrue(got["review"])
        size = 10000
        got = check_scans.partial_repeat_counts(dict(steps=[["a"], ["b", "c"]], rows=(
            [["a", "x", None]] * size + [["a", None, "y"]] * size)))
        last = got["steps"][-1]
        self.assertEqual(last["open_pairs"], size * (2 * size - 1))
        self.assertEqual(last["open_at"], list(range(1, 2 * size + 1)))
        self.assertEqual(last["groups"], [])

    def test_private_cli_and_bad_inputs(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "rows.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--partial-repeats", str(path)]
            def run(rows, *extra):
                path.write_text(json.dumps(dict(steps=[["hidden"], ["later"]], rows=rows)), encoding="utf-8")
                out = subprocess.run(cmd + list(extra), text=True, capture_output=True)
                for word in ("hidden", "privatedata", "later"):
                    self.assertNotIn(word, out.stdout + out.stderr)
                return out
            rows = [["privatedata", "x"], ["PrivateData", "x"]]
            self.assertEqual(run(rows).returncode, 0)
            rows[1] = ["privatedata", None]
            result = run(rows)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)["steps"][-1]["open_pairs"], 1)
            self.assertEqual(run([["privatedata"]]).returncode, 2)
            self.assertEqual(run(rows, "--repeats", str(path)).returncode, 2)
            self.assertEqual(run(rows, "--partial-repeats", str(path)).returncode, 2)


class Repeats(unittest.TestCase):
    def test_field_added_or_evidence_missing(self):
        data = dict(steps=[["child", "day"], ["place"], ["parent"]],
                    rows=[["A", "2", "Mill", "P"], ["A", "2", "Mill", "Q"],
                          ["A", "2", "Hill", "P"], ["A", "2", None, "P"],
                          ["B", "2", "Hill", "P"]])
        before = deepcopy(data)
        result = check_scans.repeat_counts(data)
        self.assertEqual(data, before)
        self.assertTrue(result["review"])
        self.assertEqual(result["missing_at"], [[4, 3]])
        self.assertEqual([s["columns"] for s in result["steps"]], [2, 3, 4])
        self.assertEqual([s["groups"] for s in result["steps"]], [[[1, 2, 3, 4]], [[1, 2]], []])
        self.assertEqual([(s["pairs"], s["different"], s["lost_to_missing"]) for s in result["steps"]],
                         [(6, 4, 0), (1, 2, 3), (0, 1, 0)])

    def test_literal_and_unmarked_counts_and_order(self):
        data = dict(steps=[["a"], ["b"]], rows=[
            ["A", "Q"], ["a", "Q"], ["a", "Q"], ["A", "Z"], ["A", "Q"],
            ["A ", "Q"], ["[A]", "Q"], ["[A]", "Q"], [None, "Q"], [None, "Q"],
        ])
        result = check_scans.repeat_counts(data)
        self.assertTrue(result["review"])
        self.assertEqual(result["uncertain_at"], [[7, 1], [8, 1]])
        self.assertEqual(result["missing_at"], [[9, 1], [10, 1]])
        first, last = result["steps"]
        self.assertEqual(first["groups"], [[1, 4, 5], [2, 3], [7, 8]])
        self.assertEqual(last["groups"], [[1, 5], [2, 3], [7, 8]])
        self.assertEqual([(s["complete_rows"], s["unmarked_rows"], s["pairs"], s["unmarked_pairs"])
                          for s in (first, last)], [(8, 6, 5, 4), (8, 6, 3, 2)])

    def test_brute_force_oracle_for_incomplete_rows(self):
        for cells in product((None, "X", "Y", "[Z]"), repeat=6):
            rows = [list(cells[i:i+2]) for i in (0, 2, 4)]
            got = check_scans.repeat_counts(dict(steps=[["a"], ["b"]], rows=rows))
            earlier = set(combinations(range(3), 2))
            for width, result in enumerate(got["steps"], 1):
                complete = {i for i in range(3) if None not in rows[i][:width]}
                clear = {i for i in complete if "[Z]" not in rows[i][:width]}
                seen = {(i, j) for i, j in earlier if i in complete and j in complete}
                pairs = {(i, j) for i, j in seen if rows[i][:width] == rows[j][:width]}
                self.assertEqual({(i-1, j-1) for group in result["groups"] for i, j in combinations(group, 2)}, pairs)
                self.assertEqual(result["complete_rows"], len(complete))
                self.assertEqual(result["unmarked_rows"], len(clear))
                self.assertEqual(result["pairs"], len(pairs))
                self.assertEqual(result["unmarked_pairs"], sum(i in clear and j in clear for i, j in pairs))
                self.assertEqual(result["different"], len(seen - pairs))
                self.assertEqual(result["lost_to_missing"], len(earlier - seen))
                earlier = pairs

    def test_one_large_group_returns_positions_once(self):
        count = 20000
        step, = check_scans.repeat_counts(dict(steps=[["k"]], rows=[["x"]] * count))["steps"]
        self.assertEqual(step["pairs"], count * (count - 1) // 2)
        self.assertEqual(step["groups"], [list(range(1, count + 1))])

    def test_empty_uncertain_or_different_first_step(self):
        for value in (None, "X...", "X…", "[X]", "X?", "\ufffd", "X]"):
            result = check_scans.repeat_counts(dict(steps=[["key"]], rows=[["Y"], [value]]))
            self.assertTrue(result["review"])
            self.assertEqual(result["missing_at" if value is None else "uncertain_at"], [[2, 1]])
        for rows in ([["X"]], [["X"], ["x"]], [["01"], ["1"]]):
            self.assertFalse(check_scans.repeat_counts(dict(steps=[["key"]], rows=rows))["review"])

    def test_shape(self):
        good = dict(steps=[["key"]], rows=[["x"]])
        bad_steps = [None, "x", [True], [], [[]], ["x"], [[3]], [[" "]], [["a", "a"]], [["x"], [" x"]]]
        bad_rows = [None, [], "x", ["x"], [{}], [[]], [["x", "z"]], [[1]], [[False]], [[""]], [[" "]], [[{}]]]
        for case in [None, {}, [], dict(good, extra=1)] + [dict(good, steps=x) for x in bad_steps] + [
                dict(good, rows=x) for x in bad_rows]:
            with self.assertRaises(ValueError):
                check_scans.repeat_counts(case)

    def test_cli_rejects_mixed_options_and_prints_no_values(self):
        with TemporaryDirectory() as td:
            p = Path(td) / "book.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--repeats", str(p)]
            def run(raw, code, *extra):
                p.write_text(raw, encoding="utf-8-sig")
                res = subprocess.run(cmd + list(extra), capture_output=True, text=True)
                self.assertEqual(res.returncode, code, res.stderr)
                self.assertNotIn("private", res.stdout + res.stderr)
                return res.stdout

            one = dict(steps=[["private-column"]], rows=[["private-reading"]])
            self.assertFalse(json.loads(run(json.dumps(one), 0))["review"])
            two = json.dumps(dict(one, rows=one["rows"] * 2))
            self.assertEqual(json.loads(run(two, 1))["steps"][0]["pairs"], 1)
            run('{"private": 1, "private": 2}', 2)
            run(json.dumps(dict(one, rows=[["private", "extra"]])), 2)
            for flag in ("--root", "--before", "--rows", "--repeats", "--pairs"):
                run(two, 2, flag, str(p))


class RowsByImage(unittest.TestCase):
    def setUp(self):
        self.a, self.b = (sha256(c).hexdigest() for c in (b"a", b"b"))
        table = {self.a: [["4", "A"], ["4", "B"]], self.b: [["5", "C"]]}
        self.data = dict(columns=["number", "child"],
                         expected=[dict(sha256=k, rows=len(rows)) for k, rows in table.items()],
                         first=table, second=deepcopy(table))

    def test_order_is_local_to_the_image_and_two_children_can_share_a_number(self):
        self.data["second"] = dict(reversed(list(self.data["second"].items())))
        self.assertFalse(check_scans.compare_rows(self.data)["review"])
        self.data["second"][self.a].reverse()
        before = deepcopy(self.data)
        report = check_scans.compare_rows(self.data)
        self.assertTrue(report["review"])
        self.assertEqual(report["different_at"], [[1, 1, 2], [1, 2, 2]])
        self.assertEqual(report["compared_rows"], 3)
        self.assertEqual(self.data, before)

    def test_equal_total_with_row_on_neighboring_image(self):
        self.data["first"][self.b].insert(0, self.data["first"][self.a].pop())
        report = check_scans.compare_rows(self.data)
        self.assertEqual(report["unaligned"], [
            dict(image=1, expected=2, first=1, second=2), dict(image=2, expected=1, first=2, second=1)])
        self.assertEqual(report["compared_rows"], 0)
        self.assertEqual(report["different_at"], [])
        self.assertTrue(report["review"])

    def test_a_shared_omission_and_a_misread_count(self):
        for reading in ("first", "second"):
            del self.data[reading][self.a]
        self.data["second"][self.b][0][1] = "c"
        self.data["expected"][0]["rows"] = 10**12
        report = check_scans.compare_rows(self.data)
        self.assertEqual(report["unaligned"], [dict(image=1, expected=10**12, first=None, second=None)])
        self.assertEqual(report["compared_rows"], 1)
        self.assertEqual(report["different_at"], [[2, 1, 2]])

    def test_a_blank_is_an_observation(self):
        self.data["expected"][0]["rows"] = 0
        self.data["first"][self.a] = self.data["second"][self.a] = []
        self.assertFalse(check_scans.compare_rows(self.data)["review"])
        del self.data["first"][self.a]
        self.assertTrue(check_scans.compare_rows(self.data)["review"])
        self.data["first"][self.a] = []
        self.data["expected"][1]["rows"] = 0
        self.data["first"][self.b] = self.data["second"][self.b] = []
        self.assertTrue(check_scans.compare_rows(self.data)["review"])

    def test_matching_templates_require_review(self):
        for reading in ("first", "second"):
            self.data[reading][self.a][1] = ["4", "A"]
        report = check_scans.compare_rows(self.data)
        self.assertTrue(report["review"])
        self.assertEqual(report["repeats"], [dict(image=1, reading=i, rows=[1, 2]) for i in (1, 2)])
        self.assertEqual(report["different_at"], [])

    def test_uncertainty_in_either_reading_stays_open(self):
        for mark in (None, "[gap]", "A?", "...", "A…", "\ufffd"):
            for other in (mark, "A"):
                self.data["first"][self.a][0][1] = mark
                self.data["second"][self.a][0][1] = other
                report = check_scans.compare_rows(self.data)
                self.assertEqual(report["uncertain_at"], [[1, 1, 2]])
                self.assertEqual(report["different_at"], [])
                self.assertTrue(report["review"])

    def test_reject_bad_rows_and_unknown_images(self):
        for change in ({"extra": []}, {"columns": ["n", " n"]}, {"columns": [1]}, {"columns": []},
                       {"expected": []}, {"expected": [dict(sha256=self.a, rows=True)]},
                       {"expected": self.data["expected"] * 2}, {"expected": [dict(sha256="a", rows=1)]},
                       {"first": []}, {"second": {"bad": []}}, {"second": {self.a: None}}):
            with self.assertRaises(ValueError):
                check_scans.compare_rows(dict(self.data, **change))
        for row in ("AB", {}, [], ["one"], ["1", True], [2, "abc"], [" ", "X"], ["1", []], ["1", "Y", "Z"]):
            with self.assertRaises(ValueError):
                check_scans.compare_rows(dict(self.data, second={self.a: [row]}))

    def test_command_hides_names_and_rejects_ambiguous_inputs(self):
        with TemporaryDirectory() as folder:
            p = Path(folder) / "r.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--rows", str(p)]
            def run(code, *args):
                proc = subprocess.run(cmd + list(args), capture_output=True, text=True)
                self.assertEqual(proc.returncode, code)
                for value in ("private-name", self.a, self.b):
                    self.assertNotIn(value, proc.stdout + proc.stderr)
                return proc.stdout
            p.write_text(json.dumps(self.data), encoding="utf-8-sig")
            self.assertFalse(json.loads(run(0))["review"])
            self.data["second"][self.b][0][1] = "private-name"
            p.write_text(json.dumps(self.data), encoding="utf-8")
            self.assertTrue(json.loads(run(1))["review"])
            for args in (("--root", folder), ("--before", str(p)), ("--rows", str(p)), ("--pairs", str(p)), (str(p),)):
                run(2, *args)
            p.write_text('{"private-name":1,"private-name":2}', encoding="utf-8")
            run(2)


class CaptionCoverage(unittest.TestCase):
    def setUp(self):
        self.data = dict(expected=["5v", "6", "6v", "7", "7v", "8"],
                         captions=[["5v", "6"], ["7v", "8"], ["7v", "8"]])

    def test_equal_counts_conceal_a_missing_spread(self):
        original = deepcopy(self.data)
        report = check_scans.catalogue_counts(self.data)
        self.assertEqual(self.data, original)
        self.assertEqual(report, {
            "expected": 6, "captions": 3, "listed": 6, "seen": 4,
            "missing": [3, 4], "minimum_missing": 2,
            "repeated_at": [[[2, 1], [3, 1]], [[2, 2], [3, 2]]],
            "outside_at": [], "unread_at": [], "backwards_at": [[3, 1]],
            "fits_order": False, "review": True,
        })

    def test_one_unread_slot_cannot_account_for_two_missing_labels(self):
        self.data["captions"][1] = [None, "8"]
        report = check_scans.catalogue_counts(self.data)
        self.assertEqual(report["unread_at"], [[2, 1]])
        self.assertEqual(report["minimum_missing"], 1)
        self.assertEqual(report["missing"], [3, 4])
        self.assertFalse(report["fits_order"])

    def test_the_right_blank_count_does_not_fix_the_order(self):
        self.data["captions"] = [["5v", "6"], ["7v", None], [None, "8"]]
        report = check_scans.catalogue_counts(self.data)
        self.assertEqual(report["minimum_missing"], 0)
        self.assertFalse(report["fits_order"])
        self.assertTrue(report["review"])
        self.assertFalse(report["backwards_at"])
        self.data["captions"] = [["5v"], ["6", None], [None], ["7v", "8"]]
        report = check_scans.catalogue_counts(self.data)
        self.assertTrue(report["fits_order"])
        self.assertTrue(report["review"])

    def test_empty_catalogue_and_unexpected_side(self):
        self.data["captions"] = []
        report = check_scans.catalogue_counts(self.data)
        self.assertEqual(report["minimum_missing"], 6)
        self.assertFalse(report["fits_order"])
        self.data["captions"] = [["5v", "6", "6v", "7", "7v", "X"]]
        report = check_scans.catalogue_counts(self.data)
        self.assertEqual(report["outside_at"], [[1, 6]])
        self.assertEqual(report["minimum_missing"], 1)
        self.assertNotIn("X", json.dumps(report))

    def test_folios_still_require_checksums(self):
        with self.assertRaises(ValueError):
            check_scans.check_folios(self.data)
        with self.assertRaises(ValueError):
            check_scans.check_folios(dict(expected=["a"], frames=[{"pages": ["a"]}]))
        frames = [{"pages": ["a"], "sha256": "d" * 64}, {"pages": ["b"], "sha256": "d" * 64}]
        report = check_scans.check_folios(dict(expected=["a", "b"], frames=frames))
        self.assertEqual(report["reused_images"], [[1, 2]])
        self.assertTrue(report["review"])
        self.assertNotIn("captions", report)

    def test_ambiguous_labels_and_wrong_types(self):
        for bad in [None, True, [], {}, dict(self.data, extra=3),
                    dict(self.data, expected=["a", "a"]), dict(self.data, expected=["a", None]),
                    dict(self.data, expected=["a", ""]), dict(self.data, captions=None),
                    dict(self.data, captions=[[]]), dict(self.data, captions=["a"]),
                    dict(self.data, captions=[[{}]]), dict(self.data, captions=[[False]]),
                    dict(self.data, captions=[[" 6"]]), dict(self.data, captions=[["[6]"]])]:
            with self.assertRaises(ValueError):
                check_scans.catalogue_counts(bad)

    def test_cli_and_privacy(self):
        with TemporaryDirectory() as root:
            file = Path(root) / "captions.json"
            def run(*opts):
                return subprocess.run([sys.executable, str(ROOT / "tools/check_scans.py"),
                                       "--catalogue", str(file), *opts],
                                      capture_output=True, text=True, check=False)
            file.write_text(json.dumps(self.data), encoding="utf-8")
            result = run()
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout), check_scans.catalogue_counts(self.data))
            self.data["captions"][1] = ["6v", "7"]
            file.write_text(json.dumps(self.data), encoding="utf-8")
            result = run()
            self.assertEqual(result.returncode, 0)
            self.assertTrue(json.loads(result.stdout)["fits_order"])
            for flag in ("--root", "--before", "--folios", "--catalogue"):
                self.assertEqual(run(flag, str(file)).returncode, 2)
            for text in ('{"expected":["secret"],"captions":[],"captions":[]}',
                         '{"expected":["secret"],"captions":[["[secret]"]]}'):
                file.write_text(text, encoding="utf-8")
                result = run()
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("secret", result.stdout + result.stderr)


class ExtraRow(unittest.TestCase):
    def setUp(self):
        self.data = dict(first=7, last=10, numbers=[7, 8, 8, 9, 10],
                         rows=["f", "m", "f", "f", "m"], written=[1, 3])

    def test_tied_labels_and_a_unique_fit_do_not_permit_deletion(self):
        original = deepcopy(self.data)
        report = check_scans.extra_row_counts(self.data)
        self.assertEqual(report["fits_order_at"], [2, 3])
        self.assertEqual(report["fits_counts_at"], [2, 5])
        self.assertEqual(report["fits_both_at"], [2])
        self.assertTrue(report["review"])
        self.assertEqual(self.data, original)
        self.data["rows"][2] = "m"
        self.data["written"] = [2, 2]
        self.assertEqual(check_scans.extra_row_counts(self.data)["fits_both_at"], [2, 3])

    def test_totals_and_serials_are_independent(self):
        data = dict(self.data, written=[None, None])
        report = check_scans.extra_row_counts(data)
        self.assertIsNone(report["fits_counts_at"])
        self.assertIsNone(report["fits_both_at"])
        report = check_scans.extra_row_counts(dict(data, total=4))
        self.assertEqual(report["fits_counts_at"], [1, 2, 3, 4, 5])
        self.assertEqual(report["fits_both_at"], [2, 3])
        report = check_scans.extra_row_counts(dict(self.data, total=5))
        self.assertEqual(report["fits_order_at"], [2, 3])
        self.assertEqual(report["fits_counts_at"], [])
        self.assertEqual(report["fits_both_at"], [])

    def test_blanks_and_a_label_outside_the_section(self):
        data = dict(self.data, numbers=[7, None, 9, 10, 20], rows=["m", None, "f", "f", "f"],
                    written=[None, 3])
        report = check_scans.extra_row_counts(data)
        self.assertEqual(report["fits_order_at"], [5])
        self.assertEqual(report["fits_both_at"], [5])
        self.assertEqual(report["unread_rows"], [2])
        self.assertEqual(report["unknown_at"], [2])
        self.assertEqual(check_scans.extra_row_counts(dict(data, numbers=[6, 7, 8, 9, 10]))["fits_both_at"], [1])
        self.assertFalse(check_scans.extra_row_counts(dict(data, numbers=[6, 7, 8, 10, 20]))["fits_order_at"])
        data.update(numbers=[None] * 5, rows=[None] * 5, written=[2, 3])
        self.assertEqual(check_scans.extra_row_counts(data)["fits_counts_at"], [])

    def test_compare_every_skip_with_recounting_small_books(self):
        for labels in product([None, 1, 2, 3], repeat=3):
            for marks in product(["m", "f", None], repeat=3):
                for written in ([None, 1], [2, None], [1, 1], [1, 0]):
                    data = dict(first=1, last=2, numbers=list(labels), rows=list(marks), written=written)
                    order, counts = [], []
                    for i in range(3):
                        pair = marks[:i] + marks[i + 1:]
                        if all(n in (None, j) for j, n in enumerate(labels[:i] + labels[i + 1:], 1)):
                            order.append(i + 1)
                        for a, b in product("mf", repeat=2):
                            if pair[0] in (a, None) and pair[1] in (b, None):
                                if all(w in (None, (a + b).count(m)) for m, w in zip("mf", written)):
                                    counts.append(i + 1)
                                    break
                    report = check_scans.extra_row_counts(data)
                    self.assertEqual(report["fits_order_at"], order)
                    self.assertEqual(report["fits_counts_at"], counts)
                    self.assertEqual(report["fits_both_at"], sorted(set(order) & set(counts)))

    def test_reject_private_or_misaligned_input(self):
        for bad in [None, [], {}, dict(self.data, first=6), dict(self.data, last=True),
                    dict(self.data, numbers=[7, 8, 9, 10]), dict(self.data, rows=[None]),
                    dict(self.data, written=[1, -2]), dict(self.data, total=True),
                    dict(self.data, extra="private"), dict(self.data, numbers=[None] * 4 + [True])]:
            with self.assertRaises(ValueError):
                check_scans.extra_row_counts(bad)

    def test_command_line_and_private_error(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.json"
            cmd = [sys.executable, str(ROOT / "tools" / "check_scans.py"), "--extra-row", str(path)]
            path.write_text(json.dumps(self.data), encoding="utf-8")
            report = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(report.returncode, 1)
            self.assertEqual(json.loads(report.stdout)["fits_both_at"], [2])
            path.write_text(json.dumps(dict(self.data, rows=["secret-name"])), encoding="utf-8")
            report = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(report.returncode, 2)
            self.assertNotIn("secret-name", report.stdout + report.stderr)


class Numbering(unittest.TestCase):
    def run_numbers(self, text, *extra):
        with TemporaryDirectory() as td:
            (Path(td) / "list.json").write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, str(ROOT / "tools/check_scans.py"),
                                   "--numbers", "list.json", *extra], cwd=td, capture_output=True, text=True)

    def test_two_errors_can_leave_a_correct_total(self):
        data = dict(first=7, last=11, numbers=[7, 8, 8, 9, 11], total=5)
        result = self.run_numbers(json.dumps(data))
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertIs(report["matches_total"], True)
        self.assertEqual(report["repeats"], [{"number": 8, "rows": [2, 3]}])
        self.assertEqual(report["missing_ranges"], [[10, 10]])

    def test_partial_year_is_its_own_range(self):
        result = self.run_numbers('{"first":7,"last":8,"numbers":[7,8]}')
        self.assertEqual(result.returncode, 0)
        self.assertIsNone(json.loads(result.stdout)["matches_total"])

    def test_correct_sequence_but_wrong_reported_count(self):
        status = check_scans.numbering(dict(first=1, last=1, numbers=[1], total=2))
        self.assertTrue(status["review"])
        self.assertFalse(status["matches_total"])

    def test_unclear_label_does_not_fill_a_gap(self):
        data = dict(first=2, last=8, numbers=[1, 4, None, 6, 9])
        before = deepcopy(data)
        status = check_scans.numbering(data)
        self.assertEqual(status["missing_ranges"], [[2, 3], [5, 5], [7, 8]])
        self.assertEqual(status["outside_rows"], [1, 5])
        self.assertEqual(status["unread_rows"], [3])
        self.assertEqual(data, before)

    def test_transposition_or_renumbering(self):
        status = check_scans.numbering(dict(first=1, last=4, numbers=[1, 3, None, 2, 4]))
        self.assertTrue(status["review"])
        self.assertEqual(status["missing_ranges"], [])
        self.assertEqual(status["backwards_at"], [4])
        self.assertEqual(check_scans.numbering(dict(first=1, last=2, numbers=[2, 1]))["backwards_at"], [2])

    def test_gap_may_be_in_the_wrong_place_before_trying_to_fill_it(self):
        common = dict(first=7, last=11, total=5)
        for numbers, positions in (([7, None, 8, 9, 11], [3, 4]), ([7, 8, 9, None, 11], [])):
            result = self.run_numbers(json.dumps(dict(common, numbers=numbers)))
            self.assertEqual(result.returncode, 1)
            status = json.loads(result.stdout)
            self.assertTrue(status["matches_total"])
            self.assertEqual(status["missing_ranges"], [[10, 10]])
            self.assertEqual(status["backwards_at"], [])
            self.assertEqual(status["position_mismatch_at"], positions)
            self.assertIs(status["can_complete_in_order"], not positions)
            self.assertTrue(status["review"])

    def test_count_disagreement_does_not_change_position_evidence(self):
        for values in ([None, 8, None], [None] * 3, [7, 8, 9]):
            status = check_scans.numbering(dict(first=7, last=9, numbers=values, total=2))
            self.assertFalse(status["matches_total"])
            self.assertTrue(status["can_complete_in_order"])
            self.assertEqual(status["position_mismatch_at"], [])
            self.assertTrue(status["review"])

    def test_do_not_attribute_the_shift_when_rows_are_missing_or_extra(self):
        for end, values in ((9, []), (9, [7, 9]), (9, [7, 7, 8, 9]), (10**12, [None])):
            status = check_scans.numbering(dict(first=7, last=end, numbers=values, total=len(values)))
            self.assertTrue(status["matches_total"])
            self.assertFalse(status["can_complete_in_order"])
            self.assertIsNone(status["position_mismatch_at"])
            self.assertTrue(status["review"])

    def test_positions_against_every_possible_ordered_completion(self):
        for size in range(1, 5):
            labels = list(range(7, 7 + size))
            for values in product([None, 6, *labels, 7 + size], repeat=size):
                known = {n for n in values if n is not None}
                blanks = [i for i, n in enumerate(values) if n is None]
                missing = [n for n in labels if n not in known]
                candidate = list(values)
                # In a strictly increasing sequence the absent values must also be increasing.
                for i, n in zip(blanks, missing):
                    candidate[i] = n
                possible = candidate == labels
                data = dict(first=labels[0], last=labels[-1], numbers=list(values))
                status = check_scans.numbering(data)
                self.assertEqual(data["numbers"], list(values))
                self.assertIs(status["can_complete_in_order"], possible)
                self.assertTrue(set(status["position_mismatch_at"]).isdisjoint(status["unread_rows"]))
                if not possible or blanks:
                    self.assertTrue(status["review"])

    def test_empty_column_and_large_gap_stay_compact(self):
        for values, expected in (([], [[1, 10**12]]), ([1, 10**12], [[2, 10**12 - 1]])):
            self.assertEqual(check_scans.numbering(dict(first=1, last=10**12, numbers=values))["missing_ranges"],
                             expected)

    def test_bad_shapes_are_not_a_clean_check(self):
        good = dict(first=1, last=3, numbers=[1, 2, 3])
        for bad in [None, {}, [], dict(first=1, last=3), dict(first=True), dict(first=0),
                    dict(first=4), dict(last=2.5), dict(numbers="123"), dict(numbers=[False]),
                    dict(numbers=[1, "2"]), dict(numbers=[0]), dict(total=None), dict(total=-1),
                    dict(total=True), dict(extra="private")]:
            value = {**good, **bad} if isinstance(bad, dict) and len(bad) == 1 else bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_scans.numbering(value)

    def test_no_output_from_private_fields_or_duplicate_keys(self):
        for text in ('{"first":1,"last":1,"numbers":["private"]}',
                     '{"first":1,"last":1,"numbers":["private"],"numbers":[1]}'):
            result = self.run_numbers(text)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("private", result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_cannot_skip_manifest_by_adding_numbers(self):
        for extra in (("manifest.json",), ("--root", "."), ("--before", "previous.json")):
            self.assertEqual(self.run_numbers('{"first":1,"last":1,"numbers":[1]}', *extra).returncode, 2)

    def test_utf8_signature_and_invalid_total(self):
        good = '{"first":1,"last":1,"numbers":[1]}'
        self.assertEqual(self.run_numbers("\ufeff" + good).returncode, 0)
        bad = self.run_numbers(good[:-1] + ',"total":null}')
        self.assertEqual(bad.returncode, 2)
        self.assertIn("omit total", bad.stderr)

    def test_numbering_file_cannot_silently_replace_another(self):
        good = '{"first":1,"last":1,"numbers":[1]}'
        for extra in (("--numbers", "list.json"), ("--numbers=list.json",)):
            result = self.run_numbers(good, *extra)
            self.assertEqual(result.returncode, 2)
            self.assertIn("only once", result.stderr)

    def test_no_double_input_or_output_path(self):
        for script, flag, args in (
                ("check_scans", "--before", ["scan.json"]),
                ("check_scans", "--root", ["scan.json"]),
                ("validate_method", "--before", ["--registry", "current.json"]),
                ("validate_method", "--registry", []),
                ("check_tree", "--root", ["tree.json"]),
                ("check_tree", "--html", ["tree.json"])):
            with self.subTest(script=script, flag=flag), TemporaryDirectory() as temp:
                result = subprocess.run(
                    [sys.executable, str(ROOT / "tools" / (script + ".py")), *args, flag, "private", flag + "=other"],
                    cwd=temp, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn("only once", result.stderr)
                self.assertNotIn("private", result.stderr + result.stdout)
                self.assertEqual(list(Path(temp).iterdir()), [])


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A real number on the right page still needs the cited column and, for repeats, the correct position.
class ReferenceChecks(unittest.TestCase):
    key = "a" * 64

    def setUp(self):
        self.image = {"complete": True, "rows": [["L", 7], ["R", 7], ["L", 8], ["L", 8], ["L", 9]]}
        self.ref = {"sha256": self.key, "column": "L", "number": 7}
        self.data = {"images": {self.key: self.image}, "references": [self.ref]}

    def test_number_on_the_right_image_in_the_other_column(self):
        self.data["references"] += [dict(self.ref, number=8), dict(self.ref, column="R", number=9),
                                    dict(self.ref, number=19), dict(self.ref, row=2), dict(self.ref, row=88),
                                    dict(self.ref, number=8, row=4), dict(self.ref, sha256="b" * 64)]
        out = check_scans.check_references(self.data)
        self.assertEqual(out, dict(references=8, matched=2, review=True, ambiguous=[2], other_column=[3],
                                   absent=[4], wrong_row=[5, 6], unknown_image=[8], incomplete=[], uncertain=[]))

    def test_unreadable_position_can_hide_a_repeat(self):
        for slot in ([None, 7], ["L", None], [None, None]):
            with self.subTest(slot=slot):
                self.image["rows"] = [["L", 7], slot]
                self.data["references"] = [self.ref, dict(self.ref, row=1), dict(self.ref, row=2)]
                out = check_scans.check_references(self.data)
                self.assertEqual(out["uncertain"], [1, 3])
                self.assertEqual(out["matched"], 1)
                self.image["rows"] = [slot]
                self.assertEqual(check_scans.check_references(self.data)["uncertain"], [1, 2])

    def test_irrelevant_unknowns_and_verified_empty_image(self):
        self.image["rows"] += [[None, 2], ["R", None]]
        self.assertFalse(check_scans.check_references(self.data)["review"])
        self.image["complete"] = False
        self.assertEqual(check_scans.check_references(self.data)["incomplete"], [1])
        self.image.update(complete=True, rows=[])
        self.assertEqual(check_scans.check_references(self.data)["absent"], [1])

    def test_fill_every_unknown_for_small_pages(self):
        # A clean address must point to a single slot for every way of filling in the blanks.
        choices = {(c, n): list(product([c] if c else ["L", "R"], [n] if n else [7, 8]))
                   for c in ("L", "R", None) for n in (7, 8, None)}
        for size in range(4):
            for slots in product(choices, repeat=size):
                self.image["rows"] = [list(row) for row in slots]
                possibilities = list(product(*(choices[row] for row in slots)))
                for row in range(size + 1):
                    self.data["references"] = [dict(self.ref, row=row) if row else self.ref]
                    if row:
                        certain = all(p[row - 1] == ("L", 7) for p in possibilities)
                    else:
                        certain = all(p.count(("L", 7)) == 1 for p in possibilities)
                    result = check_scans.check_references(self.data)
                    self.assertEqual(result["review"], not certain, (slots, row))

    def test_bad_address_types_do_not_match_integers(self):
        for ref in ({}, None, 1, dict(self.ref, column=" "), dict(self.ref, column="L "),
                    dict(self.ref, sha256="X" * 64), dict(self.ref, note=QUOTE),
                    *(dict(self.ref, **{field: bad}) for field in ("number", "row")
                      for bad in (0, True, -1, 1.0, None, {}, [], "1"))):
            with self.assertRaises(ValueError):
                check_scans.check_references(dict(self.data, references=[ref]))
        for image in (None, [], {}, dict(self.image, complete=1), dict(self.image, extra=True),
                      *(dict(self.image, rows=[bad]) for bad in ([], ["L"], "L7", None, ["L", True],
                                                                [1, 2], ["L", -7], ["L", "7"], ["L", 0]))):
            with self.assertRaises(ValueError):
                check_scans.check_references(dict(self.data, images={self.key: image}))
        for data in (None, {}, [], dict(self.data, images={}), dict(self.data, references=[]),
                     dict(self.data, images={self.key.upper(): self.image}), dict(self.data, extra=QUOTE)):
            with self.assertRaises(ValueError):
                check_scans.check_references(data)

    def test_cli_flags_and_reports_do_not_reveal_the_source(self):
        with TemporaryDirectory() as temp:
            p = Path(temp) / "references.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--references", p.name]

            def check(raw, code, *extra):
                p.write_text(raw, encoding="utf-8")
                run = subprocess.run(cmd + list(extra), cwd=temp, capture_output=True, text=True)
                self.assertEqual(run.returncode, code, run.stderr)
                self.assertNotIn(QUOTE, run.stderr + run.stdout)
                self.assertNotIn(self.key, run.stderr + run.stdout)
                return run.stdout

            raw = json.dumps(self.data)
            self.assertEqual(json.loads(check("\ufeff" + raw, 0))["matched"], 1)
            self.ref["column"] = QUOTE
            self.assertEqual(json.loads(check(json.dumps(self.data), 1))["other_column"], [1])
            check(json.dumps(dict(self.data, notes=QUOTE)), 2)
            check(raw.replace('"number": 7', '"number": 7, "number": 7'), 2)
            for extra in (("another.json",), ("--root", "."), ("--before", p.name),
                          ("--references", p.name), ("--rows", p.name)):
                check(raw, 2, *extra)


class Sections(unittest.TestCase):
    def setUp(self):
        self.want = ["East", 1901, "births"]
        self.other = ["East", 1901, "marriages"]
        self.gap = ["East", None, "births"]
        self.frames = [[self.want, self.other], [self.other], [self.want], [self.want]]
        self.data = dict(target=self.want, frames=self.frames, selected=[[1, 1], [1, 2]])

    def test_heading_mid_image_and_later_return(self):
        saved = deepcopy(self.data)
        got = check_scans.check_sections(self.data)
        self.assertEqual(self.data, saved)
        self.assertEqual(got, dict(
            images=4, observations=5, selected=2, matched=3,
            runs=[[[1, 1], [1, 1]], [[3, 1], [4, 1]]], resumed_at=[[3, 1]],
            missed_at=[[3, 1], [4, 1]], outside_at=[[1, 2]], unknown_in=[], unknown_out=[],
            review=True))
        self.data["selected"] = [[4, 1], [1, 1], [3, 1]]
        after = check_scans.check_sections(self.data)
        self.assertFalse(after["review"])
        self.assertEqual(after["runs"], got["runs"])
        self.assertEqual(after["resumed_at"], got["resumed_at"])

    def test_gaps_break_a_run_but_cannot_prove_a_change(self):
        self.frames[:] = [[self.want, self.gap], [[None, None, None]], [self.want]]
        got = check_scans.check_sections(self.data)
        self.assertEqual(got["runs"], [[[1, 1], [1, 1]], [[3, 1], [3, 1]]])
        self.assertEqual(got["resumed_at"], [])
        self.assertEqual(got["unknown_in"], [[1, 2]])
        self.assertEqual(got["unknown_out"], [[2, 1]])
        self.assertEqual(got["missed_at"], [[3, 1]])
        self.assertTrue(got["review"])
        self.frames[0].append(self.other)
        self.assertEqual(check_scans.check_sections(self.data)["resumed_at"], [[3, 1]])

    def test_different_heading_rules_out_the_target_even_with_a_blank(self):
        for part in (["east", 1901, "births"], ["West", None, "births"],
                     ["East", 1902, None], [None, 1901, "deaths"]):
            self.frames[:] = [[self.want, part]]
            out = check_scans.check_sections(self.data)
            self.assertEqual(out["outside_at"], [[1, 2]])
            self.assertFalse(out["unknown_in"])
            self.assertTrue(out["review"])
            self.assertFalse(check_scans.check_sections(dict(self.data, selected=[[1, 1]]))["review"])

    def test_no_match_is_never_a_pass(self):
        out = check_scans.check_sections(dict(self.data, frames=[[self.other]], selected=[]))
        self.assertEqual(out["matched"], 0)
        self.assertTrue(out["review"])

    def test_all_short_sequences_and_selections(self):
        for n in range(1, 5):
            for parts in product([self.want, self.other, self.gap], repeat=n):
                need = [[1, i] for i, v in enumerate(parts, 1) if v == self.want]
                for used in product((True, False), repeat=n):
                    chosen = [[1, i] for i, take in enumerate(used, 1) if take]
                    got = check_scans.check_sections(dict(self.data, frames=[list(parts)], selected=chosen))
                    self.assertEqual(not got["review"], bool(need) and self.gap not in parts and need == chosen)
                    self.assertEqual(got["missed_at"], [v for v in need if v not in chosen])
                    self.assertEqual(got["outside_at"], [v for v in chosen if parts[v[1] - 1] == self.other])

    def test_bad_labels_and_shapes(self):
        for bad in (None, {}, [], dict(self.data, extra=1), {"frames": self.frames},
                    dict(self.data, target=self.gap), dict(self.data, frames=[]),
                    dict(self.data, frames=[[], self.frames[0]]), dict(self.data, frames="bad"),
                    dict(self.data, frames=[self.want]), dict(self.data, selected=None)):
            with self.assertRaises(ValueError):
                check_scans.check_sections(bad)
        for value in (None, {}, "xyz", [], self.want + ["extra"], ["?", 1, "births"],
                      ["[east]", 1, "births"], ["East ", 1, "births"], ["East", 1, "…"],
                      ["East", 1, {}], ["", 1, "births"], [1, 1, "births"],
                      *[["East", x, "births"] for x in (True, 0, 1.0, "1901", 10000, -1, [])]):
            for data in (dict(self.data, target=value), dict(self.data, frames=[[self.want, value]])):
                with self.assertRaises(ValueError):
                    check_scans.check_sections(data)
        for value in (None, "11", {}, [], [True, 1], [1, 0], [0, 1], [2, 2], [1, -1], [1],
                      [5, 1], [1, 1.0], [1, 1, 1], [1, []], [1, 2]):
            with self.assertRaises(ValueError):
                check_scans.check_sections(dict(self.data, selected=[[1, 2], value]))

    def test_cli_private_and_exclusive(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "input.json"
            def run(text, code, *extra):
                path.write_text(text, encoding="utf-8")
                cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--sections", path.name]
                p = subprocess.run(cmd + list(extra), cwd=temp, capture_output=True, text=True)
                self.assertEqual(p.returncode, code, p.stderr)
                for secret in (QUOTE, "1901", "marriages", "births"):
                    self.assertNotIn(secret, p.stdout + p.stderr)
                return p.stdout

            self.want[0] = QUOTE
            raw = json.dumps(self.data)
            self.assertEqual(json.loads(run(raw, 1))["outside_at"], [[1, 2]])
            clean = dict(self.data, selected=[[1, 1], [3, 1], [4, 1]])
            self.assertFalse(json.loads(run("\ufeff" + json.dumps(clean), 0))["review"])
            run('{"target":[],' + raw[1:], 2)
            run(raw + QUOTE, 2)
            run(json.dumps(dict(self.data, selected=[[1, QUOTE]])), 2)
            for option in ("--root", "--before", "--sections", "--folios", "--numbers"):
                run(raw, 2, option, path.name)


class Folios(unittest.TestCase):
    def setUp(self):
        self.labels = ["7v", "8", "8v", "8а", "8аv", "9"]
        self.frames = [dict(sha256=c * 64, pages=self.labels[i:i+2])
                       for i, c in zip((0, 2, 4), "abc")]
        self.data = dict(expected=self.labels, frames=self.frames)

    def test_inserted_leaf_in_catalogue_order(self):
        self.assertFalse(check_scans.check_folios(self.data)["review"])
        self.frames[1:] = self.frames[1:][::-1]
        out = check_scans.check_folios(self.data)
        self.assertTrue(out["review"])
        self.assertEqual(out["seen"], 6)
        self.assertEqual(out["missing"], [])
        self.assertEqual(out["backwards_at"], [[3, 1]])
        # The archive supplied Cyrillic а. Latin a would silently lose a leaf after transliteration.
        self.frames[2]["pages"][1] = "8a"
        out = check_scans.check_folios(self.data)
        self.assertEqual(out["missing"], [4])
        self.assertEqual(out["outside_at"], [[3, 2]])

    def test_one_missing_spread_can_reappear_at_the_end(self):
        other = self.frames.pop(1)
        self.assertEqual(check_scans.check_folios(self.data)["missing"], [3, 4])
        self.frames.append(other)
        self.assertTrue(check_scans.check_folios(self.data)["review"])
        self.frames.insert(1, self.frames.pop())
        self.assertFalse(check_scans.check_folios(self.data)["review"])
        self.frames.clear()
        self.assertEqual(check_scans.check_folios(self.data)["missing"], list(range(1, 7)))

    def test_hash_reuse_is_separate_from_overlapping_images(self):
        self.frames[2]["sha256"] = self.frames[0]["sha256"]
        out = check_scans.check_folios(self.data)
        self.assertTrue(out["review"])
        self.assertEqual(out["reused_images"], [[1, 3]])
        self.assertEqual(out["repeated_at"], [])
        self.frames[2].update(sha256="c"*64, pages=["8а", "8аv", "9"])
        out = check_scans.check_folios(self.data)
        self.assertEqual(out["reused_images"], [])
        self.assertEqual(out["repeated_at"], [[[2, 2], [3, 1]]])
        self.assertTrue(out["review"])

    def test_unknown_and_extra_sides_do_not_mask_a_reversal(self):
        self.frames[1]["pages"] = ["8а", None, "foreign page", "8v"]
        out = check_scans.check_folios(self.data)
        self.assertEqual(out["unread_at"], [[2, 2]])
        self.assertEqual(out["outside_at"], [[2, 3]])
        self.assertEqual(out["backwards_at"], [[2, 4]])
        self.assertEqual(out["missing"], [])
        self.assertTrue(out["review"])

    def test_compare_with_literal_sequences(self):
        for length in range(1, 5):
            expected = self.labels[:length]
            for sides in product(expected + [None, "x"], repeat=length):
                frames = [dict(sha256="a"*64, pages=list(sides))]
                out = check_scans.check_folios(dict(expected=expected, frames=frames))
                self.assertEqual(not out["review"], list(sides) == expected)
                self.assertEqual(out["missing"], [i for i, v in enumerate(expected, 1) if v not in sides])

    def test_malformed_input(self):
        base = self.frames[0]
        for bad in (None, {}, [], 1, False, "1", dict(self.data, extra=1),
                    dict(self.data, expected=[]), dict(self.data, expected=["a", "a"]),
                    dict(self.data, frames={}), dict(self.data, expected="ab")):
            with self.assertRaises(ValueError):
                check_scans.check_folios(bad)
        for bad in (None, 3, {}, "abc", dict(base, extra=True), dict(base, pages=None),
                    dict(base, pages="ab"), dict(base, pages=[]), dict(base, sha256=None),
                    dict(base, sha256="g"*64), dict(base, sha256="a"*63)):
            with self.assertRaises(ValueError):
                check_scans.check_folios(dict(self.data, frames=[bad]))
        for value in ("", " ", "1 ", " 1", "A\nB", "?", "[12]", "...", "\ufffd", 1, [], {}, True):
            with self.assertRaises(ValueError):
                check_scans.check_folios(dict(self.data, expected=[value]))
            with self.assertRaises(ValueError):
                check_scans.check_folios(dict(self.data, frames=[dict(base, pages=[value])]))

    def test_cli_reports_positions_only(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "input.json"
            def run(text, code, *extra):
                path.write_text(text, encoding="utf-8")
                cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--folios", path.name]
                p = subprocess.run(cmd + list(extra), cwd=temp, capture_output=True, text=True)
                self.assertEqual(p.returncode, code, p.stderr)
                for secret in (QUOTE, "a" * 64):
                    self.assertNotIn(secret, p.stdout + p.stderr)
                return p.stdout

            raw = json.dumps(self.data)
            self.assertEqual(json.loads(run("\ufeff" + raw, 0))["seen"], 6)
            self.frames[0]["pages"] = [QUOTE]
            self.assertEqual(json.loads(run(json.dumps(self.data), 1))["outside_at"], [[1, 1]])
            run(json.dumps(dict(self.data, extra=QUOTE)), 2)
            run('{"expected":[],"expected":[],"frames":[]}', 2)
            run('{"expected": ["' + QUOTE + '",}', 2)
            for option in ("--root", "--before", "--folios", "--references", "--numbers"):
                run(raw, 2, option, path.name)


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. Keep the same rows even when the omitted group is the sole reason a reading is uncertain.
class OmitOneTests(unittest.TestCase):
    def evaluate(self, rows, sizes=None):
        sizes = sizes or [1] * len(rows[0])
        steps = [[f"group{i}col{j}" for j in range(k)] for i, k in enumerate(sizes)]
        data = {"steps": steps, "rows": rows}
        original = deepcopy(data)
        result = check_scans.omit_one_counts(data)
        self.assertEqual(data, original)
        self.assertEqual(result["same"] + result["one_step"] + result["several_steps"], result["pairs"])
        return result

    def test_guide(self):
        out = self.evaluate([["Ada", "4 May", "Mill", "Ben"], ["Ada", "4 May", "Mill", "Roy"],
                             ["Ada", "4 May", "Hill", "Ben"], ["Ada", "4 May", None, "Ben"]], [2, 1, 1])
        self.assertEqual(out["compared"], 3)
        self.assertEqual(out["excluded_at"], [4])
        self.assertEqual((out["pairs"], out["same"], out["one_step"], out["several_steps"]), (3, 0, 2, 1))
        self.assertEqual([s["only_difference"] for s in out["steps"]], [0, 1, 1])
        self.assertEqual([s["depends_on"] for s in out["steps"]], [[], [1, 3], [1, 2]])
        self.assertTrue(out["review"])

    def test_one_row_affects_every_split(self):
        out = self.evaluate([["A", "3"], ["A", "3"], ["A", "5"], ["B", "2"]])
        self.assertEqual(out["groups"], [[1, 2]])
        self.assertEqual(out["steps"][1], {"step": 2, "pairs_without": 3, "only_difference": 2,
                                          "affected_at": [1, 2, 3], "depends_on": [3]})
        self.assertEqual(out["steps"][0]["depends_on"], [])

    def test_two_groups_with_no_common_row(self):
        out = self.evaluate([["X", "1"], ["Y", "1"], ["X", "2"], ["Y", "2"]])
        for step in out["steps"]:
            self.assertEqual(step["only_difference"], 2)
            self.assertEqual(step["affected_at"], [1, 2, 3, 4])
            self.assertEqual(step["depends_on"], [])

    def test_column_groups_are_atomic(self):
        rows = [["a", "b", "3"], ["a", "B", "3 "]]
        self.assertFalse(self.evaluate(rows)["review"])
        out = self.evaluate(rows, [1, 2])
        self.assertEqual(out["one_step"], 1)
        self.assertEqual(out["steps"][1]["depends_on"], [1, 2])
        self.assertTrue(out["review"])

    def test_indexing_after_exclusions(self):
        out = self.evaluate([["[x]", "1"], ["X", "1"], ["X", "…"], [None, "1"], ["X", "2"]])
        self.assertEqual(out["compared"], 2)
        self.assertEqual(out["missing_at"], [[4, 1]])
        self.assertEqual(out["uncertain_at"], [[1, 1], [3, 2]])
        self.assertEqual(out["excluded_at"], [1, 3, 4])
        self.assertEqual(out["steps"][1]["affected_at"], [2, 5])

    def test_no_comparable_rows(self):
        out = self.evaluate([[None, None], ["A", "[B]"]])
        self.assertTrue(out["review"])
        self.assertEqual((out["compared"], out["pairs"], out["groups"]), (0, 0, []))
        self.assertEqual(out["steps"][0]["pairs_without"], 0)
        self.assertEqual(out["steps"][1]["depends_on"], [])

    def test_one_step_or_one_row(self):
        out = self.evaluate([["a"], ["b"], ["b"]])
        self.assertEqual(out["groups"], [[2, 3]])
        self.assertEqual(out["steps"][0]["pairs_without"], 3)
        self.assertEqual(out["steps"][0]["depends_on"], [1])
        self.assertFalse(self.evaluate([["a"]])["review"])

    def test_large_group_and_distinct_column_values(self):
        size = 16000
        out = self.evaluate([["fixed", str(i)] for i in range(size)])
        self.assertEqual(out["one_step"], size * (size - 1) // 2)
        self.assertEqual(len(out["steps"][1]["affected_at"]), size)
        self.assertEqual(out["steps"][1]["depends_on"], [])

    def test_step_order_changes_only_the_position(self):
        rows = [["a", "b", "a"], ["a", "b", "b"], ["b", "b", "a"], ["a", "b", "a"], ["b", None, "a"]]
        first = self.evaluate(rows)
        last = self.evaluate([r[::-1] for r in rows])
        self.assertEqual(first["groups"], [[1, 4]])
        self.assertEqual(first["groups"], last["groups"])
        for step, other in zip(first["steps"], reversed(last["steps"])):
            self.assertEqual({**step, "step": other["step"]}, other)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            cmd = [sys.executable, str(ROOT / "tools/check_scans.py"), "--omit-one", str(path)]

            def run(source, status, *flags):
                path.write_text(source, encoding="utf-8")
                out = subprocess.run(cmd + list(flags), text=True, capture_output=True)
                self.assertEqual(out.returncode, status, out.stderr)
                self.assertNotIn("PrivateValue", out.stdout + out.stderr)
                self.assertNotIn("PrivateField", out.stdout + out.stderr)
                return out.stdout

            data = {"steps": [["PrivateField"], ["b"]], "rows": [["PrivateValue", "1"], ["x", "2"]]}
            self.assertFalse(json.loads(run(json.dumps(data), 0))["review"])
            data["rows"][1][1] = "1"
            self.assertEqual(json.loads(run(json.dumps(data), 1))["steps"][0]["depends_on"], [1, 2])
            for option in ("--omit-one", "--repeats", "--partial-repeats", "--root", "--before"):
                run(json.dumps(data), 2, option, str(path))
            data["steps"][1][0] = "PrivateField "
            run(json.dumps(data), 2)
            run('{"rows":[],"steps":[],"rows":"PrivateValue"}', 2)
            run('{"rows":[[true]],"steps":[["PrivateField"]]}', 2)


if __name__ == "__main__":
    unittest.main()
