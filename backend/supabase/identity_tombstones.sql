-- Candidate-only tombstone contract. The digest is computed by the trusted
-- API from a key held outside the repository; raw provider subjects never enter
-- this table. Apply only in disposable acceptance until policy is approved.
begin;
create table if not exists public.identity_tombstones (
 provider text not null check(provider in ('firebase','supabase')),
 subject_fingerprint text not null check(subject_fingerprint ~ '^[0-9a-f]{64}$'),
 key_version text not null check(length(trim(key_version)) between 1 and 32),
 request_id uuid,
 created_at timestamptz not null default now(),
 primary key(provider, subject_fingerprint)
);
alter table public.identity_tombstones enable row level security;
revoke all on public.identity_tombstones from public,anon,authenticated,service_role;
grant select,insert on public.identity_tombstones to service_role;

create or replace function public.identity_tombstone_exists(p_provider text, p_subject_fingerprint text)
returns boolean language sql security invoker set search_path='' as $$
 select exists(select 1 from public.identity_tombstones
   where provider=p_provider and subject_fingerprint=p_subject_fingerprint)
$$;
revoke all on function public.identity_tombstone_exists(text,text) from public,anon,authenticated;
grant execute on function public.identity_tombstone_exists(text,text) to service_role;

create or replace function public.provision_firebase_identity_guarded(
 p_firebase_subject text, p_subject_fingerprint text, p_key_version text)
returns uuid language plpgsql security invoker set search_path='' as $$
declare v_user uuid;
begin
 if p_subject_fingerprint is null or p_subject_fingerprint !~ '^[0-9a-f]{64}$'
    or p_key_version is null or length(trim(p_key_version))=0 then
   raise exception 'Invalid identity tombstone proof' using errcode='22023';
 end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('firebase-tombstone:'||p_subject_fingerprint,0));
 if public.identity_tombstone_exists('firebase',p_subject_fingerprint) then
   raise exception 'Account identity is permanently blocked' using errcode='PT403';
 end if;
 select public.provision_firebase_identity(p_firebase_subject) into v_user;
 return v_user;
end;
$$;
revoke all on function public.provision_firebase_identity_guarded(text,text,text) from public,anon,authenticated;
grant execute on function public.provision_firebase_identity_guarded(text,text,text) to service_role;
commit;
