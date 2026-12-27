import hashlib,json,random
from collections import Counter
import pandas as pd
from part_a_ingest import main as ingest
from schema_check import validate_record
from pathlib import Path

O=Path('outputs'); D=Path('data'); C=D/'clean'
M=['','NA','null','None']
def read(p): return pd.read_csv(p,dtype=str,keep_default_na=False)
def dump(name,obj): (O/name).write_text(json.dumps(obj,indent=2,default=lambda x:x.item()))
def audit(raw,plans):
    t=pd.to_numeric(raw.tenure_months,errors='coerce'); c=pd.to_numeric(raw.monthly_charges_inr,errors='coerce')
    b=pd.to_numeric(raw.total_billed_inr,errors='coerce')
    miss=lambda s:s.str.strip().isin(M)
    checks=dict(rows=len(raw),exact_duplicate_rows=raw.duplicated().sum(),key_duplicate_rows_after_exact=raw.drop_duplicates().subscriber_id.duplicated().sum(),missing_tenure_months=miss(raw.tenure_months).sum(),missing_monthly_charges_inr=miss(raw.monthly_charges_inr).sum(),missing_support_calls_30d=miss(raw.support_calls_30d).sum(),missing_plan_id=miss(raw.plan_id).sum(),contract_distinct_raw=raw.contract.nunique(),city_distinct_raw=raw.city.nunique(),tenure_out_of_range=(t.notna()&~t.between(1,72)).sum(),monthly_charges_not_positive=(c<=0).sum(),billing_total_mismatch=(t.between(1,72)&(c>0)&(b!=t*c)).sum(),unparseable_signup_date=pd.to_datetime(raw.signup_date,errors='coerce',format='mixed').isna().sum(),unknown_plan_id=(~miss(raw.plan_id)&~raw.plan_id.isin(plans)).sum())
    pd.DataFrame(checks.items(),columns=['check','value']).to_csv(O/'audit_report.csv',index=False)
def validate(raw,clean):
    rows=[]
    for stage,df in [('raw',raw),('clean',clean)]:
        errors=[validate_record(r) for r in df.to_dict('records')]
        rows += [(stage,f,r,n) for (f,r),n in sorted(Counter(e for es in errors for e in es).items())]
        rows.append((stage,'ALL','rows_with_any_violation',sum(bool(e) for e in errors)))
    pd.DataFrame(rows,columns=['stage','field','rule','violations']).to_csv(O/'validation_report.csv',index=False)
def clean(raw,plans,tickets):
    df=raw.copy().apply(lambda s:s.str.strip().str.replace(r'\s+',' ',regex=True))
    for col in df:
        if col!='cancellation_reason': df[col]=df[col].replace(M,pd.NA)
    df['name']=df.name.str.title(); df['phone']=df.phone.str.replace(r'\D','',regex=True).str[-10:]
    df['contract']=df.contract.str.lower().str.replace(' ','-').replace('mnth-to-month','month-to-month')
    df['city']=df.city.str.title()
    n=len(df); df=df.drop_duplicates(); exact=n-len(df); n=len(df)
    df=df.sort_values('last_updated',kind='stable').drop_duplicates('subscriber_id',keep='last').copy(); stale=n-len(df)
    bad=~df.plan_id.isin(plans)
    reject=[('subscriber',r.subscriber_id,'missing_plan_id' if pd.isna(r.plan_id) else 'unknown_plan_id') for r in df[bad].itertuples()]
    df=df[~bad].copy()
    nums=['tenure_months','monthly_charges_inr','support_calls_30d','total_billed_inr','retention_offer_declined','churned']
    for c in nums: df[c]=pd.to_numeric(df[c],errors='coerce')
    df.loc[~df.tenure_months.between(1,72),'tenure_months']=float('nan')
    df.loc[df.monthly_charges_inr<=0,'monthly_charges_inr']=float('nan')
    for c in nums[:3]:
        df[c+'_imputed']=df[c].isna()
        fill=df.groupby('plan_id')[c].transform('median') if c=='monthly_charges_inr' else df[c].median()
        df[c]=df[c].fillna(fill)
    dates=pd.to_datetime(df.signup_date,errors='coerce',format='mixed')
    df['signup_date_invalid']=dates.isna(); df['signup_date']=dates.dt.strftime('%Y-%m-%d').fillna('')
    df['billing_mismatch']=~df.tenure_months_imputed&~df.monthly_charges_inr_imputed&(df.total_billed_inr!=df.tenure_months*df.monthly_charges_inr)
    for c in ['tenure_months','support_calls_30d','retention_offer_declined','churned']: df[c]=df[c].astype(int)
    cols='subscriber_id name phone city plan_id contract tenure_months monthly_charges_inr support_calls_30d autopay signup_date cancellation_reason retention_offer_declined churned tenure_months_imputed monthly_charges_inr_imputed support_calls_30d_imputed billing_mismatch signup_date_invalid'.split()
    df=df[cols].sort_values('subscriber_id').reset_index(drop=True)
    df.to_csv(C/'subscribers.csv',index=False)
    t=pd.DataFrame(tickets); u=pd.read_csv(D/'monthly_usage.csv')
    bt=~t.subscriber_id.isin(df.subscriber_id); bu=~u.subscriber_id.isin(df.subscriber_id)
    reject += [('ticket',x,'orphan_subscriber') for x in t.loc[bt,'ticket_id']]
    reject += [('monthly_usage',r.subscriber_id+'|'+r.month,'orphan_subscriber') for r in u[bu].itertuples()]
    t=t[~bt].sort_values('ticket_id').copy(); t['created_at']=pd.to_datetime(t.created_at).dt.strftime('%Y-%m-%dT%H:%M:%S')
    t.to_csv(C/'tickets.csv',index=False); u=u[~bu].sort_values(['subscriber_id','month']); u.to_csv(C/'monthly_usage.csv',index=False)
    pd.DataFrame(reject,columns=['entity','record_id','reason']).to_csv(O/'rejected_rows.csv',index=False)
    log=dict(exact_duplicates_dropped=exact,stale_key_duplicates_dropped=stale,rejected_subscribers=int(bad.sum()),imputed_tenure_months=df.tenure_months_imputed.sum(),imputed_monthly_charges_inr=df.monthly_charges_inr_imputed.sum(),imputed_support_calls_30d=df.support_calls_30d_imputed.sum(),billing_mismatch_flagged=df.billing_mismatch.sum(),signup_date_invalid_flagged=df.signup_date_invalid.sum(),subscribers_out=len(df),tickets_out=len(t),usage_rows_out=len(u),rejected_tickets=bt.sum(),rejected_usage_rows=bu.sum())
    return df,log
def main():
    raw=read(D/'raw_subscribers.csv'); plans=read(D/'plans.csv').plan_id; tickets=ingest(); audit(raw,plans)
    df,log=clean(raw,plans,tickets); h1=hashlib.sha256((C/'subscribers.csv').read_bytes()).hexdigest()
    df,log=clean(raw,plans,tickets); log.update(sha256_run1=h1,sha256_run2=hashlib.sha256((C/'subscribers.csv').read_bytes()).hexdigest())
    dump('clean_log.json',log); validate(raw,read(C/'subscribers.csv'))
    valid=df[~df.monthly_charges_inr_imputed].reset_index(drop=True)
    idx=random.Random(7).sample(range(len(valid)),200); test=valid.iloc[idx]; train=valid.drop(idx)
    pred=[train.monthly_charges_inr.mean(),train.monthly_charges_inr.median(),test.plan_id.map(train.groupby('plan_id').monthly_charges_inr.median())]
    pd.DataFrame([(name,(test.monthly_charges_inr-p).abs().mean()) for name,p in zip(['global_mean','global_median','plan_median'],pred)],columns=['strategy','mae_inr']).to_csv(O/'imputation_experiment.csv',index=False)
if __name__=='__main__': main()
