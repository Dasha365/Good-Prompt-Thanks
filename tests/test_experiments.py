import csv
from pathlib import Path
import tempfile
import unittest
from experiments.compare import compare
from experiments.run_benchmarks import FIELDS


class CompareTests(unittest.TestCase):
    def test_only_common_complete_rows_enter_paired_distance(self):
        with tempfile.TemporaryDirectory() as output:
            root = Path(output)
            for mode, trips in {"reference": [0, 10, 100], "sa": [0, 8, None]}.items():
                (root / mode).mkdir()
                with (root / mode / "cases.csv").open("w", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=FIELDS)
                    writer.writeheader()
                    for i, trip in enumerate(trips):
                        writer.writerow(dict(case_id=str(i), difficulty="easy", complete=trip is not None,
                                             distance_km=trip or 0, makespan_minutes=0,
                                             local_replans=0, global_replans=0))
            report = compare(root)
            self.assertEqual(report["common_success_count"], 2)
            self.assertEqual(report["modes"]["sa"]["distance_improvement_percent"], 20)
            self.assertEqual(report["modes"]["sa"]["overall"]["distance_km"]["mean"], 4)
