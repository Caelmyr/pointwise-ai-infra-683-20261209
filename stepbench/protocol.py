"""Bounded JSON line transport for independent calibration roles."""

import json

from .dispatch import Publisher, unique_pairs
from .inspection import Receiver

LINE_CAP = 32 * 1024 * 1024


def read_lines(source):
    while segment := source.readline(LINE_CAP+1):
        if len(segment)>LINE_CAP:
            while segment and not segment.endswith(b'\n'):
                segment = source.readline(LINE_CAP+1)
            yield None
        elif segment.strip():
            yield segment


def constant(raw):
    raise ValueError(f'invalid JSON constant {raw}')


def handlers(role):
    if role == 'publisher':
        core=Publisher()
        names = (
            'register', 'summary', 'reading', 'window', 'compare', 'coverage', 'issue', 'read',
            'import_edition', 'drop', 'roster',
        )
    else:
        core=Receiver()
        names = ('inspect', 'history', 'index', 'review', 'archive', 'restore')
    return {op:getattr(core,op) for op in names}


def parse(raw):
    if raw is None:
        raise ValueError('command exceeds line size')
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_pairs, parse_constant=constant)
    if not isinstance(value,dict) or not isinstance(value.get('op'),str):
        raise ValueError('command requires op string')
    return value


def run(role, source, output):
    commands = handlers(role)
    for raw in read_lines(source):
        try:
            command = parse(raw)
            if command['op'] not in commands:
                raise ValueError('command does not belong to this instrument role')
            result = commands[command['op']](command)
        except (KeyError,TypeError,ValueError,ZeroDivisionError,RecursionError) as error:
            result = {'error':str(error)}
        output.write(json.dumps(result,ensure_ascii=True,separators=(',',':'))+'\n')
        output.flush()
