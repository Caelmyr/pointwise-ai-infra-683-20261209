import unittest

from stepbench.dispatch import seal, unseal
from stepbench.inspection import Receiver

from fixture import edition, inspection, witness


class TestInspection(unittest.TestCase):
    def setUp(self):
        self.receiver = Receiver()
        self.ticket = edition()['printed']

    def test_exact_witness_reports_observed_and_expected_individually(self):
        accepted = self.receiver.inspect(inspection(printed=self.ticket, observed={
            'trace': 'dial', 'samples': [[6, -1, 7], [7, 0, 10], [8, 1, 13]], 'tolerance': '0',
        }))
        self.assertEqual(accepted, {
            'op': 'inspect', 'id': 'spot', 'reported': 'gauge', 'accepted': True, 'peak_error': '0',
            'points': [
                {'clock': 6, 'excitation': -1, 'observed': 7, 'expected': '7', 'error': '0'},
                {'clock': 7, 'excitation': 0, 'observed': 10, 'expected': '10', 'error': '0'},
                {'clock': 8, 'excitation': 1, 'observed': 13, 'expected': '13', 'error': '0'},
            ],
        })

    def test_negative_peak_measurement_is_absolute(self):
        later = {'trace': 'dial', 'samples': [[6, -1, 4], [7, 1, 15]], 'tolerance': '3'}
        result = self.receiver.inspect(inspection(printed=self.ticket, observed=later))
        self.assertEqual(result['peak_error'], '3')
        self.assertEqual([point['error'] for point in result['points']], ['-3', '2'])
        self.assertTrue(result['accepted'])

    def test_late_clock_and_installation_identity(self):
        """TRAP-54 prevents the publication clock itself from qualifying as a later sample."""
        with self.assertRaisesRegex(ValueError, 'later'):
            self.receiver.inspect(inspection(printed=self.ticket, observed=witness(first=4)))
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.receiver.inspect(inspection(printed=self.ticket, observed=witness('other')))
        self.assertEqual(self.receiver.index({'op': 'index', 'study': None})['inspections'], [])
        good = self.receiver.inspect(inspection(printed=self.ticket, observed=witness(first=5)))
        self.assertTrue(good['accepted'])

    def test_original_replay_reads_frozen_values(self):
        """TRAP-48 rejects collisions on the same ID while allowing an exact retry."""
        event = inspection(printed=self.ticket)
        recorded = self.receiver.inspect(event)
        copy = self.receiver.inspect(event)
        copy['points'].clear()
        self.assertEqual(self.receiver.inspect(event), recorded)
        conflict = inspection(printed=self.ticket, observed=witness(reading=14))
        with self.assertRaisesRegex(ValueError, 'replay differs'):
            self.receiver.inspect(conflict)
        self.assertEqual(self.receiver.history({'op': 'history', 'id': 'spot'})['result'], recorded)

    def test_bad_archive_is_atomic_and_valid_archive_replays(self):
        """TRAP-59 catches altered evidence even when the checksum was rebuilt."""
        entries = [
            inspection('first', self.ticket),
            inspection('second', self.ticket, witness(reading=17, tolerance='4')),
        ]
        frozen = [self.receiver.inspect(event) for event in entries]
        package = self.receiver.archive({'op': 'archive'})['printed']
        modified = unseal(package)
        modified['inspections'][1]['result']['points'][0]['observed'] = 16
        fresh = Receiver()
        with self.assertRaisesRegex(ValueError, 'archived observations'):
            fresh.restore({'op': 'restore', 'printed': seal(modified)})
        self.assertEqual(fresh.index({'op': 'index', 'study': None})['inspections'], [])
        self.assertEqual(fresh.restore({'op': 'restore', 'printed': package})['inspections'], ['first', 'second'])
        self.assertEqual([fresh.inspect(event) for event in entries], frozen)
        self.assertEqual(fresh.archive({'op': 'archive'})['printed'], package)
        with self.assertRaisesRegex(ValueError, 'empty'):
            fresh.restore({'op': 'restore', 'printed': package})

    def test_study_and_disposition_filters(self):
        self.receiver.inspect(inspection('one', self.ticket))
        other = edition('alternate')['printed']
        self.receiver.inspect(inspection('two', other))
        self.receiver.inspect(inspection('three', self.ticket))
        report = self.receiver.review({'op': 'review', 'study': 'gauge', 'state': 'accepted'})
        self.assertEqual([row['id'] for row in report['inspections']], ['one', 'three'])
        self.assertEqual((report['accepted'], report['rejected']), (2, 0))
        index = self.receiver.index({'op': 'index', 'study': 'alternate'})
        self.assertEqual(index['inspections'], [{
            'id': 'two', 'reported': 'alternate', 'accepted': True, 'peak_error': '0', 'samples': 1,
        }])

    def test_reject_invalid_witness_before_creating_receipt(self):
        invalid = [
            {'trace': 'dial', 'samples': [[7, -1, 7], [6, 1, 13]], 'tolerance': '0'},
            {'trace': 'dial', 'samples': [[6, 0, 10], [6, 1, 13]], 'tolerance': '0'},
            {'trace': 'dial', 'samples': [[6, 0, 10]], 'tolerance': '-1/3'},
            {'trace': 'dial', 'samples': [], 'tolerance': '0'},
        ]
        for observed in invalid:
            with self.subTest(observed=observed), self.assertRaises(ValueError):
                self.receiver.inspect(inspection(printed=self.ticket, observed=observed))
        with self.assertRaisesRegex(ValueError, 'unknown'):
            self.receiver.history({'op': 'history', 'id': 'spot'})

    def test_archive_duplicate_id_does_not_interrupt_a_later_valid_restore(self):
        self.receiver.inspect(inspection('first', self.ticket))
        saved = self.receiver.archive({'op': 'archive'})['printed']
        duplicate = unseal(saved)
        duplicate['inspections'].append(duplicate['inspections'][0])
        restored = Receiver()
        with self.assertRaisesRegex(ValueError, 'duplicate inspection'):
            restored.restore({'op': 'restore', 'printed': seal(duplicate)})
        self.assertEqual(restored.index({'op': 'index', 'study': None})['inspections'], [])
        self.assertEqual(restored.restore({'op': 'restore', 'printed': saved})['inspections'], ['first'])
        self.assertEqual(restored.archive({'op': 'archive'})['printed'], saved)
