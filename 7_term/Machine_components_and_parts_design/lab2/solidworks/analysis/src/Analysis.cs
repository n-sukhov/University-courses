using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Globalization;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

// SOLIDWORKS Design 2026. Числа в глобальных переменных заданы в Н, мм, кг и МПа.
// Расчёт выполняет диспетчер уравнений самой детали. C# только формирует выражения,
// читает геометрию, выгружает и проверяет результат.
public static class LabAnalysis {
    static readonly CultureInfo CI=CultureInfo.InvariantCulture;
    static readonly string[] groups={"AC","CB","AO","BO","CO","AB","AA","BB","OO"};
    static string fmt(double d){return d.ToString("0.###############",CI);}
    static double num(string s){return double.Parse(s,CI);}
    static void Check(bool ok,string msg){if(!ok) throw new Exception(msg);}
    static IEquationMgr eq;
    static readonly Dictionary<string,int> id=new Dictionary<string,int>();
    static Dictionary<string,double> val=new Dictionary<string,double>();
    static void Add(string name,string expr){
        string rhs=Regex.Replace(expr,@"[a-zA-Z_][a-zA-Z_0-9]*",m=>{
            if(new[]{"pi","sqr","abs"}.Contains(m.Value))return m.Value;
            Check(id.ContainsKey(m.Value),"Unknown "+m.Value+" in "+name);return "\""+m.Value+"\"";
        });
        string line="\""+name+"\" = "+rhs;
        int n=eq.Add2(-1,line,false);
        Check(n==id.Count,"Equation "+line+" index "+n);
        id.Add(name,n);
    }
    static void Setup(double L,double a,double p,double h,double step,double dia){
        id.Clear();
        Add("F_N","3750"); Add("E_MPa","210000");Add("fy_MPa","235"); Add("rho_kg_m3","7850");Add("grav","9.81");
        Add("FAT_MPa","50");Add("gammaFat","1.35");Add("gammaS","1.5");Add("Reserve_kg","1");
        Add("Span",fmt(L)); Add("LeftArm",fmt(a));Add("RightArm","Span - LeftArm");
        Add("HalfWidth",fmt(p)); Add("Depth",fmt(h));Add("Side","20");Add("Wall","2");
        Add("PinPitch",fmt(step));Add("PinDia",fmt(dia));
        Add("Area","Side^2 - (Side - 2*Wall)^2");
        Add("Inertia","(Side^4 - (Side - 2*Wall)^4) / 12");
        Add("Wel","2*Inertia / Side");Add("EA_N","E_MPa * Area");
        Add("q_N_mm","Area * rho_kg_m3 * grav / 1000000000");
        Add("L_AC","sqr(LeftArm^2 + HalfWidth^2)");Add("L_CB","sqr(RightArm^2 + HalfWidth^2)");
        Add("L_AO","sqr(LeftArm^2 + Depth^2)"); Add("L_BO","sqr(RightArm^2 + Depth^2)");
        Add("L_CO","sqr(HalfWidth^2 + Depth^2)");Add("L_AB","Span");
        foreach(string t in new[]{"AA","BB","OO"})Add("L_"+t,"2*HalfWidth");
        // Вес каждого стержня делится поровну. GA, GB и GO относятся к одному узлу.
        Add("GA","q_N_mm*(L_AB+L_AA+L_AC+L_AO)/2 + Reserve_kg*grav/4");
        Add("GB","q_N_mm*(L_AB+L_BB+L_CB+L_BO)/2 + Reserve_kg*grav/4");
        Add("GO","q_N_mm*(L_AO+L_BO+L_CO+L_OO)/2");
        Add("GC","q_N_mm*(L_AC+L_CB+L_CO+15*200)");
        Add("G_N","2*(GA+GB+GO)+GC");Add("Mass_kg","G_N/grav");
        Add("Pmid","GC+2*GO");
        foreach(string k in new[]{"dn","up"}){
            Add("P_"+k,"Pmid "+(k=="dn"?"+":"-")+" F_N");
            Add("RA_"+k,"GA + P_"+k+"*RightArm/(2*Span)");
            Add("RB_"+k,"GB + P_"+k+"*LeftArm/(2*Span)");
        }
        // Метод сил. Влияние единичной силы вниз в C на 9 групп стержней.
        Add("Kflex","L_AC^3/LeftArm^2+L_CB^3/RightArm^2+HalfWidth*((HalfWidth/LeftArm)^2+(HalfWidth/RightArm)^2)");
        Add("Hunit","LeftArm*RightArm/(2*Span*Depth)");
        Add("n_AB","-Hunit*Kflex/(Kflex+Span)");
        Add("n_AC","-(Hunit+n_AB)*L_AC/LeftArm");Add("n_CB","-(Hunit+n_AB)*L_CB/RightArm");
        Add("n_AA","(Hunit+n_AB)*HalfWidth/LeftArm");Add("n_BB","(Hunit+n_AB)*HalfWidth/RightArm");
        Add("n_CO","-L_CO/(2*Depth)");Add("n_OO","HalfWidth/(2*Depth)");
        Add("n_AO","RightArm*L_AO/(2*Span*Depth)");Add("n_BO","LeftArm*L_BO/(2*Span*Depth)");
        foreach(string t in groups){
            string w=(t=="CO"||t=="OO")?"GC":"Pmid";
            string proj=t=="CO"?"HalfWidth":t=="AO"?"LeftArm":t=="BO"?"RightArm":"L_"+t;
            Add("Ndn_"+t,"n_"+t+"*("+w+" + F_N)");
            Add("Nup_"+t,"n_"+t+"*("+w+" - F_N)");
            Add("Range_"+t,"abs(Ndn_"+t+" - Nup_"+t+")/Area");
            Add("Bend_"+t,"q_N_mm*L_"+t+"*"+proj+"/(8*Wel)");
            Add("Star_"+t,"abs(n_"+t+")*("+w+"+F_N)/Area + Bend_"+t);
            Add("EtaF_"+t,"gammaFat*Range_"+t+"/FAT_MPa");
            // Гибкость и устойчивость по кривой c при mu=1. В расчёт входит
            // наибольшее сжатие из двух состояний. Ограничиваем chi сверху единицей.
            Add("Lambda_"+t,"L_"+t+" / pi * sqr(Area*fy_MPa/(E_MPa*Inertia))");
            Add("Phi_"+t,"(1 + 0.49*(Lambda_"+t+" - 0.2) + Lambda_"+t+"^2)/2");
            Add("InvChi_"+t,"Phi_"+t+" + sqr(Phi_"+t+"^2 - Lambda_"+t+"^2)");
            Add("Nb_"+t,"2*Area*fy_MPa/(gammaS*(1+InvChi_"+t+"+abs(1-InvChi_"+t+")))");
            Add("Comp_"+t,"F_N*abs(n_"+t+") - n_"+t+"*"+w);
            Add("EtaB_"+t,"(Comp_"+t+"+abs(Comp_"+t+")) / (2*Nb_"+t+")");
            Add("EtaBM_"+t,"EtaB_"+t+"+gammaS*Bend_"+t+"/fy_MPa");
        }
        // Вертикальная податливость из виртуальной работы. C и O нагружены по-разному.
        Add("Work1","2*(abs(n_AC)^2*L_AC+abs(n_CB)^2*L_CB+abs(n_AB)^2*L_AB)+abs(n_AA)^2*L_AA+abs(n_BB)^2*L_BB");
        Add("Work2","2*(abs(n_AO)^2*L_AO+abs(n_BO)^2*L_BO)");
        Add("Work3","2*abs(n_CO)^2*L_CO+abs(n_OO)^2*L_OO");
        Add("Uz_F","-F_N*(Work1+Work2+Work3)/EA_N");
        Add("Uz_G","-((Work1+Work2)*Pmid+Work3*GC)/EA_N");
        Add("Uz_dn","Uz_G+Uz_F");Add("Uz_up","Uz_G-Uz_F");
        Add("Uz_lim","Span/400");Add("Safety_AO","fy_MPa/Star_AO");
        Add("FatCycles_BO","2000000/EtaF_BO^3");
        Add("EccLim_BO","(1/EtaF_BO-1)*Wel/Area");
        // Оценка пальца соответствует схеме с реакциями в серединах щёк.
        Add("PinShear","2*F_N/(pi*PinDia^2)");
        Add("PinBend","8*F_N*PinPitch/(pi*PinDia^3)");
        Add("PinEq","sqr(PinBend^2+3*PinShear^2)");
        Add("PinRange","2*PinBend");Add("PinLimit","fy_MPa/gammaS");
        Add("PinSF","fy_MPa/PinEq");Add("PinEta","PinEq/PinLimit");
        Add("PinPitchLimit","pi*PinDia^3*sqr(PinLimit^2-3*PinShear^2)/(8*F_N)");
        Add("HubBearing","F_N/(2*Wall*PinDia)");
        Add("WeldShear","abs(Ndn_BO)/(1.4*60)");
        // Конкурирующие варианты из задания.
        Add("FlatRange_BO","2*Range_BO");
        Add("FlatMass","q_N_mm*(Span+Depth+L_AO+L_BO)/grav");
        Add("BeamCount","15");
        Add("BeamI","BeamCount*(Inertia+Area*Side^2*(BeamCount^2-1)/12)");
        Add("BeamW","2*BeamI/(BeamCount*Side)");
        Add("BeamMass","BeamCount*q_N_mm*Span/grav");
        Add("BeamRange","2*F_N*LeftArm*RightArm/(Span*BeamW)");
        Add("BeamStress","BeamRange/2 + BeamCount*q_N_mm*LeftArm*RightArm/(2*BeamW)");
        Add("BeamDeflF","F_N*LeftArm^2*RightArm^2/(3*E_MPa*BeamI*Span)");
        Add("BeamDeflG","BeamCount*q_N_mm*LeftArm*(Span^3-2*Span*LeftArm^2+LeftArm^3)/(24*E_MPa*BeamI)");
        Add("BeamDefl","BeamDeflF+BeamDeflG");
    }
    static double[] point(SketchPoint p){return new double[]{p.X*1000,p.Y*1000,p.Z*1000};}
    static string group(string name){return name.Split('_')[0];}
    static void CheckEquations(ModelDoc2 doc,string dir,bool save){
        eq=doc.GetEquationMgr();
        eq.EvaluateAll();doc.ForceRebuild3(false);Check(eq.GetDisabledEquationCount()==0,"Disabled equations");
        var lines=new List<string>{"variable;value;equation"};
        val.Clear();
        for(int i=0;i<eq.GetCount();i++){
            string expr=eq.get_Equation(i);string key=expr.Split('"')[1];
            double d=eq.get_Value(i);
            Check(!eq.get_Suppression(i)&&!double.IsNaN(d)&&!double.IsInfinity(d),"Invalid "+expr);
            val.Add(key,d);
            lines.Add(key+";"+fmt(d)+";\""+expr.Substring(expr.IndexOf('=')+1).Trim().Replace("\"","\"\"")+"\"");
        }
        Console.WriteLine("SOLIDWORKS variables "+val.Count+"; Uz="+fmt(val["Uz_dn"])+", "+fmt(val["Uz_up"])+"; pin="+fmt(val["PinEq"]));
        double errN=0,errU=0,errR=0,errS=0;
        foreach(string row in File.ReadAllLines(Path.Combine(dir,"check","members.csv")).Skip(1)){
            string[] c=row.Split(';');if(c[0]!="G+F"&&c[0]!="G-F")continue;
            double n=val[(c[0]=="G+F"?"Ndn_":"Nup_")+c[1].Substring(0,2)];
            errN=Math.Max(errN,Math.Abs(n-num(c[5])));
        }
        foreach(string row in File.ReadAllLines(Path.Combine(dir,"check","nodes.csv")).Skip(1)){
            string[] c=row.Split(';');if(c[0]!="G+F"&&c[0]!="G-F")continue;
            string k=c[0]=="G+F"?"dn":"up";
            if(c[1]=="C") errU=Math.Max(errU,Math.Abs(val["Uz_"+k]-num(c[5])));
            if("AB".Contains(c[1][0]))errR=Math.Max(errR,Math.Abs(val["R"+c[1][0]+"_"+k]-num(c[9])));
        }
        foreach(string row in File.ReadAllLines(Path.Combine(dir,"check","checks.csv")).Skip(1)){
            string[] c=row.Split(';');string t=c[0].Substring(0,2);
            errS=Math.Max(errS,Math.Abs(val["Star_"+t]-num(c[3])));
            errS=Math.Max(errS,Math.Abs(val["Range_"+t]-num(c[8])));
            Check(Math.Abs(val["EtaBM_"+t]-num(c[7]))<1e-6,"Buckling "+t);
        }
        string stats=String.Format(CI,"Max delta vs. truss FE: N {0:G5} N, Uz {1:G5} mm, Rz {2:G5} N, stress {3:G5} MPa.",errN,errU,errR,errS);
        Console.WriteLine(stats);
        Check(errN<1e-5&&errU<1e-6&&errR<1e-5&&errS<1e-5,"FE cross-check");
        PartDoc pt=(PartDoc)doc;string db;
        string mat=pt.GetMaterialPropertyName2("",out db);
        double mass=doc.Extension.CreateMassProperty().Mass;
        Console.WriteLine("Material "+mat+" mass "+fmt(mass));
        Check(mat=="S235 - Lab2"&&Math.Abs(mass-21.5284052)<0.0001,"Material/mass");
        if(save){
            File.WriteAllLines(Path.Combine(dir,"equations.csv"),lines,Encoding.UTF8);
            File.WriteAllLines(Path.Combine(dir,"verified.txt"),new[]{doc.GetTitle()+" / SOLIDWORKS Design 2026 / reopened", "Material: "+mat+"; CAD mass including fixtures: "+fmt(mass)+" kg", "Global variables: "+val.Count, stats,"F = 3750 N; Uz down/up: "+fmt(val["Uz_dn"])+" / "+fmt(val["Uz_up"])+" mm","Nominal BO range: "+fmt(val["Range_BO"])+" MPa; pin equivalent upper bound: "+fmt(val["PinEq"])+" MPa"},Encoding.UTF8);
        }
    }
    public static void Build(string dir){
        ISldWorks sw=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        string target=Path.Combine(dir,"Truss_39.SLDPRT");
        Check(!File.Exists(target),"Truss_39.SLDPRT already exists. Use a new output directory.");
        File.Copy(Path.Combine(Path.GetDirectoryName(dir),"Ферма.SLDPRT"),target);
        int e=0,w=0;
        ModelDoc2 doc=(ModelDoc2)sw.OpenDoc6(target,1,1,"",ref e,ref w);
        Check(doc!=null && e==0,"Open "+e);
        PartDoc pt=(PartDoc)doc;string old=sw.GetUserPreferenceStringValue(28);
        try{
            if(!old.Split(';').Contains(dir,StringComparer.OrdinalIgnoreCase))
                Check(sw.SetUserPreferenceStringValue(28,old.TrimEnd(';')+";"+dir),"Material location");
            sw.GetMaterialDatabases();
            pt.SetMaterialPropertyName2("",Path.Combine(dir,"Lab2.sldmat"),"S235 - Lab2");
        }finally{
            Check(sw.SetUserPreferenceStringValue(28,old),"Restore library locations");
        }
        Feature axes=(Feature)pt.FeatureByName("Reference_axes_7_nodes_15_members");
        object[] bars=(object[])((Sketch)axes.GetSpecificFeature2()).GetSketchSegments();
        Check(bars.Length==15,"Axis count");
        var coords=new List<double[]>();var links=new HashSet<string>();
        foreach(SketchLine s in bars){
            var i=point((SketchPoint)s.GetStartPoint2()); var j=point((SketchPoint)s.GetEndPoint2());
            coords.Add(i);coords.Add(j);
            string key=String.Join(";",i.Concat(j).Select(x=>fmt(Math.Round(x,5))));
            Check(links.Add(key),"Duplicate axis "+key);
        }
        double left=coords.Min(v=>v[0]),L=coords.Max(v=>v[0])-left;
        double a=coords.First(v=>Math.Abs(v[1])<1e-6)[0]-left;
        double p=coords.Max(v=>v[1]),h=-coords.Min(v=>v[2]);
        Check(Math.Abs(L-2050)+Math.Abs(a-1210)+Math.Abs(p-150)+Math.Abs(h-500)<1e-5,"This build needs the lab 39 geometry");
        var forkPlanes=new SortedSet<double>();double dia=1e6;
        object[] bodies=(object[])pt.GetBodies2(0,false);
        Check(bodies.Length==54,"Bodies");
        var massData=new List<string>{"body;category;volume_mm3;mass_kg;X_mm;Y_mm;Z_mm"};
        foreach(Body2 b in bodies){
            string cat=groups.Contains(group(b.Name))?"tube":b.Name.StartsWith("C_")?"hub":b.Name.StartsWith("Support_")?"support":"loading";
            var m=(double[])b.GetMassProperties(7850);
            massData.Add(b.Name+";"+cat+";"+String.Join(";",new double[]{m[3]*1e9,m[5],1000*m[0],1000*m[1],1000*m[2]}.Select(fmt)));
            if(b.Name=="Fork"||b.Name=="Pin")foreach(Face2 f in (object[])b.GetFaces()){
                Surface s=(Surface)f.GetSurface();
                if(b.Name=="Fork"&&s.IsPlane()&&Math.Abs(((double[])f.Normal)[1])>0.99999)
                    forkPlanes.Add(Math.Round(((double[])s.PlaneParams)[4]*1000,5));
                if(b.Name=="Pin"&&s.IsCylinder())dia=Math.Min(dia,2000*((double[])s.CylinderParams)[6]);
            }
        }
        Console.WriteLine("Fork planes "+String.Join(",",forkPlanes)+" diameter "+fmt(dia));
        Check(forkPlanes.Count==4&&Math.Abs(dia-16)<0.0001,"Pin geometry");
        double step=forkPlanes.Skip(2).Average()-forkPlanes.Take(2).Average();
        File.WriteAllLines(Path.Combine(dir,"bodies.csv"),massData,Encoding.UTF8);
        eq=doc.GetEquationMgr(); Check(eq.GetCount()==0,"Input has equations");
        Setup(L,a,p,h,step,dia);CheckEquations(doc,dir,false);
        // Фиксированная карта размаха нормальных напряжений в исходном цикле.
        foreach(Body2 b in bodies){
            string t=group(b.Name); if(!groups.Contains(t))continue;
            double r=val["Range_"+t];
            int rgb=r>=30?0xD33A28:r>=25?0xF09C2A:r>=10?0x168D9B:0x426AA2;
            b.MaterialPropertyValues2=new double[]{(rgb>>16)/255.0,((rgb>>8)&255)/255.0,(rgb&255)/255.0,.48,.72,.24,.15,0,0};
        }
        CustomPropertyManager props=doc.Extension.get_CustomPropertyManager("");
        props.Add3("Description",30,"ЛР2. Расчёт фермы. Результаты в Equations / Уравнения",2);
        props.Add3("Analysis",30,"Стержни с шарнирами. Метод сил и виртуальная работа. Н, мм, кг, МПа",2);
        props.Add3("Map",30,"Размах при F=3750 Н, МПа. Синий <10, бирюза 10–25, оранжевый 25–30, красный от 30. Цвета фиксированы.",2);
        props.Add3("Supports",30,"A- xyz, A+ xz, B- z, B+ z. Вес вниз, dn = F вниз, up = F вверх.",2);
        props.Add3("Fatigue",30,"В стержнях BO шарнирной модели 1,35Δσ = 40,57 МПа. Принята категория FAT 50.",2);
        doc.ClearSelection2(true);doc.ForceRebuild3(false);doc.ShowNamedView2("*Isometric",7);doc.ViewZoomtofit2();
        Check(doc.Save3(1,ref e,ref w)&&e==0,"Save errors "+e);Console.WriteLine("Saved; warnings "+w);
        sw.CloseDoc(doc.GetTitle());
        doc=(ModelDoc2)sw.OpenDoc6(target,1,1,"",ref e,ref w);
        Check(doc!=null&&e==0,"Reopen "+e);
        CheckEquations(doc,dir,true);
        doc.ShowNamedView2("*Isometric",7);doc.ViewZoomtofit2();
        Check(doc.Extension.SaveAs(Path.Combine(dir,"Truss_39.png"),0,1,null,ref e,ref w),"Preview "+e);
    }
}
