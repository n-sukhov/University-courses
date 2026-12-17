using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

// Editable A3 sheet. The notes and sketches are a snapshot of the
// equations export and the independently calculated nodal displacements.
// All placement coordinates are in millimetres. SOLIDWORKS API uses metres.
public static class Sheet
{
    const string Template = @"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\Drawing.DRWDOT";
    const double Scale = 1.0 / 12.5;
    const double Amplification = 500;
    const int Blue = 0x9C5510; // COLORREF, RGB(16, 85, 156)
    const int Grey = 0x776E67;
    const int Orange = 0x1643AB;
    static ModelDoc2 doc;
    static DrawingDoc drawing;
    static SketchManager sketch;

    class Label { public string Text; public double X, Y, H; public bool Bold; }
    static readonly List<Label> Notes = new List<Label>();
    static readonly Dictionary<string, double> Data = new Dictionary<string, double>(StringComparer.OrdinalIgnoreCase);
    static readonly Dictionary<string, double[]> Nodes = new Dictionary<string, double[]>();
    static readonly string[] Groups = { "AC", "CB", "AB", "AO", "BO", "CO", "AA", "BB", "OO" };
    static double Load, Weight;
    static double V(string name) { return Data[name]; }
    static double Num(string s) { return double.Parse(s.Trim().Trim('"'), CultureInfo.InvariantCulture); }
    static string Format(double value, int decimals = 2, bool sign = false)
    {
        return (value < 0 ? "−" : sign ? "+" : "") +
            Math.Abs(value).ToString("F" + decimals, CultureInfo.InvariantCulture).Replace('.', ',');
    }

    static void Read(string dir)
    {
        Notes.Clear(); Data.Clear(); Nodes.Clear();
        foreach (string row in File.ReadAllLines(Path.Combine(dir,"equations.csv")))
        {
            if (String.IsNullOrWhiteSpace(row)) continue;
            string[] cell = row.Split(';');
            string key = cell[0].Trim().Trim('"');
            if (!key.Equals("variable", StringComparison.OrdinalIgnoreCase)) Data[key] = Num(cell[1]);
        }
        foreach (string row in File.ReadAllLines(Path.Combine(dir,"check","nodes.csv")))
        {
            string[] cell = row.Split(';');
            if (cell[0] != "G+F" && cell[0] != "G-F") continue;
            string id = (cell[0] == "G+F" ? "dn" : "up") + cell[1];
            Nodes[id] = new double[] { Num(cell[3]), Num(cell[5]), Num(cell[9]) };
        }
        // Verify that the display of the deformed shape corresponds to the same load cases.
        foreach (string k in new string[] {"dn", "up"})
        {
            if (Math.Abs(V("Uz_" + k) - Nodes[k+"C"][1]) > 0.00001 ||
                Math.Abs(V("RA_" + k) - Nodes[k+"A-"][2]) > 0.01 ||
                Math.Abs(V("RB_" + k) - Nodes[k+"B-"][2]) > 0.01)
                throw new InvalidDataException("Проверьте сочетания нагрузок в equations.csv и check/nodes.csv: " + k);
        }
        double down = V("RA_dn") + V("RB_dn"), up = V("RA_up") + V("RB_up");
        Load = down - up; Weight = down + up;
    }

    static void Text(string s, double x, double y, double h=3, bool bold=false)
    {
        Notes.Add(new Label { Text=s, X=x, Y=y, H=h, Bold=bold });
    }
    static void Line(double x, double y, double xx, double yy, int w=0, int color=0, bool dashed=false)
    {
        SketchSegment s = sketch.CreateLine(x/1000, y/1000, 0, xx/1000, yy/1000, 0);
        if (s == null) throw new InvalidOperationException("Не создан отрезок эскиза.");
        s.Color=color; s.Width=w;
        if (dashed) s.Style=1; // swLineHIDDEN
    }
    static void Dot(double x, double y, double radius=1.0, int color=0)
    {
        SketchSegment s=sketch.CreateCircleByRadius(x/1000, y/1000, 0, radius/1000);
        if (s==null) throw new InvalidOperationException("Не создан узел эскиза.");
        s.Width=1; s.Color=color;
    }
    static void Box(double x, double y, double w, double h)
    {
        Line(x,y,x+w,y,1); Line(x+w,y,x+w,y+h,1);
        Line(x+w,y+h,x,y+h,1); Line(x,y+h,x,y,1);
    }
    static void Arrow(double x, double from, double to, int color)
    {
        double dy=Math.Sign(from-to)*2.8;
        Line(x,from,x,to,2,color);
        Line(x,to,x-.9,to+dy,1,color);
        Line(x,to,x+.9,to+dy,1,color);
    }
    static void Support(double x, double y, bool sliding)
    {
        Line(x,y,x-3.1,y-5.3); Line(x,y,x+3.1,y-5.3);
        Line(x-3.1,y-5.3,x+3.1,y-5.3);
        if (sliding) { Dot(x-1.6,y-6.5,.65); Dot(x+1.6,y-6.5,.65); }
        double b=y-(sliding?7.8:6.4);
        Line(x-4.3,b,x+4.3,b);
    }

    static void Case(double left, bool down)
    {
        string k=down?"dn":"up";
        Text(down?"G + F     Сила вниз":"G − F     Сила вверх",left,258,3.8,true);
        Text("Uz(C) = "+Format(V("Uz_"+k),4,true)+" мм",left+111,258,3.6,true);
        double a=left+9, b=a+2050*Scale, c=a+1210*Scale, z=230, o=z-500*Scale;
        double m=Scale*Amplification;
        double bx=b+Nodes[k+"B-"][0]*m, cx=c+Nodes[k+"C"][0]*m, cz=z+V("Uz_"+k)*m,
               ox=c+Nodes[k+"O-"][0]*m, oz=o+Nodes[k+"O-"][1]*m;
        // Upper longitudinal members AB coincide in projection with the initial top chord.
        Line(a,z,c,o,0,Grey,true); Line(b,z,c,o,0,Grey,true);
        Line(c,z,c,o,0,Grey,true); Line(a,z,b,z,0,Grey,true);
        Dot(c,z,.84,Grey); Dot(c,o,.84,Grey);
        Line(a,z,bx,z,2,Blue);
        Line(a,z,cx,cz,2,Blue); Line(cx,cz,bx,z,2,Blue);
        Line(a,z,ox,oz,2,Blue); Line(bx,z,ox,oz,2,Blue); Line(cx,cz,ox,oz,2,Blue);
        Dot(a,z,1.1,Blue); Dot(bx,z,1.1,Blue); Dot(cx,cz,1.1,Blue); Dot(ox,oz,1.1,Blue);
        Support(a,z,false); Support(bx,z,true);
        Text("A",a-6,z+2,3.1,true); Text("B",bx+3,z+2,3.1,true);
        Text("C",cx-6,cz+(down?7:5),3.1,true);
        Text("O",ox+3,oz-2,3.1,true);

        Arrow(a,down?232:248,down?248:232,0);
        Arrow(bx,down?232:248,down?248:232,0);
        Arrow(cx,down?249:cz+2,down?cz+2:251,Orange);
        Text("RA = "+Format(V("RA_"+k),2,true)+" Н",a+4,248,3.0);
        Text("RB = "+Format(V("RB_"+k),2,true)+" Н",bx-42,248,3.0);
        Text("F",cx+3,249,3.3,true);
        Text("AO   "+Format(V("N"+k+"_AO"),1,true)+" Н",a+15,195,3.1);
        Text("BO   "+Format(V("N"+k+"_BO"),1,true)+" Н",b-42,195,3.1);
    }

    static void Plan()
    {
        Text("Верхний пояс в плане",222,154,3.6,true);
        Text("Ширина по осям 300 мм",349,153.6,2.9);
        const double a=231, b=a+2050*Scale, c=a+1210*Scale, z=120, h=150*Scale;
        Box(a,z-h,b-a,2*h);
        foreach (double y in new double[]{z-h,z+h})
        {
            string sign=y>z?"+":"−";
            Line(a,y,c,z,1,Blue); Line(b,y,c,z,1,Blue);
            Dot(a,y,.85); Dot(b,y,.85);
            Text("A"+sign,a-9,y+1.5,2.9); Text("B"+sign,b+2.5,y+1.5,2.9);
        }
        Dot(c,z,1.05,Blue); Text("C",c-1.7,z+7,3.1,true);
        Text("AB",a+51,z+h+6,3); Text("AC",a+33,z+6,2.8); Text("CB",b-28,z+6,2.8);
        Text("AA",a-9,z+1.5,2.8); Text("BB",b+2.5,z+1.5,2.8);
        Line(a,z-h-2,a,96); Line(b,z-h-2,b,96);
        Line(c,z-2,c,96,0,Grey,true);
        Line(a,98,b,98);
        foreach (double x in new double[]{a,c,b}) Line(x-1.2,96.8,x+1.2,99.2,1);
        Text("1210",a+43,104,2.9); Text("840",c+29,104,2.9);
    }

    static void TableAndChecks()
    {
        Text("Продольные силы и напряжения в стержнях",28,154,3.6,true);
        double[] x={28,54,71,107,143,176,208};
        string[] heading={"Группа","Шт.","N вниз, Н","N вверх, Н","Δσ, МПа","σ*, МПа"};
        Box(x[0],66,x[6]-x[0],80);
        for (int j=1;j<6;j++) Line(x[j],66,x[j],146);
        for (int i=1;i<=9;i++) Line(x[0],146-8*i,x[6],146-8*i,i==1?1:0);
        for (int j=0;j<6;j++) Text(heading[j],x[j]+3,143.5,2.8,true);
        string peakCycle="AC",peakStress="AC";
        foreach(string g in Groups)
        {
            if (V("Range_"+g)>V("Range_"+peakCycle)) peakCycle=g;
            if (V("Star_"+g)>V("Star_"+peakStress)) peakStress=g;
        }
        for (int i=0;i<Groups.Length;i++)
        {
            string g=Groups[i]; double y=135.5-i*8;
            Text(g,x[0]+4,y,2.8);
            Text(i<6?"2":"1",x[1]+7,y,2.8);
            for (int j=0;j<4;j++)
            {
                double val=V(new string[]{"Ndn_","Nup_","Range_","Star_"}[j]+g);
                string s=Format(val,2,j<2);
                bool highlight=(j==2 && g==peakCycle) || (j==3 && g==peakStress);
                Text(s,x[j+3]-5-2.1*s.Length,y,2.8,highlight);
            }
        }
        Text("Знак «+» означает растяжение, «−» сжатие. Усилия даны на один стержень.",28,61,2.85);
        double range=V("Range_"+peakCycle), star=V("Star_"+peakStress);
        Text("Проверка за цикл",222,90,3.6,true);
        Text("Максимум σ* в "+peakStress+" равен "+Format(star)+" МПа при допустимых 156,67 МПа.",222,81,3);
        Text("В "+peakCycle+" размах Δσ = "+Format(range)+" МПа. С коэффициентом 1,35 получаем "+Format(range*1.35)+" МПа.",222,73,3);
        Text("При 2 млн циклов 36 МПа < 1,35Δσ < 50 МПа.",222,65,2.9);
        Text("Ресурс сварных швов, пальца и опор требует отдельной проверки.",222,57,2.9);
    }

    static void Layout()
    {
        Box(20,10,390,277);
        Text("Усилия и перемещения фермы",26,279,5,true);
        Text("Лабораторная работа № 2   |   Труба 20×20×2 мм   |   Сталь S235",26,270);
        Text("F = ±"+Format(Load,0)+" Н     G = "+Format(Weight,3)+" Н",327,278,3.4,true);
        Line(26,265,404,265);
        Case(28,true); Case(220,false);
        Line(213,260,213,175);
        Line(28,167,43,167,0,Grey,true); Text("Исходные оси",46,168.5,2.9);
        Line(85,167,100,167,2,Blue); Text("Перемещения в плоскости XZ увеличены в 500 раз",103,168.5,2.9);
        Text("Реакции даны на один узел опоры. Ось Z направлена вверх.",241,168.5,2.9);
        Line(26,161,404,161);
        TableAndChecks(); Plan();

        Line(26,50,218,50);
        Text("Принята шарнирная схема из 15 стержней. Вес G постоянен.",28,45,2.9);
        Text("σ* учитывает осевое напряжение и местный изгиб от веса трубы.",28,37,2.9);
        Text("Δσ равен размаху осевого напряжения при смене знака силы.",28,29,2.9);
        Text("Усилия рассчитаны в SOLIDWORKS. Перемещения узлов проверены по МКЭ.",28,21,2.85);
        Box(225,10,185,40);
        Line(260,10,260,50); Line(225,30,410,30);
        Line(350,10,350,30); Line(225,20,410,20);
        Text("Разработал",228,26.5,2.8); Text("Сухов Н. М.",263,26.5); Text("Лист 1 / 1",354,26.5);
        Text("КУДМ.02.39.006",263,46,3.6,true);
        Text("Усилия и перемещения фермы",263,37);
        Text("ИТМО",228,16.8); Text("Лабораторная работа",263,16.8); Text("Формат А3",354,16.8);
    }

    static void Save(string path)
    {
        int e=0,w=0;
        bool ok=doc.Extension.SaveAs(path,0,1,null,ref e,ref w);
        if (!ok || e!=0 || !File.Exists(path)) throw new IOException("Ошибка записи "+path+" ("+e+")");
        Console.WriteLine("Saved "+path+"; warnings="+w);
    }

    public static void Build(string dir)
    {
        dir=Path.GetFullPath(dir);
        Read(dir);
        ISldWorks sw=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        string path=Path.Combine(dir,"Results.SLDDRW");
        ModelDoc2 old=(ModelDoc2)sw.GetOpenDocumentByName(path);
        if (old!=null)
        {
            if (old.GetSaveFlag()) throw new IOException("В Results.SLDDRW есть несохраненные изменения.");
            sw.CloseDoc(old.GetTitle());
        }
        doc=(ModelDoc2)sw.NewDocument(Template,8,.420,.297);
        if (doc==null) throw new InvalidOperationException("Не создан документ чертежа.");
        drawing=(DrawingDoc)doc;
        SolidWorks.Interop.sldworks.Sheet page=(SolidWorks.Interop.sldworks.Sheet)drawing.GetCurrentSheet();
        if (!drawing.SetupSheet5(page.GetName(),8,13,1,1,true,"",.420,.297,"",false))
            throw new InvalidOperationException("Не настроен А3.");
        drawing.EditSheet();
        doc.SetUnits(0,0,0,2,false);
        doc.SetUserPreferenceIntegerValue(263,5);
        doc.SetUserPreferenceIntegerValue(47,0);
        doc.ForceRebuild3(false);
        page=(SolidWorks.Interop.sldworks.Sheet)drawing.GetCurrentSheet();
        page.SetScale(1,1,false,false);
        drawing.ActivateView("");
        doc.ClearSelection2(true);
        sketch=doc.SketchManager;
        sketch.InsertSketch(true);
        sketch.AddToDB=true;
        try { Layout(); }
        finally { sketch.AddToDB=false; sketch.InsertSketch(true); doc.ClearSelection2(true); }
        foreach (Label item in Notes)
        {
            drawing.ActivateView(""); doc.ClearSelection2(true);
            Note note=(Note)doc.InsertNote(item.Text);
            if (note==null) throw new InvalidOperationException("Не создана надпись "+item.Text);
            Annotation a=(Annotation)note.GetAnnotation();
            a.SetLeader3(0,0,false,false,false,false);
            TextFormat f=(TextFormat)a.GetTextFormat(0);
            f.TypeFaceName="Arial"; f.CharHeight=item.H/1000; f.Bold=item.Bold; f.Italic=false;
            a.SetTextFormat(0,false,f);
            a.SetPosition2(item.X/1000,item.Y/1000,0);
        }
        doc.ClearSelection2(true);
        doc.ForceRebuild3(false); doc.ViewZoomtofit2(); doc.GraphicsRedraw2();
        Save(path);
        string dest=Path.Combine(dir,"output","pdf");
        Directory.CreateDirectory(dest);
        Save(Path.Combine(dest,"Results.pdf"));
    }
}
