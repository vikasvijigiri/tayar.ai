-- Restricted recovery decision ledger. No automatic transfer or new identity.
begin;
-- Reviewer authorization is an explicit operational grant, not inferred from a
-- caller-supplied UUID. Population must come from an independently approved
-- operator workflow; this table is never client-readable or client-writable.
create table if not exists public.account_recovery_reviewers (
 reviewer_ref uuid primary key,
 role text not null check(role='recovery_reviewer'),
 enabled boolean not null default true,
 granted_at timestamptz not null default now()
);
alter table public.account_recovery_reviewers enable row level security;
revoke all on public.account_recovery_reviewers from public,anon,authenticated,service_role;
grant select,insert,update on public.account_recovery_reviewers to service_role;
create table if not exists public.account_recovery_decisions (
 request_id uuid primary key references public.account_recovery_requests(id),
 reviewer_ref uuid not null,
 evidence_ref uuid not null,
 outcome text not null check(outcome in ('restore','deny')),
 decided_at timestamptz not null default now()
);
alter table public.account_recovery_decisions enable row level security;
revoke all on public.account_recovery_decisions from public,anon,authenticated,service_role;
grant select,insert on public.account_recovery_decisions to service_role;
-- This service-only contract requires an externally authenticated, authorized reviewer
-- and independently verified evidence. No public API or reviewer credential is supplied.
create or replace function public.decide_account_recovery(p_request uuid,p_version bigint,p_reviewer uuid,p_evidence uuid,p_outcome text)
returns text language plpgsql security invoker set search_path='' as $$
declare v_user uuid; v_state text; v_version bigint; v_target text; v_reviewer_enabled boolean;
begin
 if p_request is null or p_reviewer is null or p_evidence is null or p_version is null
 or p_outcome is null or p_outcome not in ('restore','deny') then
 raise exception 'Invalid review' using errcode='22023'; end if;
 select user_id into v_user from public.account_recovery_requests where id=p_request;
 if not found or v_user=p_reviewer then raise exception 'Review forbidden' using errcode='PT403'; end if;
 select enabled into v_reviewer_enabled from public.account_recovery_reviewers
   where reviewer_ref=p_reviewer and role='recovery_reviewer';
 if coalesce(v_reviewer_enabled,false) is not true then
   raise exception 'Review forbidden' using errcode='PT403';
 end if;
 select access_state,access_version into v_state,v_version from public.app_users where id=v_user for update;
 if not found or v_state<>'recovery_review' or v_version<>p_version then raise exception 'Review conflict' using errcode='40001'; end if;
 insert into public.account_recovery_decisions(request_id,reviewer_ref,evidence_ref,outcome)
 values(p_request,p_reviewer,p_evidence,p_outcome);
 v_target:=case when p_outcome='restore' then 'active' else 'suspended' end;
 update public.app_users set access_state=v_target,access_version=access_version+1 where id=v_user;
 return v_target;
end;
$$;
revoke all on function public.decide_account_recovery(uuid,bigint,uuid,uuid,text) from public,anon,authenticated;
grant execute on function public.decide_account_recovery(uuid,bigint,uuid,uuid,text) to service_role;
commit;
