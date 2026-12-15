-- Non-destructive revocation queue candidate. No production deployment.
begin;
create table if not exists public.account_revocation_jobs (
 request_id uuid primary key references public.account_deletion_requests(id),
 state text not null default 'pending' check(state in ('pending','leased','revoked','review')),
 attempts integer not null default 0 check(attempts between 0 and 10),
 lease_id uuid,
 next_at timestamptz not null default now(),
 check((state='leased')=(lease_id is not null))
);
alter table public.account_revocation_jobs enable row level security;
revoke all on public.account_revocation_jobs from public,anon,authenticated,service_role;
grant select,insert,update on public.account_revocation_jobs to service_role;
create or replace function public.claim_account_revocation(p_lease uuid)
returns jsonb language plpgsql security invoker set search_path='' as $$
declare v_req uuid; v_user uuid; v_attempts integer;
begin
 if p_lease is null then raise exception 'Lease required' using errcode='22023'; end if;
 insert into public.account_revocation_jobs(request_id)
 select id from public.account_deletion_requests on conflict do nothing;
 update public.account_revocation_jobs set state='review',lease_id=null
 where state in ('leased','pending') and attempts>=10 and next_at<=now();
 select j.request_id,d.user_id,j.attempts into v_req,v_user,v_attempts
 from public.account_revocation_jobs j join public.account_deletion_requests d on d.id=j.request_id
 join public.app_users u on u.id=d.user_id
 where j.state in ('pending','leased') and j.next_at<=now() and j.attempts<10 and u.access_state='deletion_pending'
 order by j.next_at,j.request_id limit 1 for update of j skip locked;
 if not found then return null; end if;
 update public.account_revocation_jobs set state='leased',lease_id=p_lease,attempts=v_attempts+1,next_at=now()+interval '5 minutes' where request_id=v_req;
 return jsonb_build_object('request_id',v_req,'lease_id',p_lease,'identities',
 (select coalesce(jsonb_agg(jsonb_build_object('provider',provider,'subject',provider_subject) order by provider),'[]'::jsonb)
 from public.user_identities where app_user_id=v_user));
end;
$$;
create or replace function public.finish_account_revocation(p_request uuid,p_lease uuid,p_success boolean)
returns text language plpgsql security invoker set search_path='' as $$
declare v_state text;
begin
 if p_success is null then raise exception 'Outcome required' using errcode='22023'; end if;
 update public.account_revocation_jobs set
 state=case when p_success then 'revoked' when attempts>=10 then 'review' else 'pending' end,
 lease_id=null,next_at=now()+interval '1 minute'*least(60,power(2,attempts)::integer)
 where request_id=p_request and lease_id=p_lease and state='leased' and next_at>now()
 returning state into v_state;
 if not found then raise exception 'Lease conflict' using errcode='40001'; end if;
 return v_state;
end;
$$;
revoke all on function public.claim_account_revocation(uuid),public.finish_account_revocation(uuid,uuid,boolean) from public,anon,authenticated;
grant execute on function public.claim_account_revocation(uuid),public.finish_account_revocation(uuid,uuid,boolean) to service_role;
commit;
