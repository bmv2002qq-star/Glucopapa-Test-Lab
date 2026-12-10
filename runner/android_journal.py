"""Independent synthetic journal persistence smoke on an isolated API36 emulator."""
import argparse, re, shutil
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import CORE,JOURNAL,ACT,JACT,PKGS,UI,Blocked,HarnessError,command,preflight,require,sha_file,verify_apks
from .__main__ import load,write
from .core import TARGETS,VERSION
M02=PKGS['m02']
MACT=M02+'/org.glukopapa.v4.lite.working.WorkMealEntryActivity'
EMPTY='Нет записей за этот день.'
ONE='Показано записей: 1'
RECEIPT='Для этой попытки найдена квитанция CORE. Запись проверяйте в Журнале.'
CHECKS=[
 ('empty',JOURNAL,EMPTY),
 ('pending',M02,'Предложение отправлено. Откройте CORE и подтвердите факт.'),
 ('before_approval',JOURNAL,EMPTY),
 ('saved',CORE,'Факт сохранён.'),
 ('receipt',M02,RECEIPT),
 ('one_record',JOURNAL,ONE),
 ('before_correction',CORE,'Записанная порция: 37 г'),
 ('correction_saved',CORE,'Поправка сохранена.'),
 ('after_restart',CORE,'Записанная порция: 41 г'),
 ('original_retained',CORE,'Продукт: FixtureLabMeal'),
 ('receipt_retained',M02,RECEIPT),
 ('one_after_restart',JOURNAL,ONE)]
EXITS={'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}

def validate(r,out,manifest,code):
    status=r['status']; rows=r['assertions']
    if EXITS[status]!=code or r['scope']!='ANDROID_JOURNAL_SMOKE' or r['synthetic'] is not True or r['productAcceptance']!='NOT_RUN':raise ValueError('Wrong report scope')
    if r['plannedProductSha']!=TARGETS['V4']:raise ValueError('Wrong source pin')
    if len(rows)>len(CHECKS):raise ValueError('Unexpected assertions')
    names=[]
    for row,(ident,pkg,label) in zip(rows,CHECKS):
        if (row['id'],row['package'],row['expected'],row['actual'],row['status'])!=(ident,pkg,label,label,'PASS'):raise ValueError('Wrong assertion')
        name=row['evidence']
        if not re.fullmatch(r'ui-\d+\.xml',name):raise ValueError('Wrong evidence path')
        f=Path(out)/name
        if not f.is_file() or f.is_symlink() or sha_file(f)!=row['sha256']:raise ValueError('Evidence digest mismatch')
        root=ET.parse(f).getroot()
        if root.tag!='hierarchy' or not any(n.get('package')==pkg and label in (n.get('text'),n.get('content-desc')) for n in root.iter('node')):raise ValueError('Missing observation')
        names.append(name)
    if len(names)!=len(set(names)):raise ValueError('Reused observations')
    if status=='PASS':
        if len(rows)!=len(CHECKS) or r['productExecuted'] is not True or r['apkIdentity']!={role:dict(manifest['components'][role],package=pkg) for role,pkg in PKGS.items()}:raise ValueError('Incomplete journal smoke')
        ids=r.get('mealCodes',[])
        if len(ids)!=2 or ids[0]!=ids[1] or not re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}',ids[0]):raise ValueError('Original meal identity not preserved')
        for stage,idx in [('original',0),('corrected',1)]:
            name=r.get(stage+'CodeEvidence','')
            if not re.fullmatch(r'ui-\d+\.xml',name):raise ValueError('Wrong code evidence path')
            root=ET.parse(Path(out)/name).getroot()
            if not any(n.get('package')==CORE and n.get('text')=='Код записи еды: '+ids[idx] for n in root.iter('node')):raise ValueError('Missing code evidence')
    return status

class Probe:
    def __init__(self,adb,out,report):self.adb=adb;self.out=out;self.r=report;self.ui=UI(adb,out)
    def tap(self,pkg,label):return self.ui.find(pkg,label,True)
    def expect(self,pkg,label):return self.ui.find(pkg,label)
    def observe(self,ident):
        _,pkg,label=next(x for x in CHECKS if x[0]==ident)
        name=self.expect(pkg,label)
        self.r['assertions'].append({'id':ident,'package':pkg,'expected':label,'actual':label,'status':'PASS','evidence':name,'sha256':sha_file(self.out/name)})
        write(self.out/'checkpoint.json',self.r)
    def input(self,pkg,label,value):
        if label not in ('Поле названия','Поле количества'):
            self.tap(pkg,label);self.adb('shell','input','text',value);self.expect(pkg,value)
            state=self.adb('shell','dumpsys','input_method')
            if 'mInputShown=true' in state or 'mIsInputViewShown=true' in state:self.adb('shell','input','keyevent','4')
            return
        # The pinned V4 exposes stable content descriptions on these native fields.
        # A stale input-method dump is not evidence that Back will dismiss a keyboard.
        self.tap(pkg,label)
        def field(name,expected=None):
            root=ET.parse(self.out/name).getroot()
            matches=[n for n in root.iter('node') if n.get('package')==pkg
                and n.get('class')=='android.widget.EditText' and n.get('content-desc')==label]
            if len(matches)!=1 or matches[0].get('focused')!='true':
                raise Blocked('Input focus not established: '+label)
            if expected is not None and matches[0].get('text')!=expected:
                raise Blocked('Unexpected text in focused field: '+label)
            return root
        field(self.expect(pkg,label))
        if label=='Поле количества' and re.fullmatch(r'[0-9]+',value):
            # Observe each prefix before sending another key. Do not repair reversed
            # digits, accept alternate values or bypass the actual input widget.
            for i,char in enumerate(value):
                self.adb('shell','input','text',char)
                name=self.expect(pkg,value[:i+1])
                field(name,value[:i+1])
        else:
            self.adb('shell','input','text',value)
            name=self.expect(pkg,value)
        root=field(name,value)
        # Back is permitted only with an actually observed visible keyboard.
        keyboards={'com.google.android.inputmethod.latin','com.android.inputmethod.latin'}
        if any(n.get('package') in keyboards for n in root.iter('node')):
            self.adb('shell','input','keyevent','4')
            root=ET.parse(self.out/self.expect(pkg,label)).getroot()
            if not any(n.get('package')==pkg and n.get('content-desc')==label
                and n.get('text')==value for n in root.iter('node')):
                raise Blocked('Field disappeared or changed after keyboard dismissal: '+label)
    def select(self,pkg,label):
        name=self.expect(pkg,label);root=ET.parse(self.out/name).getroot()
        matches=[n for n in root.iter('node') if n.get('package')==pkg and n.get('text')==label]
        if len(matches)!=1:raise HarnessError('Ambiguous selector')
        x1,y1,x2,y2=map(int,re.findall(r'\d+',matches[0].get('bounds','')))
        if x1>=x2 or y1>=y2:raise HarnessError('Empty selector bounds')
        self.adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
    def snapshot(self,pkg,prefix):
        # Retrieve a new hierarchy and save it independently; no upstream PASS marker.
        self.adb('shell','rm','-f',self.ui.remote);self.adb('shell','uiautomator','dump',self.ui.remote)
        xml=self.adb('shell','cat',self.ui.remote);root=ET.fromstring(xml)
        values=[n.get('text','') for n in root.iter('node') if n.get('package')==pkg and n.get('text','').startswith(prefix)]
        if len(values)!=1:raise Blocked('Expected one row: '+prefix)
        self.ui.n+=1;name='ui-%02d.xml'%self.ui.n;(self.out/name).write_text(xml,encoding='utf-8')
        return values[0],name
    def details(self):
        self.tap(CORE,'Подробности записей')
        label,_=self.snapshot(CORE,'Еда · ')
        self.tap(CORE,label)
    def code(self,stage):
        label,name=self.snapshot(CORE,'Код записи еды: ')
        self.r['mealCodes'].append(label.removeprefix('Код записи еды: '));self.r[stage+'CodeEvidence']=name
    def restart(self):
        self.adb('shell','am','force-stop',CORE);self.ui.launch(ACT)
    def receipt(self,ident):
        self.ui.launch(MACT);self.tap(M02,'Проверить квитанцию');self.observe(ident)
    def journal(self,ident):
        self.ui.launch(JACT);self.observe(ident)
    def run(self):
        self.adb('shell','input','keyevent','82')
        self.adb('shell','settings','put','secure','show_ime_with_hard_keyboard','0')
        self.ui.launch(ACT)
        for label in ('Создать локальный профиль','Разрешить журнал','Разрешить предложения еды'):self.tap(CORE,label)
        self.journal('empty')
        self.ui.launch(MACT);self.expect(M02,'Подтверждение проходит в CORE.')
        self.input(M02,'Поле названия','FixtureLabMeal');self.input(M02,'Поле количества','37')
        self.tap(M02,'Выбор единицы или типа');self.select(M02,'Граммы')
        self.tap(M02,'Сейчас');self.tap(M02,'Отправить на подтверждение');self.observe('pending')
        self.journal('before_approval')
        self.ui.launch(ACT);self.tap(CORE,'Проверить предложение');self.expect(CORE,'Подтвердить запись');self.tap(CORE,'Сохранить факт');self.observe('saved')
        self.receipt('receipt');self.journal('one_record')
        self.ui.launch(ACT);self.details();self.observe('before_correction');self.code('original')
        self.tap(CORE,'Закрыть');self.restart();self.tap(CORE,'Журнал: поправки')
        self.expect(CORE,'Еда · №1');self.input(CORE,'Уточнённая порция','41')
        self.tap(CORE,'Проверить поправку');self.tap(CORE,'Сохранить поправку');self.observe('correction_saved')
        self.restart();self.details();self.observe('after_restart');self.observe('original_retained');self.code('corrected')
        self.adb('shell','am','force-stop',CORE);self.receipt('receipt_retained');self.journal('one_after_restart')

def verify_result(r,out,manifest,returncode):
    return validate(r,out,manifest,returncode)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial',required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--apks',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--execute-disposable',action='store_true');a=p.parse_args(argv)
    a.out.mkdir(parents=True,exist_ok=False)
    r={'scope':'ANDROID_JOURNAL_SMOKE','labVersion':VERSION,'synthetic':True,'plannedProductSha':TARGETS['V4'],'productAcceptance':'NOT_RUN','status':'BLOCKED','productExecuted':False,'assertions':[],'mealCodes':[],'coverage':'meal confirmation, amendment, receipt and restart smoke only','apkIdentity':None,'device':None}
    adb=lambda *x:command('adb','-s',a.serial,*x)
    try:
        require(bool(shutil.which('adb')),'ADB not available');r['device']=preflight(a.serial,adb);manifest=load(a.manifest);r['apkIdentity']=verify_apks(manifest,a.apks);require(a.execute_disposable,'Execution not requested');preflight(a.serial,adb)
        for role in PKGS:
            apk=a.apks/(role+'.apk');require(sha_file(apk)==r['apkIdentity'][role]['apkSha256'],'APK changed after verification')
            if adb('install',str(apk)).splitlines()[-1]!='Success':raise HarnessError('Install failed')
        r['productExecuted']=True;Probe(adb,a.out,r).run();r['status']='PASS';validate(r,a.out,manifest,0)
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except (HarnessError,OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,ET.ParseError) as e:r['status']='HARNESS_ERROR';r['reason']=str(e)
    finally:write(a.out/'report.json',r)
    print(r['status'],r.get('reason',''));return EXITS[r['status']]
if __name__=='__main__':raise SystemExit(main())
