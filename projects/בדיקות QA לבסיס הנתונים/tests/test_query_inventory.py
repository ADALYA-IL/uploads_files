import tempfile
import unittest
from pathlib import Path

import openpyxl

from validation_app import catalog, query_inventory


class QueryInventoryTests(unittest.TestCase):
    def test_inventory_contains_all_active_queries(self):
        with tempfile.TemporaryDirectory() as folder:
            path = query_inventory.export_query_inventory(
                Path(folder) / "inventory.xlsx"
            )
            workbook = openpyxl.load_workbook(path, data_only=True)
            self.assertEqual(len(workbook.sheetnames), 32)
            self.assertTrue(all(
                sheet.sheet_view.rightToLeft for sheet in workbook.worksheets
            ))

            index = workbook["אינדקס"]
            rows = list(index.iter_rows(min_row=2, values_only=True))
            self.assertEqual(len(rows), 28)
            active = [row for row in rows if row[4] == "כן"]
            inactive = [row for row in rows if row[4] != "כן"]
            self.assertEqual(len(active), 28)
            self.assertEqual(len(inactive), 0)

            pc_q04 = workbook["s4q04"]
            pc_values = " ".join(
                str(cell or "")
                for row in pc_q04.iter_rows(values_only=True)
                for cell in row
            )
            self.assertIn("negative_boarding", pc_values)
            self.assertIn("passengers_up_sum", pc_values)
            pc_q01 = " ".join(
                str(cell or "")
                for row in workbook["s4q01"].iter_rows(values_only=True)
                for cell in row
            )
            self.assertIn("missing_stop_code", pc_q01)
            coverage = workbook["עמודות מקור"]
            headers = [cell.value for cell in coverage[1]]
            column_rows = [
                dict(zip(headers, row))
                for row in coverage.iter_rows(min_row=2, values_only=True)
            ]
            pc_up_count = next(
                row for row in column_rows
                if row["עולם"] == catalog.SOURCES[4][1]
                and row["עמודה"] == "passengers_up_sum"
            )
            self.assertIn("q03_numeric", pc_up_count["בדיקות לפי נושא"])
            self.assertIn("pc_trip_station_q03_numeric", pc_up_count["טבלאות תוצאה"])
            pc_stop_code = next(
                row for row in column_rows
                if row["עולם"] == catalog.SOURCES[4][1]
                and row["עמודה"] == "stop_code"
            )
            self.assertIn("q06_assignments", pc_stop_code["בדיקות לפי נושא"])
            pc_sequence = next(
                row for row in column_rows
                if row["עולם"] == catalog.SOURCES[4][1]
                and row["עמודה"] == "stop_sequence"
            )
            self.assertEqual(pc_sequence["מפתח כפילות q07"], "כן")
            self.assertEqual(len(column_rows), 236)

            transition_sheet = workbook["מעברים וכפילויות"]
            transition_values = " ".join(
                str(value or "")
                for row in transition_sheet.iter_rows(values_only=True)
                for value in row
            )
            self.assertIn("office_line_id", transition_values)
            self.assertIn("stop_sequence", transition_values)
            self.assertIn("q07", transition_values)
            workbook.close()


if __name__ == "__main__":
    unittest.main()
