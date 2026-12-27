SCHEMA = {
    "subscriber_id": {"type": "str", "required": True},
    "plan_id": {"type": "str", "required": True, "allowed": ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]},
    "contract": {"type": "str", "required": True, "allowed": ["month-to-month", "one-year", "two-year"]},
    "tenure_months": {"type": "int", "required": True, "min": 1, "max": 72},
    "monthly_charges_inr": {"type": "float", "required": True, "min": 1, "max": 3000},
    "support_calls_30d": {"type": "int", "required": True, "min": 0, "max": 20},
    "autopay": {"type": "str", "required": True, "allowed": ["Yes", "No"]},
}
def safe_int(s):
    try: return int(s)
    except (ValueError,TypeError): return None
def safe_float(s):
    try: return float(s)
    except (ValueError,TypeError): return None
def validate_record(record,schema=SCHEMA):
    errors=[]
    for field,r in schema.items():
        val=record.get(field)
        if val is None or str(val).strip() in ('','NA','null','None'):
            if r.get('required'): errors.append((field,'required'))
            continue
        v={'int':safe_int,'float':safe_float,'str':str}[r['type']](val)
        if v is None: errors.append((field,'type')); continue
        for rule,bad in [('min','min' in r and v<r['min']),('max','max' in r and v>r['max']),('allowed','allowed' in r and v not in r['allowed'])]:
            if bad: errors.append((field,rule))
    return errors
