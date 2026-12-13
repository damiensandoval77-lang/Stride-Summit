begin;
set local role authenticated;
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',true);
insert into public.stride_snapshots(user_id,revision,envelope) values ('11111111-1111-4111-8111-111111111111',1,'{"format":"stride-summit-encrypted-v1","salt":"a","iv":"b","ciphertext":"c"}');
do $$begin
 if (select count(*) from public.stride_snapshots)<>1 then raise exception 'owner read failed'; end if;
 begin
  insert into public.stride_snapshots(user_id,revision,envelope) values ('22222222-2222-4222-8222-222222222222',1,'{"format":"stride-summit-encrypted-v1","salt":"a","iv":"b","ciphertext":"c"}');
  raise exception 'cross-account insert allowed';
 exception when insufficient_privilege then null; end;
end$$;
select set_config('request.jwt.claim.sub','22222222-2222-4222-8222-222222222222',true);
do $$begin
 if (select count(*) from public.stride_snapshots)<>0 then raise exception 'cross-account read allowed'; end if;
 update public.stride_snapshots set revision=2 where user_id='11111111-1111-4111-8111-111111111111';
 if found then raise exception 'cross-account update allowed'; end if;
 delete from public.stride_snapshots where user_id='11111111-1111-4111-8111-111111111111';
 if found then raise exception 'cross-account delete allowed'; end if;
end$$;
reset role;
set local role anon;
do $$begin
 begin perform count(*) from public.stride_snapshots; raise exception 'anon read allowed'; exception when insufficient_privilege then null; end;
end$$;
rollback;
