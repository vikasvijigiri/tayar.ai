-- Candidate validated in disposable cloud PostgreSQL before migration packaging.
begin;
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

-- Only the auth.users trigger may provision a legacy identity. No client-supplied
-- ID, metadata, email or phone participates in ownership resolution.
create or replace function private.provision_supabase_learner()
returns trigger language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.app_users(id) values (new.id) on conflict (id) do nothing;
  insert into public.user_identities(app_user_id, provider, provider_subject)
    values (new.id, 'supabase', new.id::text)
    on conflict (provider, provider_subject) do nothing;
  if not exists (
    select 1 from public.user_identities
    where provider = 'supabase' and provider_subject = new.id::text
      and app_user_id = new.id
  ) then
    raise exception 'Learner identity conflict' using errcode = '23505';
  end if;
  return new;
end;
$$;
revoke all on function private.provision_supabase_learner() from public, anon, authenticated;
drop trigger if exists tayar_provision_learner on auth.users;
create trigger tayar_provision_learner after insert on auth.users
  for each row execute function private.provision_supabase_learner();

-- Repair sign-ups that happened between the foundation migration and this one.
insert into public.app_users(id) select id from auth.users on conflict (id) do nothing;
insert into public.user_identities(app_user_id, provider, provider_subject)
  select id, 'supabase', id::text from auth.users
  on conflict (provider, provider_subject) do nothing;
do $$
begin
  if exists (
    select 1 from auth.users u join public.user_identities i
      on i.provider = 'supabase' and i.provider_subject = u.id::text
    where i.app_user_id <> u.id
  ) then
    raise exception 'Legacy identities must retain their original learner IDs';
  end if;
end;
$$;
commit;
