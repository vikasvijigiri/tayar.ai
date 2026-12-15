"""Run only against a disposable CI database, never a hosted database."""
import concurrent.futures
import subprocess
import uuid


def sql(statement):
    return subprocess.check_output(
        ["docker", "exec", "tayar-auth-test", "psql", "-U", "postgres",
         "-At", "-v", "ON_ERROR_STOP=1", "-c", statement], text=True
    ).strip()


def provision(subject):
    return sql("set role service_role; select public.provision_firebase_identity('" + subject + "');").splitlines()[-1]


def main():
    subject = "ci-" + uuid.uuid4().hex
    before = int(sql("select count(*) from public.app_users"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(provision, [subject] * 16))
    assert len(set(results)) == 1
    learner = str(uuid.UUID(results[0]))
    assert provision(subject) == learner
    assert sql("select count(*) from public.user_identities where provider='firebase' and provider_subject='" + subject + "' and app_user_id='" + learner + "'") == "1"
    assert int(sql("select count(*) from public.app_users")) == before + 1
    for role in ("anon", "authenticated"):
        assert sql("select has_function_privilege('" + role + "', 'public.provision_firebase_identity(text)', 'EXECUTE')") == "f"
    distinct = provision("ci-" + uuid.uuid4().hex)
    assert str(uuid.UUID(distinct)) != learner
    assert int(sql("select count(*) from public.app_users")) == before + 2
    for role in ("anon", "authenticated"):
        try:
            sql("set role " + role + "; select public.provision_firebase_identity('" + subject + "');")
        except subprocess.CalledProcessError:
            pass
        else:
            raise AssertionError("Unexpected RPC access: " + role)
    print("Concurrent onboarding, stable UUID, no orphan rows and RPC privileges validated")


if __name__ == "__main__":
    main()
