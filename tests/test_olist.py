import csv, json, os, sys, unittest, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = json.load(open(os.path.join(ROOT, "data", "cube.json")))
O = os.path.join(ROOT, "olist")
KEEP = {"delivered","shipped","invoiced","processing","approved","created"}

class CubeInvariants(unittest.TestCase):
    def test_shape(self):
        self.assertEqual(len(C["states"]), 27); self.assertEqual(len(C["months"]), 20); self.assertEqual(C["months"][0], "2017-01"); self.assertEqual(C["months"][-1], "2018-08")
    def test_orders_sum(self):
        self.assertEqual(sum(r[2] for r in C["cube"]), C["raw"]["orders"])
    def test_item_revenue_and_freight(self):
        self.assertAlmostEqual(sum(r[3] for r in C["items"]), C["raw"]["items_revenue"], delta=1)
        self.assertAlmostEqual(sum(r[4] for r in C["items"]), C["raw"]["freight"], delta=1)
        self.assertEqual(sum(r[5] for r in C["items"]), C["raw"]["items"])
    def test_payments_sum(self):
        self.assertAlmostEqual(sum(r[3] for r in C["pay"]), C["raw"]["payments"], delta=1)
    def test_late_never_exceeds_delivered(self):
        for r in C["cube"]: self.assertLessEqual(r[6], r[4])
    def test_indices_in_range(self):
        for r in C["cube"]: self.assertTrue(0 <= r[0] < len(C["months"]) and 0 <= r[1] < len(C["states"]))
        for r in C["items"]: self.assertTrue(0 <= r[2] < len(C["cats"]))
        for r in C["pay"]: self.assertTrue(0 <= r[2] < len(C["ptypes"]))
    def test_cancelled_orders_excluded(self):
        self.assertEqual(C["cleaning"]["status"]["canceled"], 625); self.assertEqual(C["cleaning"]["orders_kept"], 98207)

@unittest.skipUnless(os.path.exists(os.path.join(O, "olist_orders_dataset.csv")), "Olist CSVs not present")
class RawReconciliation(unittest.TestCase):
    def test_orders_in_window(self):
        months = set(C["months"]); n = 0
        for r in csv.DictReader(open(os.path.join(O, "olist_orders_dataset.csv"))):
            if r["order_status"] in KEEP and r["order_purchase_timestamp"][:7] in months: n += 1
        self.assertEqual(n, C["raw"]["orders"])
    def test_items_revenue(self):
        months = set(C["months"]); kept = set()
        for r in csv.DictReader(open(os.path.join(O, "olist_orders_dataset.csv"))):
            if r["order_status"] in KEEP and r["order_purchase_timestamp"][:7] in months: kept.add(r["order_id"])
        tot = 0.0; n = 0
        for r in csv.DictReader(open(os.path.join(O, "olist_order_items_dataset.csv"))):
            if r["order_id"] in kept: tot += float(r["price"]); n += 1
        self.assertAlmostEqual(tot, C["raw"]["items_revenue"], delta=1); self.assertEqual(n, C["raw"]["items"])

if __name__ == "__main__": unittest.main(verbosity=2)
