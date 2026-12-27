# SQLite rounds halves away from zero; pandas rounds ties to even.
import sqlite3,time,re,shutil
from pathlib import Path
import numpy as np,pandas as pd
import duckdb
con=sqlite3.connect('data/care.db'); con.execute('PRAGMA foreign_keys=ON')
parts=re.split(r'^-- name: (\w+)\s*$',Path('queries.sql').read_text(),flags=re.M)
queries=dict(zip(parts[1::2],parts[2::2]))
s=pd.read_sql('SELECT * FROM subscribers',con); p=pd.read_sql('SELECT * FROM plans',con); t=pd.read_sql('SELECT * FROM tickets',con); u=pd.read_sql('SELECT * FROM monthly_usage',con)
def q02():
    x=s.merge(p,on='plan_id').groupby('plan_id').agg(subscribers=('subscriber_id','size'),avg_charges_inr=('monthly_charges_inr','mean'),churn_rate_pct=('churned','mean')).reset_index()
    x.churn_rate_pct*=100; return x
def q03():
    return p[['plan_id','plan_name']].merge(s.groupby('plan_id').size().rename('subscribers'),on='plan_id',how='left').fillna(0)
def q05():
    a=set(t.loc[t.category=='billing','subscriber_id']); b=set(t.loc[t.category=='router','subscriber_id'])
    return pd.DataFrame([[len(a)+len(b),len(a|b),len(a&b),len(a-b)]],columns=['n_union_all','n_union','n_intersect','n_billing_only'])
def q07():
    x=s.sort_values(['city','monthly_charges_inr','subscriber_id'],ascending=[True,False,True]).copy()
    g=x.groupby('city').monthly_charges_inr
    x['row_num']=x.groupby('city').cumcount()+1; x['rnk']=g.rank(method='min',ascending=False); x['dense_rnk']=g.rank(method='dense',ascending=False); x['city_avg_charges_inr']=g.transform('mean')
    return x.loc[x.row_num<=3,['city','subscriber_id','monthly_charges_inr','row_num','rnk','dense_rnk','city_avg_charges_inr']]
def q08():
    x=u.sort_values(['subscriber_id','month']).copy(); g=x.groupby('subscriber_id').data_gb
    x['usage_oct_gb']=x.data_gb; x['usage_sep_gb']=g.shift()
    x['usage_change_pct']=(100*(x.data_gb-x.usage_sep_gb)/x.usage_sep_gb).round(2)
    x['usage_3m_avg_gb']=g.transform(lambda a:a.rolling(3,min_periods=1).mean()).round(2)
    return x.loc[x.month=='2026-10',['subscriber_id','usage_oct_gb','usage_sep_gb','usage_change_pct','usage_3m_avg_gb']]
fn={n:f for n,f in zip(['q02','q03','q05','q07','q08'],[q02,q03,q05,q07,q08])}
names={k[:3]:k for k in queries}
def compare(a,b):
    if list(a)!=list(b) or len(a)!=len(b): return False
    for c in a:
        if pd.api.types.is_numeric_dtype(a[c]):
            if not np.allclose(a[c],b[c],atol=.01+1e-9,rtol=0,equal_nan=True): return False
        elif list(a[c])!=list(b[c]): return False
    return True
rows=[]; timing=[]
for n,f in fn.items():
    name=names[n]; start=time.perf_counter(); a=pd.read_sql_query(queries[name],con); dt=time.perf_counter()-start
    start=time.perf_counter(); b=f(); pt=time.perf_counter()-start
    rows.append((n,'pandas',len(a),len(b),compare(a,b)))
    if n in ['q07','q08']:
        subscribers=s; monthly_usage=u
        start=time.perf_counter(); d=duckdb.sql(queries[name]).df(); dd=time.perf_counter()-start
        timing.extend([('SQLite',n,dt),('pandas',n,pt),('DuckDB',n,dd)])
        if n=='q07': rows.append((n,'duckdb',len(a),len(d),compare(a,d)))
pd.DataFrame(rows,columns=['query','engine','rows_sql','rows_other','match']).to_csv('outputs/sql_pandas_reconciliation.csv',index=False)
pd.DataFrame(timing,columns=['engine','query','seconds']).to_csv('outputs/engine_comparison.csv',index=False)
sql=re.sub(r'LIMIT 10 OFFSET 5;','',queries[names['q01']])
Path('outputs/q01_unpaged_rows.txt').write_text(str(len(pd.read_sql_query(sql,con)))+'\n')
shutil.copyfile('outputs/sql_q09_features.csv','outputs/subscriber_features.csv')
