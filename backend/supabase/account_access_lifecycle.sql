-- Candidate only: additive access restrictions, no destructive deletion.
begin;
alter table public.app_users add column if not exists access_state text not null default 'active'
  check (access_state in ('active','suspended','recovery_review','deletion_pending','deleted'));
alter table public.app_users add column if not exists access_version bigint not null default 0 check(access_version >= 0);
create or replace function public.transition_learner_access(p_user uuid,p_version bigint,p_target text)
returns bigint language plpgsql security invoker set search_path=''
as $$
declare v_state text; v_version bigint;
begin
  select access_state,access_version into v_state,v_version from public.app_users where id=p_user for update;
  if not found or v_version is distinct from p_version then
    raise exception 'Access state conflict' using errcode='40001';
  end if;
  if not coalesce((v_state='active' and p_target in ('suspended','recovery_review','deletion_pending'))
      or (v_state in ('suspended','recovery_review') and p_target='active'),false) then
    raise exception 'Access transition not permitted' using errcode='22023';
  end if;
  update public.app_users set access_state=p_target,access_version=access_version+1 where id=p_user returning access_version into v_version;
  return v_version;
end;
$$;
revoke all on function public.transition_learner_access(uuid,bigint,text) from public,anon,authenticated;
grant execute on function public.transition_learner_access(uuid,bigint,text) to service_role;
-- Restrict the pre-existing direct legacy attempts policy, without exposing identity tables.
create or replace function public.current_legacy_learner_active()
returns boolean language sql stable security definer set search_path=''
as $$
  select exists(select 1 from public.app_users where id=(select auth.uid()) and access_state='active');
$$;
revoke all on function public.current_legacy_learner_active() from public,anon,authenticated;
grant execute on function public.current_legacy_learner_active() to authenticated;
alter policy "Users can read own attempts" on public.attempts using ((select auth.uid())=user_id and (select public.current_legacy_learner_active()));
commit;
