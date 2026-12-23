using System;
using System.Runtime.InteropServices;
using System.Reflection;
using System.IO;
using System.Globalization;
using SolidWorks.Interop.sldworks;

public static partial class Reducer
{
    static ModelDoc2 doc;
    static PartDoc part;
    static ISldWorks app;
    static Modeler modeler;
    static MathUtility math;
    static string root,log;
    static string templates=@"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\";
    static string[] names={"Редуктор с электродвигателем","Плата","Кожух","Шестерня z28 m0,5","Колесо z70 m0,5","Колесо z224 m0,3","Вал выходной","Диск нажимной","Пружина","Шайба опорная","Поводок","Вал-шестерня z28 m0,3","ISO 7046-1 M2×6","ISO 4762 M3×35","ISO 8673 M8×1","ISO 8734 2×28","ISO 8734 4×16","SKF 626-2Z","SKF 608-2Z","maxon RE 25 №118752"};
    static string Code(int n){return "КУДМ.38."+n.ToString("000");}
    static string FileFor(int n){return n==0?Path.Combine(root,Code(n)+".SLDASM"):Path.Combine(root,"parts",(n<=11?Code(n):n+" "+names[n])+".SLDPRT");}
    static void Log(string s){Console.WriteLine(s); File.AppendAllText(log,DateTime.Now.ToString("HH:mm:ss ")+s+System.Environment.NewLine);}
    static void SetProp(string key,string value){doc.Extension.get_CustomPropertyManager("").Add3(key,30,value,1);}
    static void New(int n){
        doc=(ModelDoc2)app.NewDocument(templates+(n==0?"Assembly.ASMDOT":"Part.PRTDOT"),0,0,0);
        if(doc==null) throw new Exception("NewDocument");
        doc.SetUserPreferenceIntegerValue(263,5);doc.SetUserPreferenceIntegerValue(47,0);doc.SetUserPreferenceIntegerValue(49,2);
        SetProp("Наименование",names[n]);SetProp("Обозначение",n<=11?Code(n):names[n]);SetProp("Позиция",n.ToString());
        if(n!=0) part=(PartDoc)doc;
        ((ModelView)doc.ActiveView).EnableGraphicsUpdate=false;
    }
    static void Show(int view){
        doc.ClearSelection2(true);
        ((ModelView)doc.ActiveView).EnableGraphicsUpdate=true;
        doc.ShowNamedView2("",view);doc.ViewZoomtofit2();doc.GraphicsRedraw2();
    }
    static void Save(string file){
        int e=0,w=0;
        if(!doc.Extension.SaveAs(file,0,1,null,ref e,ref w)||e!=0) throw new Exception("Save "+file+" e="+e+" w="+w);
        Log("Saved "+Path.GetFileName(file)+" w="+w);
    }
    static void Close(){
        if(doc!=null){string title=doc.GetTitle();app.CloseDoc(title);doc=null;part=null;}
    }
    static void Inspect(int n){
        Array bodies=part.GetBodies2(0,false) as Array;
        if(bodies==null||bodies.Length==0||(n<=11 && bodies.Length!=1))throw new Exception("Bodies "+(bodies==null?0:bodies.Length));
        double volume=0, z0=1,z1=-1;
        foreach(Body2 b in bodies){
            int err=b.Check2(); if(err!=0)throw new Exception("Solid Check2 "+err);
            volume+=((double[])b.GetMassProperties(1.0))[3]*1e9;
            double x,y,z; b.GetExtremePoint(0,0,1,out x,out y,out z);z1=Math.Max(z1,z);
            b.GetExtremePoint(0,0,-1,out x,out y,out z);z0=Math.Min(z0,z);
        }
        Log(String.Format("{0:D2} bodies={1} z={2:F4}..{3:F4} V={4:F3} mm3",n,bodies.Length,1000*z0,1000*z1,volume));
    }
    static void Call(string method, params object[] args){
        MethodInfo f=typeof(Reducer).GetMethod(method,BindingFlags.NonPublic|BindingFlags.Public|BindingFlags.Static);
        if(f==null) throw new Exception("Module missing "+method);
        f.Invoke(null,args);
    }
    static void BuildPart(int n){
        if(app.GetOpenDocumentByName(FileFor(n))!=null) throw new Exception("Close first: "+FileFor(n));
        Log("Start "+n+" "+names[n]);
        New(n);
        if(n==3||n==4||n==5||n==11)Gear(n);
        else if(n==8)Spring();
        else Call(n<=2?"Housing":(n<11?"Clutch":"Hardware"),n);
        SetFinish(n);
        doc.ForceRebuild3(false);Inspect(n);AssignWeight(n);
        Show(7); Save(FileFor(n));Close();
    }
    static void SetFinish(int n){
        string mat=n<=2?"Д16-Т":(n==3||n==4||n==5||n==11)?"40Х":n==8?"А-1-П-2,5":n<=11?"Сталь 45":"Сталь";
        if(n<19){
            SetProp("Материал",mat);
            string dir=Path.Combine(root,"scripts"),db=Path.Combine(dir,"KUDM.sldmat"),lib;
            string paths=app.GetUserPreferenceStringValue(28);
            bool add=!Array.Exists(paths.Split(';'),s=>String.Equals(s,dir,StringComparison.OrdinalIgnoreCase));
            try{
                if(add&&!app.SetUserPreferenceStringValue(28,paths.TrimEnd(';')+";"+dir))throw new Exception("Material registration");
                app.GetMaterialDatabases();
                part.SetMaterialPropertyName2("",db,mat);
                if(part.GetMaterialPropertyName2("",out lib)!=mat)throw new Exception("Material missing "+mat);
            }finally{ if(add&&!app.SetUserPreferenceStringValue(28,paths))throw new Exception("Restore material paths"); }
        }
        double[][] rgb={new double[]{.65,.75,.84},new double[]{.42,.61,.77},new double[]{.68,.79,.88},new double[]{.86,.68,.36},new double[]{.68,.76,.85},new double[]{.85,.69,.40},new double[]{.47,.58,.72},new double[]{.60,.69,.80},new double[]{.27,.34,.42},new double[]{.75,.8,.85},new double[]{.41,.58,.72},new double[]{.72,.78,.82},new double[]{.28,.33,.40},new double[]{.22,.26,.34},new double[]{.78,.75,.69},new double[]{.57,.61,.66},new double[]{.72,.76,.81},new double[]{.54,.60,.67},new double[]{.54,.60,.67},new double[]{.20,.34,.49}};
        double[] c=rgb[n];doc.MaterialPropertyValues=new double[]{c[0],c[1],c[2],.40,.74,.36,.29,0,0};
    }
    public static void Run(string dir,string stage,string numbers){
        System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
        root=dir; log=Path.Combine(dir,"scripts","logs",stage+".log");
        Directory.CreateDirectory(Path.GetDirectoryName(log));
        try{app=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");}
        catch(COMException ex){if(ex.ErrorCode!=unchecked((int)0x800401E3)) throw;
            app=(ISldWorks)Activator.CreateInstance(Type.GetTypeFromProgID("SldWorks.Application.34"));}
        app.Visible=true; app.UserControl=true;
        Log(app.RevisionNumber()+" "+stage+" "+numbers);
        modeler=(Modeler)app.GetModeler(); math=(MathUtility)app.GetMathUtility();
        bool prior=app.CommandInProgress;app.CommandInProgress=true;
        int failed=0;
        try{
            if(stage=="Parts"){
                if(String.IsNullOrEmpty(numbers))numbers="1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19";
                foreach(string s in numbers.Split(',')){
                    try{BuildPart(int.Parse(s));}
                    catch(Exception ex){ Log("ERROR "+s+" "+ex.GetBaseException()); failed++;Close(); }
                }
            }
            else if(stage!="Info")Call(stage);
        }
        catch(Exception ex){ Log("ERROR "+ex.GetBaseException());throw;}
        finally{ Close();app.CommandInProgress=prior; }
        if(failed>0)throw new Exception("Unbuilt parts: "+failed);
    }
}
