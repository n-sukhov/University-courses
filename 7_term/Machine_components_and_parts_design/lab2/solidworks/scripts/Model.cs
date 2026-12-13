using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

public static class Lab2Model
{
    private static Modeler modeler;
    private static MathUtility math;
    private static ModelDoc2 doc;
    private static PartDoc part;
    private static readonly List<Body2> memberEnvelopes = new List<Body2>();
    private static readonly StringBuilder log = new StringBuilder();
    private static int inserted;

    private static double[] P(double x, double y, double z)
    { return new double[] { x / 1000, y / 1000, z / 1000 }; }

    private static Body2 Box(double x0, double y0, double z0, double x1, double y1, double z1)
    { return SwTempGeometry.BoundsBox(modeler, P(x0,y0,z0), P(x1,y1,z1)); }

    private static Body2 Cyl(double x, double y, double z, double dx, double dy, double dz, double radius, double length)
    { return SwTempGeometry.Cylinder(modeler, P(x,y,z), new double[] { dx,dy,dz }, radius/1000, length/1000); }

    private static bool Overlap(Body2 a, Body2 b)
    {
        double[] x = (double[])a.GetBodyBox();
        double[] y = (double[])b.GetBodyBox();
        for (int i=0;i<3;i++) if (Math.Min(x[i+3],y[i+3])-Math.Max(x[i],y[i]) < 1e-8) return false;
        return true;
    }

    private static double Volume(Body2 b)
    { return ((double[])b.GetMassProperties(7850))[3]; }

    private static Body2 Trim(Body2 source, Body2 cutter, string name)
    {
        if (!Overlap(source,cutter)) return source;
        Body2[] result = SwTempGeometry.Boolean(source,cutter,SwTempGeometry.Cut);
        if (result.Length == 1) return result[0];
        if (result.Length == 0) throw new Exception("Cut removed entire body: "+name);
        int largest=0; double sum=0; double max=0;
        for(int i=0;i<result.Length;i++) { double v=Volume(result[i]);sum+=v;if(v>max){max=v;largest=i;} }
        if(max/sum<.98) throw new Exception("Cut split functional body: "+name+" ("+result.Length+")");
        log.AppendLine("Removed small cutting offcut from "+name);
        return result[largest];
    }

    private static Body2 Unite(Body2 a, Body2 b, string name)
    { return SwTempGeometry.Single(SwTempGeometry.Boolean(a,b,SwTempGeometry.Add),name); }

    private static void Put(Body2 body, string name, double r, double g, double b)
    {
        if (body == null || Volume(body) < 1e-12) throw new Exception("Empty body: "+name);
        Feature f = SwTempGeometry.InsertBody(part,body,name);
        object[] bodies = (object[])part.GetBodies2(0,false);
        Body2 added = null;
        foreach(object item in bodies) {
            Body2 candidate=(Body2)item;
            object[] features = (object[])candidate.GetFeatures();
            if(features!=null) foreach(object feature in features)
                if(((Feature)feature).Name==f.Name) { added=candidate;break; }
            if(added!=null) break;
        }
        if(added==null) added=(Body2)bodies[bodies.Length-1];
        added.Name=name;
        added.MaterialPropertyValues2 = new double[] { r,g,b, .35,.6,.35,.25,0,0 };
        inserted++;
        log.AppendLine(name+"; volume_m3="+Volume(added).ToString("G10",System.Globalization.CultureInfo.InvariantCulture));
        Console.WriteLine("Body "+inserted+": "+name);
    }

    private static void Member(string name, double[] a, double[] b, Body2 hub, bool trimHub)
    {
        Body2 envelope=SwTempGeometry.BoxBetween(modeler,math,a,b,.020,.020);
        Body2 tube=SwTempGeometry.TubeBetween(modeler,math,a,b,.020,.002);
        if(trimHub) tube=Trim(tube,hub,name+" at C");
        foreach(Body2 previous in memberEnvelopes) tube=Trim(tube,previous,name+" at other member");
        if(name=="AB_minus" || name=="AB_plus") {
            tube=Trim(tube,Cyl(0,-200,0,0,1,0,6.25,400),name+" A bearing bore");
            tube=Trim(tube,Cyl(2050,-200,0,0,1,0,6.25,400),name+" B bearing bore");
        }
        Put(tube,name,.48,.58,.67);
        memberEnvelopes.Add(envelope);
    }

    private static void AddAxisSketch()
    {
        doc.ClearSelection2(true);
        SketchManager sm=doc.SketchManager;
        sm.Insert3DSketch(true);
        sm.AddToDB=true;
        double[][] a={P(0,-150,0),P(0,150,0),P(2050,-150,0),P(2050,150,0),P(1210,0,0),P(1210,-150,-500),P(1210,150,-500)};
        int[,] links={ {0,2},{1,3},{0,1},{2,3},{5,6},{0,4},{1,4},{4,2},{4,3},{0,5},{1,6},{2,5},{3,6},{4,5},{4,6} };
        for(int i=0;i<links.GetLength(0);i++) {
            double[] p=a[links[i,0]],q=a[links[i,1]];
            SketchSegment line=sm.CreateLine(p[0],p[1],p[2],q[0],q[1],q[2]);
            line.ConstructionGeometry=true;
        }
        sm.AddToDB=false;
        sm.Insert3DSketch(true);
        Feature feature=(Feature)doc.FeatureByPositionReverse(0);
        if(feature!=null) { feature.Name="Reference_axes_7_nodes_15_members"; feature.Select2(false,0); doc.BlankSketch(); }
        doc.ClearSelection2(true);
    }

    private static Body2 DrillSupport(Body2 post, double x, double yc, bool sliding)
    {
        if(!sliding) return Trim(post,Cyl(x,yc-10,0,0,1,0,6.25,20),"A support bearing hole");
        Body2 slot=Box(x-10,yc-10,-6.25,x+10,yc+10,6.25);
        slot=Unite(slot,Cyl(x-10,yc-10,0,0,1,0,6.25,20),"slot left end");
        slot=Unite(slot,Cyl(x+10,yc-10,0,0,1,0,6.25,20),"slot right end");
        return Trim(post,slot,"B support sliding slot");
    }

    private static void Collar(string name, double x, double yc, double innerRadius, double outerRadius, double shaftRadius)
    {
        Body2 collar=Cyl(x,yc-2.5,0,0,1,0,outerRadius,5);
        collar=Trim(collar,Cyl(x,yc-3.5,0,0,1,0,innerRadius,7),name+" bore");
        collar=Trim(collar,Cyl(x,yc,0,0,0,1,1.65,outerRadius+3),name+" M3 screw hole");
        Put(collar,name,.62,.62,.65);
        Body2 screw=Cyl(x,yc,0,0,0,1,1.5,outerRadius+1);
        screw=Trim(screw,Cyl(x,yc-5,0,0,1,0,shaftRadius,10),name+" screw tip");
        screw=Unite(screw,Cyl(x,yc,outerRadius,0,0,1,2.5,2),name+" screw head");
        Put(screw,name+"_M3_screw",.28,.28,.30);
    }

    private static void StopWashers()
    {
        for(int side=-1;side<=1;side+=2) {
            double y0=side<0?-165.9:160.1;
            Body2 washer=Cyl(0,y0,0,0,1,0,9,5.8);
            washer=Trim(washer,Cyl(0,y0-1,0,0,1,0,6.25,8),"A thrust washer bore");
            Put(washer,"Support_A_"+(side<0?"minus":"plus")+"_Thrust_washer",.62,.62,.65);
        }
    }

    public static string CompleteStops(string outputDir)
    {
        ISldWorks app=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        string target=Path.Combine(outputDir,"Ферма.SLDPRT");
        doc=(ModelDoc2)app.GetOpenDocumentByName(target);
        if(doc==null) throw new Exception("Open model first");
        part=(PartDoc)doc;modeler=(Modeler)app.GetModeler();math=(MathUtility)app.GetMathUtility();
        foreach(object item in (object[])part.GetBodies2(0,false))
            if(((Body2)item).Name=="Support_A_minus_Thrust_washer") return "A thrust washers already exist";
        inserted=((object[])part.GetBodies2(0,false)).Length;
        StopWashers();doc.ForceRebuild3(false);doc.ShowNamedView2("*Isometric",7);doc.ViewZoomtofit2();
        int errors=0,warnings=0;
        if(!doc.Extension.SaveAs(target,0,1,null,ref errors,ref warnings)||errors!=0) throw new Exception("Save failed: "+errors);
        doc.Extension.SaveAs(Path.Combine(outputDir,"previews","Ферма.png"),0,1,null,ref errors,ref warnings);
        File.AppendAllText(Path.Combine(outputDir,"scripts","model-build.log"),log.ToString(),Encoding.UTF8);
        return "Added two A thrust washers; bodies="+inserted;
    }

    public static string Build(string outputDir)
    {
        ISldWorks app=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        app.Visible=true;
        modeler=(Modeler)app.GetModeler(); math=(MathUtility)app.GetMathUtility();
        string target=Path.Combine(outputDir,"Ферма.SLDPRT");
        if(File.Exists(target)) app.CloseDoc("Ферма.SLDPRT");
        doc=(ModelDoc2)app.NewDocument(@"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\Part.PRTDOT",0,0,0);
        if(doc==null) throw new Exception("Could not create native part");
        part=(PartDoc)doc;
        doc.SetUserPreferenceIntegerValue(263,5);
        doc.SetUserPreferenceIntegerValue(47,0);
        doc.SetUserPreferenceIntegerValue(49,1);
        log.Length=0; inserted=0; memberEnvelopes.Clear();
        Body2 hub=Box(1110,-30,-50,1310,30,50);
        double[] am=P(0,-150,0),ap=P(0,150,0),bm=P(2050,-150,0),bp=P(2050,150,0);
        double[] c=P(1210,0,0),om=P(1210,-150,-500),op=P(1210,150,-500);

        Member("AB_minus",P(-25,-150,0),P(2075,-150,0),hub,false);
        Member("AB_plus",P(-25,150,0),P(2075,150,0),hub,false);
        Member("OO",om,op,hub,false);
        Member("AA",am,ap,hub,false); Member("BB",bm,bp,hub,false);
        Member("AO_minus",am,om,hub,false); Member("AO_plus",ap,op,hub,false);
        Member("BO_minus",bm,om,hub,false); Member("BO_plus",bp,op,hub,false);
        Member("AC_minus",am,c,hub,true); Member("AC_plus",ap,c,hub,true);
        Member("CB_minus",c,bm,hub,true); Member("CB_plus",c,bp,hub,true);
        Member("CO_minus",c,om,hub,true); Member("CO_plus",c,op,hub,true);

        int n=0;
        for(int iz=-2;iz<=2;iz++) for(int iy=-1;iy<=1;iy++) {
            double y=20*iy,z=20*iz;
            Body2 tube=SwTempGeometry.TubeBetween(modeler,math,P(1110,y,z),P(1310,y,z),.020,.002);
            if(iz==0) tube=Trim(tube,Cyl(1210,-50,0,0,1,0,8.25,100),"C hole");
            Put(tube,"C_"+(++n).ToString("D2"),.30,.46,.59);
        }

        Body2 fork=Box(1185,-35,-25,1235,-31,85);
        fork=Unite(fork,Box(1185,-35,81,1235,35,85),"Fork bridge");
        fork=Unite(fork,Box(1185,31,-25,1235,35,85),"Fork cheek");
        fork=Trim(fork,Cyl(1210,-50,0,0,1,0,8.25,100),"Fork hole");
        Put(fork,"Fork",.70,.47,.23);
        Body2 pin=Cyl(1210,-41,0,0,1,0,8,82);
        pin=Unite(pin,Cyl(1210,-45,0,0,1,0,12,4),"Pin head");
        Put(pin,"Pin",.72,.72,.74);
        Collar("Pin_retaining_collar",1210,38.5,8.2,12,8);

        // External educational fixtures. A: circular bearings. B: closed X slots.
        // Their axes remain at the seven-node calculation coordinates.
        for(int ix=0;ix<2;ix++) {
            double x=ix==0?0:2050;
            string line=ix==0?"A":"B";
            Put(Cyl(x,-188,0,0,1,0,6,376),"Support_"+line+"_Pin",.72,.72,.74);
            for(int side=-1;side<=1;side+=2) {
                double yc=side*170;
                string prefix="Support_"+line+(side<0?"_minus":"_plus");
                Body2 post=Box(x-25,yc-4,-40,x+25,yc+4,20);
                post=DrillSupport(post,x,yc,ix==1);
                Put(post,prefix+"_Post",.48,.50,.53);
                Body2 plate=Box(x-40,yc-20,-45,x+40,yc+20,-40);
                for(int bolt=-1;bolt<=1;bolt+=2)
                    plate=Trim(plate,Cyl(x+bolt*30,yc,-46,0,0,1,3.5,8),"Base fixing hole");
                Put(plate,prefix+"_Base",.43,.45,.48);
                Collar(prefix+"_Collar",x,side*182.5,6.15,9,6);
            }
        }
        StopWashers();
        AddAxisSketch();
        CustomPropertyManager properties=doc.Extension.get_CustomPropertyManager("");
        properties.Add3("Description",30,"Пространственная ферма. ЛР2, вариант 39",1);
        properties.Add3("Profile",30,"Труба 20x20x2 мм",1);
        properties.Add3("Span_mm",30,"2050",1);
        properties.Add3("Width_between_axes_mm",30,"300",1);
        properties.Add3("Depth_between_axes_mm",30,"500",1);
        properties.Add3("Design_status",30,"Учебная геометрия; узлы, вилка и опоры требуют проверки прочности и усталости",1);
        properties.Add3("External_fixture",30,"Опорные стойки и вилка — внешняя оснастка; размеры предварительные",1);
        properties.Add3("Frame_end_stock",30,"Продольные трубы AB: 2100 мм, припуски по 25 мм за осями опор",1);
        doc.ForceRebuild3(false);
        doc.ShowNamedView2("*Isometric",7);
        doc.ViewZoomtofit2();
        int errors=0,warnings=0;
        if(!doc.Extension.SaveAs(target,0,1,null,ref errors,ref warnings)||errors!=0)
            throw new Exception("Save part failed, errors="+errors+", warnings="+warnings);
        string previews=Path.Combine(outputDir,"previews");Directory.CreateDirectory(previews);
        errors=0;warnings=0;
        doc.Extension.SaveAs(Path.Combine(previews,"Ферма.png"),0,1,null,ref errors,ref warnings);
        File.WriteAllText(Path.Combine(outputDir,"scripts","model-build.log"),log.ToString(),Encoding.UTF8);
        return "Created "+target+"; bodies="+inserted;
    }
}
