"""Publish the existing live-response measurement and support diagnostic trace views."""

from dataclasses import dataclass
from fractions import Fraction

from .schema import fields, fraction


@dataclass(frozen=True)
class Reading:
    offset: Fraction
    drift: Fraction
    response: Fraction
    observed: int

    def predict(self, point):
        return self.offset + self.drift*point.clock + self.response*point.signal

    def wire(self):
        return {'offset':str(self.offset),'drift':str(self.drift),'response':str(self.response),
                'observed':self.observed}

    @classmethod
    def read(cls, raw):
        fields(raw,'offset drift response observed')
        count = raw['observed']
        if type(count) is not int or not 3<=count<=256:
            raise ValueError('invalid count in printed measurement')
        return cls(*(fraction(raw[key]) for key in ('offset','drift','response')),count)


def _fit_coefficients(rows):
    """Exact least-squares fit of ``value = offset + drift*clock + response*signal``.

    All arithmetic stays in :class:`Fraction` so noisy integer samples still
    produce exact rational readings and pointwise differences.  The normal
    equations are solved with exact Gaussian elimination.  ``None`` is
    returned when the design matrix ``[1, clock, signal]`` is rank deficient:
    slow clock drift and excitation response then cannot be told apart, so the
    caller must report that no reading is identifiable instead of publishing
    a coefficient that only captures one averaged group.
    """
    count = len(rows)
    sum_clock = sum(point.clock for point in rows)
    sum_signal = sum(point.signal for point in rows)
    sum_clock_sq = sum(point.clock * point.clock for point in rows)
    sum_clock_signal = sum(point.clock * point.signal for point in rows)
    sum_signal_sq = sum(point.signal * point.signal for point in rows)
    sum_value = sum(point.value for point in rows)
    sum_clock_value = sum(point.clock * point.value for point in rows)
    sum_signal_value = sum(point.signal * point.value for point in rows)

    matrix = [
        [Fraction(count), Fraction(sum_clock), Fraction(sum_signal), Fraction(sum_value)],
        [Fraction(sum_clock), Fraction(sum_clock_sq), Fraction(sum_clock_signal),
         Fraction(sum_clock_value)],
        [Fraction(sum_signal), Fraction(sum_clock_signal), Fraction(sum_signal_sq),
         Fraction(sum_signal_value)],
    ]
    for column in range(3):
        pivot = next((row for row in range(column, 3) if matrix[row][column] != 0), None)
        if pivot is None:
            return None
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        pivot_value = matrix[column][column]
        matrix[column] = [entry / pivot_value for entry in matrix[column]]
        for row in range(3):
            if row == column:
                continue
            factor = matrix[row][column]
            if factor == 0:
                continue
            matrix[row] = [
                matrix[row][col] - factor * matrix[column][col] for col in range(4)
            ]
    return matrix[0][3], matrix[1][3], matrix[2][3]


def readout(trace):
    coefficients = _fit_coefficients(trace.rows)
    if coefficients is None:
        return None
    offset, drift, response = coefficients
    return Reading(offset, drift, response, len(trace.rows))


def summarize(trace):
    groups = {signal:[] for signal in (-1,0,1)}
    for point in trace.rows:
        groups[point.signal].append(point)
    return {'name':trace.name, 'first':trace.rows[0].clock, 'last':trace.last_clock,
            'counts':{signal:len(rows) for signal,rows in groups.items()},
            'value_min':min(point.value for point in trace.rows),
            'value_max':max(point.value for point in trace.rows)}


def errors(trace, reading):
    residuals = [(point.clock,Fraction(point.value)-reading.predict(point)) for point in trace.rows]
    peak = max(map(abs,(item[1] for item in residuals)))
    return {'peak':str(peak), 'residuals':[[clock,str(delta)] for clock,delta in residuals]}
