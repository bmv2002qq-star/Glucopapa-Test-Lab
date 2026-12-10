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
from test_local_ci_http import FakeGitHub
from runner.local_ci import Session,handler
from runner.ci_ledger import Ledger

def main():
    with tempfile.TemporaryDirectory() as tmp:
        db=pathlib.Path(tmp)/"browser.sqlite3"
        fake=FakeGitHub()
        html=(ROOT/"app/index.html").read_bytes()
        session=Session(True,fake.run,fake.download,"full-public.yml",Ledger(db))
        srv=ThreadingHTTPServer(("127.0.0.1",0),None)
        origin="http://127.0.0.1:"+str(srv.server_port)
        srv.RequestHandlerClass=handler(session,html,origin)
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        driver=None
        try:
            options=webdriver.ChromeOptions()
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
            print("PASS one confirmed UI dispatch, repeated submission disabled",flush=True)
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
            assert verified["report"]["productAcceptance"]=="NOT_RUN"
            assert verified["report"]["finalWorkIsolation"]=="PARTIAL"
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
            print("PASS persisted historical report reopened in actual browser, no duplicate dispatch",flush=True)
        finally:
            if driver:driver.quit()
            srv.shutdown();srv.server_close();thread.join(timeout=5)

if __name__=="__main__":main()
