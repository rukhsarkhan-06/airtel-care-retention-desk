from pathlib import Path
import sqlite3,pandas as pd
p=Path('data/care.db'); p.unlink(missing_ok=True)
con=sqlite3.connect(p); con.execute('PRAGMA foreign_keys = ON')
con.executescript(Path('schema.sql').read_text())
for name in ['plans','agents','subscribers','tickets','monthly_usage']:
    path=Path('data')/('' if name in ['plans','agents'] else 'clean')/(name+'.csv')
    df=pd.read_csv(path,dtype={'phone':str})
    if name=='subscribers':
        df=df[[c for c in df if c in [r[1] for r in con.execute('PRAGMA table_info(subscribers)')]]]
        df['autopay']=df.autopay.map({'Yes':1,'No':0})
    df.to_sql(name,con,if_exists='append',index=False)
con.commit()
pd.DataFrame([(n,con.execute(f'SELECT COUNT(*) FROM {n}').fetchone()[0]) for n in ['plans','subscribers','agents','tickets','monthly_usage']],columns=['table','rows']).to_csv('outputs/db_counts.csv',index=False)
cols=[x[1] for x in con.execute('PRAGMA table_info(subscribers)')]
row=dict(zip(cols,con.execute("SELECT * FROM subscribers WHERE subscriber_id='S0001'").fetchone()))
def insert(table,r):
    con.execute(f"INSERT INTO {table} ({','.join(r)}) VALUES ({','.join('?' for _ in r)})",list(r.values()))
tests=[]
for name,table,r in [
    ('fk_unknown_plan','subscribers',dict(row,subscriber_id='X1',phone='1111111111',plan_id='P99')),
    ('pk_duplicate','subscribers',dict(row,phone='1111111111')),
    ('unique_phone','subscribers',dict(row,subscriber_id='X1')),
    ('not_null_name','subscribers',dict(row,subscriber_id='X1',phone='1111111111',name=None)),
    ('fk_unknown_subscriber','tickets',dict(zip([c[1] for c in con.execute('PRAGMA table_info(tickets)')],con.execute('SELECT * FROM tickets LIMIT 1').fetchone()))|{'ticket_id':'X1','subscriber_id':'S9999'})]:
    try: insert(table,r); tests.append((name,False,''))
    except sqlite3.IntegrityError as e: tests.append((name,True,str(e)))
    finally: con.rollback()
r=dict(row,subscriber_id='X1',phone='1111111111'); r.pop('country'); r.pop('support_calls_30d'); insert('subscribers',r)
country,calls=con.execute("SELECT country,support_calls_30d FROM subscribers WHERE subscriber_id='X1'").fetchone()
tests.append(('defaults',False,f'country={country};support_calls_30d={calls}')); con.rollback()
pd.DataFrame(tests,columns=['test','raised','message']).to_csv('outputs/constraint_tests.csv',index=False)
con.close()
