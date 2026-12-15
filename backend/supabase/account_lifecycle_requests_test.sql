-- Request acceptance contract; original RED verified in run 49481952499.
begin;
do $$
declare a uuid; b uuid; req uuid := gen_random_uuid(); first_result jsonb; again jsonb;
begin
  insert into public.app_users default values returning id into a;
  insert into public.app_users default values returning id into b;
  first_result := public.request_account_deletion(a,req);
  if first_result is distinct from jsonb_build_object('request_id',req,'status','pending') then
    raise exception 'Unexpected deletion receipt';
  end if;
  again := public.request_account_deletion(a,req);
  if again is distinct from first_result then raise exception 'Idempotency failure'; end if;
  if public.request_account_deletion(a,gen_random_uuid()) is distinct from first_result then raise exception 'Alternate key changed receipt'; end if;
  if (select count(*) from public.account_deletion_requests where user_id=a)<>1 then raise exception 'Duplicate request'; end if;
  if (select access_version from public.app_users where id=a)<>1 then raise exception 'Version changed on replay'; end if;
  if has_table_privilege('authenticated','public.account_deletion_requests','SELECT') then raise exception 'Client request visibility'; end if;
  if (select access_state from public.app_users where id=a) <> 'deletion_pending'
     or (select access_state from public.app_users where id=b) <> 'active' then
    raise exception 'Wrong account state';
  end if;
  begin
    perform public.request_account_deletion(b,req);
    raise exception 'Cross-owner request reuse accepted';
  exception when unique_violation then null;
  end;
  if (select access_state from public.app_users where id=b) <> 'active' then
    raise exception 'Cross-owner state mutation';
  end if;
  if has_function_privilege('anon','public.request_account_deletion(uuid,uuid)','EXECUTE')
     or has_function_privilege('authenticated','public.request_account_deletion(uuid,uuid)','EXECUTE') then
    raise exception 'Client can invoke service-only deletion request';
  end if;
end $$;
rollback;
select 'Deletion request receipt, ownership, idempotency and pending state verified' as evidence;
