import numpy as np,pandas as pd
from scipy import stats
from pathlib import Path
import json
o=Path('outputs')
t=pd.read_csv('data/clean/tickets.csv').dropna(subset=['resolution_hours'])
a=pd.read_csv('data/agents.csv'); x=t.resolution_hours; v=x.to_numpy(); n=len(v)
def csv(name,rows,cols): pd.DataFrame(rows,columns=cols).to_csv(o/(name+'.csv'),index=False)
def dump(name,d): (o/(name+'.json')).write_text(json.dumps(d,indent=2))
q1,q3=x.quantile([.25,.75]); sd=x.std(ddof=0)
csv('descriptives',list(dict(n=n,mean=x.mean(),median=x.median(),std_sample=x.std(),std_population=sd,skew=x.skew(),q1=q1,q3=q3).items()),['metric','value'])
csv('outliers',[('IQR',k,int((x>q3+k*(q3-q1)).sum())) for k in [1,1.5,3]]+[('z-score',3,int((abs((x-x.mean())/sd)>3).sum()))],['method','parameter','count'])
base=t.city.value_counts(normalize=True)
samples={'srs':t.sample(400,random_state=7),'stratified':t.groupby('city',group_keys=False).sample(frac=400/n,random_state=7),'convenience':t.sort_values(['city','ticket_id']).head(400)}
csv('sampling',[(k,len(s),abs(s.resolution_hours.mean()-x.mean()),.5*(s.city.value_counts(normalize=True).reindex(base.index,fill_value=0)-base).abs().sum()) for k,s in samples.items()],['method','n','mean_error','city_tvd'])
rng=np.random.default_rng(42); means=np.array([rng.choice(v,50,replace=True).mean() for _ in range(500)])
se=sd/np.sqrt(50); es=means.std(ddof=1)
dump('clt',dict(empirical_sd_of_means=es,theoretical_se=se,ratio=es/se,skew_of_means=float(pd.Series(means).skew()),skew_of_population=x.skew()))
rows=[]
def add(i,d,z,df,p): rows.append((i,d,z,df,p,'reject_H0' if p<.05 else 'fail_to_reject_H0'))
def tadd(i,d,z,df): add(i,d,z,df,2*stats.t.sf(abs(z),df))
tadd('T1','Mean versus 24',(x.mean()-24)/(x.std()/np.sqrt(n)),n-1)
w=pd.to_datetime(t.created_at).dt.dayofweek<5; x1=x[w]; x2=x[~w]
tadd('T2','Weekday versus weekend',(x1.mean()-x2.mean())/np.sqrt(x1.var()/len(x1)+x2.var()/len(x2)),n-2)
d=a.hours_before-a.hours_after;tadd('T3','Paired before versus after',d.mean()/(d.std()/np.sqrt(len(d))),len(d)-1)
cities=['Bengaluru','Delhi','Hyderabad','Mumbai']; metro=t[t.city.isin(cities)]
groups=[metro.loc[metro.city==c,'resolution_hours'] for c in cities]; f,p=stats.f_oneway(*groups); add('T4','Four city means',f,3,p)
chi,p,df,_=stats.chi2_contingency(pd.crosstab(metro.city,metro.channel));add('T5','City versus channel',chi,df,p)
csv('hypothesis_tests',rows,['test_id','description','statistic','df','p_value','decision'])
rs=[]
for c,g in zip(cities,groups):
    m=g.mean(); e=stats.t.ppf(.975,len(g)-1)*g.std()/np.sqrt(len(g));rs.append((c,len(g),m,m-e,m+e))
csv('confidence_intervals',rs,['city','n','mean','ci_low','ci_high'])
rs=[]
for mu,size in [(24,40),(28,40),(24,160),(28,160)]:
    rng=np.random.default_rng(11); population=v-v.mean()+mu
    draws=rng.choice(population,(2000,size),replace=True)
    z=(draws.mean(axis=1)-24)/(draws.std(axis=1,ddof=1)/np.sqrt(size))
    rs.append((mu,size,float((abs(z)>stats.t.ppf(.975,size-1)).mean())))
csv('error_rates',rs,['true_mean','sample_size','rejection_rate'])
