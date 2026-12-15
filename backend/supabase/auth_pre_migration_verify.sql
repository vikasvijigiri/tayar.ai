-- Verify every original field and identity after migrations and replay.
do $$
begin
  if (select count(*) from public.attempts) <> (select count(*) from ci_evidence.history_before)
     or exists(select 1 from ci_evidence.history_before b left join public.attempts a on a.id=b.id where to_jsonb(a) is distinct from b.payload) then
    raise exception 'Pre-migration history not preserved';
  end if;
  if exists(select 1 from auth.users u where not exists(select 1 from public.user_identities i where i.provider='supabase' and i.provider_subject=u.id::text and i.app_user_id=u.id)) then
    raise exception 'Legacy user mapping not preserved';
  end if;
  if (select count(*) from public.app_users) <> 2 then raise exception 'Unexpected app user count'; end if;
end $$;
begin;
set local role service_role;
do $$
begin
  if public.link_firebase_identity('a2000000-0000-4000-8000-000000000001','ci-pre-migration-a') <> 'a2000000-0000-4000-8000-000000000001'::uuid then
    raise exception 'Incorrect linked learner';
  end if;
  if public.provision_firebase_identity('ci-pre-migration-a') <> 'a2000000-0000-4000-8000-000000000001'::uuid then
    raise exception 'Onboarding changed linked learner';
  end if;
  begin
    perform public.link_firebase_identity('b2000000-0000-4000-8000-000000000002','ci-pre-migration-a');
    raise exception 'Cross-account linking unexpectedly succeeded';
  exception when unique_violation then null;
  end;
end $$;
reset role;
do $$
begin
  if (select count(*) from public.app_users) <> 2
     or (select count(*) from public.user_identities where provider='firebase') <> 1
     or exists(select 1 from ci_evidence.history_before b left join public.attempts a on a.id=b.id where to_jsonb(a) is distinct from b.payload) then
    raise exception 'Linking changed history or created an orphan';
  end if;
end $$;
rollback;
select 'Pre-migration full-row history, stable IDs, service-role linking and collision rollback verified' as evidence;
