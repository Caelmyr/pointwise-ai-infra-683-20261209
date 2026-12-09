"""Validate the actual measurements of a driven calibration specimen."""

import re
from dataclasses import dataclass
from fractions import Fraction

MAX_POINTS = 256
MAX_CLOCK = 10**6
MAX_READING = 10**9
MAX_PROFILES = 8
LABEL = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_-]{0,47}\Z')


def fields(row, keys):
    if not isinstance(row,dict) or set(row) != set(keys.split()):
        raise ValueError(f'expected fields {keys}')
    return row


def name(raw):
    if not isinstance(raw,str) or not LABEL.fullmatch(raw):
        raise ValueError('invalid instrument identifier')
    return raw


def integer(raw, low, high, field):
    if type(raw) is not int or not low <= raw <= high:
        raise ValueError(f'{field} outside [{low},{high}]')
    return raw


def fraction(raw):
    if type(raw) not in (str,int) or not re.fullmatch(r'-?\d{1,80}(/\d{1,80})?',str(raw),re.ASCII):
        raise ValueError('invalid exact reading')
    return Fraction(raw)


@dataclass(frozen=True)
class Point:
    clock: int
    signal: int
    value: int

    @classmethod
    def read(cls, raw):
        if not isinstance(raw,(list,tuple)) or len(raw)!=3:
            raise ValueError('trace row requires clock, excitation, reading')
        return cls(integer(raw[0],0,MAX_CLOCK,'clock'), integer(raw[1],-1,1,'excitation'),
                   integer(raw[2],-MAX_READING,MAX_READING,'reading'))

    def wire(self):
        return [self.clock,self.signal,self.value]


@dataclass(frozen=True)
class Trace:
    name: str
    rows: tuple[Point,...]

    @classmethod
    def read(cls, raw):
        fields(raw,'name rows')
        source = raw['rows']
        if not isinstance(source,list) or not 3 <= len(source)<=MAX_POINTS:
            raise ValueError('trace requires 3 to 256 readings')
        rows = tuple(map(Point.read,source))
        if any(right.clock <= left.clock for left,right in zip(rows,rows[1:])):
            raise ValueError('clocks must increase strictly')
        return cls(name(raw['name']),rows)

    @property
    def last_clock(self):
        return self.rows[-1].clock

    def wire(self):
        return {'name':self.name,'rows':[point.wire() for point in self.rows]}


def traces(raw):
    if not isinstance(raw,list) or not 1<=len(raw)<=MAX_PROFILES:
        raise ValueError('between one and eight slot profiles required')
    profiles = tuple(map(Trace.read,raw))
    if len({trace.name for trace in profiles}) != len(profiles):
        raise ValueError('duplicate trace name')
    return profiles
