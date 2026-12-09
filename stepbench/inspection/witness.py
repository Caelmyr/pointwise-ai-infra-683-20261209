"""Receive a later physical check from the installed specimen."""

from dataclasses import dataclass
from fractions import Fraction

from ..traces import Point, fields, fraction, name

MAX_WITNESS = 64


@dataclass(frozen=True)
class Witness:
    trace: str
    samples: tuple[Point,...]
    tolerance: Fraction

    @classmethod
    def read(cls, raw):
        fields(raw,'trace samples tolerance')
        series = raw['samples']
        if not isinstance(series,list) or not 1<=len(series)<=MAX_WITNESS:
            raise ValueError('witness requires 1 to 64 observed samples')
        points = tuple(map(Point.read,series))
        if any(right.clock<=left.clock for left,right in zip(points,points[1:])):
            raise ValueError('witness clocks must increase strictly')
        tolerance = fraction(raw['tolerance'])
        if tolerance<0:
            raise ValueError('negative witness tolerance')
        return cls(name(raw['trace']),points,tolerance)

    def wire(self):
        return {'trace':self.trace,'samples':[point.wire() for point in self.samples],
                'tolerance':str(self.tolerance)}

    def matches(self, edition):
        if self.trace!=edition.trace.name:
            raise ValueError('witness trace differs from installed profile')
        if self.samples[0].clock<=edition.trace.last_clock:
            raise ValueError('witness must be later than every printed sample')


def measured(witness, reading):
    result = []
    for point in witness.samples:
        expected = reading.predict(point)
        delta = Fraction(point.value)-expected
        result.append({'clock':point.clock,'excitation':point.signal,'observed':point.value,
                       'expected':str(expected),'error':str(delta)})
    return result


def observations(witness, reading):
    points = measured(witness, reading)
    peak = max(abs(Fraction(point['error'])) for point in points)
    return points, peak
