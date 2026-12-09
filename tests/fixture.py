"""Small independently specified instrument run for shared tests."""

from stepbench.dispatch import Publisher


def trace(label='dial', center=10, gain=3):
    return {
        'name': label,
        'rows': [[0, 0, center], [1, -1, center - gain],
                 [3, 1, center + gain], [4, 0, center]],
    }


def order(label='fit', lo='3', hi='3'):
    return {'name': label, 'lo': lo, 'hi': hi}


def edition(study='gauge', label='dial'):
    pub = Publisher()
    pub.register({'op': 'register', 'id': study, 'traces': [trace(label)]})
    return pub.issue({'op': 'issue', 'id': study, 'orders': [order()]})


def witness(label='dial', first=6, reading=13, tolerance='0'):
    return {'trace': label, 'samples': [[first, 1, reading]], 'tolerance': tolerance}


def inspection(identifier='spot', printed=None, observed=None):
    return {
        'op': 'inspect',
        'id': identifier,
        'printed': edition()['printed'] if printed is None else printed,
        'witness': witness() if observed is None else observed,
    }
