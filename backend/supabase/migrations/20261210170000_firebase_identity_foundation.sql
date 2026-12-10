-- Firebase Authentication identity foundation.
-- Additive migration: preserves every existing attempts.user_id UUID and maps
-- existing Supabase Auth users to the same stable application-user UUID.
-- Firebase identities are linked only after the backend verifies BOTH the
-- Firebase ID token and the user's legacy Supabase session.

create table if not exists public.app_users (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now()
);

-- Preserve IDs referenced by historical attempts, even if a corresponding
-- auth.users row has already been removed.
insert into public.app_users (id)
select legacy_ids.id
from (
  select id from auth.users
  union
  select user_id as id from public.attempts
) as legacy_ids
on conflict (id) do nothing;

create table if not exists public.user_identities (
  id uuid primary key default gen_random_uuid(),
  app_user_id uuid not null references public.app_users(id) on delete cascade,
  provider text not null check (provider in ('supabase', 'firebase')),
  provider_subject text not null,
  created_at timestamptz not null default now(),
  constraint user_identities_provider_subject_key unique (provider, provider_subject),
  constraint user_identities_provider_app_user_key unique (provider, app_user_id),
  constraint user_identities_subject_nonempty check (length(trim(provider_subject)) > 0)
);

-- Seed legacy identity links without changing historical application-user IDs.
insert into public.user_identities (app_user_id, provider, provider_subject)
select id, 'supabase', id::text
from auth.users
on conflict (provider, provider_subject) do nothing;

-- Attempts now reference stable application users, not a specific auth vendor.
-- Existing UUIDs are retained, so historical attempts are not rewritten.
alter table public.attempts
  drop constraint if exists attempts_user_id_fkey;

alter table public.attempts
  add constraint attempts_user_id_fkey
  foreign key (user_id) references public.app_users(id) on delete cascade;

-- These tables are backend-only. The API accesses them with its server-side
-- service_role key; anon/authenticated clients receive no table privileges.
alter table public.app_users enable row level security;
alter table public.user_identities enable row level security;

revoke all on table public.app_users from anon, authenticated;
revoke all on table public.user_identities from anon, authenticated;
grant all on table public.app_users to service_role;
grant all on table public.user_identities to service_role;

comment on table public.app_users is
  'Stable Tayar.ai learner identity, independent of the authentication provider.';
comment on table public.user_identities is
  'Server-only mapping from verified provider subjects to stable Tayar.ai learner IDs.';
