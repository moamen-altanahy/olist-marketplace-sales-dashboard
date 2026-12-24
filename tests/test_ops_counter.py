"""The ops status carries the 24-hour error count, or the reason it has none."""
import unittest

from app import observability as obs


class OpsCounter(unittest.TestCase):
    def test_the_count_is_published_when_it_can_be_measured(self):
        body = obs.status_answer("t", lambda: None, errors_count=lambda: 3)
        self.assertEqual(body["live"]["errors24h"], 3)
        self.assertIsNone(body["live"]["errors24hNote"])

    def test_a_failed_count_is_null_with_its_reason(self):
        def broken():
            raise RuntimeError("relation error_events does not exist")

        body = obs.status_answer("t", lambda: None, errors_count=broken)
        self.assertIsNone(body["live"]["errors24h"])
        self.assertIn("does not exist", body["live"]["errors24hNote"])

    def test_no_counter_wired_publishes_no_field(self):
        body = obs.status_answer("t", lambda: None)
        self.assertNotIn("errors24h", body["live"])


if __name__ == "__main__":
    unittest.main()
