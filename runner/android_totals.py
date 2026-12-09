"""Independent S07 synthetic nutrient totals, zero vs unknown smoke on an isolated API36 emulator."""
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
 ('ready',M02,'Подтверждение проходит в CORE.'),
 ('catalog_selected',M02,'Выбран продукт из каталога. Укажите съеденное количество и время.'),
 ('pending',M02,'Предложение отправлено. Откройте CORE и подтвердите факт.'),
 ('saved',CORE,'Факт сохранён.'),
 ('receipt',M02,RECEIPT),
 ('one_record',JOURNAL,ONE),
 ('confirmed_detail',CORE,'Подтверждённая запись'),
 ('carbs',CORE,'Всего углеводов: 10 г'),
 ('protein_unknown',CORE,'Всего белков: не указано'),
 ('fat_zero',CORE,'Всего жиров: 0 г'),
 ('energy_unknown',CORE,'Всего энергии: не указано')]

EXITS={'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}

def validate(r,out,manifest,code):
    status=r['status']; rows=r['assertions']
    if EXITS[status]!=code or r['scope']!='ANDROID_TOTALS_SMOKE' or r['synthetic'] is not True or r['productAcceptance']!='NOT_RUN':raise ValueError('Wrong report scope')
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
        if len(rows)!=len(CHECKS) or r['productExecuted'] is not True or r['apkIdentity']!={role:dict(manifest['components'][role],package=pkg) for role,pkg in PKGS.items()}:raise ValueError('Incomplete totals smoke')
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
        self.tap(pkg,label);self.adb('shell','input','text',value);self.expect(pkg,value)
        state=self.adb('shell','dumpsys','input_method')
        if 'mInputShown=true' in state or 'mIsInputViewShown=true' in state:self.adb('shell','input','keyevent','4')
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
        self.adb('shell','settings','put','secure','show_ime_with_hard_keyboard','1')
        self.ui.launch(ACT)
        for label in ('Создать локальный профиль','Разрешить журнал','Разрешить предложения еды'):self.tap(CORE,label)
        self.journal('empty');self.ui.launch(MACT);self.observe('ready')
        self.tap(M02,'Новый продукт')
        self.input(M02,'Название продукта','FixtureLabTotals')
        self.input(M02,'Источник на этикетке','FixtureLabel')
        self.tap(M02,'Единица каталога');self.select(M02,'На 100 г')
        self.input(M02,'Углеводы на 100','25')
        self.input(M02,'Жиры на 100','0')
        self.tap(M02,'Сохранить продукт');self.observe('catalog_selected')
        self.input(M02,'Поле количества','40');self.tap(M02,'Сейчас');self.tap(M02,'Отправить на подтверждение');self.observe('pending')
        self.ui.launch(ACT);self.tap(CORE,'Проверить предложение');self.expect(CORE,'Подтвердить запись');self.tap(CORE,'Сохранить факт');self.observe('saved')
        self.receipt('receipt');self.journal('one_record')
        self.restart();self.details()
        for ident in ('confirmed_detail','carbs','protein_unknown','fat_zero','energy_unknown'):self.observe(ident)

def verify_result(r,out,manifest,returncode):
    return validate(r,out,manifest,returncode)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial',required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--apks',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--execute-disposable',action='store_true');a=p.parse_args(argv)
    a.out.mkdir(parents=True,exist_ok=False)
    r={'scope':'ANDROID_TOTALS_SMOKE','labVersion':VERSION,'synthetic':True,'plannedProductSha':TARGETS['V4'],'productAcceptance':'NOT_RUN','status':'BLOCKED','productExecuted':False,'assertions':[],'mealCodes':[],'coverage':'label-derived recorded totals after restart; zero distinct from missing, no medical calculation','apkIdentity':None,'device':None}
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
