from decimal import Decimal

from .models import EstimateOption

LOW, HIGH = Decimal('0.85'), Decimal('1.25')


def _round(x):
    x = Decimal(x)
    return int((x / 10).quantize(Decimal('1')) * 10) if x >= 100 else int(x)


def options():
    rows = EstimateOption.objects.filter(active=True)
    return {'types': [o for o in rows if o.kind == o.TYPE], 'features': [o for o in rows if o.kind == o.FEATURE],
            'speeds': [o for o in rows if o.kind == o.SPEED]}


def compute(type_id, feature_ids, speed_id):
    """Price and time range for the picked options. Returns None if the picks are not valid."""
    opts = options()
    by_id = lambda lst, pk: next((o for o in lst if str(o.pk) == str(pk)), None)  # noqa: E731
    kind = by_id(opts['types'], type_id)
    if not kind:
        return None
    feats = [o for o in opts['features'] if str(o.pk) in {str(i) for i in feature_ids}]
    if speed_id in (None, '', 0, '0'):
        speed = opts['speeds'][0] if opts['speeds'] else None   # no choice sent: the first (normal) speed
    else:
        speed = by_id(opts['speeds'], speed_id)
        if not speed:
            return None
    mult = speed.multiplier if speed else Decimal('1.00')
    total = (kind.price + sum(f.price for f in feats)) * mult
    days = kind.days + sum(f.days for f in feats)
    if speed and speed.multiplier > 1:
        days = max(1, int(days / float(speed.multiplier)))
    return {'low': _round(total * LOW), 'high': _round(total * HIGH), 'days': days,
            'labels': [kind.label] + [f.label for f in feats] + ([speed.label] if speed else [])}
