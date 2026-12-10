package org.glukopapa.testlab;
import org.json.*;
final class CgmFixtureContract {
    static final String PKG="org.glukopapa.testlab.cgmfixture";
    static final String ACTION="org.glukopapa.testlab.CGM_FIXTURE";
    static final String WIRE="[{\"type\":\"sgv\",\"_id\":\"fixture-normal\",\"date\":1767225600000,\"sgv\":123,\"verified\":true},{\"type\":\"sgv\",\"_id\":\"fixture-future\",\"date\":1767225600001,\"sgv\":123},{\"type\":\"sgv\",\"_id\":\"fixture-missing\",\"date\":1767225600000,\"sgv\":null}]";
    static JSONObject compare(String raw,String request,String source)throws Exception{
        if(raw==null||raw.length()>8192)throw new JSONException("missing report");
        JSONObject r=new JSONObject(raw);
        if(r.length()!=5||!request.equals(r.getString("request"))||!source.equals(r.getString("sourceCommit")))throw new JSONException("identity mismatch");
        JSONArray rows=r.getJSONArray("observed");if(rows.length()!=3)throw new JSONException("wrong row count");
        JSONArray checks=new JSONArray();
        String[] ids={"fixture-normal","fixture-future","fixture-missing"};
        String[] expected={"UNVERIFIED_SOURCE","INVALID","UNKNOWN"};
        boolean pass=true;
        for(int i=0;i<3;i++){
            JSONObject actual=rows.getJSONObject(i);
            boolean ok=actual.length()==4&&ids[i].equals(actual.getString("id"))&&expected[i].equals(actual.getString("quality"))&&"MG_DL".equals(actual.getString("unit"))&&actual.get("normalized")==JSONObject.NULL;
            pass&=ok;
            checks.put(new JSONObject().put("id",ids[i]).put("expected",expected[i]+" / MG_DL / no normalized value").put("actual",actual).put("status",ok?"PASS":"FAIL"));
        }
        boolean noHistory=r.get("historyProven")==Boolean.FALSE;boolean noWrites=r.get("storedCount") instanceof Integer&&r.getInt("storedCount")==0;
        checks.put(new JSONObject().put("id","no-history-trust").put("status",noHistory?"PASS":"FAIL"));
        checks.put(new JSONObject().put("id","no-store-write").put("status",noWrites?"PASS":"FAIL"));
        return new JSONObject().put("scope","V4_SOURCE_CGM_FIXTURE_ADAPTER").put("sourceCommit",source).put("request",request).put("status",pass&&noHistory&&noWrites?"PASS":"FAIL").put("productExecuted",false).put("checks",checks);
    }
}
