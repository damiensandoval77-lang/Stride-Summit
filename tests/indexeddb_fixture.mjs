/**
 * Minimal asynchronous IndexedDB API fixture for the cloud-function VM tests.
 * It implements only this app's open/get/put/abort/complete surface, including
 * isolated transaction copies and commit-time publication. It is not a browser
 * storage implementation or evidence of native cross-process persistence.
 * Native IndexedDB/Web Lock behavior is exercised by storage_stress.py.
 */
export function createIndexedDBFixture(){
 const databases=new Map();
 const clone=value=>structuredClone(value);
 const event=(target,type,extra={})=>target['on'+type]?.({type,target,...extra});
 const error=(name,message)=>new DOMException(message,name);

 function connection(database){
  let closed=false,upgrading=false;
  const db={
   onversionchange:null,
   get objectStoreNames(){return {contains:name=>database.stores.has(name)};},
   createObjectStore(name){
    if(!upgrading)throw error('InvalidStateError','No fixture version-change transaction');
    if(database.stores.has(name))throw error('ConstraintError','Fixture store already exists');
    database.stores.set(name,new Map());return {};
   },
   close(){closed=true;},
   transaction(name,mode='readonly'){
    if(closed)throw error('InvalidStateError','Fixture connection is closed');
    if(!database.stores.has(name))throw error('NotFoundError','Unknown fixture store');
    if(!['readonly','readwrite'].includes(mode))throw error('TypeError','Unsupported fixture transaction mode');
    const requests=[];let phase='queued',values,scheduled=false,complete;
    const done=new Promise(resolve=>{complete=resolve;});
    const before=database.tail;database.tail=before.then(()=>done);
    const tx={
     oncomplete:null,onabort:null,onerror:null,error:null,
     objectStore(storeName){
      if(storeName!==name)throw error('NotFoundError','Store is outside the fixture transaction');
      const enqueue=(operation,key,value)=>{
       if(!['queued','active'].includes(phase))throw error('TransactionInactiveError','Fixture transaction is not active');
       if(operation==='put'&&mode!=='readwrite')throw error('ReadOnlyError','Fixture transaction is read-only');
       const request={result:undefined,error:null,onsuccess:null,onerror:null,readyState:'pending'};
       requests.push({operation,key,value:clone(value),request});schedule();return request;
      };
      return {get:key=>enqueue('get',key),put:(value,key)=>enqueue('put',key,value)};
     },
     abort(){
      if(!['queued','active'].includes(phase))throw error('InvalidStateError','Fixture transaction cannot be aborted');
      phase='aborting';requests.length=0;
      setImmediate(()=>{phase='finished';try{event(tx,'abort');}finally{complete();}});
     },
    };
    function schedule(){
     if(scheduled||phase!=='active')return;scheduled=true;
     setImmediate(()=>{
      scheduled=false;if(phase!=='active')return;
      const next=requests.shift();
      if(!next){
       phase='committing';
       setImmediate(()=>{
        if(mode==='readwrite')database.stores.set(name,values);
        phase='finished';try{event(tx,'complete');}finally{complete();}
       });return;
      }
      const {operation,key,value,request}=next;
      try{
       if(operation==='put'){values.set(key,clone(value));request.result=key;}
       else request.result=clone(values.get(key));
       request.readyState='done';event(request,'success');
      }catch(failure){
       request.error=failure;request.readyState='done';tx.error=failure;
       event(request,'error');event(tx,'error');
       if(phase==='active')tx.abort();
      }
      schedule();
     });
    }
    before.then(()=>{
     if(phase!=='queued')return;
     values=new Map([...database.stores.get(name)].map(([key,value])=>[key,clone(value)]));
     phase='active';schedule();
    });
    return tx;
   },
  };
  return {db,setUpgrading:value=>{upgrading=value;}};
 }

 return {
  open(name,version=1){
   const request={result:undefined,error:null,transaction:null,onupgradeneeded:null,onsuccess:null,onerror:null,onblocked:null};
   setImmediate(()=>{
    try{
     let database=databases.get(name);
     if(!database){database={version:0,stores:new Map(),tail:Promise.resolve()};databases.set(name,database);}
     if(version<database.version)throw error('VersionError','Fixture database version is newer');
     const {db,setUpgrading}=connection(database);request.result=db;
     if(version>database.version){
      const oldVersion=database.version,previous=new Map(database.stores);let aborted=false;
      request.transaction={abort:()=>{aborted=true;}};setUpgrading(true);
      try{event(request,'upgradeneeded',{oldVersion,newVersion:version});}
      finally{setUpgrading(false);request.transaction=null;}
      if(aborted){database.stores=previous;throw error('AbortError','Fixture upgrade aborted');}
      database.version=version;
     }
     setImmediate(()=>event(request,'success'));
    }catch(failure){request.error=failure;event(request,'error');}
   });
   return request;
  },
 };
}
