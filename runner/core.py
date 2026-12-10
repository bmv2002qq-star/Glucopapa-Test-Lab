"""Offline synthetic fixture engine. No medical predictions or device access."""
import hashlib, json, math, random, re, os
from datetime import datetime, timezone, timedelta

VERSION = '0.1.0-dev18'
TARGETS = {'V4': 'a948e8d9e7e3ec99df403288b91338272e809c92', 'V3': None}
if os.environ.get('LAB_V4_TARGET'):
    pin=os.environ['LAB_V4_TARGET']
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted' or not re.fullmatch(r'[a-f0-9]{40}',pin):raise ValueError('Invalid hosted V4 target pin')
    TARGETS['V4']=pin
PROFILES = ('normal', 'stable', 'fall', 'rise', 'variable')
FAULTS = ('normal', 'missing', 'duplicate', 'conflict')

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')

def digest(obj): return hashlib.sha256(canonical(obj)).hexdigest()

def integer(v, lo, hi): return type(v) is int and lo <= v <= hi

def validate(s):
    if not isinstance(s, dict): raise ValueError('scenario must be an object')
    required = {'schemaVersion','scenarioId','version','seed','synthetic','relativeTime','events','expected','timeout','applicableTarget','requiredCapabilities','cgm'}
    if set(s) != required: raise ValueError('missing or unknown scenario fields')
    if type(s['schemaVersion']) is not int or s['schemaVersion'] != 1 or s['synthetic'] is not True: raise ValueError('synthetic schema 1 required')
    if not isinstance(s['scenarioId'], str) or not re.fullmatch(r'S(?:0[1-9]|10)',s['scenarioId']): raise ValueError('scenarioId')
    if not integer(s['version'],1,100000) or not integer(s['seed'],0,2**32-1) or not integer(s['timeout'],1,3600): raise ValueError('version/seed/timeout')
    if s['relativeTime'] != 'anchor_utc_ms' or s['applicableTarget'] not in ('V4','V3'): raise ValueError('time/target')
    c=s['cgm']
    if not isinstance(c,dict) or set(c)!= {'hours','stepMinutes','profile','fault'} or c['hours'] not in (6,24,72) or type(c['hours']) is not int or c['stepMinutes']!=5 or type(c['stepMinutes']) is not int or c['profile'] not in PROFILES or c['fault'] not in FAULTS: raise ValueError('CGM configuration')
    for k in ('expected','requiredCapabilities'):
        if not isinstance(s[k],list) or not s[k] or any(not isinstance(x,str) or not x.strip() for x in s[k]) or len(set(s[k]))!=len(s[k]): raise ValueError(k)
    if not isinstance(s['events'],list): raise ValueError('events')
    prev=-c['hours']*60
    for e in s['events']:
        if not isinstance(e,dict) or set(e)!= {'offsetMinutes','type','label'} or not integer(e['offsetMinutes'],-c['hours']*60,-1) or e['offsetMinutes']<prev or e['type'] not in ('meal','recorded_injection','activity','illness','settings','source_loss','restart','cgm') or not isinstance(e['label'],str) or not e['label'].strip(): raise ValueError('event')
        prev=e['offsetMinutes']
    return s

def parse_anchor(value):
    t=datetime.fromisoformat(value.replace('Z','+00:00'))
    if t.tzinfo is None or t.utcoffset()!=timedelta(0): raise ValueError('explicit UTC anchor required')
    return int(t.timestamp()*1000)

def generate(s, anchor_ms):
    validate(s)
    if not integer(anchor_ms, 259200000, 253402300799999): raise ValueError('invalid anchor')
    c=s['cgm']; n=c['hours']*12; rng=random.Random(s['seed']); points=[]
    for i in range(n):
        h=i/12; p=i/max(1,n-1); noise=(rng.random()-.5)*8
        base={'normal': 112+22*math.sin(h*math.pi/6)+14*math.sin(h*math.pi/2), 'stable':108+4*math.sin(h), 'fall':180-120*p, 'rise':72+150*p, 'variable':135+65*math.sin(h*math.pi/2)}[c['profile']]
        points.append({'timestamp':anchor_ms-(n-i)*300000,'mgdl':max(40,min(400,round(base+noise)))})
    i=n//2
    if c['fault']=='missing': del points[i]
    elif c['fault']=='duplicate': points.insert(i,dict(points[i]))
    elif c['fault']=='conflict': points.insert(i,{**points[i],'mgdl':points[i]['mgdl']+1})
    return {'synthetic':True,'unit':'mg/dL','anchorUtcMs':anchor_ms,'points':points,'events':[{**e,'timestamp':anchor_ms+e['offsetMinutes']*60000} for e in s['events']]}

def check_series(fixture, reference):
    """Compare observations to independently supplied fixed expectations."""
    pts=fixture['points']; times=[p['timestamp'] for p in pts]; values=[p['mgdl'] for p in pts]
    actual={'count':len(pts),'unique':len(set(times)),'ordered':times==sorted(times),'strictlyIncreasing':all(a<b for a,b in zip(times,times[1:])),'minSpacingMs':min((b-a for a,b in zip(times,times[1:])),default=None),'maxSpacingMs':max((b-a for a,b in zip(times,times[1:])),default=None),'firstOffsetMs':times[0]-fixture['anchorUtcMs'] if times else None,'lastOffsetMs':times[-1]-fixture['anchorUtcMs'] if times else None,'validMgdl':all(integer(v,40,400) for v in values),'unit':fixture['unit']}
    if not reference or set(reference)!=set(actual): raise ValueError('complete reference required')
    checks=[{'id':k,'expected':v,'actual':actual[k],'status':'PASS' if type(v)==type(actual[k]) and v==actual[k] else 'FAIL'} for k,v in reference.items()]
    return checks
