-- Stable learner IDs shared by Supabase Auth and Firebase Auth.
-- Existing Supabase UUIDs are preserved so historical attempts remain attached.

create table if not exists public.app_users (
  id uuid primary key,
  created_at timestamptz not null default now()
);

insert into public.app_users (id, created_at)
select id, coalesce(created_at, now())
from auth.users
on conflict (id) do nothing;

create table if not exists public.user_identities (
  id uuid primary key default gen_random_uuid(),
  app_user_id uuid not null references public.app_users(id) on delete cascade,
  provider text not null check (provider in ('supabase', 'firebase')),
  provider_subject text not null,
  created_at timestamptz not null default now(),
  constraint user_identities_provider_subject_key unique (provider, provider_subject)
);

create index if not exists user_identities_app_user_id_idx
  on public.user_identities (app_user_id);

insert into public.user_identities (app_user_id, provider, provider_subject)
select id, 'supabase', id::text
from auth.users
on conflict (provider, provider_subject) do nothing;

alter table public.user_identities enable row level security;
revoke all on public.app_users from anon, authenticated;
revoke all on public.user_identities from anon, authenticated;

alter table public.attempts
  drop constraint if exists attempts_user_id_fkey;

alter table public.attempts
  add constraint attempts_user_id_fkey
  foreign key (user_id) references public.app_users(id) on delete cascade;
