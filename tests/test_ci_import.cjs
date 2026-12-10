const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),test=require('node:test');
const html=fs.readFileSync('app/index.html','utf8');
const logic=html.split('// CI_IMPORT_VALIDATOR_BEGIN')[1].split('// CI_IMPORT_VALIDATOR_END')[0];
const validate=vm.runInNewContext(logic+'\nvalidateCiReport');
const keys=['v3-admission','v3-sdk-contract','v3-launch-fixture','research-numeric','research-numeric-android','research-m06','research-m06-android'];
function valid(){return {scope:'FRESH_PUBLIC_RESEARCH_CI_CONCLUSIONS',sourceCommit:'a948e8d9e7e3ec99df403288b91338272e809c92',stageAcceptance:'NOT_ACCEPTED',productAcceptance:'NOT_RUN',V3Android:'BLOCKED',M06NumericalEngine:'NOT_VERIFIED',TC_CALC:'NOT_RUN',status:'PASS',labCommit:'a'.repeat(40),runId:123,jobs:Object.fromEntries(keys.map(k=>[k,'success'])),unexpectedJobs:[]};}
const read=x=>validate(JSON.stringify(x));
test('valid scoped pass',()=>assert.equal(read(valid()).jobs.length,7));
test('failure remains nonpass',()=>{const x=valid();x.jobs[keys[0]]='failure';x.status='NOT_PASS';assert.equal(read(x).status,'NOT_PASS');});
test('reject false success',()=>{const x=valid();x.jobs[keys[0]]='failure';assert.throws(()=>read(x));});
test('reject product promotion',()=>{const x=valid();x.V3Android='PASS';assert.throws(()=>read(x));});
test('reject wrong source',()=>{const x=valid();x.sourceCommit='b'.repeat(40);assert.throws(()=>read(x));});
test('reject missing job',()=>{const x=valid();delete x.jobs[keys[0]];assert.throws(()=>read(x));});
test('reject extra job',()=>{const x=valid();x.jobs.extra='success';assert.throws(()=>read(x));});
test('reject executable status',()=>{const x=valid();x.jobs[keys[0]]='<script>';assert.throws(()=>read(x));});
test('reject oversized report',()=>assert.throws(()=>validate(' '.repeat(32769))));
test('reject malformed JSON',()=>assert.throws(()=>validate('{bad')));

test('full public scoped report',()=>{const x=valid();x.scope='FRESH_FULL_PUBLIC_LAB_CI_CONCLUSIONS';x.finalWorkIsolation='PARTIAL';x.jobs={'baseline-v4':'success','public-research':'success','synthetic-user-isolation':'success'};assert.equal(read(x).jobs.length,3);assert.equal(read(x).full,true);});
test('reject full public isolation promotion',()=>{const x=valid();x.scope='FRESH_FULL_PUBLIC_LAB_CI_CONCLUSIONS';x.finalWorkIsolation='PASS';x.jobs={'baseline-v4':'success','public-research':'success','synthetic-user-isolation':'success'};assert.throws(()=>read(x));});

test('current scoped pin shown',()=>{const x=valid();x.scope='CURRENT_V4_SCOPED_CI_CONCLUSIONS';x.sourceCommit='c'.repeat(40);x.finalWorkIsolation='PARTIAL';x.jobs={journal:'success',injection:'success',revoke:'success'};assert.equal(read(x).sourceCommit,x.sourceCommit);assert.equal(read(x).current,true);x.sourceCommit='main';assert.throws(()=>read(x));});
