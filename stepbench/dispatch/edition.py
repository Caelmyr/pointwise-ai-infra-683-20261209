"""Transfer the exact as-issued specimen, report choices and measurement."""

import hashlib
import hmac
import json
from dataclasses import dataclass

from ..traces import Reading, Trace, fields, name
from .orders import orders_from

MAX_PRINTED = 65536


def compact(payload):
    return json.dumps(payload,ensure_ascii=True,sort_keys=True,separators=(',',':'))


def unique_pairs(items):
    result = {}
    for key,value in items:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key]=value
    return result


def digest(payload):
    return hashlib.sha256(payload.encode()).hexdigest()


def seal(data, max_bytes=MAX_PRINTED):
    payload = compact(data)
    if len(payload)>max_bytes:
        raise ValueError('printed edition too large')
    return {'record':payload,'sha256':digest(payload)}


def unseal(raw, max_bytes=MAX_PRINTED):
    fields(raw,'record sha256')
    payload, hashed = raw['record'],raw['sha256']
    if not isinstance(payload,str) or not payload.isascii() or len(payload)>max_bytes:
        raise ValueError('invalid edition bytes')
    if not isinstance(hashed,str) or not hashed.isascii() or not hmac.compare_digest(hashed,digest(payload)):
        raise ValueError('edition checksum mismatch')
    decoded = json.loads(payload, object_pairs_hook=unique_pairs)
    if compact(decoded) != payload:
        raise ValueError('printed JSON must use canonical bytes')
    return decoded


@dataclass(frozen=True)
class Edition:
    id: str
    trace: Trace
    measurement: Reading
    orders: tuple
    accepted: tuple[str,...]

    @classmethod
    def read(cls, printed):
        raw = fields(unseal(printed),'id trace measurement orders accepted')
        trace = Trace.read(raw['trace'])
        measurement = Reading.read(raw['measurement'])
        orders = orders_from(raw['orders'])
        accepted = tuple(order.name for order in orders if order.allows(measurement.response))
        if not isinstance(raw['accepted'],list) or accepted != tuple(raw['accepted']):
            raise ValueError('reported order decisions disagree with the printed measurement')
        if measurement.observed != len(trace.rows):
            raise ValueError('printed measurement count conflicts with trace')
        return cls(name(raw['id']),trace,measurement,orders,accepted)

    def wire(self):
        return {'id':self.id,'trace':self.trace.wire(),'measurement':self.measurement.wire(),
                'orders':[order.wire() for order in self.orders],'accepted':list(self.accepted)}

    def print(self):
        return seal(self.wire())
