begin;
do $$
declare learner uuid; question uuid; session_id uuid := gen_random_uuid(); answer_id uuid := gen_random_uuid(); result jsonb;
begin
  insert into public.app_users default values returning id into learner;
  insert into public.questions(exam_id,question_text,options,answer_key,source_document,source_page,active,source_verified)
  values('rrb_ntpc','Synthetic','[]','A','CI fixture','1',true,true) returning id into question;
  insert into public.practice_sessions(id,user_id,exam_id,mode,requested_count,question_ids)
  values(session_id,learner,'rrb_ntpc','practice',1,array[question]);
  result := public.submit_practice_answer(learner,session_id,question,answer_id,'A',1000);
  if result->>'saved' is distinct from 'true' then raise exception 'Active submission failed'; end if;
  if public.submit_practice_answer(learner,session_id,question,answer_id,'A',1000) is distinct from result then raise exception 'Active replay changed'; end if;
  perform public.transition_learner_access(learner,0,'deletion_pending');
  begin
    perform public.create_practice_session(learner,session_id,'rrb_ntpc',1,'practice');
    raise exception 'Restricted session replay accepted';
  exception when sqlstate 'PT403' then null;
  end;
  begin
    perform public.submit_practice_answer(learner,session_id,question,answer_id,'A',1000);
    raise exception 'Restricted answer replay accepted';
  exception when sqlstate 'PT403' then null;
  end;
  begin
    perform public.due_revision(learner,10);
    raise exception 'Restricted revision accepted';
  exception when sqlstate 'PT403' then null;
  end;
  if (select count(*) from public.attempts where user_id=learner)<>1 then raise exception 'Attempt count changed'; end if;
end $$;
rollback;
select 'Restricted session replay, answer replay and revision reads rejected' as evidence;
