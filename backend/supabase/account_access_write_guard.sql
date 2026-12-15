-- Candidate only. Apply after access lifecycle and learner services schema.
begin;
create or replace function public.guard_active_learner_write()
returns trigger language plpgsql security invoker set search_path=''
as $$
begin
  -- Lock the same learner row used by access-state transitions.
  -- The write and a concurrent suspension therefore serialize.
  perform 1 from public.app_users where id=NEW.user_id and access_state='active' for update;
  if not found then raise exception 'Account access restricted' using errcode='PT403'; end if;
  return NEW;
end;
$$;
revoke all on function public.guard_active_learner_write() from public,anon,authenticated;
grant execute on function public.guard_active_learner_write() to service_role;
drop trigger if exists enforce_active_learner_write on public.attempts;
create trigger enforce_active_learner_write before insert or update on public.attempts
for each row execute function public.guard_active_learner_write();
drop trigger if exists enforce_active_learner_write on public.practice_sessions;
create trigger enforce_active_learner_write before insert or update on public.practice_sessions
for each row execute function public.guard_active_learner_write();
commit;
