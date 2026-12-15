"""Concurrent deletion requests against disposable CI database only."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg

DSN = "postgresql://postgres:ci-only@127.0.0.1:55433/postgres"


def main():
    with psycopg.connect(DSN, autocommit=True) as observer:
        learner = observer.execute("insert into public.app_users default values returning id").fetchone()[0]
        def request(_):
            with psycopg.connect(DSN) as conn:
                conn.execute("set local role service_role")
                conn.execute("set local statement_timeout='15s'")
                return conn.execute("select public.request_account_deletion(%s,%s)",(learner,uuid4())).fetchone()[0]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(request,range(16)))
        assert all(item==results[0] for item in results)
        assert results[0]["status"]=="pending"
        assert observer.execute("select count(*) from public.account_deletion_requests where user_id=%s",(learner,)).fetchone()[0]==1
        assert observer.execute("select access_state,access_version from public.app_users where id=%s",(learner,)).fetchone()==("deletion_pending",1)
        print("Concurrent distinct-key deletion requests: one receipt, one state transition verified.")


if __name__=="__main__":
    main()
