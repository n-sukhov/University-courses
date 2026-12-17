using System;
using System.IO;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

// Идеализированная ферма. Длины профилей равны расстояниям между
// центрами шарниров. Перекрытия торцов нужны для осевой модели Simulation.
public static class Weldment
{
    const string Template = @"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\Part.PRTDOT";
    const string Steel = "S235 - Lab2";
    static readonly double[][] xyz = {
        new[]{0.0,-.150,0}, new[]{0.0,.150,0},
        new[]{2.050,-.150,0}, new[]{2.050,.150,0},
        new[]{1.210,0,0}, new[]{1.210,-.150,-.500}, new[]{1.210,.150,-.500}
    };
    static readonly int[,] pairs = {
        {0,2},{1,3},{0,1},{2,3},{5,6},{0,4},{1,4},{4,2},{4,3},
        {0,5},{1,6},{2,5},{3,6},{4,5},{4,6}
    };
    static readonly string[] names = {
        "AB_minus","AB_plus","AA","BB","OO","AC_minus","AC_plus","CB_minus","CB_plus",
        "AO_minus","AO_plus","BO_minus","BO_plus","CO_minus","CO_plus"
    };
    static void Check(bool ok,string message) { if(!ok) throw new InvalidOperationException(message); }
    static ModelDoc2 NewPart(ISldWorks app)
    {
        ModelDoc2 doc=(ModelDoc2)app.NewDocument(Template,0,0,0);
        Check(doc!=null,"Cannot create a part from "+Template);
        return doc;
    }
    static void Save(ModelDoc2 doc,string f)
    {
        int e=0,w=0;
        bool ok=doc.Extension.SaveAs(f,0,1,null,ref e,ref w);
        Console.WriteLine("Save "+f+" errors="+e+" warnings="+w);
        Check(ok && e==0 && File.Exists(f),"Cannot save "+f+" error="+e);
    }
    static string Profile(ISldWorks app,string path)
    {
        ModelDoc2 d=NewPart(app);
        try {
            Feature plane=(Feature)d.FirstFeature();
            while(plane!=null && plane.GetTypeName2()!="RefPlane")
                plane=(Feature)plane.GetNextFeature();
            Check(plane!=null && plane.Select2(false,0),"Front plane");
            SketchManager sm=d.SketchManager;
            sm.InsertSketch(true);
            Feature profile=(Feature)sm.ActiveSketch;
            Check(profile!=null,"Profile sketch");
            sm.AddToDB=true;
            try {
                foreach(double h in new[]{.010,.008})
                    Check(sm.CreateCornerRectangle(-h,-h,0,h,h,0)!=null,"Square profile");
            } finally { sm.AddToDB=false; }
            sm.InsertSketch(true);
            d.ClearSelection2(true);
            string cfg=d.ConfigurationManager.ActiveConfiguration.Name;
            // Сохраняем именно выделенный эскиз как библиотечный элемент.
            Check(profile.Select2(false,0),"Select profile for library");
            Save(d,path);
            return cfg;
        } finally { app.CloseDoc(d.GetTitle()); }
    }
    static void Material(ISldWorks app,PartDoc part,string db)
    {
        Check(File.Exists(db),"Material database "+db);
        string folder=Path.GetDirectoryName(db);
        string old=app.GetUserPreferenceStringValue(28);
        bool add=!Array.Exists(old.Split(';'),s=>String.Equals(s,folder,StringComparison.OrdinalIgnoreCase));
        try {
            if(add) Check(app.SetUserPreferenceStringValue(28,old.TrimEnd(';')+";"+folder),"Register material");
            app.GetMaterialDatabases();
            part.SetMaterialPropertyName2("",db,Steel);
        } finally {
            if(add) Check(app.SetUserPreferenceStringValue(28,old),"Restore material location");
        }
        string lib;
        Check(part.GetMaterialPropertyName2("",out lib)==Steel,"S235 was not assigned");
    }
    static Feature Member(ModelDoc2 d,SketchSegment line,string path,string cfg)
    {
        FeatureManager fm=d.FeatureManager;
        foreach(string variant in new[]{cfg,""}) {
            d.ClearSelection2(true);
            line.Select4(false,null);
            StructuralMemberGroup g=fm.CreateStructuralMemberGroup();
            g.Segments=new SketchSegment[]{line};
            g.ApplyCornerTreatment=false;
            g.Angle=0.0;
            // Отдельная операция для каждого профиля исключает подрезку
            // смежных групп по умолчанию в Structural Member.
            Feature f=fm.InsertStructuralWeldment5(path,1,false,
                new DispatchWrapper[]{new DispatchWrapper(g)},variant);
            if(f!=null) return f;
        }
        return null;
    }
    static void CheckGeometry(PartDoc part)
    {
        object[] bodies=(object[])part.GetBodies2(0,false);
        Check(part.IsWeldment() && bodies!=null && bodies.Length==names.Length,"Expected 15 weldment bodies");
        bool[] found=new bool[names.Length];
        double mass=0.0;
        foreach(Body2 b in bodies){
            double[] m=(double[])b.GetMassProperties(7850);
            bool matched=false;
            for(int i=0;i<names.Length;i++){
                if(found[i]) continue;
                double[] p=xyz[pairs[i,0]],q=xyz[pairs[i,1]];
                double l2=0,dist2=0;
                for(int j=0;j<3;j++){
                    double dx=q[j]-p[j],delta=m[j]-(q[j]+p[j])/2;
                    l2+=dx*dx;
                    dist2+=delta*delta;
                }
                if(dist2>1e-14) continue;
                double area=m[3]*1e6/Math.Sqrt(l2);
                Check(Math.Abs(area-144)<1e-4,names[i]+" section "+area+" mm2");
                b.Name=names[i];
                mass+=m[5];
                found[i]=true;
                matched=true;
                break;
            }
            Check(matched,"Unexpected centroid for "+b.Name);
        }
        Console.WriteLine("15 structural members checked, A=144 mm2, mass="+mass+" kg");
    }
    public static void Build(string dir)
    {
        dir=Path.GetFullPath(dir);
        Directory.CreateDirectory(dir);
        string target=Path.Combine(dir,"Frame39.SLDPRT");
        string path=Path.Combine(dir,"SHS_20x20x2.sldlfp");
        Check(!File.Exists(target),"Already exists: "+target);
        ISldWorks app=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        string cfg=File.Exists(path) ? "Default" : Profile(app,path);
        ModelDoc2 d=NewPart(app);
        PartDoc part=(PartDoc)d;
        SketchManager sm=d.SketchManager;
        d.ClearSelection2(true);
        sm.Insert3DSketch(true);
        Feature axes=(Feature)sm.ActiveSketch;
        SketchSegment[] seg=new SketchSegment[names.Length];
        sm.AddToDB=true;
        try {
            for(int i=0;i<names.Length;i++){
                double[] p=xyz[pairs[i,0]],q=xyz[pairs[i,1]];
                seg[i]=sm.CreateLine(p[0],p[1],p[2],q[0],q[1],q[2]);
                Check(seg[i]!=null,"Axis "+names[i]);
            }
        } finally { sm.AddToDB=false; }
        sm.Insert3DSketch(true);
        axes.Name="Axes_7_nodes_15_members";
        d.ClearSelection2(true);
        Check(d.FeatureManager.InsertWeldmentFeature()!=null,"InsertWeldmentFeature");
        for(int i=0;i<names.Length;i++){
            Feature f=Member(d,seg[i],path,cfg);
            Check(f!=null,"InsertStructuralWeldment5 "+names[i]);
            f.Name="SHS_"+names[i];
            Console.WriteLine((i+1)+" "+f.Name);
        }
        d.ClearSelection2(true);
        if(axes.Select2(false,0)) d.BlankSketch();
        d.ClearSelection2(true);
        d.ForceRebuild3(false);
        CheckGeometry(part);
        Material(app,part,Path.Combine(Path.GetDirectoryName(dir),"Lab2.sldmat"));
        d.Extension.get_CustomPropertyManager("").Add3("Description",30,
            "ЛР 2. Балочная модель для SOLIDWORKS Simulation, трубы по осям без подрезки",2);
        d.ShowNamedView2("*Isometric",7);
        d.ViewZoomtofit2();
        Save(d,target);
    }
}
