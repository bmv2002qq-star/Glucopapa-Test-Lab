package lab;
import java.time.Instant;
import java.time.Duration;
import java.math.BigDecimal;
import org.glukopapa.v4.lite.cgm.CgmIntake;
import org.glukopapa.v4.lite.research.calc.SyntheticCgmInput;
import java.nio.file.*;
import java.util.*;
import org.glukopapa.v4.lite.contract.ResultStamp;
import org.glukopapa.v4.lite.research.calc.SyntheticCalcContract;
import static org.glukopapa.v4.lite.research.calc.SyntheticCalcContract.*;
import static org.glukopapa.v4.lite.research.calc.SyntheticInputGate.*;
public final class M06InputCorpus {
    static final Instant CAP=Instant.parse("2026-01-01T00:00:00Z"), NOW=CAP.plusSeconds(30), END=CAP.plusSeconds(120);
    static final String DIGEST="a".repeat(64);
    static Snapshot snapshot(Scope scope,long rev) {return new Snapshot(scope,"lab-a",1,rev,2,DIGEST,CAP);}
    static String evidence(Role r) {return "lab-"+r.name();}
    static ResultStamp.Model model(Role r) {return r==Role.COB?ResultStamp.Model.COB:r==Role.IOB?ResultStamp.Model.IOB:null;}
    static Shape shape(Role r) {return model(r)==null?Shape.PREPARED:Shape.POINT;}
    static Unit unit(Role r) {return switch(r){case MEAL,COB->Unit.CARBOHYDRATE_GRAMS;case CGM->Unit.GLUCOSE_MMOL_L;case SETTINGS->Unit.SETTINGS_VERSION;case IOB->Unit.INSULIN_UNITS;};}
    static ResultStamp.Metadata metadata(Role r,ResultStamp.Scope scope) {
        return model(r)==null?null:new ResultStamp.Metadata(model(r),scope,ResultStamp.Status.MODEL_ESTIMATE,"lab-a","v1",DIGEST,4,1,2,CAP.toString(),END.toString(),evidence(r));
    }
    static List<Pin> pins(){return Arrays.stream(Role.values()).map(r->new Pin(r,evidence(r),model(r)==null?null:"v1",shape(r))).toList();}
    static List<TaggedInput> inputs(Snapshot s){
        var rows=new ArrayList<TaggedInput>();for(Role r:Role.values()) rows.add(new TaggedInput(new Input(r,s,shape(r),State.READY,evidence(r),END,metadata(r,ResultStamp.Scope.TEST)),unit(r)));return rows;
    }
    static Outcome cgmCase(String op) {
        Snapshot s=snapshot(Scope.FIXTURE,4);
        Instant now=CAP, measured=CAP.minusSeconds(73), received=CAP;
        Duration limit=Duration.ofSeconds(73);
        boolean verified=true, other=false; BigDecimal value=new BigDecimal("8");
        CgmIntake.Unit rawUnit=CgmIntake.Unit.MMOL_L;
        switch(op) {
            case "cgmJustFresh"->measured=measured.plusNanos(1);
            case "cgmExact"->{}
            case "cgmJustStale"->measured=measured.minusNanos(1);
            case "cgmFuture"->measured=CAP.plusNanos(1);
            case "cgmExpiredAfter"->now=CAP.plusNanos(1);
            case "cgmLateReceipt"->received=CAP.plusNanos(1);
            case "cgmUnverified"->verified=false;
            case "cgmUnknownUnit"->rawUnit=CgmIntake.Unit.UNKNOWN;
            case "cgmOtherSource"->other=true;
            case "cgmMgDl"->rawUnit=CgmIntake.Unit.MG_DL;
            case "cgmMissingValue"->value=null;
            case "cgmAfterDeadline"->{measured=CAP;limit=Duration.ofSeconds(300);now=END;}
            default->throw new IllegalArgumentException(op);
        }
        var source=new CgmIntake.Source("lab-a","lab-cgm",verified);
        var raw=new CgmIntake.Raw("lab-sample",value,rawUnit,measured,null);
        var pin=new SyntheticCgmInput.Pin(s,source,raw,received,limit,END,evidence(Role.CGM));
        var offered=new SyntheticCgmInput.Offered(s,other?new CgmIntake.Source("lab-a","other",true):source,raw,received);
        var prepared=SyntheticCgmInput.prepare(pin,offered);
        var rows=inputs(s);rows.remove(Role.CGM.ordinal());prepared.ifPresent(rows::add);
        return SyntheticCalcContract.assess(new Expected(s,now,END,pins()),rows);
    }
    static Outcome execute(String op,String role){
        if(op.startsWith("cgm"))return cgmCase(op);
        Snapshot s=snapshot(Scope.FIXTURE,4);Expected expected=new Expected(s,NOW,END,pins());var rows=inputs(s);
        if(op.equals("validThenMissing")||op.equals("validThenWrong")){
            Outcome prior=SyntheticCalcContract.assess(expected,rows);
            if(prior.status()!=Status.FIXTURE_INPUTS_MATCH||prior.reason()!=Reason.NO_ENGINE)throw new AssertionError("Baseline not admitted");
            op=op.equals("validThenMissing")?"omit":"unit";
        }
        if(op.equals("mixedMissingWrong")){
            rows.remove(Role.MEAL.ordinal());
            var original=rows.get(0);rows.set(0,new TaggedInput(original.input(),Unit.FIXTURE_UNITLESS));
            return SyntheticCalcContract.assess(expected,rows);
        }
        if(op.equals("mixedUnknownExpired")){
            var original=rows.get(Role.COB.ordinal());var i=original.input();
            rows.set(Role.COB.ordinal(),new TaggedInput(new Input(i.role(),i.snapshot(),i.shape(),State.UNKNOWN,i.evidence(),i.expires(),i.model()),original.unit()));
            return SyntheticCalcContract.assess(new Expected(s,END,END,pins()),rows);
        }
        if(op.equals("deadlineNow"))expected=new Expected(s,END,END,pins());
        else if(op.equals("futureSnapshot"))expected=new Expected(s,CAP.minusNanos(1),END,pins());
        else if(op.equals("oldAfterNew"))expected=new Expected(snapshot(Scope.FIXTURE,5),NOW,END,pins());
        else if(op.equals("repeat")){SyntheticCalcContract.assess(expected,rows);}
        else if(!op.equals("baseline")){
            Role r=Role.valueOf(role);int n=r.ordinal();var original=rows.get(n);var i=original.input();
            if(op.equals("omit"))rows.remove(n);
            else if(op.equals("duplicate"))rows.add(original);
            else{
                Snapshot is=i.snapshot();Shape sh=i.shape();State st=i.state();String ev=i.evidence();Instant ex=i.expires();ResultStamp.Metadata m=i.model();Unit u=original.unit();
                switch(op){
                    case "unknown"->st=State.UNKNOWN;
                    case "unit"->u=Unit.FIXTURE_UNITLESS;
                    case "scope"->is=snapshot(Scope.WORK,4);
                    case "revision"->is=snapshot(Scope.FIXTURE,5);
                    case "evidence"->ev="untrusted";
                    case "reuse"->ev=evidence(Role.COB);
                    case "shape"->sh=Shape.RANGE;
                    case "modelScope"->m=metadata(r,ResultStamp.Scope.RESEARCH);
                    case "metadataMissing"->m=null;
                    case "modelVersion"->m=new ResultStamp.Metadata(m.model(),m.scope(),m.status(),m.profileId(),"v2",m.digest(),m.inputRevision(),m.restoreEpoch(),m.settingsRevision(),m.asOfUtc(),m.validUntilUtc(),m.evidenceRef());
                    case "modelDigest"->m=new ResultStamp.Metadata(m.model(),m.scope(),m.status(),m.profileId(),m.version(),"b".repeat(64),m.inputRevision(),m.restoreEpoch(),m.settingsRevision(),m.asOfUtc(),m.validUntilUtc(),m.evidenceRef());
                    case "modelUnknown"->m=new ResultStamp.Metadata(m.model(),m.scope(),ResultStamp.Status.UNKNOWN,m.profileId(),m.version(),m.digest(),m.inputRevision(),m.restoreEpoch(),m.settingsRevision(),m.asOfUtc(),m.validUntilUtc(),m.evidenceRef());
                    case "expiresNow"->ex=NOW;
                    default->throw new IllegalArgumentException(op);
                }
                rows.set(n,new TaggedInput(new Input(r,is,sh,st,ev,ex,m),u));
            }
        }
        return SyntheticCalcContract.assess(expected,rows);
    }
    public static void main(String[] args)throws Exception{
        var components=Outcome.class.getRecordComponents();
        if(components.length!=2||!components[0].getName().equals("status")||!components[1].getName().equals("reason"))throw new AssertionError("Unexpected output shape");
        for(String line:Files.readAllLines(Path.of(args[0]))){
            var row=line.split("\\t",-1);if(row.length!=3)throw new IllegalArgumentException("Invalid case");
            Outcome o=execute(row[1],row[2]);System.out.println(row[0]+"\t"+o.status()+"\t"+o.reason());
        }
    }
}
