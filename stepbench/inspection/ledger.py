"""Keep accepted and rejected witness results tied to the actual edition."""

from copy import deepcopy
from dataclasses import dataclass

from ..dispatch import Edition, compact, seal, unseal
from ..traces import fields, name
from .witness import Witness, observations

MAX_INSPECTIONS = 128
MAX_ARCHIVE = 16 * 1024 * 1024


@dataclass(frozen=True)
class Entry:
    ticket: dict
    witness: Witness
    result: dict

    def wire(self):
        return {
            'ticket': dict(self.ticket),
            'witness': self.witness.wire(),
            'result': deepcopy(self.result),
        }

    @classmethod
    def read(cls, row):
        fields(row, 'ticket witness result')
        edition = Edition.read(row['ticket'])
        witness = Witness.read(row['witness'])
        witness.matches(edition)
        result = fields(row['result'], 'op id reported accepted peak_error points')
        if result['op'] != 'inspect' or result['reported'] != edition.id:
            raise ValueError('archived inspection belongs to another edition')
        name(result['id'])
        if type(result['accepted']) is not bool:
            raise ValueError('invalid historical inspection decision')
        points, peak = observations(witness, edition.measurement)
        if compact(result['points']) != compact(points) or result['peak_error'] != str(peak):
            raise ValueError('archived observations disagree with witness')
        return cls(dict(row['ticket']), witness, deepcopy(result))


class Ledger:
    def __init__(self):
        self.results = {}

    def previous(self, key, ticket, witness):
        old = self.results.get(key)
        if old is None:
            if len(self.results) >= MAX_INSPECTIONS:
                raise ValueError('inspection session is full')
            return None
        if old.ticket != ticket or old.witness != witness:
            raise ValueError('inspection replay differs from initially recorded input')
        return deepcopy(old.result)

    def record(self, key, ticket, witness, result):
        if key in self.results:
            raise ValueError('already inspected')
        self.results[key] = Entry(dict(ticket), witness, deepcopy(result))
        return deepcopy(result)

    def history(self, key):
        stored = self.results.get(name(key))
        if stored is None:
            raise ValueError('unknown inspection')
        return stored.wire()

    def index(self, study):
        return [
            {
                'id': key,
                'reported': entry.result['reported'],
                'accepted': entry.result['accepted'],
                'peak_error': entry.result['peak_error'],
                'samples': len(entry.witness.samples),
            }
            for key, entry in self.results.items()
            if study is None or entry.result['reported'] == study
        ]

    def dump(self):
        return seal({
            'version': 1,
            'inspections': [entry.wire() for entry in self.results.values()],
        }, max_bytes=MAX_ARCHIVE)

    def restore(self, capsule):
        raw = fields(unseal(capsule, max_bytes=MAX_ARCHIVE), 'version inspections')
        if type(raw['version']) is not int or raw['version'] != 1:
            raise ValueError('unsupported inspection archive')
        rows = raw['inspections']
        if not isinstance(rows, list) or len(rows) > MAX_INSPECTIONS:
            raise ValueError('invalid inspection archive length')
        replacement = {}
        for row in rows:
            entry = Entry.read(row)
            key = entry.result['id']
            if key in replacement:
                raise ValueError('duplicate inspection in archive')
            replacement[key] = entry
        self.results = replacement
