import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTITIONS = ROOT / "partitions.csv"
FLASH_SIZE = 16 * 1024 * 1024


def read_partitions():
    rows = {}
    for raw in PARTITIONS.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        fields = [field.strip() for field in line.split(",")]
        name, ptype, subtype, offset, size = fields[:5]
        rows[name] = {
            "type": ptype,
            "subtype": subtype,
            "offset": int(offset, 0),
            "size": int(size, 0),
        }
    return rows


class PartitionLayoutTest(unittest.TestCase):
    def test_layout_reserves_assets_and_recovery_partitions(self):
        expected = {
            "nvs": ("data", "nvs", 0x9000, 0x5000),
            "otadata": ("data", "ota", 0xE000, 0x2000),
            "app0": ("app", "ota_0", 0x10000, 0x800000),
            "app1": ("app", "ota_1", 0x810000, 0x200000),
            "assets": ("data", "0x40", 0xA10000, 0x400000),
            "spiffs": ("data", "spiffs", 0xE10000, 0x1E0000),
            "coredump": ("data", "coredump", 0xFF0000, 0x10000),
        }
        actual = {
            name: (row["type"], row["subtype"], row["offset"], row["size"])
            for name, row in read_partitions().items()
        }
        self.assertEqual(actual, expected)

    def test_partitions_do_not_overlap_and_end_at_flash_limit(self):
        rows = sorted(read_partitions().values(), key=lambda row: row["offset"])
        for current, following in zip(rows, rows[1:]):
            self.assertLessEqual(current["offset"] + current["size"], following["offset"])
        self.assertEqual(rows[-1]["offset"] + rows[-1]["size"], FLASH_SIZE)


if __name__ == "__main__":
    unittest.main()
