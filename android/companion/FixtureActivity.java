package org.glukopapa.v4.lite.cgm;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import java.time.*;
import org.json.*;

/** Separate, ephemeral TEST package. Actual V4 decoder; no storage or network. */
public final class FixtureActivity extends Activity {
    private static final String CALLER="org.glukopapa.testlab";
    private static final String WIRE="[{\"type\":\"sgv\",\"_id\":\"fixture-normal\",\"date\":1767225600000,\"sgv\":123,\"verified\":true},{\"type\":\"sgv\",\"_id\":\"fixture-future\",\"date\":1767225600001,\"sgv\":123},{\"type\":\"sgv\",\"_id\":\"fixture-missing\",\"date\":1767225600000,\"sgv\":null}]";
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        setResult(RESULT_CANCELED);
        try{
            if(Build.VERSION.SDK_INT!=36||!"ranchu".equals(Build.HARDWARE)||!CALLER.equals(getCallingPackage())||
                getPackageManager().checkSignatures(CALLER,getPackageName())!=PackageManager.SIGNATURE_MATCH)throw new IllegalStateException("admission");
            Intent in=getIntent();
            if(!"org.glukopapa.testlab.CGM_FIXTURE".equals(in.getAction())||in.getData()!=null||in.getClipData()!=null||in.getExtras()==null||in.getExtras().size()!=2)throw new IllegalArgumentException("contract");
            String request=in.getStringExtra("request"),wire=in.getStringExtra("wire");
            if(request==null||!request.matches("[a-f0-9]{32}")||!WIRE.equals(wire))throw new IllegalArgumentException("fixed fixture only");
            CgmIntake intake=new CgmIntake(Duration.ZERO);
            var batch=XdripSgvAdapter.decode("lab-fixture-only",SgvJson.rows(wire),Instant.parse("2026-01-01T00:00:00Z"),intake);
            JSONArray observed=new JSONArray();
            for(var reading:batch.readings())observed.put(new JSONObject().put("id",reading.raw().eventId()).put("quality",reading.quality().name()).put("unit",reading.raw().unit().name()).put("normalized",reading.normalizedMmolL()==null?JSONObject.NULL:reading.normalizedMmolL().toPlainString()));
            JSONObject report=new JSONObject().put("sourceCommit",BuildPin.SOURCE).put("request",request).put("observed",observed).put("historyProven",batch.historyProven()).put("storedCount",intake.snapshot("lab-fixture-only").size());
            setResult(RESULT_OK,new Intent().putExtra("report",report.toString()));
        }catch(Exception ignored){setResult(RESULT_CANCELED);}
        finish();
    }
}
