from pathlib import Path
import json,pandas as pd
from contract import clean_for_prompt,build_prompt,parse,check
from mock_llm import mock_extract
O=Path('outputs')
def extract(ticket_id,text,max_attempts):
    feedback=''; chars=0
    for attempt in range(1,max_attempts+1):
        prompt=build_prompt(text,feedback);chars+=len(prompt)
        try: obj=parse(mock_extract(prompt,ticket_id,attempt))
        except ValueError as e: reason='parse'; feedback='Your previous response was invalid: '+str(e); continue
        errors=check(obj)
        if errors: reason='validation';feedback='Your previous response was invalid: '+', '.join(errors);continue
        return (ticket_id,'accepted',attempt,'',obj['issue_type'],obj['urgency']),chars
    return (ticket_id,'rejected',max_attempts,reason,'',''),chars
def main():
    t=pd.read_csv('data/clean/tickets.csv').sort_values('ticket_id').head(300); rows=[]; before=t.text.str.len().sum();t['clean_text']=t.text.map(clean_for_prompt);after=t.clean_text.str.len().sum()
    for m in [1,2,3]:
        results=[]; chars=0
        for r in t.itertuples():
            result,c=extract(r.ticket_id,r.clean_text,m);results.append(result);chars+=c
        df=pd.DataFrame(results,columns='ticket_id status attempts failure_reason issue_type urgency'.split());accepted=(df.status=='accepted').sum()
        rows.append((m,accepted,len(df)-accepted,df.attempts.mean(),chars))
        if m==2:
            df.to_csv(O/'extraction_results.csv',index=False)
            a=df[df.status=='accepted'].merge(t,on='ticket_id');mapped=a.category.replace({'router':'technical','roaming':'technical','sim':'technical'})
            (O/'extraction_quality.json').write_text(json.dumps(dict(accepted=int(accepted),issue_type_agreement=(a.issue_type==mapped).mean()),indent=2))
    pd.DataFrame(rows,columns='max_attempts accepted rejected mean_attempts prompt_chars'.split()).to_csv(O/'extraction_tradeoff.csv',index=False)
    (O/'prompt_cleaning.json').write_text(json.dumps(dict(chars_before=int(before),chars_after=int(after),reduction_pct=100*(before-after)/before),indent=2))
if __name__=='__main__':main()
