from django.test import SimpleTestCase

from . import recommend, risk, sampling
from .risk import HIGH, LOW, MODERATE, NO_TRAVEL, SEVERE


class WindTests(SimpleTestCase):
    def test_boundaries(self):
        cases = [(24.9, LOW), (25, MODERATE), (34.9, MODERATE), (35, HIGH),
                 (44.9, HIGH), (45, SEVERE), (54.9, SEVERE), (55, NO_TRAVEL)]
        for mph, want in cases:
            self.assertEqual(risk.classify_wind(mph), want, mph)


class PrecipTests(SimpleTestCase):
    def test_rain(self):
        cases = [(0.09, LOW), (0.10, MODERATE), (0.25, MODERATE), (0.26, HIGH),
                 (0.50, HIGH), (0.51, SEVERE), (1.00, SEVERE), (1.01, NO_TRAVEL)]
        for v, want in cases:
            self.assertEqual(risk.classify_rain(v), want, v)

    def test_snow(self):
        cases = [(0.4, LOW), (0.5, MODERATE), (1.0, MODERATE), (1.1, HIGH),
                 (2.0, HIGH), (2.1, SEVERE), (3.0, SEVERE), (3.1, NO_TRAVEL)]
        for v, want in cases:
            self.assertEqual(risk.classify_snow(v), want, v)


class LoadRuleTests(SimpleTestCase):
    def test_55_mph_is_no_travel_for_any_load(self):
        self.assertEqual(risk.assess(55, 0, 0, 0)["level"], NO_TRAVEL)

    def test_45_to_54_over_30k_is_no_travel(self):
        self.assertEqual(risk.assess(50, 0, 0, 30_001)["level"], NO_TRAVEL)
        self.assertEqual(risk.assess(50, 0, 0, 30_000)["level"], SEVERE)

    def test_35_to_44_over_40k_is_severe(self):
        self.assertEqual(risk.assess(40, 0, 0, 40_001)["level"], SEVERE)
        self.assertEqual(risk.assess(40, 0, 0, 40_000)["level"], HIGH)

    def test_worst_of_three_conditions_wins(self):
        a = risk.assess(10, 0.6, 0.1, 10_000)
        self.assertEqual(a["level"], SEVERE)
        self.assertEqual(a["drivers"], ["rain"])


class SamplingTests(SimpleTestCase):
    def setUp(self):
        # ~ 1 degree of latitude per vertex = about 69 miles; straight line north.
        self.coords = [[0.0, float(i)] for i in range(0, 6)]
        self.dist, self.dur = sampling.cumulative(self.coords, 3600 * 6)

    def test_checkpoints_cover_route_and_end_at_destination(self):
        cps = sampling.sample_checkpoints(self.coords, self.dist, self.dur, 50)
        total = self.dist[-1] / sampling.M_PER_MILE
        self.assertAlmostEqual(cps[0]["mile"], 0)
        self.assertAlmostEqual(cps[-1]["mile"], total, places=3)
        self.assertEqual(cps[-1]["segment_miles"], 0)
        self.assertAlmostEqual(sum(c["segment_miles"] for c in cps), total, places=3)

    def test_eta_grows_with_distance(self):
        cps = sampling.sample_checkpoints(self.coords, self.dist, self.dur, 25)
        etas = [c["eta_offset_s"] for c in cps]
        self.assertEqual(etas, sorted(etas))
        self.assertAlmostEqual(etas[-1], 3600 * 6, places=3)


class RecommendTests(SimpleTestCase):
    def _route(self, name, levels_miles, duration):
        cps = [{"level": lvl, "segment_miles": m} for lvl, m in levels_miles]
        return {"name": name, "checkpoints": cps, "summary": recommend.summarize(cps), "duration_s": duration}

    def test_fewest_severe_beats_faster(self):
        fast = self._route("fast", [(SEVERE, 10), (LOW, 90)], 1000)
        slow = self._route("slow", [(HIGH, 50), (LOW, 50)], 9000)
        self.assertEqual(recommend.rank([fast, slow])[0]["name"], "slow")

    def test_tie_on_risk_goes_to_shorter_time(self):
        a = self._route("a", [(LOW, 100)], 5000)
        b = self._route("b", [(LOW, 100)], 4000)
        self.assertEqual(recommend.rank([a, b])[0]["name"], "b")

    def test_no_travel_route_avoided_when_alternative_exists(self):
        nt = self._route("nt", [(NO_TRAVEL, 1), (LOW, 99)], 100)
        ok = self._route("ok", [(MODERATE, 100)], 9999)
        self.assertEqual(recommend.rank([nt, ok])[0]["name"], "ok")

    def test_weighted_average_risk(self):
        s = recommend.summarize([{"level": 0, "segment_miles": 75}, {"level": 4, "segment_miles": 25}])
        self.assertAlmostEqual(s["avg_risk"], 1.0)
