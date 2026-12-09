"""Choose receipt rows for the receiving team's review without reopening them."""

from ..traces import fields, name


def select(event, rows):
    fields(event, 'op study state')
    target = None if event['study'] is None else name(event['study'])
    state = event['state']
    if state not in ('all', 'accepted', 'rejected'):
        raise ValueError('receipt state must be all, accepted or rejected')
    selected = []
    for row in rows:
        if target is not None and row['reported'] != target:
            continue
        if state != 'all' and row['accepted'] != (state == 'accepted'):
            continue
        selected.append(row)
    return {
        'inspections': selected,
        'accepted': sum(row['accepted'] for row in selected),
        'rejected': sum(not row['accepted'] for row in selected),
    }
