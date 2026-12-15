-- Verify corrective constraints and actual rejection, using disposable data.
begin;
do $$
declare learner uuid;
begin
  insert into public.app_users default values returning id into learner;
  insert into public.user_identities(app_user_id,provider,provider_subject) values(learner,'firebase','ci-drift-subject');
  begin
    insert into public.user_identities(app_user_id,provider,provider_subject) values(learner,'firebase','ci-drift-duplicate');
    raise exception 'Duplicate provider accepted';
  exception when unique_violation then null;
  end;
  begin
    insert into public.user_identities(app_user_id,provider,provider_subject) values(learner,'supabase','   ');
    raise exception 'Blank subject accepted';
  exception when check_violation then null;
  end;
  if has_table_privilege('anon','public.user_identities','SELECT') or has_table_privilege('authenticated','public.user_identities','SELECT') then
    raise exception 'Identity table exposed';
  end if;
end $$;
rollback;
select 'Drift reconciliation constraints, generated UUID and restricted identity grants verified' as evidence;
