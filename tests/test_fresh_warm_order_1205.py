"""t750u item 3: public freshwater regions warm first and together; private Cape Fear never delays them."""
import threading
import time
import unittest
from unittest import mock

import freshwater


class WarmOrder(unittest.TestCase):
    def test_groups_split_public_and_private(self):
        public, private = freshwater.warm_groups()
        self.assertEqual(set(public), {"falls-lake", "neuse-river", "jordan-lake"})
        self.assertEqual(private, ["cape-fear-river"])

    def test_warm_ids_is_public_first(self):
        ids = freshwater.warm_ids()
        self.assertEqual(ids[-1], "cape-fear-river")
        self.assertEqual(set(ids[:3]), {"falls-lake", "neuse-river", "jordan-lake"})

    def test_public_start_together_then_private(self):
        order, gate = [], threading.Event()

        def fake_refresh(rid):
            order.append(rid)
            ev = threading.Event()
            if rid == "cape-fear-river":
                ev.set()
            else:
                threading.Timer(0.15, ev.set).start()
            return ev

        with mock.patch.object(freshwater, "ensure_refresh", side_effect=fake_refresh), \
                mock.patch.object(freshwater, "peek_age", return_value=(None, None)), \
                mock.patch.object(freshwater, "backoff_remaining", return_value=0):
            t0 = time.time()
            freshwater._warm_pass()
            elapsed = time.time() - t0
        self.assertEqual(order[-1], "cape-fear-river")
        self.assertEqual(set(order[:3]), {"falls-lake", "neuse-river", "jordan-lake"})
        self.assertLess(elapsed, 0.40, "public regions must refresh in parallel, not one after another")

    def test_fresh_or_backed_off_regions_are_skipped(self):
        with mock.patch.object(freshwater, "ensure_refresh") as ref, \
                mock.patch.object(freshwater, "peek_age", return_value=({"x": 1}, 5.0)), \
                mock.patch.object(freshwater, "_is_complete", return_value=True):
            freshwater._warm_pass()
        ref.assert_not_called()
        with mock.patch.object(freshwater, "ensure_refresh") as ref, \
                mock.patch.object(freshwater, "peek_age", return_value=(None, None)), \
                mock.patch.object(freshwater, "backoff_remaining", return_value=30):
            freshwater._warm_pass()
        ref.assert_not_called()


if __name__ == "__main__":
    unittest.main()
