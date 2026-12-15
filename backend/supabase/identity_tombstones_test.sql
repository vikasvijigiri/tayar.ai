begin;
do $$ declare digest text := repeat('a',64); blocked uuid; begin
 insert into public.identity_tombstones(provider,subject_fingerprint,key_version)
 values('firebase',digest,'v1');
 begin
   perform public.provision_firebase_identity_guarded('blocked-fixture',digest,'v1');
   raise exception 'Tombstoned identity was reprovisioned';
 exception when sqlstate='PT403' then null; end;
 if has_table_privilege('authenticated','public.identity_tombstones','SELECT') then
   raise exception 'Client can read identity tombstones';
 end if;
end $$;
rollback;
select 'Identity tombstone deny and client isolation verified' as evidence;
