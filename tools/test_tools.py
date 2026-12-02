import json, os, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import queuecheck

class Q(unittest.TestCase):
    def test_bad_queue_detected(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, 'q.json')
        json.dump({'shots': [{'id': 'a', 'status': 'weird'}, {'id': 'a', 'status': 'done', 'clip': 'nope.mp4'}]}, open(p, 'w'))
        errs, n = queuecheck.check(p)
        self.assertEqual(n, 1); self.assertEqual(len(errs), 3)

    def test_real_queue_is_valid(self):
        errs, n = queuecheck.check(os.path.join(os.path.dirname(__file__), '..', 'film', 'QUEUE.json'))
        self.assertEqual(errs, [])

if __name__ == '__main__':
    unittest.main(verbosity=2)
