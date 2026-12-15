begin;
do $$
declare u uuid; r uuid:=gen_random_uuid(); reviewer uuid:=gen_random_uuid(); evidence uuid:=gen_random_uuid(); v text;
begin
 insert into public.app_users default values returning id into u;
 insert into public.account_recovery_reviewers(reviewer_ref,role) values(reviewer,'recovery_reviewer');
 perform public.request_account_recovery(u,r);
 begin
 perform public.decide_account_recovery(r,1,u,evidence,'restore');
 raise exception 'Self review accepted';
 exception when sqlstate 'PT403' then null; end;
 begin
 perform public.decide_account_recovery(r,0,reviewer,evidence,'restore');
 raise exception 'Stale review accepted';
 exception when serialization_failure then null; end;
 v:=public.decide_account_recovery(r,1,reviewer,evidence,'restore');
 if v<>'active' or (select access_state from public.app_users where id=u)<>'active' then raise exception 'Restore failed'; end if;
 if (select count(*) from public.account_recovery_decisions where request_id=r and reviewer_ref=reviewer and evidence_ref=evidence)=0 then raise exception 'Audit missing'; end if;
 begin
 perform public.decide_account_recovery(r,1,reviewer,evidence,'restore');
 raise exception 'Review replay accepted';
 exception when serialization_failure then null; end;
 if has_function_privilege('authenticated','public.decide_account_recovery(uuid,bigint,uuid,uuid,text)','EXECUTE') then raise exception 'Client review grant'; end if;
end $$;
rollback;
select 'Recovery decision audit, stale version and self-review denial verified' as evidence;
