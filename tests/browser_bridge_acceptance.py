"""Actual Chrome + existing LAB HTTP/SQLite bridge; GitHub transport is synthetic."""
import pathlib,sys,tempfile,threading
from http.server import ThreadingHTTPServer
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"tests"))
from runner.current_gate import GROUPS,summarize
from runner.local_ci import REPO,TITLE,CURRENT,V4_REPO
import hashlib,io,json,zipfile

PIN='3c96eef455e5acf63c680b637d3d1073f63fe69e'
class FakeGitHub:
    def __init__(self):
        self.calls=[];self.req=None;self.done=False;self.commit='a'*40
        r=summarize({k:{'result':'success'} for k in GROUPS},PIN)
        r.update(runId=321,labCommit=self.commit)
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('conclusions.json',json.dumps(r))
        self.data=b.getvalue()
        self.artifact={'id':654,'name':'lab-current-v4-conclusions','digest':'sha256:'+hashlib.sha256(self.data).hexdigest(),'size_in_bytes':len(self.data),'expired':False}
    def run(self,*args):
        self.calls.append(args)
        if args[0]=='workflow':
            assert args[:7]==('workflow','run',CURRENT,'--repo',REPO,'--ref','main')
            assert args[-1]=='target_sha='+PIN
            self.req=args[-3].removeprefix('request_id=')
            return ''
        p=args[-1]
        if p==f'repos/{V4_REPO}/commits/integration%2Fv4-lite':return json.dumps({'sha':PIN})
        x={'display_title':TITLE+self.req,'event':'workflow_dispatch','head_branch':'main','head_repository':{'full_name':REPO},'path':'.github/workflows/'+CURRENT,'id':321,'status':'completed' if self.done else 'in_progress','conclusion':'success' if self.done else None,'head_sha':self.commit}
        if '/runs?' in p:return json.dumps({'workflow_runs':[x]})
        if '/artifacts?' in p:return json.dumps({'total_count':1,'artifacts':[self.artifact]})
        if '/artifacts/654' in p:return json.dumps(dict(self.artifact,workflow_run={'id':321,'head_sha':self.commit}))
        if p.endswith('/runs/321'):return json.dumps(x)
        raise AssertionError(p)
    def download(self,*args):
        self.calls.append(args);assert args[-1].endswith('/artifacts/654/zip')
        return self.data
from runner.local_ci import Session,handler
from runner.ci_ledger import Ledger

def main():
    with tempfile.TemporaryDirectory() as tmp:
        db=pathlib.Path(tmp)/"browser.sqlite3"
        fake=FakeGitHub()
        html=(ROOT/"app/index.html").read_bytes()
        session=Session(True,fake.run,fake.download,CURRENT,Ledger(db))
        srv=ThreadingHTTPServer(("127.0.0.1",0),None)
        origin="http://127.0.0.1:"+str(srv.server_port)
        srv.RequestHandlerClass=handler(session,html,origin)
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        driver=None
        try:
            options=webdriver.ChromeOptions()
            options.add_experimental_option("prefs",{"download.default_directory":tmp,"download.prompt_for_download":False})
            options.add_argument("--headless=new")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--window-size=1280,900")
            options.add_argument("--user-data-dir="+str(pathlib.Path(tmp)/"chrome"))
            driver=webdriver.Chrome(service=Service(sys.argv[1]),options=options)
            wait=WebDriverWait(driver,15)
            def el(i):return driver.find_element(By.ID,i)
            def click(element):
                driver.execute_script("arguments[0].scrollIntoView({block:\"center\",inline:\"nearest\"})",element)
                wait.until(lambda _:driver.execute_script("const e=arguments[0],r=e.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!h && (h===e || e.contains(h));",element))
                element.click()
            def show_testing():
                click(driver.find_element(By.CSS_SELECTOR,'[data-tab="testing"]'))
                wait.until(lambda _:el("testing").is_displayed())
                wait.until(EC.element_to_be_clickable((By.ID,"ciLaunch")))
                if el("ciAuto").is_selected():click(el("ciAuto"))
            driver.get(origin+"/");show_testing()
            click(el("ciLaunch"));wait.until(EC.alert_is_present()).dismiss()
            assert fake.calls==[],"Cancelled confirmation dispatched"
            print("PASS cancel confirmation does not dispatch",flush=True)
            click(el("ciLaunch"));wait.until(EC.alert_is_present()).accept()
            wait.until(lambda _: "SUBMIT_UNKNOWN" in el("ciRunStatus").text or "SUBMITTED" in el("ciRunStatus").text)
            wait.until(EC.element_to_be_clickable((By.ID,"ciRefresh")))
            assert not el("ciLaunch").is_enabled()
            assert len([c for c in fake.calls if c[0]=="workflow"])==1
            assert session.status()["request"]["sourceCommit"]==PIN
            print("PASS exact current V4 pin persisted, one confirmed UI dispatch, repeated submission disabled",flush=True)
            click(el("ciRefresh"))
            wait.until(lambda _: "IN_PROGRESS" in el("ciRunStatus").text)
            wait.until(EC.element_to_be_clickable((By.ID,"ciRefresh")))
            assert not el("ciFetch").is_enabled()
            fake.done=True
            click(el("ciRefresh"))
            wait.until(lambda _: "COMPLETED" in el("ciRunStatus").text)
            wait.until(EC.element_to_be_clickable((By.ID,"ciFetch")))
            click(el("ciFetch"))
            wait.until(lambda _: el("report").is_displayed() and el("ciVerifiedExport").is_enabled())
            assert "SHA-256" in el("ciInfo").text
            verified=driver.execute_script("return window.labVerifiedExport")
            assert verified["report"]["runId"]==321
            assert verified["report"]["sourceCommit"]==PIN
            assert verified["report"]["productAcceptance"]=="NOT_RUN"
            assert verified["report"]["finalWorkIsolation"]=="PARTIAL"
            assert el("ciRunSummary").is_displayed() and el("ciSummaryStatus").text=="PASS"
            assert "3 из 3" in el("ciSummaryCounts").text and PIN in el("ciSummaryIdentity").text
            assert "SHA-256" in el("ciSummaryProvenance").text
            assert all(not el(x).is_displayed() for x in ("previewSummary","previewIdentity","previewDetails","previewEvidence"))
            assert el("appMode").text=="CI"
            print("PASS current report summary and identity exclude historical preview",flush=True)
            click(el("ciVerifiedHtml"))
            exported=pathlib.Path(tmp)/"lab_ci_verified_321.html"
            wait.until(lambda _:exported.is_file())
            html_report=exported.read_text(encoding="utf-8")
            assert PIN in html_report and fake.artifact["digest"] in html_report and "3 из 3" in html_report and "NOT_RUN" in html_report
            assert "тесты не запускались" not in html_report and "Журнал" in html_report
            print("PASS verified HTML export contains actual CI results and digest",flush=True)
            print("PASS actual browser receives digest-verified synthetic report, no product acceptance",flush=True)
            driver.refresh();show_testing()
            # Refresh after reconnect so persisted history includes saved report.
            history=el("ciHistory")
            driver.execute_script("arguments[0].closest('details').open=true",history)
            button=wait.until(EC.element_to_be_clickable((By.XPATH,"//*[@id='ciHistory']//button[contains(., '321')]")))
            click(button)
            wait.until(lambda _:el("report").is_displayed() and el("ciVerifiedExport").is_enabled())
            assert "Локальная копия" in el("ciInfo").text
            assert driver.execute_script("return window.labVerifiedExport.provenance")=="LOCAL_ARCHIVE_DIGEST_RECHECKED"
            assert len([c for c in fake.calls if c[0]=="workflow"])==1
            assert driver.execute_script("return window.labVerifiedExport.report.sourceCommit")==PIN
            print("PASS persisted historical report reopened in actual browser, no duplicate dispatch",flush=True)
            assert "Локальная копия" in el("ciSummaryProvenance").text
            click(el("ciRead"))
            assert "подлинность не подтверждена" in el("ciSummaryProvenance").text
            assert not el("ciVerifiedExport").is_enabled() and not el("ciVerifiedHtml").is_enabled()
            click(el("ciClear"))
            assert not el("ciRunSummary").is_displayed() and el("previewSummary").is_displayed()
            print("PASS import cannot claim verification; clear restores preview",flush=True)
        finally:
            if driver:driver.quit()
            srv.shutdown();srv.server_close();thread.join(timeout=5)

if __name__=="__main__":main()
