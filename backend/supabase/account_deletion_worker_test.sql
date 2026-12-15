begin;
do $$
declare u uuid; r uuid:=gen_random_uuid(); l uuid:=gen_random_uuid(); job jsonb;
begin
 insert into public.app_users default values returning id into u;
 insert into public.user_identities(app_user_id,provider,provider_subject) values(u,'firebase','worker-fixture');
 perform public.request_account_deletion(u,r);
 job:=public.claim_account_revocation(l);
 if job is distinct from jsonb_build_object('request_id',r,'lease_id',l,'identities',jsonb_build_array(jsonb_build_object('provider','firebase','subject','worker-fixture'))) then raise exception 'Invalid job'; end if;
 if public.claim_account_revocation(gen_random_uuid()) is not null then raise exception 'Duplicate claim'; end if;
 begin
 perform public.finish_account_revocation(r,gen_random_uuid(),true);
 raise exception 'Wrong lease accepted';
 exception when serialization_failure then null; end;
 if public.finish_account_revocation(r,l,false)<>'pending' then raise exception 'Retry not durable'; end if;
 update public.account_revocation_jobs set next_at=now() where request_id=r;
 l:=gen_random_uuid();
 job:=public.claim_account_revocation(l);
 if job->>'lease_id'<>l::text then raise exception 'Reclaim failed'; end if;
 if public.finish_account_revocation(r,l,true)<>'revoked' then raise exception 'Completion failed'; end if;
 if (select access_state from public.app_users where id=u)<>'deletion_pending' then raise exception 'Revocation falsely marked account deleted'; end if;
 if has_function_privilege('authenticated','public.claim_account_revocation(uuid)','EXECUTE') then raise exception 'Client claim permission'; end if;
end $$;
rollback;
select 'Revocation lease, retry, stale lease and pending account verified' as evidence;
