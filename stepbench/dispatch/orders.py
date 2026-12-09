"""Represent independent report orders checked at one real installation."""

from dataclasses import dataclass
from fractions import Fraction

from ..traces import fields, fraction, name


@dataclass(frozen=True)
class Order:
    name: str
    lo: Fraction
    hi: Fraction

    @classmethod
    def read(cls, raw):
        fields(raw,'name lo hi')
        lo, hi = fraction(raw['lo']), fraction(raw['hi'])
        if lo>hi:
            raise ValueError('report interval is reversed')
        return cls(name(raw['name']),lo,hi)

    def allows(self, value):
        return self.lo<=value<=self.hi

    def wire(self):
        return {'name':self.name,'lo':str(self.lo),'hi':str(self.hi)}


def orders_from(raw):
    if not isinstance(raw,list) or len(raw)>64:
        raise ValueError('at most 64 report orders')
    orders = tuple(map(Order.read,raw))
    if len({order.name for order in orders})!=len(orders):
        raise ValueError('report identifiers must be unique')
    return orders
