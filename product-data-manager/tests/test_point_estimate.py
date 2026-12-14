from __future__ import annotations

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.point_estimate_engine import (
    PROFILE_BOUNDARIES,
    PROFILE_PRODUCT_CAPS,
    apply_estimate_overrides,
    calculate_scenario,
    iter_customer_details,
    profile_caps_for_detail,
)
from core.point_estimate_exporter import build_point_estimate_export
from core.point_estimate_presets import generate_preset
from core.point_estimate_storage import (
    PointEstimateError,
    PointEstimateStorage,
)

ROOT = Path(__file__).resolve().parent.parent
APP_DB = ROOT / "data" / "app.db"

PROFILE_POINTS = {
    "熊猫（经典细支）89S硬盒": 150,
    "黄鹤楼（漫天游十年）90S硬盒": 100,
    "大前门软盒": 21,
    "利群新版硬盒": 20,
    "南京(炫赫门)97S硬盒": 12,
    "黄山(新制皖烟)硬盒": 10,
    "红双喜硬盒": 18,
    "黄山(硬记忆)硬盒": 6,
    "黄山硬盒": 5,
}

PROFILE_STOCK = {
    "熊猫（经典细支）89S硬盒": 1.672,
    "黄鹤楼（漫天游十年）90S硬盒": 0.4,
    "大前门软盒": 8.008,
    "利群新版硬盒": 3.04,
    "南京(炫赫门)97S硬盒": 150.892,
    "黄山(新制皖烟)硬盒": 725.0,
    "红双喜硬盒": 6.428,
    "黄山(硬记忆)硬盒": 250.0,
    "黄山硬盒": 727.496,
}


def load_customers(db_path: Path) -> list[dict]:
    connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT customer_code, customer_name, district, tier_text,
                   available_points
            FROM customer_records
            WHERE version_id = (
                SELECT id FROM customer_versions ORDER BY id DESC LIMIT 1
            )
            ORDER BY row_no ASC, id ASC
            """
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def profile_detail(caps: dict[str, list[int]] | None = None) -> dict:
    products = []
    for index, name in enumerate(PROFILE_PRODUCT_CAPS):
        stock = PROFILE_STOCK[name]
        products.append(
            {
                "id": index + 1,
                "item_id": index + 1,
                "seq": index + 1,
                "name": name,
                "barcode": f"69000000000{index:02d}",
                "manufacturer": "测试工业",
                "inventory_code": f"02100000{index}",
                "points": PROFILE_POINTS[name],
                "priority": index + 1,
                "sort_order": index + 1,
                "stock_box": stock,
                "stock_carton": stock * 250,
                "target_box": stock,
                "target_carton": stock * 250,
                "enabled": True,
                "match_status": "matched",
                "caps": list(
                    (caps or PROFILE_PRODUCT_CAPS)[name]
                ),
            }
        )
    return {
        "id": 1,
        "name": "画像基准",
        "boundaries": list(PROFILE_BOUNDARIES),
        "guard": {"retention_ratio": 0.25, "min_units": 1},
        "products": products,
    }


@unittest.skipUnless(APP_DB.exists(), "需要仓库内的 data/app.db")
class PointEstimateEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.customers = load_customers(APP_DB)

    def test_profile_golden_numbers(self) -> None:
        detail = profile_detail()
        result = calculate_scenario(detail, self.customers)
        summary = result["summary"]
        self.assertEqual(summary["customer_count"], 17766)
        self.assertEqual(summary["total_points"], 4831218)
        self.assertEqual(summary["total_demand_units"], 515863)
        self.assertEqual(summary["total_used_points"], 4128909)
        self.assertEqual(summary["remaining_points"], 702309)
        self.assertAlmostEqual(summary["total_demand_box"], 2063.452, places=3)
        self.assertAlmostEqual(summary["usage_rate"], 85.46, places=2)
        demand_by_name = {
            product["name"]: product["demand_units"]
            for product in result["products"]
        }
        self.assertEqual(demand_by_name["熊猫（经典细支）89S硬盒"], 944)
        self.assertEqual(demand_by_name["黄山硬盒"], 205361)
        sample = next(
            row
            for row in iter_customer_details(self.customers, detail)
            if row["customer_code"] == "341623111880"
        )
        self.assertEqual(sample["available_points"], 12259)
        self.assertEqual(sample["total_used"], 2205)
        self.assertEqual(sample["final_remaining"], 10054)
        self.assertEqual(
            sum(step["actual"] for step in sample["steps"]), 230
        )

    def test_profile_caps_loader(self) -> None:
        detail = profile_detail(caps={name: [0] * 10 for name in PROFILE_PRODUCT_CAPS})
        caps = profile_caps_for_detail(detail)
        self.assertIsNotNone(caps)
        self.assertEqual(caps[1], PROFILE_PRODUCT_CAPS["熊猫（经典细支）89S硬盒"])
        self.assertEqual(caps[9], PROFILE_PRODUCT_CAPS["黄山硬盒"])

    def test_presets_produce_valid_candidates(self) -> None:
        detail = profile_detail(caps={name: [0] * 10 for name in PROFILE_PRODUCT_CAPS})
        for key in ("balanced", "priority", "tail_guard", "high_tier"):
            with self.subTest(key=key):
                preset = generate_preset(detail, self.customers, key)
                self.assertEqual(len(preset["caps"]), 9)
                for item in preset["caps"]:
                    self.assertEqual(len(item["caps"]), 10)
                    for cap in item["caps"]:
                        self.assertGreaterEqual(cap, 0)
                self.assertTrue(
                    all(
                        tier["last_guard_ok"]
                        for tier in preset["result"]["tiers"]
                    )
                )
                self.assertGreater(
                    preset["result"]["summary"]["total_demand_units"], 0
                )
        tail = generate_preset(detail, self.customers, "tail_guard")
        self.assertAlmostEqual(tail["guard"]["retention_ratio"], 0.8)

    def test_apply_overrides(self) -> None:
        detail = profile_detail(caps={name: [0] * 10 for name in PROFILE_PRODUCT_CAPS})
        product_id = detail["products"][0]["id"]
        updated = apply_estimate_overrides(
            detail,
            {
                "products": [
                    {
                        "id": product_id,
                        "priority": 2,
                        "points": 120,
                        "target_box": 2.0,
                    }
                ],
                "caps": [
                    {"product_id": product_id, "tier_seq": 10, "cap": 3}
                ],
                "guard": {"retention_ratio": 0.5, "min_units": 2},
            },
        )
        product = next(
            item for item in updated["products"] if item["id"] == product_id
        )
        self.assertEqual(product["points"], 120)
        self.assertEqual(product["caps"][9], 3)
        self.assertAlmostEqual(product["target_carton"], 500.0)
        self.assertEqual(updated["guard"]["retention_ratio"], 0.5)
        self.assertEqual(updated["guard"]["min_units"], 2)
        # 原始 detail 不应被修改
        self.assertEqual(detail["products"][0]["points"], 150)


@unittest.skipUnless(APP_DB.exists(), "需要仓库内的 data/app.db")
class PointEstimateStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "app.db"
        shutil.copyfile(APP_DB, self.db_path)
        connection = sqlite3.connect(self.db_path)
        columns = [
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(incentive_point_entries)"
            )
        ]
        if "priority" not in columns:
            connection.execute(
                "ALTER TABLE incentive_point_entries ADD COLUMN priority INTEGER"
            )
        if "sort_order" not in columns:
            connection.execute(
                "ALTER TABLE incentive_point_entries ADD COLUMN sort_order INTEGER"
            )
        connection.execute("UPDATE incentive_point_entries SET is_enabled = 0")
        names = [
            "熊猫（经典细支）89S硬盒",
            "黄鹤楼（漫天游十年）90S硬盒",
            "大前门软盒",
            "利群新版硬盒",
            "南京(炫赫门)97S硬盒",
            "黄山(新制皖烟)硬盒",
            "红双喜硬盒",
            "黄山硬盒",
        ]
        for index, name in enumerate(names):
            row = connection.execute(
                """
                SELECT e.id FROM incentive_point_entries e
                JOIN incentive_point_items i ON i.id = e.item_id
                WHERE e.small_version_id = 1 AND i.name = ?
                """,
                (name,),
            ).fetchone()
            if row is None:
                continue
            connection.execute(
                """
                UPDATE incentive_point_entries
                SET is_enabled = 1, is_manual = 1,
                    current_points = ?, priority = ?, sort_order = ?
                WHERE id = ?
                """,
                (PROFILE_POINTS[name], index + 1, index + 1, row[0]),
            )
        connection.commit()
        connection.close()
        self.store = PointEstimateStorage(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_full_scenario_lifecycle(self) -> None:
        context = self.store.get_context()
        self.assertTrue(context["can_create"])
        self.assertGreaterEqual(context["enabled_product_count"], 8)
        self.assertTrue(all(item["ready"] for item in context["readiness"].values()))
        cycle_id = context["cycle"]["id"]

        scenario = self.store.create_scenario(cycle_id)
        self.assertEqual(scenario["status"], "draft")
        self.assertEqual(scenario["revision"], 1)
        self.assertGreaterEqual(len(scenario["products"]), 8)
        self.assertEqual(len(scenario["boundaries"]), 10)
        first = scenario["products"][0]
        self.assertEqual(len(first["caps"]), 10)
        self.assertEqual(first["match_status"], "matched")
        self.assertGreater(first["stock_box"], 0)

        customers = self.store.get_customers(scenario["id"])
        result = calculate_scenario(scenario, customers)
        self.assertEqual(result["summary"]["customer_count"], 17766)
        self.assertEqual(result["summary"]["total_points"], 4831218)

        preset = generate_preset(scenario, customers, "priority")
        self.assertGreater(preset["result"]["summary"]["total_demand_units"], 0)

        caps = []
        for item in preset["caps"]:
            for index, cap in enumerate(item["caps"]):
                caps.append(
                    {
                        "product_id": item["product_id"],
                        "tier_seq": index + 1,
                        "cap": cap,
                    }
                )
        product_payload = []
        for index, product in enumerate(scenario["products"]):
            product_payload.append(
                {
                    "id": product["id"],
                    "priority": index + 1,
                    "sort_order": index + 1,
                    "points": product["points"],
                    "enabled": product["enabled"],
                    "target_box": product["target_box"],
                    "target_carton": product["target_carton"],
                    "inventory_code": product["inventory_code"],
                }
            )
        saved = self.store.update_scenario(
            scenario["id"],
            {
                "name": "测试测算方案",
                "products": product_payload,
                "caps": caps,
                "guard": preset["guard"],
                "base_revision": scenario["revision"],
            },
        )
        self.assertEqual(saved["revision"], 2)
        self.assertEqual(saved["name"], "测试测算方案")
        self.assertEqual(saved["guard"]["retention_ratio"], preset["guard"]["retention_ratio"])
        self.assertEqual(
            saved["products"][0]["caps"], preset["caps"][0]["caps"]
        )

        synced = self.store.sync_priority_to_incentive(scenario["id"])
        self.assertEqual(synced["revision"], 3)

        refreshed = self.store.refresh_source(scenario["id"])
        self.assertGreaterEqual(len(refreshed["products"]), 8)

        content = build_point_estimate_export(
            refreshed,
            calculate_scenario(refreshed, customers),
            iter_customer_details(customers, refreshed),
        )
        self.assertTrue(content.startswith(b"PK"))
        self.assertGreater(len(content), 10000)

        duplicate = self.store.duplicate_scenario(refreshed["id"])
        self.assertNotEqual(duplicate["id"], refreshed["id"])
        self.assertEqual(duplicate["status"], "draft")

        confirmed = self.store.confirm_scenario(refreshed["id"])
        self.assertEqual(confirmed["status"], "confirmed")
        with self.assertRaises(PointEstimateError):
            self.store.update_scenario(
                refreshed["id"], {"name": "不可修改"}
            )
        with self.assertRaises(PointEstimateError):
            self.store.delete_scenario(refreshed["id"])
        self.store.delete_scenario(duplicate["id"])

    def test_conflict_and_manual_inventory(self) -> None:
        context = self.store.get_context()
        scenario = self.store.create_scenario(context["cycle"]["id"])
        product = scenario["products"][0]
        updated = self.store.update_scenario(
            scenario["id"],
            {
                "products": [
                    {
                        "id": product["id"],
                        "inventory_code": product["inventory_code"],
                    }
                ],
                "base_revision": scenario["revision"],
            },
        )
        self.assertEqual(updated["revision"], 2)
        with self.assertRaises(Exception):
            self.store.update_scenario(
                scenario["id"],
                {"name": "旧版本保存"},
                base_revision=1,
            )
        manual = self.store.update_scenario(
            scenario["id"],
            {
                "products": [
                    {
                        "id": product["id"],
                        "inventory_code": "999999999",
                    }
                ],
                "base_revision": updated["revision"],
            },
        )
        manual_product = next(
            item
            for item in manual["products"]
            if item["id"] == product["id"]
        )
        self.assertEqual(manual_product["inventory_code"], "999999999")
        self.assertEqual(manual_product["match_status"], "manual_missing")
        self.assertEqual(manual_product["stock_box"], 0)


if __name__ == "__main__":
    unittest.main()
