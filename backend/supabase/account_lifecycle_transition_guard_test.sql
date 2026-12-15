begin;
do $$
declare u uuid; v uuid; r uuid:=gen_random_uuid(); target text;
begin
 insert into public.app_users default values returning id into u;
 insert into public.app_users default values returning id into v;
 foreach target in array array['recovery_review','deletion_pending','deleted'] loop
 begin
 perform public.transition_learner_access(u,0,target);
 raise exception 'Lifecycle request bypass accepted';
 exception when invalid_parameter_value then null; end;
 end loop;
 perform public.request_account_recovery(u,r);
 begin
 perform public.transition_learner_access(u,1,'active');
 raise exception 'Recovery review bypass accepted';
 exception when invalid_parameter_value then null; end;
 perform public.decide_account_recovery(r,1,gen_random_uuid(),gen_random_uuid(),'deny');
 begin
 perform public.transition_learner_access(u,2,'active');
 raise exception 'Denied recovery bypass accepted';
 exception when invalid_parameter_value then null; end;
 if (select access_state from public.app_users where id=u)<>'suspended' then raise exception 'Denied account changed'; end if;
 perform public.transition_learner_access(v,0,'suspended');
 perform public.transition_learner_access(v,1,'active');
 perform public.request_account_deletion(v,gen_random_uuid());
 begin
 perform public.transition_learner_access(v,3,'active');
 raise exception 'Deletion bypass accepted';
 exception when invalid_parameter_value then null; end;
 if (select access_state from public.app_users where id=v)<>'deletion_pending' then raise exception 'Deletion state changed'; end if;
end $$;
rollback;
select 'Generic lifecycle transition bypasses rejected; ordinary suspension preserved' as evidence;
