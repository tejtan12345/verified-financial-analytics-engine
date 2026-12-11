import unittest
from numeric_metrics import year_column,line_values,extract
class NumericTests(unittest.TestCase):
    def test_ascending_years(self):
        self.assertEqual(year_column("2017 2018 2019","2019"),2)
    def test_negative_not_consumed(self):
        self.assertEqual(line_values("Dividends paid (389) (353) (319)","dividends paid")[0],[-389,-353,-319])
    def test_statement_extraction(self):
        pages=[{"doc":"X_2022_10K","page":10,"text":"Consolidated Balance Sheets\n(in millions)\n2021 2022\nTotal current assets 100 120\nTotal current liabilities 80 90"}]
        r=extract("What is the working capital ratio?",pages,"X_2022_10K")
        self.assertAlmostEqual(r["value"],120/90)
