import json,pandas as pd
from pathlib import Path
o=Path('outputs');f=pd.read_csv(o/'subscriber_features.csv');t=pd.read_csv('data/clean/tickets.csv');s=pd.read_csv(o/'churn_scores.csv');e=pd.read_csv(o/'extraction_results.csv')
d=e[e.status=='accepted'].merge(t[['ticket_id','subscriber_id','created_at']],on='ticket_id').merge(s,on='subscriber_id').merge(f[['subscriber_id','churned']],on='subscriber_id')
d['u']=d.urgency.map({'urgent':0,'normal':1,'low':2});d['r']=d.risk_band.map({'High':0,'Medium':1,'Low':2})
a=d.sort_values(['u','created_at','ticket_id']).head(25);b=d.sort_values(['u','r','created_at','ticket_id']).head(25)
b['ticket_id subscriber_id urgency issue_type risk_band churn_probability'.split()].to_csv(o/'priority_queue.csv',index=False)
aa=a.drop_duplicates('subscriber_id');bb=b.drop_duplicates('subscriber_id');base=f.churned.mean()
(o/'queue_evaluation.json').write_text(json.dumps(dict(base_churn_rate=base,urgency_only_distinct_subscribers=len(aa),urgency_only_churn_rate=aa.churned.mean(),risk_aware_distinct_subscribers=len(bb),risk_aware_churn_rate=bb.churned.mean(),risk_aware_lift=bb.churned.mean()/base,urgency_only_low_band_tickets=int((a.risk_band=='Low').sum())),indent=2))
