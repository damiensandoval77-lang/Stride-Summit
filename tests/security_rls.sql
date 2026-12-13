begin;
set local role authenticated;
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',true);
select set_config('request.jwt.claim.session_id','aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',true);
insert into public.stride_snapshots(user_id,revision,envelope) values ('11111111-1111-4111-8111-111111111111',1,'{"format":"stride-summit-encrypted-v1","salt":"a","iv":"b","ciphertext":"c"}');
do $$begin
 if (select count(*) from public.stride_snapshots)<>1 then raise exception 'owner read failed'; end if;
 begin
  insert into public.stride_snapshots(user_id,revision,envelope) values ('22222222-2222-4222-8222-222222222222',1,'{"format":"stride-summit-encrypted-v1","salt":"a","iv":"b","ciphertext":"c"}');
  raise exception 'cross-account insert allowed';
 exception when insufficient_privilege then null; end;
end$$;
select set_config('request.jwt.claim.sub','22222222-2222-4222-8222-222222222222',true);
select set_config('request.jwt.claim.session_id','bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',true);
do $$begin
 if (select count(*) from public.stride_snapshots)<>0 then raise exception 'cross-account read allowed'; end if;
 update public.stride_snapshots set revision=2 where user_id='11111111-1111-4111-8111-111111111111';
 if found then raise exception 'cross-account update allowed'; end if;
 delete from public.stride_snapshots where user_id='11111111-1111-4111-8111-111111111111';
 if found then raise exception 'cross-account delete allowed'; end if;
end$$;
reset role;
-- A correctly signed identity must still lose backup access after logout.
delete from auth.sessions where id='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
set local role authenticated;
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',true);
select set_config('request.jwt.claim.session_id','aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',true);
do $$begin
 if public.stride_session_active() then raise exception 'revoked session still active'; end if;
 if (select count(*) from public.stride_snapshots)<>0 then raise exception 'revoked session read allowed'; end if;
 update public.stride_snapshots set revision=3 where user_id='11111111-1111-4111-8111-111111111111';
 if found then raise exception 'revoked session update allowed'; end if;
 delete from public.stride_snapshots where user_id='11111111-1111-4111-8111-111111111111';
 if found then raise exception 'revoked session delete allowed'; end if;
 begin
  insert into public.stride_snapshots(user_id,revision,envelope) values ('11111111-1111-4111-8111-111111111111',1,'{"format":"stride-summit-encrypted-v1","salt":"a","iv":"b","ciphertext":"c"}');
  raise exception 'revoked session insert allowed';
 exception when insufficient_privilege then null; end;
end$$;
reset role;
set local role anon;
do $$begin
 begin perform count(*) from public.stride_snapshots; raise exception 'anon read allowed'; exception when insufficient_privilege then null; end;
 begin perform public.stride_session_active(); raise exception 'anon session lookup allowed'; exception when insufficient_privilege then null; end;
end$$;
rollback;
