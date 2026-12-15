-- Synthetic reproduction of observed cloud identity schema differences.
-- Run only in disposable CI after the foundation and before corrective DDL.
alter table public.app_users alter column id drop default;
alter table public.user_identities drop constraint user_identities_provider_app_user_key;
alter table public.user_identities drop constraint user_identities_subject_nonempty;
select 'Synthetic cloud drift fixture prepared' as evidence;
