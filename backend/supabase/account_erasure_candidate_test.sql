begin;
do $$
declare a uuid; b uuid; q uuid; r uuid:=gen_random_uuid(); l uuid:=gen_random_uuid(); job jsonb; sa uuid:=gen_random_uuid(); sb uuid:=gen_random_uuid();
begin
 a:=public.provision_firebase_identity('erasure-fixture-a');
 b:=public.provision_firebase_identity('erasure-fixture-b');
 select id into q from public.questions limit 1;
 insert into public.attempts(user_id,question_id,is_correct,elapsed_ms) values(a,q,true,100),(b,q,false,200);
 insert into public.practice_sessions(id,user_id,exam_id,mode,requested_count,question_ids)
 values(sa,a,'rrb_ntpc','practice',1,array[q]),(sb,b,'rrb_ntpc','practice',1,array[q]);
 perform public.request_account_deletion(a,r);
 begin
 perform private.erase_learner_history(r);
 raise exception 'Premature erasure accepted';
 exception when sqlstate 'PT403' then null; end;
 if (select count(*) from public.attempts where user_id=a)<>1 then raise exception 'Premature data loss'; end if;
 job:=public.claim_account_revocation(l);
 if job->>'request_id' is distinct from r::text then raise exception 'Wrong job'; end if;
 perform public.finish_account_revocation(r,l,true);
 if private.erase_learner_history(r)<>'erased' then raise exception 'Erasure failed'; end if;
 if private.erase_learner_history(r)<>'erased' then raise exception 'Erasure replay failed'; end if;
 if exists(select 1 from public.attempts where user_id=a) or exists(select 1 from public.practice_sessions where user_id=a) then raise exception 'Owner data remains'; end if;
 if (select count(*) from public.attempts where user_id=b)<>1 or not exists(select 1 from public.practice_sessions where id=sb and user_id=b) then raise exception 'Other learner data lost'; end if;
 if (select access_state from public.app_users where id=a)<>'deleted' then raise exception 'Tombstone missing'; end if;
 begin
 perform public.provision_firebase_identity('erasure-fixture-a');
 raise exception 'Deleted identity reprovisioned';
 exception when sqlstate 'PT403' then null; end;
 if has_function_privilege('service_role','private.erase_learner_history(uuid)','EXECUTE') or has_function_privilege('authenticated','private.erase_learner_history(uuid)','EXECUTE') then raise exception 'Erasure exposed'; end if;
end $$;
rollback;
select 'Synthetic history erasure, isolation, idempotency and retained identity restriction verified' as evidence;
