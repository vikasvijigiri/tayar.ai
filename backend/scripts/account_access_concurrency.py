"""Disposable CI PostgreSQL only. Verify both lock orderings with independent connections."""
import concurrent.futures
import time

import psycopg

DSN = "postgresql://postgres:ci-only@127.0.0.1:55433/postgres"


def wait_for_block(observer, pid):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if observer.execute("select cardinality(pg_blocking_pids(%s))", (pid,)).fetchone()[0] > 0:
            return
        time.sleep(0.05)
    raise AssertionError("Expected transaction never blocked on learner row")


def run():
    with psycopg.connect(DSN, autocommit=True) as observer:
        question = observer.execute("select id from public.questions limit 1").fetchone()[0]
        for suspend_first in (True, False):
            learner = observer.execute("insert into public.app_users default values returning id").fetchone()[0]
            with psycopg.connect(DSN) as first, psycopg.connect(DSN) as second:
                for conn in (first, second):
                    conn.execute("set local role service_role")
                    conn.execute("set local statement_timeout='15s'")
                pid = second.info.backend_pid

                def write(conn):
                    conn.execute("insert into public.attempts(user_id,question_id,is_correct,elapsed_ms,answer_given) values(%s,%s,true,1000,'A')", (learner, question))

                def suspend(conn):
                    conn.execute("select public.transition_learner_access(%s,0,'suspended')", (learner,))

                if suspend_first:
                    suspend(first)
                else:
                    write(first)

                def contender():
                    try:
                        if suspend_first:
                            write(second)
                        else:
                            suspend(second)
                        second.commit()
                        return "committed"
                    except psycopg.Error as exc:
                        second.rollback()
                        return exc.sqlstate

                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(contender)
                    try:
                        wait_for_block(observer, pid)
                        first.commit()
                    except BaseException:
                        first.rollback()
                        raise
                    assert future.result(timeout=20) == ("PT403" if suspend_first else "committed")
            assert observer.execute("select access_state,access_version from public.app_users where id=%s", (learner,)).fetchone() == ("suspended", 1)
            assert observer.execute("select count(*) from public.attempts where user_id=%s", (learner,)).fetchone()[0] == (0 if suspend_first else 1)
        print("Concurrent access transition and attempt write: both lock orders verified; persisted rows match serialized order.")


if __name__ == "__main__":
    run()
