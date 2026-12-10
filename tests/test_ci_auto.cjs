const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),test=require('node:test');
const html=fs.readFileSync('app/index.html','utf8');
const source=html.split('// CI_AUTO_POLICY_BEGIN')[1].split('// CI_AUTO_POLICY_END')[0];
const next=vm.runInNewContext(source+'\nnextCiAction');
const active={connected:true,enabled:true,visible:true,busy:false,request:{state:'IN_PROGRESS',runId:123},fetched:null,attempts:0};
const done={...active,request:{state:'COMPLETED',runId:123,conclusion:'success'}};
test('active run refresh only',()=>assert.equal(next(active),'refresh'));
test('uncertain submission refresh only',()=>assert.equal(next({...active,request:{state:'SUBMIT_UNKNOWN',runId:null}}),'refresh'));
test('completed success fetch',()=>assert.equal(next(done),'report'));
test('completed failure fetch',()=>assert.equal(next({...done,request:{...done.request,conclusion:'failure'}}),'report'));
test('cancelled never fetch',()=>assert.equal(next({...done,request:{...done.request,conclusion:'cancelled'}}),null));
test('no run or invalid id',()=>{assert.equal(next({...active,request:null}),null);assert.equal(next({...done,request:{...done.request,runId:0}}),null);});
test('no overlapping requests',()=>assert.equal(next({...active,busy:true}),null));
test('no action when disabled or hidden or disconnected',()=>{for(const key of ['enabled','visible','connected'])assert.equal(next({...active,[key]:false}),null);});
test('no repeated successful archive fetch',()=>assert.equal(next({...done,fetched:123}),null));
test('bounded report retries',()=>assert.equal(next({...done,attempts:3}),null));

test('definite non-submission does not refresh',()=>assert.equal(next({...active,request:{state:'NOT_SUBMITTED',runId:null}}),null));
