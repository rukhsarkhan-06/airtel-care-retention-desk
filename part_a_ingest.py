import os, time, json
import requests
from mock_api import MockTicketAPI

def fetch_all(api, per_page=50, sleep=time.sleep):
    headers={"Authorization":"Bearer "+os.environ.get("CARE_API_TOKEN","demo-key")}
    stats=dict(api_calls=0,pages_with_data=0,rate_limited_429=0,timeouts=0,simulated_wait_seconds=0)
    rows=[]; page=1; failures=0
    while True:
        stats["api_calls"]+=1
        try:
            response=api.get(page=page,per_page=per_page,headers=headers)
        except requests.exceptions.Timeout:
            stats["timeouts"]+=1; wait=2**failures
        else:
            if response.status_code==429:
                stats["rate_limited_429"]+=1
                wait=float(response.headers.get("Retry-After",2**failures))
            elif response.status_code!=200:
                raise RuntimeError(f"HTTP {response.status_code}")
            else:
                batch=response.json()
                if not batch: break
                rows.extend(batch); stats["pages_with_data"]+=1
                page+=1; failures=0; continue
        failures+=1
        if failures>=5: raise RuntimeError("Retry limit")
        sleep(wait); stats["simulated_wait_seconds"]+=wait
    unique={}
    for row in rows: unique.setdefault(row["ticket_id"],row)
    stats.update(raw_rows_fetched=len(rows),unique_tickets=len(unique),duplicates_removed=len(rows)-len(unique))
    return list(unique.values()),stats

def main():
    class NoAuth(MockTicketAPI):
        def get(self, page=1, per_page=50, headers=None):
            return super().get(page,per_page,None)
    rows,stats=fetch_all(MockTicketAPI(),sleep=lambda s:None)
    api=NoAuth()
    try: fetch_all(api,sleep=lambda s:None)
    except RuntimeError as e:
        stats.update(auth_failure_status=int(str(e).split()[-1]),auth_failure_retried=api.calls>1)
    with open("outputs/ingest_report.json","w") as f: json.dump(stats,f,indent=2)
    return rows

if __name__=="__main__": main()
