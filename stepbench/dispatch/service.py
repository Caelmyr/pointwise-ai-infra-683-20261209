"""Register actual loading profiles and print one immutable physical edition."""

from ..traces import errors, fields, name, portion, readout, snapshot, summarize, traces
from .books import Books
from .coverage import coverage
from .edition import Edition
from .orders import orders_from


def candidate(job, trace, reading, orders):
    names = tuple(order.name for order in orders if order.allows(reading.response))
    return Edition(job, trace, reading, orders, names)


class Publisher:
    def __init__(self):
        self.books = Books()

    def register(self, event):
        fields(event, 'op id traces')
        job = name(event['id'])
        self.books.available(job)
        profiles = traces(event['traces'])
        self.books.profiles[job] = tuple((trace, readout(trace)) for trace in profiles)
        return {'op': 'register', 'id': job, 'traces': [trace.name for trace in profiles]}

    def summary(self, event):
        fields(event, 'op id')
        profiles = self.books.lookup(name(event['id']))
        return {'op': 'summary', 'traces': [summarize(trace) for trace, _ in profiles]}

    def reading(self, event):
        fields(event, 'op id trace')
        trace, reading = self.books.selected(name(event['id']), name(event['trace']))
        return {
            'op': 'reading',
            'trace': trace.name,
            'reading': None if reading is None else reading.wire(),
            'fit': None if reading is None else errors(trace, reading),
        }

    def window(self, event):
        fields(event, 'op id trace lo hi')
        trace, reading = self.books.selected(name(event['id']), name(event['trace']))
        points = portion(trace, event['lo'], event['hi'])
        return {'op': 'window', **snapshot(trace, points, reading)}

    def candidates(self, job, orders):
        return [
            candidate(job, trace, reading, orders)
            for trace, reading in self.books.lookup(job)
            if reading is not None
        ]

    def compare(self, event):
        fields(event, 'op id orders')
        job = name(event['id'])
        return {
            'op': 'compare',
            'id': job,
            'spaces': [
                {
                    'trace': item.trace.name,
                    'reading': item.measurement.wire(),
                    'accepted': list(item.accepted),
                }
                for item in self.candidates(job, orders_from(event['orders']))
            ],
        }

    def coverage(self, event):
        fields(event, 'op id orders')
        job = name(event['id'])
        orders = orders_from(event['orders'])
        eligible = coverage(orders, self.books.lookup(job))
        return {'op': 'coverage', 'id': job, **eligible}

    def issue(self, event):
        extended = 'tie' in event
        fields(event, 'op id orders tie' if extended else 'op id orders')
        tie = event['tie'] if extended else 'first'
        if tie not in ('first', 'any'):
            raise ValueError('issue tie policy must be first or any')
        job = name(event['id'])
        if job in self.books.filed:
            return self.books.read(job)
        options = self.candidates(job, orders_from(event['orders']))
        if not options:
            raise ValueError('no identifiable trace')
        adopted = self.select(options, tie)
        return self.books.file(adopted, adopted.print())

    @staticmethod
    def select(options, tie):
        best_count = max(len(edition.accepted) for edition in options)
        eligible = [edition for edition in options if len(edition.accepted) == best_count]
        if tie == 'any':
            return min(eligible, key=lambda edition: edition.trace.name)
        return eligible[0]

    def read(self, event):
        fields(event, 'op id')
        return self.books.read(name(event['id']))

    def import_edition(self, event):
        fields(event, 'op printed')
        return self.books.load(event['printed'])

    def drop(self, event):
        fields(event, 'op id')
        job = name(event['id'])
        self.books.drop(job)
        return {'op': 'drop', 'id': job}

    def roster(self, event):
        fields(event, 'op')
        return {'op': 'roster', 'studies': self.books.roster()}
