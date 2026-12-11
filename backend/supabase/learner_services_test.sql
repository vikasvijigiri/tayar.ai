begin;
insert into auth.users(id) values
  ('10000000-0000-4000-8000-000000000001'),
  ('20000000-0000-4000-8000-000000000002');
set local role service_role;
do $$
declare
  owner_a uuid := '10000000-0000-4000-8000-000000000001';
  owner_b uuid := '20000000-0000-4000-8000-000000000002';
  session_a uuid := '40000000-0000-4000-8000-000000000001';
  session_b uuid := '40000000-0000-4000-8000-000000000002';
  key_a uuid := '50000000-0000-4000-8000-000000000001';
  result jsonb; repeated jsonb; q uuid; correct text; revision jsonb;
begin
  result := public.create_practice_session(owner_a,session_a,'rrb_ntpc',2,'practice');
  repeated := public.create_practice_session(owner_a,session_a,'rrb_ntpc',2,'practice');
  if result <> repeated or jsonb_array_length(result->'question_ids') <> 2 then
    raise exception 'Session creation is not idempotent or bounded';
  end if;
  if result ? 'user_id' then raise exception 'Owner identifier leaked'; end if;
  q := (result->'question_ids'->>0)::uuid;
  select answer_key into correct from public.questions where id = q;
  begin
    perform public.create_practice_session(owner_b,session_a,'rrb_ntpc',2,'practice');
    raise exception 'Other user resumed session';
  exception when unique_violation then null; end;
  begin
    perform public.submit_practice_answer(owner_b,session_a,q,key_a,correct,1000);
    raise exception 'Other user submitted answer';
  exception when no_data_found then null; end;
  result := public.submit_practice_answer(owner_a,session_a,q,key_a,correct,1000);
  if not (result->>'saved')::boolean or not (result->>'is_correct')::boolean then
    raise exception 'Server grading failed';
  end if;
  update public.practice_sessions set expires_at = now() - interval '1 second' where id = session_a;
  repeated := public.submit_practice_answer(owner_a,session_a,q,key_a,correct,1000);
  if result <> repeated then raise exception 'Retry after expiry lost receipt'; end if;
  if (select count(*) from public.attempts where user_id = owner_a) <> 1 then
    raise exception 'Duplicate retry persisted twice';
  end if;
  begin
    perform public.submit_practice_answer(owner_a,session_a,q,key_a,correct,1001);
    raise exception 'Changed retry was accepted';
  exception when unique_violation then null; end;
  select question_ids[2] into q from public.practice_sessions where id = session_a;
  begin
    perform public.submit_practice_answer(owner_a,session_a,q,gen_random_uuid(),'A',1000);
    raise exception 'Expired session accepted a new answer';
  exception when check_violation then null; end;
  insert into public.attempts(user_id,question_id,is_correct,elapsed_ms,answer_given,created_at)
    values(owner_a,q,false,1000,'A',now() - interval '2 days');
  revision := public.due_revision(owner_a,20);
  if jsonb_array_length(revision) <> 1 then raise exception 'Mistake not scheduled'; end if;
  if public.due_revision(owner_b,20) <> '[]'::jsonb then raise exception 'Revision leaked'; end if;
  result := public.create_practice_session(owner_a,session_b,'rrb_ntpc',10,'revision');
  if result->'question_ids'->>0 <> q::text then raise exception 'Wrong revision selection'; end if;
  select answer_key into correct from public.questions where id = q;
  perform public.submit_practice_answer(owner_a,session_b,q,gen_random_uuid(),correct,1000);
  if public.due_revision(owner_a,20) <> '[]'::jsonb then raise exception 'Solved mistake stayed due'; end if;
  if (select completed_at from public.practice_sessions where id = session_b) is null then
    raise exception 'Fully answered session did not complete';
  end if;
end;
$$;
reset role;
do $$
begin
  if has_table_privilege('authenticated','public.practice_sessions','SELECT')
    or has_table_privilege('anon','public.practice_session_answers','INSERT')
    or has_function_privilege('authenticated','public.submit_practice_answer(uuid,uuid,uuid,uuid,text,integer)','EXECUTE') then
    raise exception 'Client can bypass API ownership or grading';
  end if;
end;
$$;
rollback;
