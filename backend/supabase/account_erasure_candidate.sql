-- Owner-only candidate for synthetic database acceptance. Not a deployable migration.
-- Provider mappings remain restricted tombstones until a retention policy is approved.
begin;
create schema if not exists private;
create table if not exists private.account_erasure_receipts (
 request_id uuid primary key references public.account_deletion_requests(id),
 completed_at timestamptz not null default now()
);
alter table private.account_erasure_receipts enable row level security;
revoke all on private.account_erasure_receipts from public,anon,authenticated,service_role;
create or replace function private.erase_learner_history(p_request uuid)
returns text language plpgsql security invoker set search_path='' as $$
declare v_user uuid; v_state text;
begin
 select user_id into v_user from public.account_deletion_requests where id=p_request;
 if not found then raise exception 'Request unavailable' using errcode='PT403'; end if;
 select access_state into v_state from public.app_users where id=v_user for update;
 if v_state='deleted' and exists(select 1 from private.account_erasure_receipts where request_id=p_request) then return 'erased'; end if;
 if v_state is distinct from 'deletion_pending' or not exists(
 select 1 from public.account_revocation_jobs where request_id=p_request and state='revoked')
 then raise exception 'Erasure prerequisites missing' using errcode='PT403'; end if;
 delete from public.practice_sessions where user_id=v_user;
 delete from public.attempts where user_id=v_user;
 insert into private.account_erasure_receipts(request_id) values(p_request);
 update public.app_users set access_state='deleted',access_version=access_version+1 where id=v_user;
 return 'erased';
end;
$$;
revoke all on function private.erase_learner_history(uuid) from public,anon,authenticated,service_role;
commit;
