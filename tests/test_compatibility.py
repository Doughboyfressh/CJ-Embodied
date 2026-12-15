"""Continue a synthetic timing journal captured with ./cj.sh --backend check at f93d381.

The CLI took three grip readings (automatic, tick 3, tick 4), probed a lamp,
withdrew and restored #2, withdrew #3 and retried the probe with its original
operation ID. Keep the original receipts independent of the current code.
"""

import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj.life import Session, trial


BASELINE = Path(__file__).parent / "fixtures" / "timing-v1.json"


class TimingCompatibilityTests(unittest.TestCase):
    def test_replay_preserves_historical_decisions_and_current_evidence(self):
        raw = BASELINE.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "f73c3826261ebc28a27b26397f55bf554b3e2f593b7704ac92f1af0aa86fb50e")
        events = json.loads(raw)
        session = Session(BASELINE, backend="check")
        state = session.read()
        status = state.status()
        self.assertEqual((status["revision"], status["trials"], status["withdrawn"]),
                         (7, 4, [3]))
        self.assertEqual((status["spent"], status["remaining"]), (27, 485))
        self.assertEqual(session.why(1)["event"], events[0])
        self.assertEqual(session.why(4), dict(event=events[3], withdrawn_since=[3]))
        self.assertEqual(state.decide(1, 1),
                         dict(models=129, tick=5, prediction=None, onset=[4, 12],
                              votes=dict(yes=55, no=74), rule=None, evidence=[1, 2, 4]))
        self.assertEqual(BASELINE.read_bytes(), raw)

    def test_retry_then_extend_the_same_history(self):
        raw = BASELINE.read_bytes()
        events = json.loads(raw)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "life.json"
            path.write_bytes(raw)
            session = Session(path, backend="check")
            retry = session.commit(trial("lamp", 1, 1, probe=True), op="first-probe", expected=3)
            self.assertEqual(retry, events[3])
            self.assertEqual(path.read_bytes(), raw)

            before = session.read()
            self.assertEqual(before.status()["spent"], 27)
            event = session.commit(trial("lamp", 1, 1), expected=7)
            self.assertEqual((event["seq"], event["prev"]), (8, events[-1]["hash"]))
            self.assertEqual(event["result"], dict(decision=before.decide(1, 1),
                                                  drive=4, reading=1, cost=7, spent=34))

            reopened = Session(path, backend="check")
            state = reopened.read()
            status = state.status()
            self.assertEqual((status["revision"], status["trials"], status["spent"]), (8, 5, 34))
            self.assertEqual(state.decide(1, 1)["evidence"], [1, 2, 4, 8])
            self.assertEqual(reopened.why(4), dict(event=events[3], withdrawn_since=[3]))
            self.assertEqual(json.loads(path.read_bytes()), events + [event])
        self.assertEqual(BASELINE.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
