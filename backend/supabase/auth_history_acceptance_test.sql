-- Disposable database only. All fixture writes rolled back.
begin;
insert into auth.users(id) values ('a1000000-0000-4000-8000-000000000001'), ('b1000000-0000-4000-8000-000000000002');
insert into public.questions(id,exam_id,question_text,options,answer_key,source_document)
values ('c1000000-0000-4000-8000-000000000003','rrb_ntpc','CI fixture','["1","2","3","4"]','A','CI fixture');
insert into public.attempts(id,user_id,question_id,is_correct,elapsed_ms,answer_given)
values ('d1000000-0000-4000-8000-000000000004','a1000000-0000-4000-8000-000000000001','c1000000-0000-4000-8000-000000000003',true,1234,'A'),
('e1000000-0000-4000-8000-000000000005','b1000000-0000-4000-8000-000000000002','c1000000-0000-4000-8000-000000000003',false,5678,'B');
do $$
begin
  if public.link_firebase_identity('a1000000-0000-4000-8000-000000000001','ci-history-a') <> 'a1000000-0000-4000-8000-000000000001'::uuid then
    raise exception 'Legacy identity changed';
  end if;
  if not exists(select 1 from public.attempts where id='d1000000-0000-4000-8000-000000000004' and user_id='a1000000-0000-4000-8000-000000000001' and is_correct and elapsed_ms=1234 and answer_given='A') then
    raise exception 'History changed during linking';
  end if;
end $$;
set local role authenticated;
select set_config('request.jwt.claim.sub','a1000000-0000-4000-8000-000000000001',true);
do $$
begin
  if (select count(*) from public.attempts where id in ('d1000000-0000-4000-8000-000000000004','e1000000-0000-4000-8000-000000000005')) <> 1
     or exists(select 1 from public.attempts where id='e1000000-0000-4000-8000-000000000005') then
    raise exception 'Learner A isolation failed';
  end if;
end $$;
select set_config('request.jwt.claim.sub','b1000000-0000-4000-8000-000000000002',true);
do $$
begin
  if (select count(*) from public.attempts where id in ('d1000000-0000-4000-8000-000000000004','e1000000-0000-4000-8000-000000000005')) <> 1
     or exists(select 1 from public.attempts where id='d1000000-0000-4000-8000-000000000004') then
    raise exception 'Learner B isolation failed';
  end if;
end $$;
reset role;
rollback;
