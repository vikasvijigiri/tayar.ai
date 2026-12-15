-- Recovery review only: no identity reassignment or automatic unlock.
begin;
create table if not exists public.account_recovery_requests (
 id uuid primary key,
 user_id uuid not null references public.app_users(id),
 status text not null default 'review' check(status='review'),
 created_at timestamptz not null default now(),
 unique(user_id)
);
alter table public.account_recovery_requests enable row level security;
revoke all on public.account_recovery_requests from public,anon,authenticated,service_role;
grant select,insert on public.account_recovery_requests to service_role;
create or replace function public.request_account_recovery(p_user uuid,p_request uuid)
returns jsonb language plpgsql security invoker set search_path='' as $$
declare v_state text; v_id uuid; v_owner uuid;
begin
 if p_user is null or p_request is null then raise exception 'Invalid request' using errcode='22023'; end if;
 select access_state into v_state from public.app_users where id=p_user for update;
 if not found then raise exception 'Account access restricted' using errcode='PT403'; end if;
 select user_id into v_owner from public.account_recovery_requests where id=p_request;
 if found and v_owner<>p_user then raise exception 'Request conflict' using errcode='23505'; end if;
 select id into v_id from public.account_recovery_requests where user_id=p_user;
 if found then
  if v_state<>'recovery_review' then raise exception 'Account access restricted' using errcode='PT403'; end if;
  return jsonb_build_object('request_id',v_id,'status','review');
 end if;
 if v_state not in ('active','suspended') then raise exception 'Account access restricted' using errcode='PT403'; end if;
 insert into public.account_recovery_requests(id,user_id) values(p_request,p_user);
 update public.app_users set access_state='recovery_review',access_version=access_version+1 where id=p_user;
 return jsonb_build_object('request_id',p_request,'status','review');
end;
$$;
revoke all on function public.request_account_recovery(uuid,uuid) from public,anon,authenticated;
grant execute on function public.request_account_recovery(uuid,uuid) to service_role;
commit;
