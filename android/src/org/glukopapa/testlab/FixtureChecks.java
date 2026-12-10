package org.glukopapa.testlab;
import android.content.res.AssetManager;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Fixed, synthetic fixture validation only. No V4 IPC, medical logic or user data. */
final class FixtureChecks {
    private static JSONObject asset(AssetManager assets,String name) throws Exception {
        try(InputStream in=assets.open(name); ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[4096]; int n;
            while((n=in.read(b))!=-1){if(out.size()+n>65536)throw new IOException("asset limit");out.write(b,0,n);}
            return new JSONObject(new String(out.toByteArray(),StandardCharsets.UTF_8));
        }
    }
    private static boolean integral(Object x){return x instanceof Integer || x instanceof Long;}
    private static boolean equal(Object a,Object b){
        return integral(a)&&integral(b)?((Number)a).longValue()==((Number)b).longValue():Objects.equals(a,b);
    }
    static JSONArray checks(JSONObject fixture,JSONObject ref) throws Exception {
        if(fixture.get("synthetic")!=Boolean.TRUE || !integral(fixture.get("anchorUtcMs")) || fixture.getJSONArray("events").length()!=0)throw new JSONException("synthetic fixture required");
        long anchor=fixture.getLong("anchorUtcMs");
        JSONArray points=fixture.getJSONArray("points");
        if(points.length()>1000)throw new JSONException("fixture too large");
        Set<Long> times=new HashSet<>();
        long first=0,last=0,min=Long.MAX_VALUE,max=Long.MIN_VALUE;
        boolean ordered=true,strict=true,valid=true;
        for(int i=0;i<points.length();i++){
            JSONObject p=points.getJSONObject(i);Object raw=p.get("timestamp"),value=p.get("mgdl");
            if(!integral(raw))throw new JSONException("timestamp not integral");
            long t=((Number)raw).longValue();
            if(t<0||t>253402300799999L)throw new JSONException("timestamp outside fixture bounds");
            if(i==0)first=t;
            else{long gap=t-last;ordered&=gap>=0;strict&=gap>0;min=Math.min(min,gap);max=Math.max(max,gap);}
            valid&=integral(value)&&((Number)value).longValue()>=40&&((Number)value).longValue()<=400;
            last=t;times.add(t);
        }
        LinkedHashMap<String,Object> actual=new LinkedHashMap<>();
        actual.put("count",points.length());actual.put("unique",times.size());actual.put("ordered",ordered);actual.put("strictlyIncreasing",strict);
        actual.put("minSpacingMs",points.length()>1?min:JSONObject.NULL);actual.put("maxSpacingMs",points.length()>1?max:JSONObject.NULL);
        actual.put("firstOffsetMs",points.length()>0?first-anchor:JSONObject.NULL);actual.put("lastOffsetMs",points.length()>0?last-anchor:JSONObject.NULL);
        actual.put("validMgdl",valid);actual.put("unit",fixture.getString("unit"));
        if(ref.length()!=actual.size())throw new JSONException("complete reference required");
        JSONArray rows=new JSONArray();
        for(Map.Entry<String,Object> e:actual.entrySet()){
            Object expected=ref.get(e.getKey());
            rows.put(new JSONObject().put("id",e.getKey()).put("expected",expected).put("actual",e.getValue()).put("status",equal(expected,e.getValue())?"PASS":"FAIL"));
        }
        return rows;
    }
    static boolean pass(JSONArray checks)throws Exception{
        if(checks.length()!=10)return false;
        for(int i=0;i<checks.length();i++)if(!"PASS".equals(checks.getJSONObject(i).getString("status")))return false;
        return true;
    }
    static String run(AssetManager assets,String raw)throws Exception{
        if(raw==null||raw.length()>1000)throw new JSONException("invalid selection");
        JSONArray selected=new JSONArray(raw);TreeSet<String> ids=new TreeSet<>();
        if(selected.length()<1||selected.length()>10)throw new JSONException("invalid selection");
        for(int i=0;i<selected.length();i++){Object x=selected.get(i);if(!(x instanceof String)||!((String)x).matches("S(0[1-9]|10)")||!ids.add((String)x))throw new JSONException("invalid selection");}
        JSONArray rows=new JSONArray();
        for(String id:ids){
            JSONObject row=new JSONObject().put("id",id).put("selected",true).put("fixtureStatus","NOT_RUN").put("productStatus","NOT_RUN").put("checks",new JSONArray()).put("reason","Нет отдельного локального эталона V4.");
            if(id.equals("S02")){
                JSONObject fixture=asset(assets,"fixture-s02.json"), ref=asset(assets,"reference-s02.json");
                JSONArray actual=checks(fixture,ref);
                // Negative control: same independent reference, one deliberately missing point.
                JSONObject changed=new JSONObject(fixture.toString());
                changed.getJSONArray("points").remove(144);
                JSONArray negative=checks(changed,ref);
                boolean negativeRejected=!pass(negative);
                if(!negativeRejected)throw new JSONException("negative control not rejected");
                row.put("fixtureStatus",pass(actual)?"PASS":"FAIL").put("checks",actual).put("negativeControl","REJECTED").put("productStatus","BLOCKED").put("reason","10 проверок синтетического ряда; отрицательный контроль отклонён. V4 не запускалась.").put("seed",42).put("anchor","2026-01-01T00:00:00Z");
            }
            rows.put(row);
        }
        return new JSONObject().put("scope","OFFLINE_FIXTURE_ONLY").put("productExecuted",false).put("execution","ANDROID_NATIVE_FIXED_FIXTURE").put("results",rows).toString();
    }
}
