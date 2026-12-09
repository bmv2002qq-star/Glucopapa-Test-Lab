"""Independent S06 synthetic record-link smoke; no dose calculation or medical device."""
import argparse,re,shutil,time
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_journal import Probe,M02,MACT,EMPTY,ONE,RECEIPT,EXITS
from .android_s02 import CORE,JOURNAL,ACT,JACT,PKGS,Blocked,HarnessError,command,preflight,require,sha_file,verify_apks
from .__main__ import load,write
from .core import TARGETS,VERSION
M03=PKGS['m03']
IACT=M03+'/org.glukopapa.v4.lite.working.WorkInjectionEntryActivity'
UNKNOWN='aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'
PENDING='Предложение отправлено. Откройте CORE и подтвердите факт.'
LINK='Код связанной еды: '
TWO='Показано записей: 2'

def checks(code):
    return [
      ('empty',JOURNAL,EMPTY),('meal_pending',M02,PENDING),('meal_saved',CORE,'Факт сохранён.'),
      ('meal_receipt',M02,RECEIPT),('meal_count',JOURNAL,ONE),
      ('meal_identity',CORE,'Код записи еды: '+code),
      ('invalid_pending',M03,PENDING),('invalid_link',CORE,LINK+UNKNOWN),
      ('invalid_rejected',CORE,'Инъекция не записана: связанная запись еды недоступна. Проверьте Журнал.'),
      ('invalid_no_write',JOURNAL,ONE),('invalid_closed',M03,'Локальная попытка закрыта.'),
      ('valid_pending',M03,PENDING),('valid_link',CORE,LINK+code),
      ('valid_saved',CORE,'Факт сохранён.'),('injection_receipt',M03,RECEIPT),
      ('two_records',JOURNAL,TWO),('link_after_restart',CORE,LINK+code)]

def observed_label(root,pkg,label,ident):
    # Native review dialog contains several lines in one TextView.
    # Require an entire line, not an arbitrary substring or a different package.
    multiline=ident in ('invalid_link','valid_link','void_link')
    return any(n.get('package')==pkg and any(
        label in (v or '').splitlines() if multiline else v==label
        for v in (n.get('text'),n.get('content-desc')))
        for n in root.iter('node'))


def validate(r,out,manifest,exitcode):
    status=r['status']; rows=r['assertions']; code=r.get('mealCode') or ''
    if EXITS[status]!=exitcode or r['scope']!='ANDROID_INJECTION_LINK_SMOKE' or r['synthetic'] is not True or r['productAcceptance']!='NOT_RUN' or r['plannedProductSha']!=TARGETS['V4']:raise ValueError('Scope or exit mismatch')
    names=[]
    expected=checks(code)
    if len(rows)>len(expected):raise ValueError('Unexpected evidence count')
    for row,(ident,pkg,label) in zip(rows,expected):
        if (row['id'],row['package'],row['expected'],row['actual'],row['status'])!=(ident,pkg,label,label,'PASS'):raise ValueError('Assertion mismatch')
        name=row['evidence']
        if not re.fullmatch(r'ui-\d+\.xml',name):raise ValueError('Invalid evidence name')
        f=Path(out)/name
        if not f.is_file() or f.is_symlink() or sha_file(f)!=row['sha256']:raise ValueError('Evidence digest mismatch')
        root=ET.parse(f).getroot()
        if root.tag!='hierarchy' or not observed_label(root,pkg,label,ident):raise ValueError('Observation missing')
        names.append(name)
    if len(names)!=len(set(names)):raise ValueError('Repeated XML evidence')
    if status=='PASS':
        if len(rows)!=len(expected) or r['productExecuted'] is not True or not re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}',code) or code==UNKNOWN:raise ValueError('Incomplete linked record proof')
        if r['apkIdentity']!={role:dict(manifest['components'][role],package=pkg) for role,pkg in PKGS.items()}:raise ValueError('Wrong APK identity')
    return status

class LinkProbe(Probe):
    def observe(self,ident):
        _,pkg,label=next(x for x in checks(self.r.get('mealCode') or '') if x[0]==ident)
        if ident in ('invalid_link','valid_link','void_link'):
            name=self.review_line(pkg,label,ident)
        else:
            name=self.expect(pkg,label)
        self.r['assertions'].append({'id':ident,'package':pkg,'expected':label,'actual':label,'status':'PASS','evidence':name,'sha256':sha_file(self.out/name)})
        write(self.out/'checkpoint.json',self.r)
    def review_line(self,pkg,label,ident):
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            self.adb('shell','rm','-f',self.ui.remote)
            self.adb('shell','uiautomator','dump',self.ui.remote)
            xml=self.adb('shell','cat',self.ui.remote)
            root=ET.fromstring(xml)
            if observed_label(root,pkg,label,ident):
                self.ui.n+=1;name='ui-%02d.xml'%self.ui.n
                (self.out/name).write_text(xml,encoding='utf-8')
                return name
            time.sleep(.3)
        raise Blocked('Exact meal-code line not observed in native review dialog')
    def form(self,pkg,act,title,quantity,selector,pending,code=None):
        self.ui.launch(act)
        if code is not None:
            self.tap(pkg,'Связать с записью еды')
            self.input(pkg,'Поле кода еды',code)
            self.tap(pkg,'Указать связь')
        self.input(pkg,'Поле названия',title);self.input(pkg,'Поле количества',quantity)
        self.tap(pkg,'Выбор единицы или типа');self.select(pkg,selector)
        self.tap(pkg,'Сейчас');self.tap(pkg,'Отправить на подтверждение');self.observe(pending)
    def approve(self,link=None):
        self.ui.launch(ACT);self.tap(CORE,'Проверить предложение');self.expect(CORE,'Подтвердить запись')
        if link:self.observe(link)
        self.tap(CORE,'Сохранить факт')
    def run(self):
        self.adb('shell','input','keyevent','82')
        self.adb('shell','settings','put','secure','show_ime_with_hard_keyboard','1')
        self.ui.launch(ACT)
        for label in ('Создать локальный профиль','Разрешить журнал','Разрешить предложения еды','Разрешить предложения инъекций'):self.tap(CORE,label)
        self.journal('empty')
        self.form(M02,MACT,'FixtureLabLinkedMeal','42','Граммы','meal_pending')
        self.approve();self.observe('meal_saved');self.receipt('meal_receipt');self.journal('meal_count')
        self.ui.launch(ACT);self.details()
        label,_=self.snapshot(CORE,'Код записи еды: ')
        self.r['mealCode']=label.removeprefix('Код записи еды: ')
        require(bool(re.fullmatch(r'[a-f0-9-]{36}',self.r['mealCode'])) and self.r['mealCode']!=UNKNOWN,'Unexpected meal identity')
        self.observe('meal_identity')
        self.tap(CORE,'Закрыть');self.restart();self.expect(CORE,'Проверить предложение')
        self.form(M03,IACT,'FixtureLabRecordedShot','2','Быстрый','invalid_pending',UNKNOWN)
        self.approve('invalid_link');self.observe('invalid_rejected');self.journal('invalid_no_write')
        self.ui.launch(IACT);self.tap(M03,'Закрыть попытку');self.tap(M03,'Закрыть');self.observe('invalid_closed')
        self.form(M03,IACT,'FixtureLabRecordedShot','2','Быстрый','valid_pending',self.r['mealCode'])
        self.approve('valid_link');self.observe('valid_saved')
        self.ui.launch(IACT);self.tap(M03,'Проверить квитанцию');self.observe('injection_receipt')
        self.journal('two_records');self.restart();self.tap(CORE,'Подробности записей')
        label,_=self.snapshot(CORE,'Инъекция · быстрый · ');self.tap(CORE,label);self.observe('link_after_restart')

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial',required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--apks',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--execute-disposable',action='store_true');a=p.parse_args(argv)
    a.out.mkdir(parents=True,exist_ok=False)
    r={'scope':'ANDROID_INJECTION_LINK_SMOKE','scenarioId':'S06','labVersion':VERSION,'synthetic':True,'plannedProductSha':TARGETS['V4'],'productAcceptance':'NOT_RUN','status':'BLOCKED','productExecuted':False,'assertions':[],'mealCode':None,'apkIdentity':None,'device':None,'coverage':'known and unknown meal link, receipt, restart; voided meal case not run'}
    adb=lambda *x:command('adb','-s',a.serial,*x)
    try:
        require(bool(shutil.which('adb')),'ADB not available');r['device']=preflight(a.serial,adb);manifest=load(a.manifest);r['apkIdentity']=verify_apks(manifest,a.apks);require(a.execute_disposable,'Execution not requested');preflight(a.serial,adb)
        for role in PKGS:
            apk=a.apks/(role+'.apk');require(sha_file(apk)==r['apkIdentity'][role]['apkSha256'],'APK changed after verification')
            if adb('install',str(apk)).splitlines()[-1]!='Success':raise HarnessError('Install failed')
        r['productExecuted']=True;LinkProbe(adb,a.out,r).run();r['status']='PASS';validate(r,a.out,manifest,0)
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except (HarnessError,OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,ET.ParseError) as e:r['status']='HARNESS_ERROR';r['reason']=str(e)
    finally:write(a.out/'report.json',r)
    print(r['status'],r.get('reason',''));return EXITS[r['status']]
if __name__=='__main__':raise SystemExit(main())
