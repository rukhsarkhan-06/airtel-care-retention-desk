import json
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.model_selection import train_test_split,StratifiedKFold,cross_validate,cross_val_predict
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier,GradientBoostingClassifier
from sklearn.metrics import accuracy_score,precision_score,recall_score,f1_score,roc_auc_score
from imblearn.over_sampling import SMOTE
O=Path('outputs')
def csv(name,rows,cols): pd.DataFrame(rows,columns=cols).to_csv(O/(name+'.csv'),index=False)
def dump(name,d): (O/(name+'.json')).write_text(json.dumps(d,indent=2,default=lambda x:x.item()))
df=pd.read_csv(O/'subscriber_features.csv'); y=df.churned
num='tenure_months monthly_charges_inr support_calls_30d autopay tickets_90d avg_resolution_hours high_priority_tickets usage_change_pct usage_3m_avg_gb'.split()
df[['tickets_90d','high_priority_tickets']]=df[['tickets_90d','high_priority_tickets']].fillna(0)
X=pd.get_dummies(df[num+['line','contract']],columns=['line','contract'],drop_first=True).astype(float)
tr,te,yt,ye=train_test_split(X,y,test_size=.2,random_state=42,stratify=y)
cv=StratifiedKFold(5,shuffle=True,random_state=42)
def lr(**kwargs): return LogisticRegression(random_state=42,max_iter=1000,**kwargs)
def pipe(model): return make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),model)
base=dict(train_rows=len(tr),test_rows=len(te),train_churners=yt.sum(),test_churners=ye.sum(),lazy_accuracy=(ye==0).mean(),lazy_recall=0)
leaks=pd.DataFrame({'retention_offer_declined':df.retention_offer_declined,'cancellation_reason':df.cancellation_reason.fillna('').ne('').astype(int)})
scan=[]
for c in num+list(leaks):
    v=leaks[c] if c in leaks else df[c].fillna(df[c].median())
    a=roc_auc_score(y,v); a=max(a,1-a); scan.append((c,a,a>=.9))
csv('leakage_scan',scan,['feature','single_feature_auc','flagged'])
plain=pipe(lr()).fit(tr,yt); rows=[]
for name,m,xx in [('clean',plain,te),('with_leaks',pipe(lr()).fit(tr.join(leaks),yt),te.join(leaks))]:
    co=np.sort(abs(m[-1].coef_[0])); rows.append((name,roc_auc_score(ye,m.predict_proba(xx)[:,1]),co[-1],np.median(co[:-1])))
csv('leakage_model_comparison',rows,['variant','test_auc','largest_abs_coefficient','median_abs_other_coefficients'])
models={'lr':lr()}
for k in [3,5,7,9,11]: models[f'knn_k{k}']=KNeighborsClassifier(n_neighbors=k)
models['knn_k7_manhattan']=KNeighborsClassifier(n_neighbors=7,p=1)
models.update(dt_entropy=DecisionTreeClassifier(criterion='entropy',random_state=42),dt_gini=DecisionTreeClassifier(random_state=42),dt_entropy_d4=DecisionTreeClassifier(criterion='entropy',max_depth=4,random_state=42))
for n in [10,20,50,100]: models[f'rf_{n}']=RandomForestClassifier(n_estimators=n,random_state=42)
for r in [.1,.5]: models[f'gb_lr{r}']=GradientBoostingClassifier(learning_rate=r,max_depth=3,n_estimators=100,random_state=42)
rows=[]
for name,m in models.items():
    r=cross_validate(pipe(m),tr,yt,cv=cv,scoring=['f1','roc_auc','accuracy'],return_train_score=True)
    a=r['test_roc_auc']; f=r['test_f1']; sd=a.std(ddof=1)
    rows.append((name,f.mean(),f.std(ddof=1),a.mean(),sd,a.mean()-2*sd,a.mean()+2*sd,r['test_accuracy'].mean(),r['train_accuracy'].mean(),r['fit_time'].mean()))
    print(name,flush=True)
csv('model_comparison',rows,'model cv_f1_mean cv_f1_std cv_auc_mean cv_auc_std cv_auc_low cv_auc_high cv_accuracy_mean train_accuracy_mean fit_seconds_mean'.split())
pre=make_pipeline(SimpleImputer(strategy='median'),StandardScaler()).fit(tr)
xt=pre.transform(tr); xe=pre.transform(te); smx,smy=SMOTE(random_state=42).fit_resample(xt,yt)
base.update(smote_train_rows=len(smx),smote_train_churners=smy.sum());dump('split_and_baseline',base)
prob=plain.predict_proba(te)[:,1]
balanced=pipe(lr(class_weight='balanced')).fit(tr,yt).predict_proba(te)[:,1]
sm=lr().fit(smx,smy).predict_proba(xe)[:,1]
def metrics(y,p):
    pred=p>=.5
    return accuracy_score(y,pred),precision_score(y,pred,zero_division=0),recall_score(y,pred),f1_score(y,pred),roc_auc_score(y,p)
csv('imbalance_comparison',[(n,*metrics(ye,p)) for n,p in [('none',prob),('class_weight_balanced',balanced),('smote',sm)]],'strategy accuracy precision recall f1 roc_auc'.split())
rows=[]
for th in np.round(np.arange(.10,.71,.05),2):
    z=prob>=th; tp=int((z&(ye==1)).sum());fp=int((z&(ye==0)).sum());fn=int((~z&(ye==1)).sum()); net=tp*.35*4800-(tp+fp)*500
    rows.append((th,tp,fp,fn,precision_score(ye,z,zero_division=0),recall_score(ye,z),f1_score(ye,z),net))
cols='threshold tp fp fn precision recall f1 net_value_inr'.split();csv('threshold_table',rows,cols)
tab=pd.DataFrame(rows,columns=cols); best=tab.loc[tab.net_value_inr.idxmax()]; fbest=tab.loc[tab.f1.round(12).idxmax()];th=float(best.threshold)
dump('chosen_threshold',dict(threshold=th,net_value_inr=best.net_value_inr,f1_optimal_threshold=fbest.threshold,net_value_at_f1_optimal_inr=fbest.net_value_inr))
csv('lr_coefficients',zip(X.columns,plain[-1].coef_[0]),['feature','coefficient'])
p=cross_val_predict(pipe(lr()),X,y,cv=cv,method='predict_proba')[:,1]; band=np.where(p>=th,'High',np.where(p>=th/2,'Medium','Low'))
score=pd.DataFrame(dict(subscriber_id=df.subscriber_id,churn_probability=p.round(4),risk_band=band));score.to_csv(O/'churn_scores.csv',index=False)
dump('churn_scores_summary',dict(oof_roc_auc=roc_auc_score(y,p),threshold=th,rows_per_band=score.risk_band.value_counts().to_dict(),churn_rate_per_band=pd.DataFrame(dict(band=band,y=y)).groupby('band').y.mean().to_dict()))
