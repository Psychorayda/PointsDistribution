from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core.point_range_storage import (
    DEFAULT_BOUNDARIES,
    DEFAULT_PLAN_DATE,
    PointRangeConflictError,
    PointRangeError,
    PointRangeStorage,
    PointRangeUnchangedError,
)
from core.storage import NotFoundError


class PointRangeStorageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "app.db"
        self.store = PointRangeStorage(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_seed_default_plan(self) -> None:
        versions = self.store.list_versions()
        self.assertEqual(len(versions), 1)
        latest = versions[0]
        self.assertEqual(latest["plan_date"], DEFAULT_PLAN_DATE)
        self.assertEqual(latest["boundaries"], list(DEFAULT_BOUNDARIES))
        self.assertEqual(latest["segment_count"], 10)
        self.assertEqual(latest["revision"], 1)
        self.assertIsNone(latest["ranges"][-1]["upper"])

    def test_seed_is_idempotent(self) -> None:
        PointRangeStorage(self.db_path)
        self.assertEqual(len(self.store.list_versions()), 1)

    def test_save_new_day(self) -> None:
        boundaries = list(DEFAULT_BOUNDARIES) + [10000]
        saved = self.store.save_version(
            boundaries, plan_date="2026-12-08"
        )
        self.assertEqual(saved["plan_date"], "2026-12-08")
        self.assertEqual(saved["revision"], 1)
        self.assertEqual(saved["boundaries"], boundaries)
        self.assertEqual(saved["segment_count"], 11)
        self.assertIsNone(saved["ranges"][-1]["upper"])
        versions = self.store.list_versions()
        self.assertEqual(len(versions), 2)
        self.assertEqual(versions[0]["plan_date"], "2026-12-08")

    def test_same_day_overwrites_version(self) -> None:
        first = self.store.save_version(
            [0, 20, 100], plan_date="2026-12-08"
        )
        second = self.store.save_version(
            [0, 30, 100, 200],
            base_version_id=first["id"],
            base_revision=first["revision"],
            plan_date="2026-12-08",
        )
        self.assertEqual(second["id"], first["id"])
        self.assertEqual(second["revision"], 2)
        self.assertEqual(second["boundaries"], [0, 30, 100, 200])
        self.assertEqual(len(self.store.list_versions()), 2)

    def test_unchanged_version_rejected(self) -> None:
        first = self.store.save_version(
            [0, 20, 100], plan_date="2026-12-08"
        )
        with self.assertRaises(PointRangeUnchangedError):
            self.store.save_version(
                [0, 20, 100],
                base_version_id=first["id"],
                base_revision=first["revision"],
                plan_date="2026-12-08",
            )

    def test_stale_revision_rejected(self) -> None:
        first = self.store.save_version(
            [0, 20, 100], plan_date="2026-12-08"
        )
        self.store.save_version(
            [0, 30, 100],
            base_version_id=first["id"],
            base_revision=first["revision"],
            plan_date="2026-12-08",
        )
        with self.assertRaises(PointRangeConflictError):
            self.store.save_version(
                [0, 40, 100],
                base_version_id=first["id"],
                base_revision=first["revision"],
                plan_date="2026-12-08",
            )

    def test_clock_rollback_rejected(self) -> None:
        self.store.save_version([0, 20, 100], plan_date="2026-12-08")
        with self.assertRaises(PointRangeError):
            self.store.save_version([0, 30, 100], plan_date="2026-12-07")

    def test_invalid_boundaries_rejected(self) -> None:
        cases = [
            [],
            [10],
            [0, 0],
            [0, 10, 10],
            [0, 10, 5],
            [-1, 0],
            [0, "10"],
            [0, 1.5],
        ]
        for boundaries in cases:
            with self.subTest(boundaries=boundaries):
                with self.assertRaises(PointRangeError):
                    self.store.save_version(
                        boundaries, plan_date="2026-12-08"
                    )

    def test_single_open_segment(self) -> None:
        saved = self.store.save_version([0], plan_date="2026-12-08")
        self.assertEqual(saved["segment_count"], 1)
        self.assertEqual(
            saved["ranges"],
            [{"seq": 1, "lower": 0, "upper": None}],
        )

    def test_get_current_prefers_same_day(self) -> None:
        current = self.store.get_current("2026-12-08")
        self.assertIsNotNone(current)
        self.assertEqual(current["plan_date"], DEFAULT_PLAN_DATE)

        self.store.save_version([0, 20, 100], plan_date="2026-12-08")
        current = self.store.get_current("2026-12-08")
        self.assertIsNotNone(current)
        self.assertEqual(current["plan_date"], "2026-12-08")

    def test_get_version_not_found(self) -> None:
        with self.assertRaises(NotFoundError):
            self.store.get_version(999)


if __name__ == "__main__":
    unittest.main()
