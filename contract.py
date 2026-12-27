import json
CONTRACT={'reasoning':{'type':'str'},'customer_name':{'type':'str','nullable':True},'product':{'type':'str','nullable':True},'issue_type':{'type':'str','allowed':['billing','technical','cancellation','other']},'urgency':{'type':'str','allowed':['urgent','normal','low']},'refund_requested':{'type':'bool'},'amount_inr':{'type':'number','nullable':True}}
def clean_for_prompt(text): return ' '.join(text.replace('!','').split())
def build_prompt(text,feedback=''):
    return 'Write only valid JSON following this contract\n'+json.dumps(CONTRACT)+('\n'+feedback if feedback else '')+'\nMESSAGE: '+text
def parse(raw):
    obj=json.loads(raw)
    if not isinstance(obj,dict): raise ValueError('not an object')
    return obj
def check(obj):
    errors=[]
    for k,rule in CONTRACT.items():
        if k not in obj: errors.append(k+' missing');continue
        v=obj[k]
        if v is None and rule.get('nullable'): continue
        typ=rule['type']; ok=(type(v) is str if typ=='str' else type(v) is bool if typ=='bool' else type(v) in (int,float))
        if not ok:errors.append(k+' wrong type')
        elif 'allowed' in rule and v not in rule['allowed']:errors.append(k+' invalid value')
    return errors
