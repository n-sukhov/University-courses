using System;
using System.IO;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;

public static partial class Reducer {
    const string ClosedName="Рабочая", OpenName="Без кожуха", TrainName="Зубчатые передачи";
    class Placement {
        public int pos;
        public double[] tf;
        public Placement(int p,double x,double y,double z){
            pos=p;tf=new double[]{1,0,0,0,1,0,0,0,1,.001*x,.001*y,.001*z,1,0,0,0};
        }
    }
    static List<Placement> Plan(){
        const double A=20,B=44.68,C=82.48;
        var rows=new List<Placement>();
        rows.Add(new Placement(1,0,0,0));
        rows.Add(new Placement(2,0,0,0));
        rows.Add(new Placement(3,A,0,1));
        rows.Add(new Placement(4,B,0,1));
        rows.Add(new Placement(5,C,0,11.5));
        rows.Add(new Placement(6,C,0,0));
        rows.Add(new Placement(7,C,0,17.5));
        rows.Add(new Placement(8,C,0,22));
        rows.Add(new Placement(9,C,0,39.5));
        rows.Add(new Placement(10,C,0,53));
        rows.Add(new Placement(11,B,0,11));
        for(int i=0;i<3;i++){
            double t=(.5+i*2.0/3)*Math.PI;
            rows.Add(new Placement(12,A+8.5*Math.Cos(t),8.5*Math.Sin(t),-6.2));
        }
        foreach(double x in new double[]{2.5,62.5,122.5})foreach(double y in new double[]{-37.5,37.5})
            rows.Add(new Placement(13,x,y,-9));
        rows.Add(new Placement(14,C,0,43));
        rows.Add(new Placement(15,C,0,57));
        rows.Add(new Placement(16,C-10,0,53));
        rows.Add(new Placement(16,C+10,0,53));
        rows.Add(new Placement(17,B,0,-16));
        rows.Add(new Placement(17,B,0,-6));
        rows.Add(new Placement(18,C,0,-16));
        rows.Add(new Placement(18,C,0,-7));
        rows.Add(new Placement(19,A,0,0));
        return rows;
    }
    static void Config(string name){
        if(doc.ConfigurationManager.ActiveConfiguration.Name!=name)doc.ShowConfiguration2(name);
        if(doc.ConfigurationManager.ActiveConfiguration.Name!=name)throw new Exception("Configuration "+name);
        doc.ForceRebuild3(false);
    }
    static void MakeConfig(string label,int[] hide){
        ConfigurationManager cm=doc.ConfigurationManager;
        Configuration cfg=cm.AddConfiguration2(label,"","",0,"",label,true);
        if(cfg==null)throw new Exception("New configuration "+label);
        Config(label);
        foreach(Component2 c in (Array)((AssemblyDoc)doc).GetComponents(false)){
            foreach(int pos in hide)if(String.Equals(c.GetPathName(),FileFor(pos),StringComparison.OrdinalIgnoreCase)){
                if(!c.IsSuppressed())c.SetSuppression2(0);
                break;
            }
        }
        doc.ForceRebuild3(false);
    }
    static void PrepScene(){
        string file=@"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\data\graphics\Scenes\Studio\Plain White.p2s";
        if(File.Exists(file))Log("White studio "+doc.Extension.InsertScene(file));
        doc.SetUserPreferenceToggle(131,false);
        int lamp=0;
        for(int i=0;i<doc.GetLightSourceCount();i++){
            string key=doc.GetLightSourceName(i);
            double a=0,d=0,s=0,x=0,y=0,z=0; int color=0;bool on=false,locked=false;
            if(key=="UnNamed"){
                doc.SetLightSourceName(i,"Key-"+i);
                key=doc.GetLightSourceName(i);
            }
            if(i==0&&doc.GetAmbientLightProperties(key,ref a,ref d,ref s,ref color,ref on,ref locked)){
                Log("Ambient "+key+" "+a+" -> "+doc.SetAmbientLightProperties(key,.95,d,s,16777215,true,false));
            }else if(i>0){
                doc.GetDirectionLightProperties(key,ref a,ref d,ref s,ref color,ref on,ref locked,ref x,ref y,ref z);
                double[] dirs={-.48,.61,.63, .75,.43,.50, .24,-.80,-.55};
                int k=(lamp%3)*3;
                Log("Sun "+key+" "+d+" ("+x+","+y+","+z+") -> "+doc.SetDirectionLightProperties(key,a,lamp==0?.86:.42,.27,16777215,true,true,dirs[k],dirs[k+1],dirs[k+2]));
                lamp++;
            }else Log("Light "+key);
        }
    }
    static void Snap(string name,int view){
        Show(1);doc.ViewDisplayShaded();
        ModelView v=(ModelView)doc.ActiveView;
        v.FrameState=1;
        if(view==7){
            // Поворот к входному валу позволяет одновременно видеть обе ступени.
            v.RotateAboutCenter(.40, .56);
        }
        v.DisplayMode=5;doc.ViewZoomtofit2();
        v.ZoomByFactor(view==7?1.03:.85);
        doc.GraphicsRedraw2();
        string dest=Path.Combine(root,"previews",name);
        int mode=app.GetUserPreferenceIntegerValue(6),dpi=app.GetUserPreferenceIntegerValue(9);
        bool shadow=app.GetUserPreferenceToggle(131);
        try{
            app.SetUserPreferenceToggle(131,false);
            app.SetUserPreferenceIntegerValue(6,1);
            app.SetUserPreferenceIntegerValue(9,240);
            Save(dest+".png");
        }finally{app.SetUserPreferenceToggle(131,shadow);app.SetUserPreferenceIntegerValue(6,mode);app.SetUserPreferenceIntegerValue(9,dpi);}
    }
    static void Render(){
        PrepScene();
        Config(OpenName);Snap("open",7);
        Config(TrainName);Snap("train",1);Snap("gears",7);
        Config(ClosedName);Snap("assembly",7);
        foreach(string label in new string[]{ClosedName,OpenName,TrainName})
            ((Configuration)doc.GetConfigurationByName(label)).AddRebuildSaveMark=true;
        doc.Extension.ForceRebuildAll();Config(ClosedName);
        int e=0,w=0;
        if(!doc.Save3(1,ref e,ref w))throw new Exception("Save3 "+e);
        Log("All configurations saved w="+w+", needs rebuild="+doc.Extension.NeedsRebuild2);
    }
    static void Preview(){
        int e=0,w=0;
        if(app.GetOpenDocumentByName(FileFor(0))!=null)throw new Exception("Close "+FileFor(0));
        doc=(ModelDoc2)app.OpenDoc6(FileFor(0),2,1,ClosedName,ref e,ref w);
        if(doc==null||e!=0)throw new Exception("OpenDoc6");
        Render();Close();
    }
    static void VerifyConfig(string label, int target,bool details){
        Config(label);
        AssemblyDoc ass=(AssemblyDoc)doc;
        ass.ResolveAllLightWeightComponents(false);
        List<Placement> rows=Plan();
        int count=0, fixedCount=0;
        foreach(Component2 c in (Array)ass.GetComponents(false)){
            if(c.IsSuppressed())continue;
            count++;
            if(c.IsFixed())fixedCount++;
            string path=c.GetPathName();
            if(!File.Exists(path)||c.GetModelDoc2()==null)throw new Exception("Unresolved "+path);
            double[] t=(double[])c.Transform2.ArrayData;
            int k=rows.FindIndex(delegate(Placement p){
                if(!String.Equals(path,FileFor(p.pos),StringComparison.OrdinalIgnoreCase))return false;
                for(int j=0;j<=12;j++)if(Math.Abs(t[j]-p.tf[j])>1e-8)return false;
                return true;
            });
            if(k<0)throw new Exception("Unexpected placement "+c.Name2+" "+t[9]+","+t[10]+","+t[11]);
            if(details)Log(String.Format("{0:D2} {1}   ({2:F4}, {3:F4}, {4:F4})  {5}",rows[k].pos,c.Name2,t[9]*1000,t[10]*1000,t[11]*1000,c.ReferencedConfiguration));
            rows.RemoveAt(k);
        }
        Log(label+" active="+count+" fixed="+fixedCount);
        if(count!=target||count!=fixedCount)throw new Exception("Unexpected components, target="+target);
    }
    static void Assembly(){
        if(app.GetOpenDocumentByName(FileFor(0))!=null)throw new Exception("Close "+FileFor(0));
        List<Placement> rows=Plan();
        string[] files=new string[rows.Count],cs=new string[rows.Count];
        double[] tt=new double[rows.Count*16];
        for(int i=0;i<rows.Count;i++){
            files[i]=FileFor(rows[i].pos);cs[i]="";
            if(!File.Exists(files[i]))throw new FileNotFoundException(files[i]);
            Array.Copy(rows[i].tf,0,tt,16*i,16);
        }
        New(0);
        AssemblyDoc ass=(AssemblyDoc)doc;
        doc.ConfigurationManager.ActiveConfiguration.Name=ClosedName;
        Log("Insert "+rows.Count);
        Array inserted=(Array)ass.AddComponents3(files,tt,cs);
        if(inserted==null||inserted.Length!=rows.Count)throw new Exception("AddComponents3");
        for(int i=0;i<rows.Count;i++){
            Component2 c=(Component2)inserted.GetValue(i);
            if(c==null)throw new Exception("null "+files[i]);
            if(!c.IsFixed()){
                if(!c.Select4(false,null,false))throw new Exception("Select "+c.Name2);
                ass.FixComponent();
            }
        }
        doc.ClearSelection2(true);
        VerifyConfig(ClosedName,29,false);
        MakeConfig(OpenName,new int[]{2,13});
        VerifyConfig(OpenName,22,false);
        MakeConfig(TrainName,new int[]{2,13,7,8,9,10,14,15,16});
        VerifyConfig(TrainName,14,false);
        Config(ClosedName);Show(7);Save(FileFor(0));
        Render();
        Close();
    }
    static void Refresh(){
        int e=0,w=0;
        for(int i=1;i<=20;i++){
            int n=i%20;
            if(app.GetOpenDocumentByName(FileFor(n))!=null)throw new Exception("Close "+FileFor(n));
            doc=(ModelDoc2)app.OpenDoc6(FileFor(n),n==0?2:1,n==0?65:1,"",ref e,ref w);
            if(doc==null||e!=0)throw new Exception("Open "+n+" e="+e);
            Log("Open "+n+" w="+w+" rebuild="+doc.Extension.NeedsRebuild2+" changed="+doc.GetSaveFlag());
            if(doc.Extension.NeedsRebuild2!=0 || w==32 || doc.GetSaveFlag()){
                doc.EditRebuild3();
                if(doc.Extension.NeedsRebuild2!=0)doc.ForceRebuild3(false);
                if(doc.Extension.NeedsRebuild2!=0|| !doc.Save3(1,ref e,ref w))throw new Exception("Rebuild "+n);
                Log("Saved "+n+" e="+e+" w="+w);
            }
            Close();
        }
        Check();
    }
    static void Check(){
        int e=0,w=0;
        if(app.GetOpenDocumentByName(FileFor(0))!=null)throw new Exception("Close "+FileFor(0));
        doc=(ModelDoc2)app.OpenDoc6(FileFor(0),2,65,"",ref e,ref w);
        Log("Reopened e="+e+" w="+w);
        if(doc==null||e!=0)throw new Exception("OpenDoc6");
        VerifyConfig(TrainName,14,false);
        VerifyConfig(OpenName,22,false);
        doc.GraphicsRedraw2();
        Save(Path.Combine(root,"scripts","logs","final-open.png"));
        VerifyConfig(ClosedName,29,true);CheckMasses();
        Log("NeedsRebuild="+doc.Extension.NeedsRebuild2);
        if(doc.Extension.NeedsRebuild2!=0 || Math.Abs(Weight(doc)-1.2148)>.0001)throw new Exception("Weight or rebuild");
        AssemblyDoc ass=(AssemblyDoc)doc;
        InterferenceDetectionMgr mgr=ass.InterferenceDetectionManager;
        int conflicts=0;
        try{
            mgr.TreatCoincidenceAsInterference=false;
            mgr.IncludeMultibodyPartInterferences=false;
            mgr.IgnoreHiddenBodies=false;
            mgr.MakeInterferingPartsTransparent=false;
            Array overlaps=mgr.GetInterferences() as Array;
            if(overlaps!=null)foreach(Interference overlap in overlaps){
                string title="Overlap mm3="+(overlap.Volume*1e9).ToString("G8");
                foreach(Component2 c in (Array)overlap.Components)title+=" "+c.Name2;
                Log(title);conflicts++;
            }
            Log("Interferences="+conflicts);
        } finally{mgr.Done();}
        Close();
        if(conflicts!=0)throw new Exception("Inspect interference list");
    }
}
