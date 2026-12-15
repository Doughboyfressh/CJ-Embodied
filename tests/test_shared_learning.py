"""A learned answer must disappear if the shared induction operation is removed."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from cj import experience, transform
from cj.life import Session


class SharedLearningTests(unittest.TestCase):
    def test_no_fallback_on_body_word_forecast_or_combined_decision(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "life.json"
            session = Session(path)
            session.commit(dict(kind="birth", seed=28, wiring="dcba"))
            # Give the controller observations of every control. A new
            # decision now requires reasoning rather than motor exploration.
            for action in ("a", "b", "c", "d", "grip", "open"):
                session.commit(dict(kind="move", action=action, word=None))
            session.commit(dict(kind="label", ref=2, word="binary=2"))
            groups = experience.legacy(ROOT / "examples" / "legacy.json")
            session.commit(dict(kind="import", subjects=groups))
            life = session.read()
            self.assertTrue(life.decide()["plan"])
            self.assertTrue(life.decide(action="a")["predicted"])
            self.assertEqual(life.decide(word="binary=2")["action"], "a")
            self.assertEqual(life.forecast("binary")["value"], 2)
            self.assertEqual(life.anticipate("binary")["action"], "a")
            before = path.read_bytes()
            # Keep the same complete journal, sensors, labels, task and
            # control list. Only the ability to induce a rule is disabled.
            empty = transform.fit([])
            with patch.object(transform, "fit", return_value=empty):
                self.assertFalse(life.decide()["plan"])
                self.assertFalse(life.decide(action="a")["predicted"])
                self.assertIsNone(life.forecast("binary")["value"])
                with self.assertRaises(ValueError):
                    life.decide(word="binary=2")
                with self.assertRaises(ValueError):
                    life.anticipate("binary")
                with self.assertRaises(ValueError):
                    session.commit(dict(kind="follow", name="binary", x=None, source=None))
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(Session(path).read().anticipate("binary")["action"], "a")


if __name__ == "__main__":
    unittest.main()
