begin;
do $$
declare learner uuid; question uuid; attempt uuid; session_id uuid := gen_random_uuid();
begin
  insert into public.app_users default values returning id into learner;
  select id into question from public.questions limit 1;
  if question is null then raise exception 'Missing fixture question'; end if;
  insert into public.attempts(user_id,question_id,is_correct,elapsed_ms,answer_given)
    values(learner,question,true,1000,'A') returning id into attempt;
  insert into public.practice_sessions(id,user_id,exam_id,mode,requested_count,question_ids)
    values(session_id,learner,'rrb_ntpc','practice',1,array[question]);
  perform public.transition_learner_access(learner,0,'suspended');
  begin
    insert into public.attempts(user_id,question_id,is_correct,elapsed_ms,answer_given)
      values(learner,question,false,2000,'B');
    raise exception 'Restricted attempt accepted';
  exception when sqlstate 'PT403' then null;
  end;
  begin
    update public.attempts set elapsed_ms=3000 where id=attempt;
    raise exception 'Restricted attempt update accepted';
  exception when sqlstate 'PT403' then null;
  end;
  begin
    insert into public.practice_sessions(id,user_id,exam_id,mode,requested_count,question_ids)
      values(gen_random_uuid(),learner,'rrb_ntpc','practice',1,array[question]);
    raise exception 'Restricted session accepted';
  exception when sqlstate 'PT403' then null;
  end;
  begin
    update public.practice_sessions set completed_at=now() where id=session_id;
    raise exception 'Restricted session update accepted';
  exception when sqlstate 'PT403' then null;
  end;
  if (select count(*) from public.attempts where user_id=learner)<>1
     or (select elapsed_ms from public.attempts where id=attempt)<>1000
     or (select count(*) from public.practice_sessions where user_id=learner)<>1
     or (select completed_at from public.practice_sessions where id=session_id) is not null
  then raise exception 'Restricted writes changed data'; end if;
end $$;
rollback;
select 'Restricted attempt and practice-session writes rejected; persisted data unchanged' as evidence;
