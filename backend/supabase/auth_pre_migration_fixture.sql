-- Synthetic legacy data before stable identity migration; disposable CI only.
insert into auth.users(id) values ('a2000000-0000-4000-8000-000000000001'), ('b2000000-0000-4000-8000-000000000002');
insert into public.questions(id,exam_id,question_text,options,answer_key,source_document)
values ('c2000000-0000-4000-8000-000000000003','rrb_ntpc','Synthetic migration fixture','["1","2","3","4"]','A','CI only');
insert into public.attempts(id,user_id,question_id,is_correct,elapsed_ms,confidence,answer_given,idempotency_key,created_at)
values ('d2000000-0000-4000-8000-000000000004','a2000000-0000-4000-8000-000000000001','c2000000-0000-4000-8000-000000000003',true,1234,4,'A','f2000000-0000-4000-8000-000000000006','2026-01-01T00:00:00Z'),
('e2000000-0000-4000-8000-000000000005','b2000000-0000-4000-8000-000000000002','c2000000-0000-4000-8000-000000000003',false,5678,2,'B',null,'2026-01-02T00:00:00Z');
create schema ci_evidence;
revoke all on schema ci_evidence from public, anon, authenticated;
create table ci_evidence.history_before as select id,to_jsonb(attempts) as payload from public.attempts;
