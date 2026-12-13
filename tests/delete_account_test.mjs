/** Server handler contract tests with a synthetic Auth/PostgREST service. */
import assert from 'node:assert/strict';
import {createDeleteAccountHandler} from '../supabase/functions/stride-delete-account/handler.ts';
const user='11111111-1111-4111-8111-111111111111', other='22222222-2222-4222-8222-222222222222';
const config={url:'https://fixture.supabase.co',publishableKey:'fixture-public',serviceRoleKey:'fixture-server-only',allowedOrigins:[
 'https://damiensandoval77-lang.github.io',
 'https://stride-summit-verified.modernferret3.chatgpt.site',
]};
let checks=0;
async function scenario(overrides={}){
 const calls=[];
 const fetcher=async(url,options)=>{
  const path=new URL(url).pathname+new URL(url).search;
  calls.push({path,...options,body:options.body?JSON.parse(options.body):null});
  let payload={},status=200;
  if(path==='/auth/v1/user'){payload={id:user,email:'fixture@example.invalid'};status=overrides.userStatus||200;}
  else if(path==='/rest/v1/rpc/stride_session_active'){payload=overrides.active??true;status=overrides.sessionStatus||200;}
  else if(path==='/auth/v1/token?grant_type=password'){payload={access_token:'fresh-token-only',user:{id:overrides.reauthUser||user}};status=overrides.passwordStatus||200;}
  else if(path==='/auth/v1/logout?scope=global')status=overrides.logoutStatus||200;
  else if(path==='/auth/v1/admin/users/'+user)status=overrides.deleteStatus||200;
  else throw Error('Unexpected request '+path);
  return new Response(JSON.stringify(payload),{status,headers:{'Content-Type':'application/json'}});
 };
 const body=overrides.body??{password:'synthetic-test-password',confirmation:'DELETE'};
 const headers={origin:overrides.origin??config.allowedOrigins[0],'content-type':'application/json',authorization:overrides.auth??'Bearer valid-user-token'};
 if(overrides.omitOrigin)delete headers.origin;
 const request=new Request(config.url+'/functions/v1/stride-delete-account',{method:overrides.method||'POST',headers,...(overrides.method==='OPTIONS'?{}:{body:JSON.stringify(body)})});
 const response=await createDeleteAccountHandler(config,fetcher)(request);
 return {response,calls};
}
function check(condition,label){assert.ok(condition,label);checks++;console.log('PASS '+label);}
let r=await scenario();
check(r.response.status===200&&(await r.response.json()).deleted===true,'valid caller reauthentication and account deletion');
check(r.calls.map(c=>c.path).join('|')==='/auth/v1/user|/rest/v1/rpc/stride_session_active|/auth/v1/token?grant_type=password|/auth/v1/logout?scope=global|/auth/v1/admin/users/'+user,'verify identity and active session, reauthenticate, revoke, then delete');
check(r.calls[2].body.email==='fixture@example.invalid','reauthentication uses Auth-returned email');
check(r.calls.every((c,i)=>i===4||!JSON.stringify(c).includes(config.serviceRoleKey)),'privileged key used only for server-side admin deletion');
r=await scenario({body:{password:'synthetic-test-password',confirmation:'DELETE',user_id:other,email:'attacker@example.invalid'}});
check(r.calls.at(-1).path.endsWith(user)&&r.calls[2].body.email==='fixture@example.invalid','injected account ID and email cannot redirect deletion');
for(const [values,status,label] of [
 [{origin:'https://evil.example.invalid'},403,'foreign origin rejected'],
 [{auth:'Bearer invalid'},401,'invalid bearer rejected'],
 [{body:{password:'synthetic-test-password',confirmation:'delete'}},400,'typed confirmation enforced'],
 [{body:{password:'x'.repeat(3000),confirmation:'DELETE'}},413,'oversized input rejected'],
 [{userStatus:401},401,'invalid real Auth token rejected'],
 [{active:false},401,'revoked session rejected'],
 [{sessionStatus:500},503,'session validation fails closed'],
 [{passwordStatus:400},403,'wrong current password rejected'],
 [{passwordStatus:429},429,'reauthentication throttling preserved'],
 [{reauthUser:other},403,'reauthentication identity mismatch rejected'],
 [{logoutStatus:500},503,'failed revocation stops deletion'],
 [{deleteStatus:500},503,'failed admin deletion never reports success'],
 ]){
 r=await scenario(values);check(r.response.status===status,label);
 if(!values.deleteStatus)check(!r.calls.some(c=>c.path.startsWith('/auth/v1/admin/')),label+' without any admin deletion');
}
r=await scenario({method:'OPTIONS'});check(r.response.status===204&&r.calls.length===0,'browser CORS preflight makes no Auth calls');
for(const origin of config.allowedOrigins){
 r=await scenario({origin,method:'OPTIONS'});
 check(r.response.status===204&&r.calls.length===0&&r.response.headers.get('Access-Control-Allow-Origin')===origin&&r.response.headers.get('Vary')==='Origin','exact allowed origin has matching preflight response: '+origin);
 r=await scenario({origin});
 check(r.response.status===200&&(await r.response.json()).deleted===true&&r.response.headers.get('Access-Control-Allow-Origin')===origin&&r.calls.at(-1).path.endsWith(user),'exact allowed origin retains authenticated caller-only deletion: '+origin);
}
for(const origin of [
 'https://stride-summit-verified.modernferret3.chatgpt.site.evil.example',
 'https://other.modernferret3.chatgpt.site',
 'https://damiensandoval77-lang.github.io.evil.example',
 'http://stride-summit-verified.modernferret3.chatgpt.site',
 'null',
]){
 for(const method of ['POST','OPTIONS']){
  r=await scenario({origin,method});
  check(r.response.status===403&&r.calls.length===0&&r.response.headers.get('Access-Control-Allow-Origin')===null,'unapproved origin rejected before Auth for '+method+': '+origin);
 }
}
r=await scenario({omitOrigin:true});check(r.response.status===403&&r.calls.length===0&&r.response.headers.get('Access-Control-Allow-Origin')===null,'missing origin rejected without Auth calls or CORS grant');
console.log(`${checks}/${checks} deletion handler checks passed (synthetic API; not hosted account acceptance).`);
