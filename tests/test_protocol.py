"""Exercise the same JSON pipe as a terminal operator."""

from io import BytesIO, StringIO
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from stepbench.protocol import read_lines, run

from fixture import inspection, order, trace, witness


def term(role, events):
    child = subprocess.run(
        [sys.executable, '-B', '-m', 'stepbench', role],
        input=''.join(json.dumps(command, separators=(',', ':')) + '\n' for command in events),
        text=True,
        capture_output=True,
        check=True,
        timeout=10,
    )
    if child.stderr:
        raise AssertionError(child.stderr)
    output = [json.loads(line) for line in child.stdout.splitlines()]
    if len(output) != len(events):
        raise AssertionError('a command was lost or duplicated')
    return output


class TestProtocol(unittest.TestCase):
    def test_empty_and_malformed_frames_recover(self):
        raw = BytesIO(
            b'\n{"op":"roster","op":"register"}\n[]\n\xff\n'
            b'{"op":"roster","x":NaN}\n{"op":"roster"}\n   \n'
        )
        output = StringIO()
        run('publisher', raw, output)
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(events), 5)
        self.assertIn('duplicate', events[0]['error'])
        self.assertIn('op string', events[1]['error'])
        self.assertIn('codec', events[2]['error'])
        self.assertIn('JSON constant', events[3]['error'])
        self.assertEqual(events[4], {'op': 'roster', 'studies': []})

    def test_overlong_line_is_drained_once_until_ending(self):
        source = BytesIO(b'x' * 70 + b'\n{"op":"roster"}\n\n')
        with patch('stepbench.protocol.LINE_CAP', 24):
            self.assertEqual(list(read_lines(source)), [None, b'{"op":"roster"}\n'])
        dry_eof = BytesIO(b'y' * 33)
        with patch('stepbench.protocol.LINE_CAP', 16):
            self.assertEqual(list(read_lines(dry_eof)), [None])

    def test_role_cannot_write_other_terminal_state(self):
        responses = term('receiver', [
            {'op': 'register', 'id': 'bend', 'traces': [trace()]},
            {'op': 'history', 'id': 'bend'},
            {'op': 'index', 'study': None},
        ])
        self.assertIn('role', responses[0]['error'])
        self.assertIn('unknown', responses[1]['error'])
        self.assertEqual(responses[2], {'op': 'index', 'inspections': []})

    def test_published_edition_and_receiver_round_trip_are_separate(self):
        registration, preview, issued, repeated = term('publisher', [
            {'op': 'register', 'id': 'bend', 'traces': [trace('little', gain=1), trace('wide', gain=5)]},
            {'op': 'compare', 'id': 'bend', 'orders': [order('short', '1', '1'), order('wide', '5', '5')]},
            {'op': 'issue', 'id': 'bend', 'orders': [order('wide', '5', '5')]},
            {'op': 'read', 'id': 'bend'},
        ])
        self.assertEqual(registration['traces'], ['little', 'wide'])
        self.assertEqual([row['accepted'] for row in preview['spaces']], [['short'], ['wide']])
        self.assertEqual(issued['trace']['name'], 'wide')
        self.assertEqual(repeated, issued)
        actual = inspection('dock', issued['printed'], witness('wide', first=11, reading=15))
        reply, history, saved = term('receiver', [actual, {'op': 'history', 'id': 'dock'}, {'op': 'archive'}])
        self.assertTrue(reply['accepted'])
        self.assertEqual(history['ticket'], issued['printed'])
        self.assertEqual(history['witness']['samples'], [[11, 1, 15]])
        self.assertEqual(history['result'], reply)
        restored, again, rearchive = term('receiver', [
            {'op': 'restore', 'printed': saved['printed']}, actual, {'op': 'archive'},
        ])
        self.assertEqual(restored['inspections'], ['dock'])
        self.assertEqual(again, reply)
        self.assertEqual(rearchive, saved)

    def test_ties_are_deterministic_across_full_terminal_restarts(self):
        register = {'op': 'register', 'id': 'swap', 'traces': [trace('one', gain=1), trace('four', gain=4)]}
        issue = {'op': 'issue', 'id': 'swap', 'orders': [order('low', '1', '1'), order('high', '4', '4')]}
        original = term('publisher', [register, issue])[-1]
        retry = term('publisher', [register, issue])[-1]
        reversed_register = {**register, 'traces': list(reversed(register['traces']))}
        other = term('publisher', [reversed_register, issue])[-1]
        self.assertEqual(original, retry)
        self.assertEqual(original['accepted'], ['low'])
        self.assertEqual(other['accepted'], ['high'])
        self.assertNotEqual(original['printed'], other['printed'])
        saved, readback = term('publisher', [
            {'op': 'import_edition', 'printed': original['printed']},
            {'op': 'read', 'id': 'swap'},
        ])
        self.assertEqual(saved, original)
        self.assertEqual(readback['printed'], original['printed'])
