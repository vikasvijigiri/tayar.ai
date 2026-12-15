-- Additive candidate, not an applied hosted migration.
begin;
lock table public.app_users, public.user_identities in share row exclusive mode;
do $$
begin
  if exists(select 1 from public.user_identities where length(trim(provider_subject))=0)
     or exists(select 1 from public.user_identities group by provider,app_user_id having count(*)>1) then
    raise exception 'Identity integrity conflict; manual review required' using errcode='23514';
  end if;
  if not exists(select 1 from pg_constraint where conrelid='public.user_identities'::regclass and conname='user_identities_subject_nonempty') then
    alter table public.user_identities add constraint user_identities_subject_nonempty check(length(trim(provider_subject))>0);
  end if;
  if not exists(select 1 from pg_constraint where conrelid='public.user_identities'::regclass and conname='user_identities_provider_app_user_key') then
    alter table public.user_identities add constraint user_identities_provider_app_user_key unique(provider,app_user_id);
  end if;
end $$;
alter table public.app_users alter column id set default gen_random_uuid();
alter table public.app_users enable row level security;
alter table public.user_identities enable row level security;
revoke all on public.app_users, public.user_identities from public, anon, authenticated;
grant select,insert,update,delete on public.app_users, public.user_identities to service_role;
commit;
