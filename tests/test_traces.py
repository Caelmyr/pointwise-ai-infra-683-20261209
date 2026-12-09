from fractions import Fraction
import unittest

from stepbench.dispatch import Publisher
from stepbench.traces import Point, Trace, errors, portion, readout, snapshot, summarize

from fixture import trace


class TestTraces(unittest.TestCase):
    def test_full_scale_keeps_exact_extrema_and_counts(self):
        specimen = Trace.read({
            'name': 'limits',
            'rows': [[0, -1, -10**9], [4, 0, 0], [10**6, 1, 10**9]],
        })
        self.assertEqual(summarize(specimen), {
            'name': 'limits',
            'first': 0,
            'last': 10**6,
            'counts': {-1: 1, 0: 1, 1: 1},
            'value_min': -10**9,
            'value_max': 10**9,
        })
        self.assertEqual(specimen.wire()['rows'][-1], [10**6, 1, 10**9])

    def test_invalid_boolean_and_out_of_range_samples(self):
        invalid = (
            [True, 0, 3], [0, False, 3], [0, 0, False], [-1, 0, 0], [10**6 + 1, 0, 0],
            [0, -2, 0], [0, 2, 0], [0, 0, 10**9+1], [0, 0, -10**9-1], [0, 1],
        )
        for raw in invalid:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                Point.read(raw)

    def test_duplicate_clock_leaves_registration_empty(self):
        """TRAP-15 preserves the whole press roster on a failed registration."""
        pub = Publisher()
        malformed = {'name': 'repeat', 'rows': [[0, -1, 0], [1, 0, 0], [1, 1, 0]]}
        attempt = {'op': 'register', 'id': 'case', 'traces': [trace(), malformed]}
        with self.assertRaisesRegex(ValueError, 'clocks'):
            pub.register(attempt)
        self.assertEqual(pub.roster({'op': 'roster'}), {'op': 'roster', 'studies': []})
        attempt['traces'].pop()
        self.assertEqual(pub.register(attempt)['traces'], ['dial'])

    def test_exact_steady_profile(self):
        specimen = Trace.read(trace(center=-8, gain=2))
        reading = readout(specimen)
        self.assertEqual(reading.wire(), {'offset': '-8', 'drift': '0', 'response': '2', 'observed': 4})
        self.assertEqual(reading.predict(Point(14, -1, -10)), Fraction(-10))
        self.assertEqual(errors(specimen, reading), {
            'peak': '0', 'residuals': [[0, '0'], [1, '0'], [3, '0'], [4, '0']],
        })

    def test_closed_window_retains_physical_rows(self):
        specimen = Trace.read(trace())
        selected = portion(specimen, 1, 3)
        data = snapshot(specimen, selected, readout(specimen))
        self.assertEqual(data['rows'], [[1, -1, 7], [3, 1, 13]])
        self.assertEqual(data['counts'], {-1: 1, 0: 0, 1: 1})
        self.assertEqual((data['reading_min'], data['reading_max']), (7, 13))
        self.assertEqual((data['mean_residual'], data['peak_residual']), ('0', '0'))

    def test_empty_or_reversed_window(self):
        specimen = Trace.read(trace())
        empty = snapshot(specimen, portion(specimen, 2, 2), readout(specimen))
        self.assertEqual(empty['samples'], 0)
        for attr in ('first', 'last', 'reading_min', 'reading_max', 'mean_residual', 'peak_residual'):
            self.assertIsNone(empty[attr])
        with self.assertRaisesRegex(ValueError, 'reversed'):
            portion(specimen, 4, 3)

    def test_missing_excitation_has_no_model_for_linear_signal(self):
        specimen = Trace.read({'name': 'no-dial', 'rows': [[0, 0, 2], [1, 0, 5], [2, 0, 8]]})
        reading = readout(specimen)
        self.assertIsNone(reading)
        view = snapshot(specimen, specimen.rows, reading)
        self.assertEqual(view['samples'], 3)
        self.assertIsNone(view['mean_residual'])
        self.assertEqual(view['reading_max'], 8)

    def test_duplicate_trace_name_fails_before_registration(self):
        pub = Publisher()
        with self.assertRaisesRegex(ValueError, 'duplicate trace'):
            pub.register({'op': 'register', 'id': 'gauge', 'traces': [trace(), trace()]})
        with self.assertRaisesRegex(ValueError, 'not registered'):
            pub.summary({'op': 'summary', 'id': 'gauge'})
