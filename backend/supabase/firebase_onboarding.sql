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
    if found then return v_user; end if;
    insert into public.app_users default values returning id into v_user;
    insert into public.user_identities(app_user_id, provider, provider_subject)
      values(v_user, 'firebase', p_firebase_subject);
    return v_user;
end;
$$;
revoke all on function public.provision_firebase_identity(text) from public, anon, authenticated;
grant execute on function public.provision_firebase_identity(text) to service_role;
commit;
