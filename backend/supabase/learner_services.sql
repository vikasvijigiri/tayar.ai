-- Candidate for cloud validation and CLI migration packaging. Backend-only tables.
begin;
create table public.practice_sessions (
  id uuid primary key,
  user_id uuid not null references public.app_users(id) on delete cascade,
  exam_id text not null references public.exams(id),
  mode text not null check (mode in ('practice', 'revision')),
  requested_count integer not null check (requested_count between 1 and 50),
  question_ids uuid[] not null,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '8 minutes'),
  completed_at timestamptz,
  check (cardinality(question_ids) between 1 and 50)
);
create index practice_sessions_owner_created on public.practice_sessions(user_id, created_at desc, id);
create table public.practice_session_answers (
  session_id uuid not null references public.practice_sessions(id) on delete cascade,
  question_id uuid not null references public.questions(id),
  attempt_id uuid not null references public.attempts(id) on delete cascade,
  primary key(session_id, question_id), unique(attempt_id)
);
alter table public.practice_sessions enable row level security;
alter table public.practice_session_answers enable row level security;
revoke all on public.practice_sessions, public.practice_session_answers from public, anon, authenticated;
grant all on public.practice_sessions, public.practice_session_answers to service_role;

create or replace function public.create_practice_session(
  p_user_id uuid, p_session_id uuid, p_exam_id text, p_count integer, p_mode text
) returns jsonb language plpgsql security invoker set search_path = '' as $$
declare s public.practice_sessions; ids uuid[];
begin
  if p_count not between 1 and 50 or p_exam_id <> 'rrb_ntpc'
     or p_mode not in ('practice', 'revision') then
    raise exception 'Invalid session configuration' using errcode = '22023';
  end if;
  select * into s from public.practice_sessions where id = p_session_id and user_id = p_user_id;
  if found then
    if s.exam_id <> p_exam_id or s.mode <> p_mode or s.requested_count <> p_count then
      raise exception 'Idempotency key reused' using errcode = '23505';
    end if;
    return to_jsonb(s) - 'user_id';
  end if;
  select array_agg(id order by ordering) into ids from (
    select q.id, md5(q.id::text || p_session_id::text) as ordering
    from public.questions q
    where q.exam_id = p_exam_id and q.active and q.source_verified
      and (p_mode = 'practice' or exists (
        select 1 from (
          select a.is_correct, a.created_at from public.attempts a
          where a.user_id = p_user_id and a.question_id = q.id
          order by a.created_at desc, a.id desc limit 1
        ) latest where not latest.is_correct and latest.created_at <= now() - interval '1 day'
      ))
    order by ordering limit p_count
  ) selected;
  if ids is null then raise exception 'No eligible verified questions' using errcode = 'P0002'; end if;
  insert into public.practice_sessions(id,user_id,exam_id,mode,requested_count,question_ids)
    values(p_session_id,p_user_id,p_exam_id,p_mode,p_count,ids) on conflict (id) do nothing;
  select * into s from public.practice_sessions where id = p_session_id and user_id = p_user_id;
  if not found or s.exam_id <> p_exam_id or s.mode <> p_mode or s.requested_count <> p_count then
    raise exception 'Idempotency key reused' using errcode = '23505';
  end if;
  return to_jsonb(s) - 'user_id';
end;
$$;

-- Session lock makes membership, expiry, grading, deduplication and persistence
-- one transaction. Neither the answer key nor the owner comes from client JSON.
create or replace function public.submit_practice_answer(
  p_user_id uuid, p_session_id uuid, p_question_id uuid,
  p_key uuid, p_answer text, p_elapsed integer
) returns jsonb language plpgsql security invoker set search_path = '' as $$
declare s public.practice_sessions; q public.questions; a public.attempts;
begin
  if p_answer not in ('A','B','C','D') or p_elapsed not between 0 and 3600000 then
    raise exception 'Invalid answer' using errcode = '22023';
  end if;
  select * into s from public.practice_sessions
    where id = p_session_id and user_id = p_user_id for update;
  if not found then raise exception 'Session not found' using errcode = 'P0002'; end if;
  if not p_question_id = any(s.question_ids) then
    raise exception 'Question not in session' using errcode = 'P0002';
  end if;
  select * into q from public.questions where id = p_question_id and active and source_verified;
  if not found then raise exception 'Question no longer published' using errcode = 'P0002'; end if;
  select * into a from public.attempts where user_id = p_user_id and idempotency_key = p_key;
  if found then
    if a.question_id <> p_question_id or a.answer_given <> p_answer or a.elapsed_ms <> p_elapsed
      or not exists(select 1 from public.practice_session_answers
                    where session_id = p_session_id and attempt_id = a.id) then
      raise exception 'Idempotency key reused' using errcode = '23505';
    end if;
  else
    if s.completed_at is not null or s.expires_at <= now() then
      raise exception 'Session closed' using errcode = '23514';
    end if;
    if exists(select 1 from public.practice_session_answers
              where session_id = p_session_id and question_id = p_question_id) then
      raise exception 'Question already answered' using errcode = '23505';
    end if;
    if q.answer_key not in ('A','B','C','D') then
      raise exception 'Invalid verified answer key' using errcode = '22000';
    end if;
    insert into public.attempts(user_id,question_id,is_correct,elapsed_ms,answer_given,idempotency_key)
      values(p_user_id,p_question_id,p_answer = q.answer_key,p_elapsed,p_answer,p_key) returning * into a;
    insert into public.practice_session_answers(session_id,question_id,attempt_id)
      values(p_session_id,p_question_id,a.id);
    if (select count(*) from public.practice_session_answers where session_id = p_session_id)
       = cardinality(s.question_ids) then
      update public.practice_sessions set completed_at = now() where id = p_session_id;
    end if;
  end if;
  return jsonb_build_object('saved',true,'is_correct',a.is_correct,'answer_key',q.answer_key,
    'solution_steps',q.solution_steps,'source_document',q.source_document,'source_page',q.source_page,
    'attempt_id',a.id,'session_id',s.id,'question_id',q.id);
end;
$$;

create or replace function public.due_revision(p_user_id uuid, p_limit integer)
returns jsonb language sql stable security invoker set search_path = '' as $$
  select coalesce(jsonb_agg(to_jsonb(items)), '[]'::jsonb) from (
    select q.id as question_id, q.question_text, q.source_document, q.source_page,
           latest.created_at + interval '1 day' as due_at
    from (
      select distinct on (question_id) question_id, is_correct, created_at
      from public.attempts where user_id = p_user_id
      order by question_id, created_at desc, id desc
    ) latest join public.questions q on q.id = latest.question_id
    where not latest.is_correct and latest.created_at <= now() - interval '1 day'
      and q.active and q.source_verified
    order by latest.created_at, q.id limit least(greatest(p_limit,1),50)
  ) items;
$$;
revoke all on function public.create_practice_session(uuid,uuid,text,integer,text) from public, anon, authenticated;
revoke all on function public.submit_practice_answer(uuid,uuid,uuid,uuid,text,integer) from public, anon, authenticated;
revoke all on function public.due_revision(uuid,integer) from public, anon, authenticated;
grant execute on function public.create_practice_session(uuid,uuid,text,integer,text) to service_role;
grant execute on function public.submit_practice_answer(uuid,uuid,uuid,uuid,text,integer) to service_role;
grant execute on function public.due_revision(uuid,integer) to service_role;
commit;
