"""Session-only simulated readings with original units and full precision."""
import re, math
from conditional import numeric
from sensors import Reading


def numeric_examples(examples):
    return {k:v for k,v in examples.items() if numeric(v) is not None}


def override(examples, key, text, unavailable=False):
    original=numeric_examples(examples)[key]
    match=re.fullmatch(r'[+-]?\d+(?:\.\d+)?\s*(.*)',str(original))
    unit=match.group(1) if match else ''
    value=None
    if not unavailable:
        try:value=float(str(text).strip().replace(',','.'))
        except (ValueError,OverflowError):pass
        if value is not None and not math.isfinite(value):value=None
    # Only a number may be entered; no change of unit.
    if not unavailable and (value is None or not re.fullmatch(r'[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)',str(text).strip())):
        raise ValueError('Informe um número válido na unidade indicada.')
    return Reading(value,unit,'Simulação manual')
