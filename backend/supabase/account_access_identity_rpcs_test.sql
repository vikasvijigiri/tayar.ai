begin;
do $$
declare learner uuid; legacy uuid; subject text;
begin
  select public.provision_firebase_identity('ci-access-test') into learner;
  perform public.transition_learner_access(learner,0,'deletion_pending');
  begin
    perform public.provision_firebase_identity('ci-access-test');
    raise exception 'Restricted onboarding accepted';
  exception when sqlstate 'PT403' then null;
  end;
  if (select count(*) from public.user_identities where provider='firebase' and provider_subject='ci-access-test')<>1 then raise exception 'Identity mapping changed'; end if;
  select app_user_id,provider_subject into legacy,subject from public.user_identities where provider='supabase' order by app_user_id limit 1;
  perform public.transition_learner_access(legacy,0,'suspended');
  begin
    perform public.link_firebase_identity(subject,'ci-restricted-link');
    raise exception 'Restricted linking accepted';
  exception when sqlstate 'PT403' then null;
  end;
  if exists(select 1 from public.user_identities where provider_subject='ci-restricted-link') then raise exception 'Restricted mapping created'; end if;
end $$;
rollback;
select 'Restricted onboarding and linking denied transactionally' as evidence;
