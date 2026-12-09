import hashlib
import unittest

from stepbench.dispatch import Edition, Publisher, seal

from fixture import edition, order, trace


class TestDispatch(unittest.TestCase):
    def setUp(self):
        self.press = Publisher()
        self.press.register({
            'op': 'register', 'id': 'meters',
            'traces': [trace('soft', gain=3), trace('hard', gain=7)],
        })

    def test_reports_use_exact_inclusive_bounds(self):
        """TRAP-22 exercises both outer equality and zero-width reports."""
        data = self.press.coverage({
            'op': 'coverage', 'id': 'meters',
            'orders': [order('closed', '3', '7'), order('point', '7', '7'), order('past', '8', '9')],
        })
        closed, point, past = data['reports']
        self.assertEqual(closed['eligible'], ['soft', 'hard'])
        self.assertEqual(point['eligible'], ['hard'])
        self.assertEqual([item['margin'] for item in point['slots']], ['-4', '0'])
        self.assertEqual(past['best_margin'], '-1')
        self.assertEqual(data['unavailable'], ['past'])
        self.assertEqual(data['jointly_available'], [])

    def test_maximum_coverage_changes_real_profile(self):
        issued = self.press.issue({
            'op': 'issue', 'id': 'meters',
            'orders': [order('first'), order('wide', '3', '7'), order('upper', '7', '7'),
                       order('more', '6', '8')],
        })
        self.assertEqual(issued['trace']['name'], 'hard')
        self.assertEqual(issued['accepted'], ['wide', 'upper', 'more'])
        self.assertEqual(Edition.read(issued['printed']).wire()['trace'], trace('hard', gain=7))

    def test_tie_picks_first_physical_trace_and_freezes_order_list(self):
        early = self.press.issue({
            'op': 'issue', 'id': 'meters', 'orders': [order('high', '7', '7'), order('low')],
        })
        self.assertEqual(early['trace']['name'], 'soft')
        self.assertEqual(early['accepted'], ['low'])
        retry = self.press.issue({'op': 'issue', 'id': 'meters', 'orders': [order('other', '7', '7')]})
        self.assertEqual(retry, early)
        retry['orders'].clear()
        self.assertEqual(self.press.read({'op': 'read', 'id': 'meters'}), early)

    def test_preview_does_not_issue_or_change_roster(self):
        plan = self.press.compare({'op': 'compare', 'id': 'meters', 'orders': [order('upper', '7', '7')]})
        self.assertEqual([result['accepted'] for result in plan['spaces']], [[], ['upper']])
        with self.assertRaisesRegex(ValueError, 'no issued'):
            self.press.read({'op': 'read', 'id': 'meters'})
        self.assertEqual(self.press.roster({'op': 'roster'})['studies'], [
            {'id': 'meters', 'registered': True, 'issued': False},
        ])

    def test_import_preserves_original_print(self):
        """TRAP-39 reopens the exact as-issued edition on an empty publisher."""
        old = edition('reserved')
        self.assertEqual(self.press.import_edition({'op': 'import_edition', 'printed': old['printed']}), old)
        self.assertEqual(self.press.issue({'op': 'issue', 'id': 'reserved', 'orders': []}), old)
        self.assertEqual(self.press.roster({'op': 'roster'})['studies'][-1], {
            'id': 'reserved', 'registered': False, 'issued': True,
        })
        other = Publisher()
        other.register({'op': 'register', 'id': 'reserved', 'traces': [trace('other')]})
        conflicting = other.issue({'op': 'issue', 'id': 'reserved', 'orders': []})
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            self.press.import_edition({'op': 'import_edition', 'printed': conflicting['printed']})
        self.assertEqual(self.press.read({'op': 'read', 'id': 'reserved'}), old)

    def test_incomplete_study_can_drop_and_register_again(self):
        self.assertEqual(self.press.drop({'op': 'drop', 'id': 'meters'})['id'], 'meters')
        self.assertEqual(self.press.roster({'op': 'roster'})['studies'], [])
        self.press.register({'op': 'register', 'id': 'meters', 'traces': [trace()]})
        self.press.issue({'op': 'issue', 'id': 'meters', 'orders': []})
        with self.assertRaisesRegex(ValueError, 'cannot drop'):
            self.press.drop({'op': 'drop', 'id': 'meters'})

    def test_print_validates_identity_digest_and_claimed_orders(self):
        printed = edition()['printed']
        with self.assertRaisesRegex(ValueError, 'checksum'):
            Edition.read({**printed, 'sha256': '0' * 64})
        widened = printed['record'] + ' '
        with self.assertRaisesRegex(ValueError, 'canonical'):
            Edition.read({'record': widened, 'sha256': hashlib.sha256(widened.encode()).hexdigest()})
        decoded = Edition.read(printed).wire()
        decoded['accepted'] = []
        with self.assertRaisesRegex(ValueError, 'decisions disagree'):
            Edition.read(seal(decoded))

    def test_reversed_or_duplicate_orders_fail_atomically(self):
        attempts = ([order('bad', '4', '2')], [order('dup'), order('dup', '5', '6')])
        for attempted in attempts:
            with self.subTest(attempted=attempted), self.assertRaises(ValueError):
                self.press.issue({'op': 'issue', 'id': 'meters', 'orders': attempted})
        self.assertEqual(self.press.issue({'op': 'issue', 'id': 'meters', 'orders': [order()]})['accepted'], ['fit'])


    def test_flexible_tie_issues_one_authorized_maximum_profile(self):
        all_orders = [order('low'), order('high', '7', '7')]
        bad_request = {'op': 'issue', 'id': 'meters', 'orders': all_orders, 'tie': 'last'}
        with self.assertRaisesRegex(ValueError, 'tie policy'):
            self.press.issue(bad_request)
        request = {**bad_request, 'tie': 'any'}
        latest = self.press.issue(request)
        committed = latest['trace']['name']
        self.assertIn(committed, ('soft', 'hard'))
        self.assertEqual(latest['accepted'], ['low'] if committed == 'soft' else ['high'])
        self.assertEqual(self.press.read({'op': 'read', 'id': 'meters'}), latest)
