"""Public bootstrap preview smoke. Not the full Dev18 runner or clinical verification."""
import hashlib, json, os, pathlib, re, subprocess, sys, time, zipfile
from xml.etree import ElementTree as ET
apk=pathlib.Path(sys.argv[1])
out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=False)
report={"scope":"LAB_PREVIEW_BOOTSTRAP_ONLY","status":"BLOCKED","productStatus":"NOT_RUN","checks":[]}
pkg="org.glukopapa.testlab"
remote="/data/local/tmp/lab-bootstrap.xml"
def run(*a):
    r=subprocess.run(a,text=True,capture_output=True,timeout=60,check=True)
    return r.stdout.strip()
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    require(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","Dedicated hosted CI required")
    sdk=pathlib.Path(os.environ["ANDROID_SDK_ROOT"]); bt=sdk/"build-tools/36.0.0"
    report["apkSha256"]=digest(apk)
    with zipfile.ZipFile(apk) as z:
        require(z.read("assets/index.html")==pathlib.Path("app/index.html").read_bytes(),"HTML mismatch")
    badging=run(str(bt/"aapt"),"dump","badging",str(apk))
    permissions=run(str(bt/"aapt"),"dump","permissions",str(apk))
    manifest=run(str(bt/"aapt"),"dump","xmltree",str(apk),"AndroidManifest.xml")
    require("package: name='org.glukopapa.testlab' versionCode='18'" in badging and "uses-permission" not in permissions,"APK identity or permissions")
    require(re.search(r"android:testOnly.*0xffffffff",manifest),"Test-only required")
    (out/"signature.txt").write_text(run(str(bt/"apksigner"),"verify","--print-certs",str(apk)),encoding="utf-8")
    devices=[l.split() for l in run("adb","devices").splitlines()[1:] if l.strip()]
    require(len(devices)==1 and len(devices[0])==2 and devices[0][0].startswith("emulator-") and devices[0][1]=="device","One emulator only")
    serial=devices[0][0]
    def adb(*a): return run("adb","-s",serial,*a)
    for key,val in [("ro.kernel.qemu","1"),("ro.build.version.sdk","36"),("sys.boot_completed","1")]:
        require(adb("shell","getprop",key)==val,key)
    require(adb("emu","avd","name").splitlines()[0]=="GP_LAB_DISPOSABLE_BOOTSTRAP","Wrong AVD")
    require(not adb("shell","pm","list","packages","-3"),"Existing user apps")
    require(not adb("reverse","--list"),"Existing reverse tunnel")
    report["status"]="FAIL"
    require("Success" in adb("install","-t",str(apk)).splitlines(),"Install failed")
    adb("shell","input","keyevent","82")
    require("Status: ok" in adb("shell","am","start","-W","-n",pkg+"/.MainActivity"),"Launch failed")
    time.sleep(3)
    def wait(label,button=False):
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            adb("shell","rm","-f",remote)
            try:
                dump=adb("shell","uiautomator","dump",remote)
                xml=adb("shell","cat",remote)
                root=ET.fromstring(xml)
                require(root.tag=="hierarchy","Invalid hierarchy")
                (out/"last-hierarchy.xml").write_text(xml,encoding="utf-8")
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, ET.ParseError, RuntimeError) as exc:
                detail=getattr(exc,"stderr",None) or getattr(exc,"stdout",None) or str(exc)
                with (out/"uiautomator-retries.txt").open("a",encoding="utf-8") as log:
                    log.write(label+": "+str(detail)[:2000]+"\n")
                time.sleep(1)
                continue
            for n in root.iter("node"):
                if n.get("package")!=pkg or label not in (n.get("text"),n.get("content-desc")): continue
                if button and not (n.get("clickable")=="true" and n.get("enabled")=="true"): continue
                f=out/("ui-%02d.xml"%(len(report["checks"])+1))
                f.write_text(xml,encoding="utf-8")
                report["checks"].append({"label":label,"file":f.name,"sha256":digest(f)})
                return n
            time.sleep(.25)
        raise RuntimeError("UI assertion not observed: "+label)
    def tap(label):
        n=wait(label,True)
        b=re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",n.get("bounds",""))
        require(b,"Invalid bounds")
        x1,y1,x2,y2=map(int,b.groups()); require(x2>x1 and y2>y1,"Empty bounds")
        adb("shell","input","tap",str((x1+x2)//2),str((y1+y2)//2))
    wait("Конфигурация")
    for label,heading in [("Сценарии","Набор V4 Lite"),("Тестирование","Испытательный стенд"),("Отчёт","Сводка запуска"),("Эмулятор","Конфигурация")]:
        tap(label); wait(heading)
    report["status"]="PASS"
try:
    main()
except Exception as exc:
    report["reason"]=str(exc)
    print("FAIL:",report["reason"],flush=True)
    if report["status"]=="FAIL":
        try:
            logs=run("adb","-s","emulator-5554","logcat","-d","-b","crash","-t","100")
            (out/"crash.txt").write_text(logs,encoding="utf-8")
        except Exception:
            pass
finally:
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
sys.exit(0 if report["status"]=="PASS" else 1)
