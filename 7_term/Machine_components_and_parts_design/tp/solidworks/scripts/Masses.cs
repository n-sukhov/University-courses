using System;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;

public static partial class Reducer
{
    // Покупные изделия с условной внутренней геометрией.
    // Для резьбового участка масса оценена по цилиндру среднего диаметра резьбы.
    static double SpecMass(int n){
        if(n==17)return .0085;
        if(n==18)return .0121;
        if(n==19)return .130;
        if(n<12 || n>14)return 0;
        double d=n==12?2:n==13?3:8,pitch=n==12?.4:n==13?.5:1;
        double length=n==12?4.9:n==13?35:-6.8;
        double cyl=((double[])((Body2)((Array)part.GetBodies2(0,false)).GetValue(0)).GetMassProperties(1))[3]*1e9;
        double d2=d-.649519*pitch;
        return (cyl-Math.PI/4*(d*d-d2*d2)*length)*7850e-9;
    }
    static double Weight(ModelDoc2 model){
        MassProperty2 props=(MassProperty2)model.Extension.CreateMassProperty2();
        props.UseSystemUnits=true;props.Recalculate();
        return props.Mass;
    }
    static void AssignWeight(int n){
        double kg=SpecMass(n);
        if(kg==0)return;
        MassProperty2 props=(MassProperty2)doc.Extension.CreateMassProperty2();
        props.UseSystemUnits=true;
        MassPropertyOverrideOptions options=(MassPropertyOverrideOptions)props.GetOverrideOptions();
        options.OverrideMass=true;
        options.SetOverrideMassValue(kg);
        if(!props.SetOverrideOptions(options,2,null))throw new Exception("SetOverrideOptions "+n);
        props.Recalculate();
        SetProp("Источник массы",n==19?"maxon RE 25, 118752":n>=17?"Каталог SKF":"Расчёт по среднему диаметру резьбы");
        Log("Position "+n+" kg="+kg+" actual="+props.Mass);
    }
    static void Weights(){
        int e=0,w=0;
        if(app.GetOpenDocumentByName(FileFor(0))!=null)throw new Exception("Close assembly");
        for(int n=1;n<=19;n++){
            if(app.GetOpenDocumentByName(FileFor(n))!=null)throw new Exception("Close "+FileFor(n));
            doc=(ModelDoc2)app.OpenDoc6(FileFor(n),1,1,"",ref e,ref w);
            if(doc==null || e!=0)throw new Exception("Open "+n+" "+e);
            part=(PartDoc)doc;
            SetFinish(n);
            AssignWeight(n);
            doc.ForceRebuild3(false);
            double expected=SpecMass(n);
            if(expected==0)foreach(Body2 b in (Array)part.GetBodies2(0,false))expected+=((double[])b.GetMassProperties(1))[3]*(n<=2?2780:7850);
            Log("Position "+n+" m_expected="+expected+" m_actual="+Weight(doc));
            if(Math.Abs(Weight(doc)-expected)>.00001)throw new Exception("Confirm mass "+Weight(doc));
            if(!doc.Save3(1,ref e,ref w))throw new Exception("Save "+n);
            Close();
        }
        doc=(ModelDoc2)app.OpenDoc6(FileFor(0),2,65,ClosedName,ref e,ref w);
        if(doc==null || e!=0)throw new Exception("Open assembly "+e);
        VerifyConfig(ClosedName,29,false);
        CheckMasses();
        doc.Extension.ForceRebuildAll();Config(ClosedName);
        if(!doc.Save3(1,ref e,ref w))throw new Exception("Save assembly");
        Log("Assembly saved w="+w+" needsRebuild="+doc.Extension.NeedsRebuild2);
        Close();
    }
    static void CheckMasses(){
        var seen=new HashSet<string>();
        foreach(Component2 c in (Array)((AssemblyDoc)doc).GetComponents(false)){
            if(c.IsSuppressed() || !seen.Add(c.GetPathName()))continue;
            ModelDoc2 src=(ModelDoc2)c.GetModelDoc2();
            string db;
            string mat=((PartDoc)src).GetMaterialPropertyName2(c.ReferencedConfiguration,out db);
            Log(String.Format("kg={0:F7} {1}  {2}",Weight(src),Path.GetFileName(c.GetPathName()),mat));
        }
        Log("Assembly kg="+Weight(doc).ToString("F7"));
    }
}
