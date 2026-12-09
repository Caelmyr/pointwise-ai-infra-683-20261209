"""Keep the press roster and as-issued editions independent of previews."""

from copy import deepcopy

from .edition import Edition

MAX_STUDIES = 64


class Books:
    def __init__(self):
        self.profiles = {}
        self.filed = {}

    def available(self, study):
        if study in self.profiles:
            raise ValueError('study exists')
        if study in self.filed:
            raise ValueError('study already has an edition')
        if len(self.profiles.keys() | self.filed.keys()) >= MAX_STUDIES:
            raise ValueError('press roster is full')

    def lookup(self, study):
        if study not in self.profiles:
            raise ValueError('study not registered')
        return self.profiles[study]

    def selected(self, study, profile):
        for trace, reading in self.lookup(study):
            if trace.name == profile:
                return trace, reading
        raise ValueError('unknown trace')

    def read(self, study):
        result = self.filed.get(study)
        if result is None:
            raise ValueError('no issued edition')
        return deepcopy(result)

    def file(self, edition, printed):
        result = {'op': 'edition', **edition.wire(), 'printed': deepcopy(printed)}
        self.filed[edition.id] = result
        return deepcopy(result)

    def load(self, printed):
        edition = Edition.read(printed)
        if edition.id in self.filed:
            previous = self.filed[edition.id]
            if previous['printed'] != printed:
                raise ValueError('imported edition conflicts with an issued edition')
            return deepcopy(previous)
        self.available(edition.id)
        return self.file(edition, printed)

    def drop(self, study):
        if study in self.filed:
            raise ValueError('cannot drop an issued edition')
        self.lookup(study)
        del self.profiles[study]

    def roster(self):
        active = list(self.profiles)
        return [
            {'id': study, 'registered': study in self.profiles, 'issued': study in self.filed}
            for study in dict.fromkeys([*active, *self.filed])
        ]
