begin;
do $$
declare a uuid; b uuid; c uuid; r uuid:=gen_random_uuid(); receipt jsonb;
begin
 insert into public.app_users default values returning id into a;
 insert into public.app_users default values returning id into b;
 insert into public.app_users default values returning id into c;
 receipt:=public.request_account_recovery(a,r);
 if receipt is distinct from jsonb_build_object('request_id',r,'status','review') then raise exception 'Invalid recovery receipt'; end if;
 if public.request_account_recovery(a,gen_random_uuid()) is distinct from receipt then raise exception 'Unstable recovery receipt'; end if;
 if (select access_state from public.app_users where id=a)<>'recovery_review' or (select access_version from public.app_users where id=a)<>1 then raise exception 'Invalid recovery state'; end if;
 begin
 perform public.request_account_recovery(b,r);
 raise exception 'Cross-owner request accepted';
 exception when unique_violation then null; end;
 perform public.request_account_deletion(c,gen_random_uuid());
 begin
 perform public.request_account_recovery(c,gen_random_uuid());
 raise exception 'Deletion pending recovery accepted';
 exception when sqlstate 'PT403' then null; end;
 if (select access_state from public.app_users where id=b)<>'active' then raise exception 'Other learner changed'; end if;
 if has_function_privilege('authenticated','public.request_account_recovery(uuid,uuid)','EXECUTE') or has_table_privilege('anon','public.account_recovery_requests','SELECT') then raise exception 'Client recovery grant'; end if;
end $$;
rollback;
select 'Recovery review isolation, replay and deletion precedence verified' as evidence;
