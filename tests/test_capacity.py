"""Represent upper bounds with physical traces and actual archived outcomes."""

import unittest

from stepbench.dispatch import Publisher, unseal
from stepbench.inspection import Receiver
from stepbench.inspection.ledger import MAX_ARCHIVE, MAX_INSPECTIONS

from fixture import edition, inspection, order, trace


class TestCapacity(unittest.TestCase):
    def test_press_counts_issued_and_pending_studies_together(self):
        press = Publisher()
        recovered = edition('restored')
        press.import_edition({'op': 'import_edition', 'printed': recovered['printed']})
        for number in range(63):
            request = {'op': 'register', 'id': f'live-{number}', 'traces': [trace()]}
            press.register(request)
        self.assertEqual(len(press.roster({'op': 'roster'})['studies']), 64)
        overflow = {'op': 'register', 'id': 'overflow', 'traces': [trace()]}
        with self.assertRaisesRegex(ValueError, 'full'):
            press.register(overflow)
        press.drop({'op': 'drop', 'id': 'live-0'})
        self.assertEqual(press.register(overflow)['id'], 'overflow')
        self.assertEqual(press.read({'op': 'read', 'id': 'restored'}), recovered)

    def test_largest_profile_and_work_order_dimensions(self):
        press = Publisher()
        profiles = [
            {'name': f'physical-{profile}', 'rows': [
                [clock, (clock % 3) - 1, 7 + profile * ((clock % 3) - 1)]
                for clock in range(256)
            ]}
            for profile in range(8)
        ]
        all_orders = [order(f'slot-{i}', '7', '7') for i in range(64)]
        registration = {'op': 'register', 'id': 'big', 'traces': profiles}
        self.assertEqual(len(press.register(registration)['traces']), 8)
        over_orders = {'op': 'issue', 'id': 'big', 'orders': [*all_orders, order('extra')]}
        with self.assertRaisesRegex(ValueError, '64'):
            press.issue(over_orders)
        accepted = press.issue({'op': 'issue', 'id': 'big', 'orders': all_orders})
        self.assertEqual(accepted['trace']['name'], 'physical-7')
        self.assertEqual(len(accepted['trace']['rows']), 256)
        self.assertEqual(accepted['accepted'], [record['name'] for record in all_orders])
        with self.assertRaisesRegex(ValueError, 'eight'):
            press.register({**registration, 'id': 'extra', 'traces': [*profiles, trace()]})
        too_many = {**profiles[0], 'rows': [*profiles[0]['rows'], [256, 0, 7]]}
        with self.assertRaisesRegex(ValueError, '256'):
            press.register({**registration, 'id': 'extra', 'traces': [too_many]})

    def test_full_witness_archive_exceeds_single_print_and_restarts(self):
        receiver = Receiver()
        printed = edition()['printed']
        samples = [[clock, (clock % 3) - 1, 10 + 3 * ((clock % 3) - 1)] for clock in range(6, 70)]
        case = {'trace': 'dial', 'samples': samples, 'tolerance': '0'}
        for number in range(MAX_INSPECTIONS):
            result = receiver.inspect(inspection(f'witness-{number}', printed, case))
            self.assertEqual(result['peak_error'], '0')
        self.assertEqual(len(result['points']), 64)
        with self.assertRaisesRegex(ValueError, 'full'):
            receiver.inspect(inspection('overflow', printed, case))
        package = receiver.archive({'op': 'archive'})['printed']
        self.assertGreater(len(package['record']), 65536)
        self.assertEqual(len(unseal(package, max_bytes=MAX_ARCHIVE)['inspections']), 128)
        fresh = Receiver()
        restored = fresh.restore({'op': 'restore', 'printed': package})
        self.assertEqual(restored['inspections'][0], 'witness-0')
        self.assertEqual(restored['inspections'][-1], 'witness-127')
        self.assertEqual(fresh.inspect(inspection('witness-127', printed, case)), result)
        self.assertEqual(fresh.archive({'op': 'archive'}), {'op': 'archive', 'printed': package})

    def test_excess_witness_keeps_next_valid_filing_available(self):
        receiver = Receiver()
        printed = edition()['printed']
        long = {'trace': 'dial', 'samples': [[clock, 0, 10] for clock in range(6, 71)], 'tolerance': '0'}
        with self.assertRaisesRegex(ValueError, '64'):
            receiver.inspect(inspection('ceiling', printed, long))
        permitted = {**long, 'samples': long['samples'][:-1]}
        result = receiver.inspect(inspection('ceiling', printed, permitted))
        self.assertEqual(len(result['points']), 64)
        self.assertTrue(result['accepted'])
