import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent))

import server  # noqa: E402
from check import parse_claims, parse_tables  # noqa: E402
from mcp_stdio import handle  # noqa: E402

TABLE = """
| Group | Week 12 sleep (hours) | Attendance |
|---|---|---|
| Walking | 7.1 | 78% |
| Reading | 6.4 | 91% |
"""


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patch = mock.patch.object(server, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)

    def verdict(self, sentence, cells, operation="same", table=TABLE):
        (self.root / "d.md").write_text(sentence + "\n" + table, encoding="utf-8")
        out = server.check_numbers("d.md", [{"number": "N1", "operation": operation, "cells": cells}])
        return out["results"][0]["verdict"]


class Verdicts(Base):
    def test_same_and_different(self):
        self.assertEqual(self.verdict("Attendance in the walking group was 78%.", ["T1:r1c2"]), "SAME AS THE CELL")
        self.assertEqual(self.verdict("Attendance in the walking group was 82%.", ["T1:r1c2"]), "DIFFERENT FROM THE CELL")

    def test_equal_value_from_the_wrong_row_never_passes(self):
        self.assertEqual(self.verdict("Attendance in the walking group was 91%.", ["T1:r2c2"]), "CHECK BY HAND")

    def test_wrong_column_never_gives_a_verdict(self):
        self.assertEqual(self.verdict("Walking group sleep at week 12 was 78 hours.", ["T1:r1c2"]), "CHECK BY HAND")

    def test_doubtful_sentences_go_to_a_person(self):
        for sentence in ["Attendance in the walking group was not 82%.",
                         "Attendance in the walking group was about 80%.",
                         "Walking attendance was over 70%.",
                         "Attendance was 82% in the walking group and the reading group."]:
            self.assertEqual(self.verdict(sentence, ["T1:r1c2"]), "CHECK BY HAND", sentence)

    def test_percent_and_plain_number_do_not_mix(self):
        self.assertEqual(self.verdict("Attendance in the walking group was 78.", ["T1:r1c2"]), "CHECK BY HAND")

    def test_calculations_are_never_a_final_verdict(self):
        self.assertEqual(self.verdict("Attendance in the walking group was 86%.", ["T1:r1c2", "T1:r2c2"], "percent_of"),
                         "CHECK BY HAND")

    def test_bad_links(self):
        for cells, op in [(["T9:r1c1"], "same"), (["T1:r1c2"], "difference"), (["T1:r1c2"], "guess")]:
            self.assertEqual(self.verdict("Walking attendance was 78%.", cells, op), "BAD LINK")

    def test_skipped_numbers_show_up(self):
        (self.root / "d.md").write_text("Walking attendance was 78%. It was 2025.\n" + TABLE, encoding="utf-8")
        out = server.check_numbers("d.md", [])
        self.assertEqual([r["verdict"] for r in out["results"]], ["NOT SUBMITTED"] * 2)

    def test_report_escapes_and_lists_unchecked_numbers(self):
        (self.root / "d.md").write_text("Half of walkers saw https://x.org at week 12.\n" + TABLE, encoding="utf-8")
        report = Path(server.check_numbers("d.md", [])["report_saved_to"]).read_text(encoding="utf-8")
        self.assertNotIn("https://x.org", report)
        self.assertIn("NOT checked", report)


class ReviewRepros(Base):
    def test_meaning_the_table_does_not_hold_never_gets_a_firm_verdict(self):
        base = "Attendance in the walking group was 78%."
        self.assertEqual(self.verdict(base, ["T1:r1c2"]), "SAME AS THE CELL")
        for sentence in ["Attendance in the walking group among women was 78%.",
                         "Non-attendance in the walking group was 78%.",
                         "Attendance in the walking group fell by 78%.",
                         "The attendance target in the walking group was 78%.",
                         "It is false that attendance in the walking group was 78%.",
                         "In a subgroup,\nattendance in the walking group was 78%.",
                         "Attendance in the walking group was 78% million."]:
            self.assertEqual(self.verdict(sentence, ["T1:r1c2"]), "CHECK BY HAND", sentence)

    def test_order_endings_and_signs(self):
        cases = [("| G | A to B |", "| Walking | 5 |", "B to A in the walking group was 5."),
                 ("| G | Aid |", "| Walking | 5 |", "AIDS in the walking group was 5."),
                 ("| G | Vitamin A |", "| Walking | 5 |", "Vitamin in the walking group was a 5."),
                 ("| G | Attendance |", "| Walking | 78% |", "Attendance in the walking group was \u201378%."),
                 ("| G | Attendance |", "| Walking | 78% |", "Attendance in the walking group was \u226078%."),
                 ("| G | Attendance |", "| Walking | 78% |", "Attendance in the walking group was 78%?"),
                 ("| G | Time (hours per week) |", "| Walking | 5 |", "Time in the walking group was 5 week per hours.")]
        for header, row, sentence in cases:
            table = f"\n{header}\n|---|---|\n{row}\n"
            self.assertNotIn(self.verdict(sentence, ["T1:r1c1"], table=table),
                             ("SAME AS THE CELL", "DIFFERENT FROM THE CELL"), sentence)
        twins = "\n| G | Attendance |\n|---|---|\n| Walking | 78% |\n| **Walking** group | 60% |\n"
        self.assertEqual(self.verdict("Attendance in the walking group was 78%.", ["T1:r1c1"], table=twins), "CHECK BY HAND")

    def test_incomplete_list_says_so(self):
        (self.root / "d.md").write_text("Walking attendance was 78%.\n" + TABLE, encoding="utf-8")
        self.assertIn("INCOMPLETE", server.check_numbers("d.md", []))

    def test_time_point_and_unit_must_match(self):
        table = "\n| Group | Week 12 sleep (hours) | Week 24 sleep (hours) |\n|---|---|---|\n| Walking | 7.1 | 6.0 |\n"
        good = "Week 12 sleep in the walking group was 7.1 hours."
        for sentence in ["Week 24 sleep in the walking group was 7.1 hours.",
                         "Week 12 sleep in the walking group was 7.1 minutes.",
                         "Sleep in the walking group was 7.1 hours."]:
            (self.root / "d.md").write_text(sentence + "\n" + table, encoding="utf-8")
            rows = server.check_numbers("d.md", [{"number": k, "operation": "same", "cells": ["T1:r1c1"]}
                                                  for k in ("N1", "N2", "N3")])["results"]
            self.assertTrue(all(r["verdict"] in ("CHECK BY HAND", "NOT SUBMITTED") for r in rows), sentence)
        (self.root / "d.md").write_text(good + "\n" + table, encoding="utf-8")
        rows = server.check_numbers("d.md", [{"number": "N1", "operation": "same", "cells": ["T1:r1c1"]}])["results"]
        self.assertEqual(rows[-1]["written"] if len(rows) == 1 else rows[0]["written"], "7.1")

    def test_ranges_repeated_rows_and_unread_digits(self):
        ranged = "\n| Group | Attendance |\n|---|---|\n| Walking | 40-60 |\n"
        self.assertEqual(self.verdict("Attendance in the walking group was 40.", ["T1:r1c1"], table=ranged),
                         "CHECK BY HAND")
        self.assertNotIn(self.verdict("Attendance in the walking group was 78%.", ["T1:r1c2"], table=TABLE + TABLE),
                         ("SAME AS THE CELL", "DIFFERENT FROM THE CELL"))
        _, _, _, unread = parse_claims(["Take 40mg and 5x daily.", "# Results 2025"])
        self.assertEqual(len(unread), 2)


class Parsing(unittest.TestCase):
    def test_numbers(self):
        claims, _, _, _ = parse_claims(["1. We saw 1,200 people, -3.5 change and 40 % overall.", "Dose B12 and COVID-19, 5/10."])
        self.assertEqual([c["written"] for c in claims.values()], ["1,200", "-3.5", "40 %"])

    def test_week_in_a_header_is_a_name_only_there(self):
        cells = parse_tables(TABLE.strip().splitlines())
        claims, _, names, _ = parse_claims(["At week 12 walking sleep was 12 hours."], cells)
        self.assertEqual([c["written"] for c in claims.values()], ["12"])
        self.assertEqual(len(names), 1)

    def test_two_numbers_in_a_cell(self):
        cells = parse_tables(["| G | Falls |", "|---|---|", "| A | 12 (40%) |"])
        self.assertEqual(sorted(cells), ["T1:r1c1.1", "T1:r1c1.2"])
        self.assertFalse(cells["T1:r1c1.1"]["percent"])

    def test_protocol(self):
        self.assertEqual(len(handle({"id": 1, "method": "tools/list"}, "x", server.TOOLS)["result"]["tools"]), 3)
        bad = handle({"id": 2, "method": "tools/call", "params": {"name": "check_numbers", "arguments": {"name": "a", "links": "x"}}}, "x", server.TOOLS)
        self.assertIn("exactly this shape", bad["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
