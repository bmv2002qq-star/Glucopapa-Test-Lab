package org.glukopapa.testlab;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.TextView;
import android.widget.Toast;
import android.view.WindowInsets;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** Local fixture testing only. No network permission, V4 IPC, shell or dosing functionality. */
public final class MainActivity extends Activity {
    private static final int EXPORT = 410, IMPORT_CI = 411, CGM_TEST = 412;
    private String probeRequest, probeSource;
    private boolean importingCi;
    private WebView web;
    private byte[] pending;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if (Build.VERSION.SDK_INT != 36 || !"ranchu".equals(Build.HARDWARE)) {
            message("Test Lab предназначен только для выделенного эмулятора Android 16.");
            return;
        }
        try {
            String html;
            try (InputStream in = getAssets().open("index.html"); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] b = new byte[8192]; int n;
                while ((n = in.read(b)) != -1) {
                    if (out.size() + n > 512 * 1024) throw new IllegalStateException("Asset limit");
                    out.write(b, 0, n);
                }
                html = new String(out.toByteArray(), StandardCharsets.UTF_8);
            }
            html = html.replace("<head>", "<head><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'; frame-src 'none'\">");
            web = new WebView(this);
            web.getSettings().setJavaScriptEnabled(true);
            web.getSettings().setAllowFileAccess(false);
            web.getSettings().setAllowContentAccess(false);
            web.getSettings().setBlockNetworkLoads(true);
            web.getSettings().setJavaScriptCanOpenWindowsAutomatically(false);
            web.getSettings().setSupportMultipleWindows(false);
            web.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) { return true; }
                @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                    return new WebResourceResponse("text/plain", "UTF-8", new ByteArrayInputStream(new byte[0]));
                }
            });
            web.addJavascriptInterface(new ExportBridge(), "LabExport");
            setContentView(web);
            web.setOnApplyWindowInsetsListener((v,insets) -> {
                android.graphics.Insets bars=insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                v.setPadding(bars.left,bars.top,bars.right,bars.bottom); return insets;
            });
            web.loadDataWithBaseURL("https://lab.invalid/", html, "text/html", "UTF-8", null);
        } catch (Exception e) { message("Не удалось открыть локальный интерфейс Test Lab."); }
    }
    private void message(String s) { TextView t=new TextView(this); t.setPadding(32,64,32,32); t.setText(s); setContentView(t); }
    private void toast(String s) { Toast.makeText(this,s,Toast.LENGTH_LONG).show(); }

    public final class ExportBridge {
        @JavascriptInterface public void runCgmFixture() {
            runOnUiThread(() -> {
                if (probeRequest!=null || isFinishing()) return;
                try {
                    if (Build.VERSION.SDK_INT!=36 || !"ranchu".equals(Build.HARDWARE)) throw new IllegalStateException();
                    if (getPackageManager().checkSignatures(getPackageName(),CgmFixtureContract.PKG)!=android.content.pm.PackageManager.SIGNATURE_MATCH) throw new IllegalStateException();
                    try (InputStream in=getAssets().open("v4-source.txt")) { byte[] b=new byte[41]; int n=in.read(b); if(n!=40||in.read()!=-1)throw new IllegalStateException(); probeSource=new String(b,0,n,StandardCharsets.US_ASCII); }
                    if(!probeSource.matches("[a-f0-9]{40}"))throw new IllegalStateException();
                    probeRequest=java.util.UUID.randomUUID().toString().replace("-","");
                    Intent i=new Intent(CgmFixtureContract.ACTION).setClassName(CgmFixtureContract.PKG,"org.glukopapa.v4.lite.cgm.FixtureActivity").putExtra("request",probeRequest).putExtra("wire",CgmFixtureContract.WIRE);
                    startActivityForResult(i,CGM_TEST);
                }catch(Exception e){probeRequest=null;probeSource=null;probeResult(null);}
            });
        }
        @JavascriptInterface public String runOffline(String selection) {
            if (Build.VERSION.SDK_INT!=36 || !"ranchu".equals(Build.HARDWARE)) return "";
            try { return FixtureChecks.run(getAssets(),selection); }
            catch(Exception e) { return ""; }
        }
        @JavascriptInterface public void pickCiReport() {
            runOnUiThread(() -> {
                if (importingCi || pending != null || isFinishing()) return;
                importingCi=true;
                Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/json");
                try { startActivityForResult(i,IMPORT_CI); } catch (RuntimeException e) { importingCi=false; toast("Импорт недоступен"); }
            });
        }
        @JavascriptInterface public void save(String name, String text, String mime) {
            if (name == null || text == null || mime == null || text.length() > 262144) return;
            boolean json = "application/json".equals(mime) && name.matches("lab_[a-zA-Z0-9_]+\\.json");
            boolean html = "text/html".equals(mime) && name.matches("lab_[a-zA-Z0-9_]+\\.html");
            if (!json && !html) return;
            byte[] data=text.getBytes(StandardCharsets.UTF_8);
            if (data.length > 262144) return;
            runOnUiThread(() -> {
                if (pending != null || importingCi || isFinishing()) return;
                pending=data;
                Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(mime).putExtra(Intent.EXTRA_TITLE,name);
                try { startActivityForResult(i,EXPORT); } catch (RuntimeException e) { pending=null; toast("Экспорт недоступен"); }
            });
        }
    }
    private void probeResult(org.json.JSONObject report) {
        if(web==null)return;
        String text=report==null?"":report.toString();
        String encoded=android.util.Base64.encodeToString(text.getBytes(StandardCharsets.UTF_8),android.util.Base64.NO_WRAP);
        web.evaluateJavascript("window.labReceiveCgmFixture(\'"+encoded+"\')",null);
    }
    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if(request==CGM_TEST){
            String id=probeRequest,source=probeSource;probeRequest=null;probeSource=null;
            try{if(result!=RESULT_OK||data==null||id==null||source==null)throw new IllegalStateException();probeResult(CgmFixtureContract.compare(data.getStringExtra("report"),id,source));}
            catch(Exception e){probeResult(null);}return;
        }
        if (request==IMPORT_CI) {
            importingCi=false;
            if (result!=RESULT_OK || data==null || data.getData()==null || web==null) return;
            try (InputStream in=getContentResolver().openInputStream(data.getData()); ByteArrayOutputStream out=new ByteArrayOutputStream()) {
                if (in==null) throw new IllegalStateException("No input");
                byte[] b=new byte[4096]; int n;
                while ((n=in.read(b))!=-1) {
                    if (out.size()+n>32768) throw new IllegalStateException("Report limit");
                    out.write(b,0,n);
                }
                String encoded=android.util.Base64.encodeToString(out.toByteArray(),android.util.Base64.NO_WRAP);
                // Base64 alphabet cannot introduce JS syntax; no raw imported text evaluated.
                web.evaluateJavascript("window.labReceiveCiReport('"+encoded+"')",null);
            } catch(Exception e) { toast("Не удалось прочитать отчёт CI"); }
            return;
        }
        if (request!=EXPORT) return;
        byte[] bytes=pending; pending=null;
        if (result!=RESULT_OK || data==null || data.getData()==null || bytes==null) return;
        try (OutputStream out=getContentResolver().openOutputStream(data.getData(),"w")) {
            if (out==null) throw new IllegalStateException("No output");
            out.write(bytes); out.flush(); toast("Файл сохранён");
        } catch(Exception e) { toast("Не удалось сохранить файл"); }
    }
    @Override protected void onDestroy() {
        pending=null;
        if (web!=null) { web.removeJavascriptInterface("LabExport"); web.destroy(); web=null; }
        super.onDestroy();
    }
}
