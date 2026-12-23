using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using SolidWorks.Interop.sldworks;

// Обозначения позиций и номинальные размеры в командах заданы на бумаге.
// Виды создаются из документов проекта через SOLIDWORKS API. Геометрия
// условных изображений, размеры и текст не имеют ребер-ссылок на модель.
public sealed class KudmDrawing
{
    const string Font = "GOST Type BU";
    const double Rad = Math.PI / 180.0;
    const double MM = .001;
    static readonly CultureInfo CI = CultureInfo.InvariantCulture;
    static readonly double[] Scales = { 5,4,2.5,2,1,.5,.4,.25,.2,.1,.05 };
    readonly HashSet<int> linked = new HashSet<int>();
    readonly List<string[]> notes = new List<string[]>();
    readonly ISldWorks sw;
    readonly string root, name, path, source, logFile, template;
    readonly int number;
    readonly List<string[]> commands = new List<string[]>();
    ModelDoc2 model, opened;
    DrawingDoc drawing;
    Sheet sheet;
    int count = 0;

    KudmDrawing(ISldWorks app, string file, string drwdot)
    {
        sw = app;
        template = drwdot;
        root = Directory.GetParent(file).Parent.Parent.FullName;
        name = Path.GetFileNameWithoutExtension(file);
        number = Int32.Parse(name.Substring(0,2));
        path = Path.Combine(root, name + ".SLDDRW");
        logFile = Path.Combine(root, "scripts", "logs", name + ".log");
        if (number == 3) source = Path.Combine(root, "КУДМ.38.000.SLDASM");
        if (number >= 5) source = Path.Combine(root, "parts", "КУДМ.38." + (number - 4).ToString("000") + ".SLDPRT");
        foreach (string line in File.ReadAllLines(file, Encoding.UTF8))
            if (line.Length > 0) commands.Add(line.Split('\t'));
    }
    static double D(string[] p, int i) { return Double.Parse(p[i], CI); }
    static string F(double d) { return d.ToString("0.###", CI); }
    void Log(string s)
    {
        File.AppendAllText(logFile, DateTime.Now.ToString("HH:mm:ss") + "  " + s + System.Environment.NewLine, Encoding.UTF8);
    }
    void OpenSource()
    {
        if (source == null) return;
        if (!File.Exists(source)) throw new FileNotFoundException(source);
        if (sw.GetOpenDocumentByName(source) == null)
        {
            int errors = 0, warnings = 0;
            opened = (ModelDoc2)sw.OpenDoc6(source, number == 3 ? 2 : 1, 1, "", ref errors, ref warnings);
            if (opened == null || errors != 0)
                throw new IOException("OpenDoc6 " + source + " errors=" + errors);
            Log("Источник " + source + " warnings=" + warnings);
        }
    }
    void NewSheet()
    {
        string[] p = commands[0];
        double w = D(p,1), h = D(p,2);
        int size = w == 210 ? 7 : w == 420 ? 8 : w == 594 ? 9 : w == 841 ? 10 : 12;
        model = (ModelDoc2)sw.NewDocument(template, size, w*MM, h*MM);
        if (model == null) throw new InvalidOperationException("NewDocument " + template);
        drawing = (DrawingDoc)model;
        sheet = (Sheet)drawing.GetCurrentSheet();
        if (!drawing.SetupSheet5(sheet.GetName(), size, 13, 1, 1, true, "", w*MM, h*MM, "", false))
            throw new InvalidOperationException("SetupSheet5 " + name);
        drawing.EditSheet();
        sheet = (Sheet)drawing.GetCurrentSheet();
        model.SetUnits(0,0,0,2,false);
        CustomPropertyManager data=model.Extension.get_CustomPropertyManager("");
        string code=number==3?"000СБ":number==4?"000Е1":number<3?"000":(number-4).ToString("000");
        data.Add3("Обозначение",30,"КУДМ.38."+code,1);
        data.Add3("Версия",30,"02",1);
        data.Add3("Организация",30,"Университет ИТМО",1);
        data.Add3("Разработал",30,"Н. М. Сухов",1);
        data.Add3("Формат",30,w==210?"А4":w==420?"А3":w==594?"А2":"А1",1);
        data.Add3("Лист",30,number==2?"2":"1",1);
        data.Add3("Листов",30,number<3?"2":"1",1);
        foreach(string[] row in commands)
            if(row[0]=="T" && D(row,1)>w-39 && Math.Abs(D(row,2)-30)<.1 && row[5].Contains(":"))
                data.Add3("Масштаб",30,row[5],1);
        model.SetUserPreferenceIntegerValue(263,5);
        model.SetUserPreferenceIntegerValue(47,0);
        model.SetUserPreferenceIntegerValue(49,2);
        model.SetUserPreferenceIntegerValue(53,4);
        model.SetUserPreferenceIntegerValue(55,1);
        foreach (int flag in new int[]{189,190,308,309,402,447,448,449})
            model.SetUserPreferenceToggle(flag, false);
        model.ForceRebuild3(false);
        Log("Лист " + F(w) + " x " + F(h));
    }
    void CreateView(string[] p)
    {
        bool iso = p[0] == "I";
        int j = iso ? 1 : 5;
        string orientation = iso ? "*Isometric" : p[2];
        double x1 = D(p,j), y1 = D(p,j+1), x2 = D(p,j+2), y2 = D(p,j+3);
        double x = (x1+x2)/2, y = (y1+y2)/2 + (iso ? 4 : 0);
        double scale = D(p, iso ? 5 : 4);
        model.ClearSelection2(true);
        View v = drawing.CreateDrawViewFromModelView3(source, orientation, x*MM, y*MM, 0);
        if (v == null) throw new InvalidOperationException("CreateDrawViewFromModelView3 " + orientation);
        if (number == 3) v.ReferencedConfiguration = "Рабочая";
        if (number == 12) v.ReferencedConfiguration = "Свободная 24 мм";
        v.UseSheetScale = 0;
        v.ScaleDecimal = scale;
        if (!iso && D(p,3) != 0) v.Angle = D(p,3)*Rad;
        v.SetDisplayMode3(false, 2, false, true);
        v.SetDisplayTangentEdges2(0);
        sheet.SetScale(1,1,false,false);
        model.ForceRebuild3(false);
        double[] bb = (double[])v.GetOutline();
        if (iso)
        {
            foreach (double k in Scales)
            {
                if ((bb[2]-bb[0])/MM <= (x2-x1) && (bb[3]-bb[1])/MM <= (y2-y1-8)) break;
                if (k >= scale) continue;
                v.ScaleDecimal = scale = k;
                model.ForceRebuild3(false);
                bb = (double[])v.GetOutline();
            }
            string ratio = scale >= 1 ? F(scale) + ":1" : "1:" + F(1/scale);
            notes.Add(new string[] {"T",F(x),F(y1+2),"3.5","0","М " + ratio.Replace('.',','),"center"});
        }
        else
        {
            double dw = (bb[2]-bb[0])/MM - (x2-x1), dh = (bb[3]-bb[1])/MM - (y2-y1);
            // В габарит SOLIDWORKS входит симметричная рамка выбора.
            if (Math.Abs(dw - dh) > .75 || Math.Abs(dw) > 25 || Math.Abs(dh) > 25)
                throw new InvalidOperationException("Unexpected view size " + orientation + " dx=" + F(dw) + " dy=" + F(dh));
            linked.Add(Int32.Parse(p[1]));
        }
        double[] position = (double[])v.Position;
        v.Position = new double[] {position[0] + x*MM - (bb[0]+bb[2])/2,
                                   position[1] + y*MM - (bb[1]+bb[3])/2};
        model.ForceRebuild3(false);
        bb = (double[])v.GetOutline();
        Log(orientation + " x" + F(v.ScaleDecimal) + "  " + F(bb[0]/MM) + "," + F(bb[1]/MM) + " – " +
            F(bb[2]/MM) + "," + F(bb[3]/MM) + "  " + v.GetReferencedModelName() + "  " + v.ReferencedConfiguration);
        if (v.ScaleDecimal < .001 || bb[2] <= bb[0] || bb[3] <= bb[1] || String.IsNullOrEmpty(v.GetReferencedModelName()))
            throw new InvalidOperationException("Пустой вид " + orientation);
    }
    void Sketch()
    {
        sheet.SetScale(1,1,false,false);
        drawing.ActivateView("");
        model.ClearSelection2(true);
        SketchManager sm = model.SketchManager;
        sm.InsertSketch(true);
        sm.AddToDB = true;
        try
        {
            foreach (string[] p in commands)
            {
                if (p[0] == "T") { notes.Add(p); continue; }
                if (p[0] != "L" && p[0] != "C" && p[0] != "A") continue;
                if (linked.Contains(Int32.Parse(p[1]))) continue;
                SketchSegment s;
                double x = D(p,4)*MM, y = D(p,5)*MM;
                if (p[0] == "C") s = sm.CreateCircleByRadius(x,y,0,D(p,6)*MM);
                else if (p[0] == "A") s = sm.CreateArc(x,y,0,D(p,6)*MM,D(p,7)*MM,0,D(p,8)*MM,D(p,9)*MM,0,1);
                else s = sm.CreateLine(x,y,0,D(p,6)*MM,D(p,7)*MM,0);
                if (s == null) throw new InvalidOperationException("Sketch " + String.Join(" ",p));
                s.Color = 0;
                s.Width = Int32.Parse(p[2]);
                if (p[3] != "0") s.Style = Int32.Parse(p[3]);
                count++;
            }
        }
        finally { sm.AddToDB = false; sm.InsertSketch(true); model.ClearSelection2(true); }
        Log("Эскиз — " + count + " элементов");
    }
    void Annotations()
    {
        drawing.ActivateView("");
        foreach (string[] p in notes)
        {
            double x = D(p,1), y = D(p,2), h = D(p,3), angle = D(p,4)*Rad;
            model.ClearSelection2(true);
            Note n = (Note)model.InsertNote(p[5]);
            if (n == null) throw new InvalidOperationException("InsertNote " + p[5]);
            Annotation a = (Annotation)n.GetAnnotation();
            a.SetLeader3(0,0,false,false,false,false);
            TextFormat format = (TextFormat)a.GetTextFormat(0);
            format.TypeFaceName = Font;
            // GOST Type BU: SW задаёт CharHeight относительно метрики шрифта,
            // DXF использует фактическую высоту прописной буквы и базовую линию.
            double eh = h*1.349;
            format.CharHeight = eh*MM;
            format.Bold = false;
            format.Italic = false;
            a.SetTextFormat(0, false, format);
            n.SetTextJustification(p.Length == 7 ? 2 : 1);
            n.SetTextVerticalJustification(3);
            if (angle != 0) n.Angle = angle;
            double offset = Math.Max(eh*1.070,eh*.8034+1);
            a.SetPosition2((x-Math.Sin(angle)*offset)*MM,(y+Math.Cos(angle)*offset)*MM,0);
        }
        model.ClearSelection2(true);
        Log("Примечания — " + notes.Count);
    }
    void Save(string target)
    {
        int errors = 0, warnings = 0;
        bool ok = model.Extension.SaveAs(target,0,1,null,ref errors,ref warnings);
        Log("SaveAs " + Path.GetFileName(target) + " errors=" + errors + " warnings=" + warnings);
        if (!ok || errors != 0 || !File.Exists(target)) throw new IOException("SaveAs " + target + " errors=" + errors);
    }
    void Build(bool project)
    {
        File.WriteAllText(logFile, name + System.Environment.NewLine, Encoding.UTF8);
        if (sw.GetOpenDocumentByName(path) != null) throw new IOException("Закройте открытый чертеж " + path);
        try
        {
            OpenSource();
            NewSheet();
            foreach (string[] p in commands)
                if (p[0] == "I" || (project && p[0] == "V")) CreateView(p);
            ModelView win = (ModelView)model.ActiveView;
            if (win != null) win.EnableGraphicsUpdate = false;
            try { Sketch(); Annotations(); }
            finally { if (win != null) win.EnableGraphicsUpdate = true; }
            model.ForceRebuild3(false);
            model.ViewZoomtofit2();
            model.GraphicsRedraw2();
            Save(path);
            Save(Path.Combine(root, "previews", name + ".pdf"));
        }
        catch (Exception ex) { Log(ex.ToString()); throw; }
        finally
        {
            if (model != null) sw.CloseDoc(model.GetTitle());
            if (opened != null) sw.CloseDoc(opened.GetTitle());
        }
    }
    // Проверка выполняется в новом сеансе открытия файла. Изменения не сохраняются.
    void Verify()
    {
        int e=0, w=0, total=0, ann=0;
        bool own = sw.GetOpenDocumentByName(path) == null;
        if (!own) throw new IOException("Закройте открытый чертеж " + path);
        try
        {
            // Silent, ReadOnly, LoadModel, OverrideDefaultLoadLightweight.
            model=(ModelDoc2)sw.OpenDoc6(path,3,1|2|16|64,"",ref e,ref w);
            if (model==null || e!=0) throw new IOException("OpenDoc6 "+path+" errors="+e);
            drawing=(DrawingDoc)model;
            model.ForceRebuild3(false);
            sheet=(Sheet)drawing.GetCurrentSheet();
            double width=0,height=0;
            sheet.GetSize(ref width,ref height);
            if (drawing.GetSheetCount()!=1 || Math.Abs(width/MM-D(commands[0],1))>.01 ||
                Math.Abs(height/MM-D(commands[0],2))>.01)
                throw new InvalidOperationException("Неверный формат листа "+name);
            View page=(View)drawing.GetFirstView();
            if (page==null) throw new InvalidOperationException("Нет листа "+name);
            ann=page.GetNoteCount();
            for(View v=(View)page.GetNextView();v!=null;v=(View)v.GetNextView())
            {
                total++;
                ann+=v.GetNoteCount();
                ModelDoc2 src=v.ReferencedDocument;
                if(src==null || !String.Equals(src.GetPathName(),source,StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("Не загружена модель "+v.GetReferencedModelName()+" "+name);
                if(number==12 && v.ReferencedConfiguration!="Свободная 24 мм")
                    throw new InvalidOperationException("Неверная конфигурация пружины");
                if(number==3 && v.ReferencedConfiguration!="Рабочая")
                    throw new InvalidOperationException("Неверная конфигурация сборки");
            }
            if ((total==0)!=(source==null)) throw new InvalidOperationException("Виды модели "+name);
            int expected=commands.FindAll(c=>c[0]=="T" || c[0]=="I").Count;
            string result="Проверка открытия "+name+" errors="+e+" warnings="+w+
                " views="+total+" notes="+ann+"/"+expected;
            Log(result);
            Console.WriteLine(result);
            if (ann<expected) throw new InvalidOperationException("Пропущены надписи "+name);
        }
        catch (Exception ex) { Log(ex.ToString()); throw; }
        finally { if (model!=null) sw.CloseDoc(model.GetTitle()); }
    }
    public static void Run(string[] files, string drwdot, bool project, bool verify)
    {
        ISldWorks app = (ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        bool prior = app.CommandInProgress;
        try
        {
            app.CommandInProgress = true;
            foreach (string file in files)
            {
                KudmDrawing task = new KudmDrawing(app, file, drwdot);
                Console.WriteLine(DateTime.Now.ToString("HH:mm:ss") + " " + task.name);
                if (verify) task.Verify(); else task.Build(project);
            }
        }
        finally { app.CommandInProgress = prior; }
    }
}
