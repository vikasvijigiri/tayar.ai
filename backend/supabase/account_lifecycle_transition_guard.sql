-- Apply after recovery ledger. Dedicated requests and review own lifecycle transitions.
begin;
create or replace function public.transition_learner_access(p_user uuid,p_version bigint,p_target text)
returns bigint language plpgsql security invoker set search_path=''
as $$
declare v_state text; v_version bigint;
begin
  select access_state,access_version into v_state,v_version from public.app_users where id=p_user for update;
  if not found or v_version is distinct from p_version then
    raise exception 'Access state conflict' using errcode='40001';
  end if;
  if not coalesce((v_state='active' and p_target='suspended')
      or (v_state='suspended' and p_target='active' and not exists (select 1 from public.account_recovery_requests where user_id=p_user)),false) then
    raise exception 'Access transition not permitted' using errcode='22023';
  end if;
  update public.app_users set access_state=p_target,access_version=access_version+1 where id=p_user returning access_version into v_version;
  return v_version;
end;
$$;
revoke all on function public.transition_learner_access(uuid,bigint,text) from public,anon,authenticated;
grant execute on function public.transition_learner_access(uuid,bigint,text) to service_role;
commit;
