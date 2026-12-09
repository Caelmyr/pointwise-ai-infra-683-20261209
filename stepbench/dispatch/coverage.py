"""Expose separate reports and the physical slots that can carry them."""

from fractions import Fraction


def margin(order, response):
    if response < order.lo:
        return response - order.lo
    if response > order.hi:
        return order.hi - response
    return min(response - order.lo, order.hi - response)


def detail(order, profiles):
    slots = []
    for trace, reading in profiles:
        if reading is None:
            slots.append({'trace': trace.name, 'margin': None, 'eligible': False})
            continue
        clearance = margin(order, reading.response)
        slots.append({'trace': trace.name, 'margin': str(clearance), 'eligible': clearance >= 0})
    eligible = [slot['trace'] for slot in slots if slot['eligible']]
    measured = [Fraction(slot['margin']) for slot in slots if slot['margin'] is not None]
    return {
        **order.wire(),
        'slots': slots,
        'eligible': eligible,
        'best_margin': str(max(measured)) if measured else None,
    }


def coverage(orders, profiles):
    reports = [detail(order, profiles) for order in orders]
    usable = [trace.name for trace, reading in profiles if reading is not None]
    by_slot = {profile: [] for profile in usable}
    for report in reports:
        for profile in report['eligible']:
            by_slot[profile].append(report['name'])
    return {
        'reports': reports,
        'by_slot': by_slot,
        'unavailable': [report['name'] for report in reports if not report['eligible']],
        'jointly_available': [profile for profile, names in by_slot.items() if len(names) == len(orders)],
    }
