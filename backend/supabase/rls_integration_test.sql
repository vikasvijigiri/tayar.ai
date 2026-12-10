-- Integration test for the actual PostgreSQL RLS policies and role grants.
-- Runs only against the disposable PostgreSQL database created by backend-ci.yml.
BEGIN;

INSERT INTO auth.users (id) VALUES
  ('10000000-0000-4000-8000-000000000001'),
  ('20000000-0000-4000-8000-000000000002')
ON CONFLICT (id) DO NOTHING;

SET LOCAL ROLE service_role;
INSERT INTO public.questions (
  id, exam_id, question_text, options, answer_key,
  source_document, source_page, source_verified, active
) VALUES (
  '30000000-0000-4000-8000-000000000003',
  'rrb_ntpc',
  'RLS integration fixture question',
  '["A) one", "B) two", "C) three", "D) four"]'::jsonb,
  'A',
  'CI-only RLS fixture',
  '1',
  true,
  true
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.attempts (user_id, question_id, is_correct, elapsed_ms)
VALUES
  ('10000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000003', true, 1000),
  ('20000000-0000-4000-8000-000000000002', '30000000-0000-4000-8000-000000000003', false, 2000);
RESET ROLE;

SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claim.sub', '10000000-0000-4000-8000-000000000001', true);
DO $$
DECLARE visible_attempts integer;
BEGIN
  SELECT count(*) INTO visible_attempts FROM public.attempts;
  IF visible_attempts <> 1 THEN
    RAISE EXCEPTION 'User A should see exactly one own attempt; saw %', visible_attempts;
  END IF;
  IF has_table_privilege(current_user, 'public.attempts', 'INSERT')
     OR has_table_privilege(current_user, 'public.attempts', 'UPDATE')
     OR has_table_privilege(current_user, 'public.attempts', 'DELETE') THEN
    RAISE EXCEPTION 'Authenticated users must not directly mutate attempts';
  END IF;
  IF has_table_privilege(current_user, 'public.questions', 'SELECT') THEN
    RAISE EXCEPTION 'Authenticated users must not directly read the protected question table';
  END IF;
END $$;

SELECT set_config('request.jwt.claim.sub', '20000000-0000-4000-8000-000000000002', true);
DO $$
DECLARE visible_attempts integer;
BEGIN
  SELECT count(*) INTO visible_attempts FROM public.attempts;
  IF visible_attempts <> 1 THEN
    RAISE EXCEPTION 'User B should see exactly one own attempt; saw %', visible_attempts;
  END IF;
END $$;
RESET ROLE;

DO $$
BEGIN
  IF has_table_privilege('anon', 'public.attempts', 'SELECT')
     OR has_table_privilege('anon', 'public.attempts', 'INSERT')
     OR has_table_privilege('anon', 'public.questions', 'SELECT') THEN
    RAISE EXCEPTION 'Anonymous role has an unexpected table privilege';
  END IF;
END $$;

ROLLBACK;
