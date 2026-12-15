"""The replay only exports recorded public readings and decision traces."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import terra, view


def embedded(html):
    data, = re.findall(r'<script type="application/json" id="frames">(.*?)</script>', html, re.S)
    return json.loads(data)


def transitions():
    world = terra.new(hand=(2, 2), parcel=(3, 2), dock=(4, 2))
    frames = []
    for seq, action in zip((2, 5, 8, 11), ("b", "grip", "b", "open")):
        before = terra.sense(world)
        world = terra.step(world, action)
        frames.append(dict(seq=seq, before=before, action=action, after=terra.sense(world),
                           predicted={}, reason="Demonstrated control.", plan=[action],
                           evidence=[f["seq"] for f in frames]))
    return frames


class ReplayTests(unittest.TestCase):
    def test_round_trip_actions_without_renumbering_evidence(self):
        frames = transitions()
        original = json.loads(json.dumps(frames))
        html = view.render(frames)
        self.assertEqual(frames, original)
        self.assertEqual(html, view.render(frames))
        replay = embedded(html)
        self.assertEqual(replay, original)
        self.assertEqual(replay[-1]["after"]["placed"], 1)
        self.assertEqual(replay[-1]["evidence"], [2, 5, 8])

    def test_only_known_public_fields_and_observed_or_predicted_values(self):
        frame = transitions()[0]
        frame["predicted"] = {"pressure": None, "ox": 0, "gx": -2, "private": 1}
        frame["before"]["private"] = frame["after"]["private"] = 23
        frame["private"] = "hidden state"
        html = view.render([frame])
        self.assertNotIn("private", html)
        self.assertNotIn("hidden state", html)
        self.assertEqual(embedded(html)[0]["predicted"], {"ox": 0, "gx": -2})
        self.assertIsNone(frame["predicted"]["pressure"])

    def test_untrusted_text_remains_inert_and_round_trips(self):
        frame = transitions()[0]
        text = '</ScRiPt><script>alert(1)</script> & "Δ"\n\u2028'
        frame.update(reason=text, action=text, plan=[text])
        html = view.render([frame])
        self.assertEqual(embedded(html), [frame])
        self.assertEqual(html.lower().count("</script>"), 2)
        self.assertNotIn("innerHTML", html)
        self.assertIn("default-src 'none'", html)

    def test_no_demo_frames_in_empty_replay(self):
        self.assertEqual(embedded(view.render([])), [])

    def test_invalid_records_do_not_become_measurements(self):
        for key, invalid in (("plan", "grip"), ("evidence", [True]), ("predicted", {"hx": "?"}),
                             ("after", {}), ("before", {"ox": False})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                view.render([transitions()[0] | {key: invalid}])


if __name__ == "__main__":
    unittest.main()
