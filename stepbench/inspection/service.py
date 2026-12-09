"""Inspect the actual trace identity and read the physical witness receipt."""

from ..dispatch import Edition
from ..traces import fields, name
from .filtering import select
from .ledger import Ledger
from .witness import Witness, observations


def verdict(key, edition, witness):
    points, peak = observations(witness, edition.measurement)
    # The tolerance is an inclusive bound on every pointwise deviation, so the
    # receipt rejects a late run whose true peak difference exceeds it.  Frozen
    # historical results (including older verdicts) are never re-adjudicated.
    accepted = peak <= witness.tolerance
    return {'op':'inspect','id':key,'reported':edition.id,'accepted':accepted,
            'peak_error':str(peak),'points':points}


class Receiver:
    def __init__(self):
        self.ledger = Ledger()

    def inspect(self, event):
        fields(event,'op id printed witness')
        key = name(event['id'])
        edition = Edition.read(event['printed'])
        witness = Witness.read(event['witness'])
        witness.matches(edition)
        previous = self.ledger.previous(key,event['printed'],witness)
        if previous is not None:
            return previous
        result = verdict(key,edition,witness)
        return self.ledger.record(key,event['printed'],witness,result)

    def history(self, event):
        fields(event,'op id')
        return {'op':'history',**self.ledger.history(event['id'])}

    def index(self, event):
        fields(event, 'op study')
        study = None if event['study'] is None else name(event['study'])
        return {'op': 'index', 'inspections': self.ledger.index(study)}

    def review(self, event):
        return {'op': 'review', **select(event, self.ledger.index(None))}

    def archive(self, event):
        fields(event,'op')
        return {'op':'archive','printed':self.ledger.dump()}

    def restore(self, event):
        fields(event,'op printed')
        if self.ledger.results:
            raise ValueError('restore requires an empty inspection ledger')
        self.ledger.restore(event['printed'])
        return {'op':'restore','inspections':list(self.ledger.results)}
