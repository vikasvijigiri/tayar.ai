begin;
do $$
declare learner uuid; version bigint;
begin
  insert into public.app_users default values returning id into learner;
  if not exists(select 1 from public.app_users where id=learner and access_state='active' and access_version=0) then raise exception 'Default state mismatch'; end if;
  select public.transition_learner_access(learner,0,'suspended') into version;
  if version<>1 then raise exception 'Version mismatch'; end if;
  begin
    perform public.transition_learner_access(learner,0,'active');
    raise exception 'Stale transition accepted';
  exception when serialization_failure then null;
  end;
  perform public.transition_learner_access(learner,1,'active');
  perform public.transition_learner_access(learner,2,'deletion_pending');
  begin
    perform public.transition_learner_access(learner,3,'active');
    raise exception 'Pending deletion reactivated';
  exception when invalid_parameter_value then null;
  end;
  if has_function_privilege('anon','public.transition_learner_access(uuid,bigint,text)','EXECUTE') or has_function_privilege('authenticated','public.transition_learner_access(uuid,bigint,text)','EXECUTE') then raise exception 'Client transition privilege'; end if;
  if not exists(select 1 from public.app_users where id=learner and access_state='deletion_pending' and access_version=3) then raise exception 'Final state mismatch'; end if;
end $$;
-- Test actual direct RLS with the existing seeded legacy identity and history.
select set_config('request.jwt.claim.sub',(select id::text from auth.users order by id limit 1),true);
set local role authenticated;
do $$ begin
 if (select count(*) from public.attempts) <> 1 then raise exception 'Active owner history not visible'; end if;
end $$;
reset role;
update public.app_users set access_state='suspended' where id=auth.uid();
set local role authenticated;
do $$ begin
 if exists(select 1 from public.attempts) then raise exception 'Suspended owner history visible'; end if;
end $$;
reset role;
rollback;
select 'Lifecycle transitions, stale version rejection, restricted RPC and legacy RLS verified' as evidence;
