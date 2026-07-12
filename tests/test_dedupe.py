import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import dedupe


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        return FakeResult(self.rows)


class SameDayDedupeTests(unittest.TestCase):
    def test_transitive_group_member_without_direct_winner_match_stays_new(self):
        winner = {"item_uid": "a"}
        direct_duplicate = {"item_uid": "b"}
        transitive_only = {"item_uid": "c"}
        conn = FakeConnection([winner, direct_duplicate, transitive_only])
        evidence = {
            "duplicate_of_uid": "a",
            "duplicate_type": "same_day",
            "match_method": "fuzzy_title",
        }

        with patch.object(dedupe, "build_same_day_groups", return_value=[[winner, direct_duplicate, transitive_only]]), \
             patch.object(dedupe, "choose_best_item", return_value=winner), \
             patch.object(dedupe, "make_duplicate_record", side_effect=[evidence, None]), \
             patch.object(dedupe, "mark_duplicate") as mark:
            stats = dedupe.resolve_same_day_duplicates(conn, "2026-07-12")

        self.assertEqual(stats, {"duplicate_today": 1})
        mark.assert_called_once_with(conn, direct_duplicate, evidence, "duplicate_today")


if __name__ == "__main__":
    unittest.main()
