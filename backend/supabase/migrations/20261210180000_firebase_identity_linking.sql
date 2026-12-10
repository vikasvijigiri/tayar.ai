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
