-- Cloud-only disposable database test; rolls back fixture data.
begin;
insert into auth.users(id) values
  ('10000000-0000-4000-8000-000000000001'),
  ('20000000-0000-4000-8000-000000000002');
do $$
declare a uuid := '10000000-0000-4000-8000-000000000001';
begin
  if not exists (select 1 from public.app_users where id = a)
    or not exists (select 1 from public.user_identities where app_user_id = a
                   and provider = 'supabase' and provider_subject = a::text) then
    raise exception 'Fresh sign-up was not provisioned';
  end if;
  if has_schema_privilege('authenticated', 'private', 'USAGE')
    or has_table_privilege('authenticated', 'public.user_identities', 'SELECT')
    or has_function_privilege('anon', 'public.link_firebase_identity(text,text)', 'EXECUTE') then
    raise exception 'Identity internals are exposed';
  end if;
end;
$$;
set local role service_role;
select public.link_firebase_identity('10000000-0000-4000-8000-000000000001', 'firebase-a');
select public.link_firebase_identity('10000000-0000-4000-8000-000000000001', 'firebase-a');
do $$
begin
  begin
    perform public.link_firebase_identity('20000000-0000-4000-8000-000000000002', 'firebase-a');
    raise exception 'Cross-account linking was allowed';
  exception when unique_violation then null;
  end;
  begin
    perform public.link_firebase_identity('10000000-0000-4000-8000-000000000001', 'firebase-other');
    raise exception 'A second Firebase identity replaced the first';
  exception when unique_violation then null;
  end;
  if (select count(*) from public.user_identities where provider = 'firebase') <> 1 then
    raise exception 'Duplicate/collision handling changed identity mappings';
  end if;
end;
$$;
reset role;
rollback;
