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


def readout(trace):
    negative = [point.value for point in trace.rows if point.signal==-1]
    positive = [point.value for point in trace.rows if point.signal==1]
    if not negative or not positive:
        return None
    left, right = Fraction(sum(negative),len(negative)), Fraction(sum(positive),len(positive))
    return Reading((left+right)/2,Fraction(0),(right-left)/2,len(trace.rows))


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
