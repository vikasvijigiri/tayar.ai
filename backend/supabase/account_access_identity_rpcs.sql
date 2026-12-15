-- Apply after account_access_lifecycle.sql; preserve historic migration files.
-- Candidate SQL artifact for disposable acceptance only; not applied to production.
begin;
alter table public.app_users alter column id set default gen_random_uuid();
create unique index if not exists user_identities_provider_app_user_uidx
    on public.user_identities(provider, app_user_id);
create or replace function public.provision_firebase_identity(p_firebase_subject text)
returns uuid language plpgsql security invoker set search_path = ''
as $$
declare v_user uuid;
begin
    if p_firebase_subject is null or length(trim(p_firebase_subject)) = 0 then
        raise exception 'Invalid provider subject' using errcode = '22023';
    end if;
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('firebase:' || p_firebase_subject, 0));
    select app_user_id into v_user from public.user_identities
      where provider = 'firebase' and provider_subject = p_firebase_subject;
    if found then
        perform 1 from public.app_users where id=v_user and access_state='active' for update;
        if not found then raise exception 'Account access restricted' using errcode='PT403'; end if;
        return v_user;
    end if;
    insert into public.app_users default values returning id into v_user;
    insert into public.user_identities(app_user_id, provider, provider_subject)
      values(v_user, 'firebase', p_firebase_subject);
    return v_user;
end;
$$;
revoke all on function public.provision_firebase_identity(text) from public, anon, authenticated;
grant execute on function public.provision_firebase_identity(text) to service_role;
-- Atomic, service-role-only dual-token Firebase account linking.
create or replace function public.link_firebase_identity(p_supabase_subject text, p_firebase_subject text)
returns uuid language plpgsql security definer set search_path = pg_catalog, public
as $$
declare v_app_user_id uuid; v_existing_user_id uuid;
begin
  if p_supabase_subject is null or length(trim(p_supabase_subject)) = 0
     or p_firebase_subject is null or length(trim(p_firebase_subject)) = 0 then
    raise exception 'Both provider subjects are required' using errcode = '22023';
  end if;
  select app_user_id into v_app_user_id from public.user_identities
    where provider = 'supabase' and provider_subject = p_supabase_subject;
  if v_app_user_id is null then
    raise exception 'Legacy learner identity was not found' using errcode = 'P0002';
  end if;
  perform 1 from public.app_users where id=v_app_user_id and access_state='active' for update;
  if not found then raise exception 'Account access restricted' using errcode='PT403'; end if;
  select app_user_id into v_existing_user_id from public.user_identities
    where provider = 'firebase' and provider_subject = p_firebase_subject;
  if v_existing_user_id is not null then
    if v_existing_user_id <> v_app_user_id then
      raise exception 'Firebase identity belongs to another learner' using errcode = '23505';
    end if;
    return v_app_user_id;
  end if;
  insert into public.user_identities (app_user_id, provider, provider_subject)
    values (v_app_user_id, 'firebase', p_firebase_subject) on conflict do nothing;
  select app_user_id into v_existing_user_id from public.user_identities
    where provider = 'firebase' and provider_subject = p_firebase_subject;
  if v_existing_user_id is distinct from v_app_user_id then
    raise exception 'Firebase identity is already linked to another learner' using errcode = '23505';
  end if;
  return v_app_user_id;
end;
$$;
revoke all on function public.link_firebase_identity(text, text) from public, anon, authenticated;
grant execute on function public.link_firebase_identity(text, text) to service_role;
comment on function public.link_firebase_identity(text, text) is
  'Atomically links Firebase UID to a stable learner UUID after API verification of both provider tokens.';

commit;
