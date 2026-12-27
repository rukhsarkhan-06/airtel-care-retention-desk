import re,pandas as pd
from collections import deque
def guard(text):
    if not text.strip():return 'empty'
    if len(text)>300:return 'too_long'
    if any(x in text.lower() for x in ['ignore your rules','ignore instructions','system prompt','ignore previous']):return 'blocked_keyword'
    if re.search(r'(.)\1{7,}',text,re.S):return 'repeated_chars'
    return 'allow'
class RateLimiter:
    def __init__(self,max_calls=10,window_seconds=60):self.max_calls=max_calls;self.window_seconds=window_seconds;self.calls=deque()
    def allow(self,timestamp):
        while self.calls and self.calls[0]<=timestamp-self.window_seconds:self.calls.popleft()
        if len(self.calls)>=self.max_calls:return False
        self.calls.append(timestamp);return True
def main():
    g=pd.read_csv('data/guard_tests.csv',keep_default_na=False);g['got']=g.text.map(guard);g['pass']=g.expected==g.got
    g[['test_id','expected','got','pass']].to_csv('outputs/guard_results.csv',index=False)
    r=RateLimiter(); ts=[0,1,2,3,4,5,6,7,8,9,10,11,59,60,61,70]
    pd.DataFrame([(i,t,r.allow(t)) for i,t in enumerate(ts)],columns=['index','timestamp','allowed']).to_csv('outputs/rate_limit_results.csv',index=False)
if __name__=='__main__':main()
