"""Bounded operations for the expression interpreter."""
import math
from fractions import Fraction

LIMIT = 1000
MAGNITUDE = 1000000


def checked(value):
    if type(value) is int or isinstance(value, Fraction):
        if abs(value) > MAGNITUDE or (isinstance(value, Fraction) and value.denominator > MAGNITUDE):
            raise ValueError('Sayı sınırı')
    elif type(value) is bool:
        pass
    elif isinstance(value, (set, frozenset, list, tuple, range)):
        if len(value) > LIMIT:
            raise ValueError('Koleksiyon sınırı')
        for item in value:
            if type(item) is not int or abs(item) > MAGNITUDE:
                raise ValueError('Koleksiyon elemanı geçersiz')
    else:
        raise ValueError('Tür desteklenmiyor')
    return value


def call(name, args):
    if name == 'range':
        if not 1 <= len(args) <= 3 or any(type(x) is not int for x in args):
            raise ValueError('range argümanı')
        return checked(range(*args))
    if name in ('set', 'frozenset', 'sorted'):
        if len(args) > 1 or (args and not isinstance(args[0], (list, tuple, set, frozenset, range))):
            raise ValueError('Koleksiyon argümanı')
        return checked({'set': set, 'frozenset': frozenset, 'sorted': sorted}[name](*args))
    if name in ('len', 'sum', 'min', 'max'):
        if len(args) != 1 or not isinstance(args[0], (list, tuple, set, frozenset, range)):
            raise ValueError('Koleksiyon argümanı')
        return checked({'len': len, 'sum': sum, 'min': min, 'max': max}[name](args[0]))
    if name in ('comb', 'factorial', 'gcd', 'lcm'):
        if any(type(x) is not int or abs(x) > 1000 for x in args):
            raise ValueError('Fonksiyon argümanı')
        if name == 'factorial' and (len(args) != 1 or not 0 <= args[0] <= 9):
            raise ValueError('Faktöriyel sınırı')
        if name == 'comb' and (len(args) != 2 or not 0 <= args[1] <= args[0] <= 1000):
            raise ValueError('Kombinasyon sınırı')
        return checked(getattr(math, name)(*args))
    raise ValueError('İzin verilmeyen fonksiyon')
