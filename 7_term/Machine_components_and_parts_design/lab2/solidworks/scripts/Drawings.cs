using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using SolidWorks.Interop.sldworks;

// All model and API coordinates are in metres. Drawing layout helpers use millimetres.
// Build attaches to an existing SOLIDWORKS process; compiling this file has no side effects.
public static class Lab2Drawings
{
    private const string Template = @"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\Drawing.DRWDOT";
    private static ISldWorks app;
    private static MathUtility math;
    private static ModelDoc2 source;
    private static object[] allBodies;
    private static string sourcePath;
    private static readonly List<string> messages = new List<string>();

    private sealed class NoteSpec
    {
        public string Text;
        public double X, Y, Height;
        public bool Bold;
    }

    private sealed class DimSpec
    {
        public double[] A, B;
        public double Offset, Value;
        public bool Vertical;
    }

    private sealed class SheetContext
    {
        public ModelDoc2 Model;
        public DrawingDoc Drawing;
        public string Name;
        public bool SketchOpen;
        public readonly List<NoteSpec> Notes = new List<NoteSpec>();
        public readonly List<DimSpec> Dimensions = new List<DimSpec>();
    }

    public static string Build(string outputDir)
    {
        messages.Clear();
        outputDir = Path.GetFullPath(outputDir);
        Directory.CreateDirectory(outputDir);
        sourcePath = Path.Combine(outputDir, "Ферма.SLDPRT");
        if (!File.Exists(sourcePath)) throw new FileNotFoundException("Нет исходной модели фермы.", sourcePath);
        if (!File.Exists(Template)) throw new FileNotFoundException("Нет шаблона чертежа SOLIDWORKS.", Template);
        app = (ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        math = (MathUtility)app.GetMathUtility();
        source = (ModelDoc2)app.GetOpenDocumentByName(sourcePath);
        if (source == null)
        {
            int errors = 0, warnings = 0;
            source = (ModelDoc2)app.OpenDoc6(sourcePath, 1, 1, "", ref errors, ref warnings);
            if (source == null) throw new InvalidOperationException("Не удалось открыть модель: " + errors.ToString());
        }
        allBodies = (object[])((PartDoc)source).GetBodies2(0, false);
        if (allBodies == null || allBodies.Length == 0) throw new InvalidOperationException("В исходной модели нет твердых тел.");

        MakeGeneral(outputDir);
        MakeCentral(outputDir);
        MakeSupports(outputDir);
        MakeComparison(outputDir);
        MakeDiagrams(outputDir);
        return String.Join(System.Environment.NewLine, messages.ToArray());
    }

    private static SheetContext NewSheet(string fileName)
    {
        app.CloseDoc(fileName);
        ModelDoc2 model = (ModelDoc2)app.NewDocument(Template, 8, .420, .297);
        if (model == null) throw new InvalidOperationException("Не удалось создать чертеж " + fileName);
        DrawingDoc drawing = (DrawingDoc)model;
        Sheet sheet = (Sheet)drawing.GetCurrentSheet();
        // A blank native sheet is used so no installation-specific title-block placeholders remain.
        bool setup = drawing.SetupSheet5(sheet.GetName(), 8, 13, 1, 1, true, "", .420, .297, "", false);
        if (!setup) throw new InvalidOperationException("Не удалось настроить лист А3.");
        drawing.EditSheet();
        model.SetUnits(0, 0, 0, 2, false);
        model.SetUserPreferenceIntegerValue(263, 5); // MMGS unit system.
        model.SetUserPreferenceIntegerValue(47, 0);  // Linear dimensions in mm.
        model.SetUserPreferenceIntegerValue(49, 1);  // One decimal place.
        model.ForceRebuild3(false);
        SheetContext c = new SheetContext();
        c.Model = model; c.Drawing = drawing; c.Name = fileName;
        return c;
    }

    private static void StartSketch(SheetContext c)
    {
        if (c.SketchOpen) return;
        // Creating the first model view can change the sheet scale automatically.
        // The views use explicit scales; the sheet sketch must stay at 1:1.
        ((Sheet)c.Drawing.GetCurrentSheet()).SetScale(1, 1, false, false);
        c.Drawing.ActivateView("");
        c.Model.ClearSelection2(true);
        c.Model.SketchManager.InsertSketch(true);
        c.Model.SketchManager.AddToDB = true;
        c.SketchOpen = true;
    }

    private static void EndSketch(SheetContext c)
    {
        if (!c.SketchOpen) return;
        c.Model.SketchManager.AddToDB = false;
        c.Model.SketchManager.InsertSketch(true);
        c.Model.ClearSelection2(true);
        c.SketchOpen = false;
    }

    private static void Line(SheetContext c, double x1, double y1, double x2, double y2, bool thin)
    {
        StartSketch(c);
        SketchSegment s = c.Model.SketchManager.CreateLine(x1 / 1000, y1 / 1000, 0, x2 / 1000, y2 / 1000, 0);
        if (s == null) throw new InvalidOperationException("Не удалось создать линию эскиза листа.");
        s.Color = 0;
        s.Width = thin ? 0 : 1;
    }

    private static void Line(SheetContext c, double x1, double y1, double x2, double y2)
    { Line(c, x1, y1, x2, y2, false); }

    private static void Rect(SheetContext c, double x, double y, double w, double h, bool thin)
    {
        Line(c, x, y, x + w, y, thin); Line(c, x + w, y, x + w, y + h, thin);
        Line(c, x + w, y + h, x, y + h, thin); Line(c, x, y + h, x, y, thin);
    }

    private static void Circle(SheetContext c, double x, double y, double r)
    {
        StartSketch(c);
        SketchSegment s = c.Model.SketchManager.CreateCircleByRadius(x / 1000, y / 1000, 0, r / 1000);
        if (s != null) { s.Width = 0; s.Color = 0; }
    }

    private static void Text(SheetContext c, string text, double x, double y, double height, bool bold)
    {
        NoteSpec n = new NoteSpec();
        n.Text = text; n.X = x; n.Y = y; n.Height = height; n.Bold = bold;
        c.Notes.Add(n);
    }

    private static void Arrow(SheetContext c, double x1, double y1, double x2, double y2, double size)
    {
        Line(c, x1, y1, x2, y2, true);
        double dx = x1 - x2, dy = y1 - y2;
        double len = Math.Sqrt(dx * dx + dy * dy);
        if (len < .001) return;
        dx /= len; dy /= len;
        Line(c, x2, y2, x2 + size * dx + size * .30 * dy, y2 + size * dy - size * .30 * dx, true);
        Line(c, x2, y2, x2 + size * dx - size * .30 * dy, y2 + size * dy + size * .30 * dx, true);
    }

    private static void SupportSymbol(SheetContext c, double x, double y, bool sliding)
    {
        Line(c, x, y, x - 3.2, y - 5.5, true);
        Line(c, x - 3.2, y - 5.5, x + 3.2, y - 5.5, true);
        Line(c, x + 3.2, y - 5.5, x, y, true);
        if (sliding) { Circle(c, x - 1.8, y - 6.7, .65); Circle(c, x + 1.8, y - 6.7, .65); }
        Line(c, x - 4.5, y - (sliding ? 8 : 6.5), x + 4.5, y - (sliding ? 8 : 6.5), true);
    }

    private static void Frame(SheetContext c, string title, string designation)
    {
        Rect(c, 20, 10, 390, 277, false);
        Text(c, title, 26, 279, 5.0, true);
        Text(c, "Лабораторная работа № 2  |  Размеры в миллиметрах", 26, 270, 3.0, false);
        Line(c, 26, 265, 404, 265, true);
        Rect(c, 225, 10, 185, 40, false);
        Line(c, 260, 10, 260, 50, true);
        Line(c, 225, 30, 410, 30, true);
        Line(c, 350, 10, 350, 30, true);
        Line(c, 225, 20, 410, 20, true);
        Text(c, "Разработал", 228, 26.5, 2.8, false);
        Text(c, "Сухов Н. М.", 263, 26.5, 3.0, false);
        Text(c, "Лист 1 / 1", 354, 26.5, 3.0, false);
        Text(c, designation, 263, 46, 3.6, true);
        Text(c, title, 263, 37, 3.0, false);
        Text(c, "ИТМО", 228, 16.8, 3.0, false);
        Text(c, "Лабораторная работа", 263, 16.8, 3.0, false);
        Text(c, "Формат А3", 354, 16.8, 3.0, false);
    }

    private static object[] Bodies(Predicate<Body2> predicate)
    {
        List<object> selected = new List<object>();
        foreach (object value in allBodies)
        {
            Body2 body = (Body2)value;
            if (predicate(body)) selected.Add(body);
        }
        return selected.ToArray();
    }

    private static View ModelView(SheetContext c, string orientation, double x, double y, double scale, object[] bodies)
    {
        EndSketch(c);
        c.Model.ClearSelection2(true);
        View v = c.Drawing.CreateDrawViewFromModelView3(sourcePath, orientation, x / 1000, y / 1000, 0);
        if (v == null) throw new InvalidOperationException("Не удалось создать вид " + orientation);
        v.UseSheetScale = 0;
        v.ScaleDecimal = scale;
        if(orientation=="*Right") v.Angle=-Math.PI/2;
        if (bodies != null)
        {
            if (bodies.Length == 0) throw new InvalidOperationException("Для вида " + orientation + " не найдены тела.");
            DispatchWrapper[] wrappers = new DispatchWrapper[bodies.Length];
            for(int i=0;i<bodies.Length;i++) wrappers[i]=new DispatchWrapper(bodies[i]);
            v.Bodies = wrappers;
            if(v.GetBodiesCount()!=bodies.Length)
                throw new InvalidOperationException("Не применен фильтр тел: "+v.GetName2());
        }
        v.SetDisplayMode3(false, 2, false, true);
        c.Model.ForceRebuild3(false);
        v.Position = new double[] { x / 1000, y / 1000 };
        c.Model.ForceRebuild3(false);
        // Filtering bodies does not move the drawing view origin with the
        // remaining geometry. Centre the selected geometry explicitly.
        double[] bb=Bounds(bodies==null?allBodies:bodies);
        double[] centre=Project(v,(bb[0]+bb[3])/2,(bb[1]+bb[4])/2,(bb[2]+bb[5])/2);
        double[] position=(double[])v.Position;
        v.Position=new double[] { position[0]+(x-centre[0])/1000, position[1]+(y-centre[1])/1000 };
        c.Model.ForceRebuild3(false);
        return v;
    }

    // ModelToViewTransform maps the actual model points into sheet coordinates.
    private static double[] Project(View v, double x, double y, double z)
    {
        MathPoint p = (MathPoint)math.CreatePoint(new double[] { x, y, z });
        MathPoint transformed = (MathPoint)p.MultiplyTransform(v.ModelToViewTransform);
        double[] a = (double[])transformed.ArrayData;
        return new double[] { a[0] * 1000, a[1] * 1000 };
    }

    private static double[] Outline(View v)
    {
        double[] a = (double[])v.GetOutline();
        return new double[] { a[0] * 1000, a[1] * 1000, a[2] * 1000, a[3] * 1000 };
    }

    private static void Dimension(SheetContext c, double[] a, double[] b, double offset, double actualMetres, bool vertical)
    {
        DimSpec d = new DimSpec(); d.A = a; d.B = b; d.Offset = offset; d.Value = actualMetres; d.Vertical = vertical;
        c.Dimensions.Add(d);
    }

    private static double[] P(double x, double y) { return new double[] { x / 1000, y / 1000, 0 }; }

    private static void ApplyDimension(SheetContext c, DimSpec d)
    {
        double[] p0, p1, text;
        if (d.Vertical)
        {
            p0 = P(d.Offset, d.A[1]); p1 = P(d.Offset, d.B[1]);
            text = P(d.Offset + 1.5, (d.A[1] + d.B[1]) / 2);
        }
        else
        {
            p0 = P(d.A[0], d.Offset); p1 = P(d.B[0], d.Offset);
            text = P((d.A[0] + d.B[0]) / 2, d.Offset + 1.5);
        }
        object result = null;
        try
        {
            c.Drawing.ActivateView(""); c.Model.ClearSelection2(true);
            result = c.Drawing.CreateLinearDim4(p0, p1, new double[] { 0, 0, 1 },
                P(d.A[0], d.A[1]), P(d.B[0], d.B[1]), text, d.Value,
                d.Vertical ? Math.PI / 2 : 0, .0030);
        }
        catch (COMException) { }
        if (result != null) return;

        // The API occasionally rejects non-associative dimensions. Preserve a correct,
        // editable sheet dimension as native lines and text rather than silently omitting it.
        messages.Add(c.Name + ": размер " + (d.Value * 1000).ToString("0.###", CultureInfo.InvariantCulture) + " выполнен линиями эскиза.");
        double x0 = p0[0] * 1000, y0 = p0[1] * 1000, x1 = p1[0] * 1000, y1 = p1[1] * 1000;
        Line(c, d.A[0], d.A[1], x0, y0, true); Line(c, d.B[0], d.B[1], x1, y1, true);
        Arrow(c, x1, y1, x0, y0, 2.4); Arrow(c, x0, y0, x1, y1, 2.4);
        Text(c, (d.Value * 1000).ToString("0.###", CultureInfo.InvariantCulture),
            (x0 + x1) / 2 + (d.Vertical ? 2 : -4), (y0 + y1) / 2 + 3, 3.0, false);
        EndSketch(c);
    }

    private static void Finish(SheetContext c, string outputDir)
    {
        EndSketch(c);
        foreach (DimSpec d in c.Dimensions) ApplyDimension(c, d);
        EndSketch(c);
        foreach (NoteSpec n in c.Notes)
        {
            c.Drawing.ActivateView(""); c.Model.ClearSelection2(true);
            Note note = (Note)c.Model.InsertNote(n.Text);
            if (note == null) throw new InvalidOperationException("Не удалось вставить надпись: " + n.Text);
            Annotation annotation = (Annotation)note.GetAnnotation();
            annotation.SetLeader3(0, 0, false, false, false, false);
            TextFormat f = (TextFormat)annotation.GetTextFormat(0);
            if (f != null)
            {
                f.TypeFaceName = "Arial"; f.CharHeight = n.Height / 1000;
                f.Bold = n.Bold; f.Italic = false;
                annotation.SetTextFormat(0, false, f);
            }
            annotation.SetPosition2(n.X / 1000, n.Y / 1000, 0);
        }
        c.Model.ClearSelection2(true);
        c.Model.ForceRebuild3(false);
        c.Model.ViewZoomtofit2();
        c.Model.GraphicsRedraw2();
        int errors = 0, warnings = 0;
        string path = Path.Combine(outputDir, c.Name);
        bool ok = c.Model.Extension.SaveAs(path, 0, 1, null, ref errors, ref warnings);
        if (!ok || errors != 0 || !File.Exists(path))
            throw new InvalidOperationException("Ошибка сохранения " + path + ": " + errors.ToString());
        messages.Add(c.Name + ": сохранен; предупреждения SOLIDWORKS=" + warnings.ToString());
        string previewDir = Path.Combine(outputDir, "previews");
        Directory.CreateDirectory(previewDir);
        string pdfPath = Path.Combine(previewDir, Path.GetFileNameWithoutExtension(c.Name) + ".pdf");
        errors = 0; warnings = 0;
        bool pdfOk = c.Model.Extension.SaveAs(pdfPath, 0, 1, null, ref errors, ref warnings);
        if (!pdfOk || errors != 0 || !File.Exists(pdfPath))
            throw new InvalidOperationException("Ошибка экспорта PDF " + pdfPath + ": " + errors.ToString());
        messages.Add("previews/" + Path.GetFileName(pdfPath) + ": экспортирован");
    }

    private static void MakeGeneral(string outputDir)
    {
        SheetContext c = NewSheet("Общий_вид.SLDDRW");
        View side = ModelView(c, "*Bottom", 142, 223, .1, null);
        View plan = ModelView(c, "*Front", 142, 132, .1, null);
        View end = ModelView(c, "*Right", 331, 224, .1, null);
        View iso = ModelView(c, "*Isometric", 328, 127, 1.0 / 15, null);
        Frame(c, "Пространственная ферма. Общий вид", "КУДМ.02.39.001 ВО");
        Text(c, "Вид по оси Y  (1:10)", 29, 258, 3.8, true);
        Text(c, "Вид по оси Z  (1:10)", 29, 166, 3.8, true);
        Text(c, "Поперечный вид  (1:10)", 280, 259, 3.8, true);
        Text(c, "Аксонометрия  (1:15)", 280, 179, 3.8, true);
        double[] a = Project(side, 0, 0, 0), b = Project(side, 2.05, 0, 0);
        double[] load = Project(side, 1.21, 0, 0), lower = Project(side, 1.21, 0, -.5);
        double[] box = Outline(side);
        Dimension(c, a, load, box[1] - 8, 1.21, false);
        Dimension(c, load, b, box[1] - 8, .84, false);
        Dimension(c, a, b, box[1] - 18, 2.05, false);
        Dimension(c, load, lower, box[2] + 8, .5, true);
        double[] p1 = Project(plan, 2.05, -.15, 0), p2 = Project(plan, 2.05, .15, 0);
        Dimension(c, p1, p2, Outline(plan)[2] + 8, .3, true);
        double[] cs = Project(side, 1.21, 0, 0);
        Arrow(c, cs[0], cs[1] + 12, cs[0], cs[1] + 3, 3);
        Arrow(c, cs[0], cs[1] - 12, cs[0], cs[1] - 3, 3);
        Text(c, "F = ±3750 Н", cs[0] + 5, cs[1] - 15, 3.2, false);
        Text(c, "Профиль всех стержней: труба 20×20×2.", 27, 86, 3.0, false);
        Text(c, "Осевой каркас: 7 узлов, 15 стержней. Высота 500; ширина 300.", 27, 78, 3.0, false);
        Text(c, "Пролет по опорам 2050; заготовки AB длиной 2100.", 27, 70, 3.0, false);
        Text(c, "Опоры удерживают конструкцию при обоих знаках силы; B допускает ход по X.", 27, 62, 3.0, false);
        Text(c, "Расчёт выполнен в отдельной модели.", 27, 45, 3.0, false);
        Text(c, "Проверка ресурса узлов и швов выполняется отдельно.", 27, 37, 3.0, false);
        Finish(c, outputDir);
    }

    private static void MakeCentral(string outputDir)
    {
        object[] bodies = Bodies(delegate(Body2 b) { string n = b.Name; return n.StartsWith("C_") || n.StartsWith("Pin") || n.StartsWith("Fork"); });
        SheetContext c = NewSheet("Центральный_узел.SLDDRW");
        View side = ModelView(c, "*Bottom", 142, 196, .5, bodies);
        View end = ModelView(c, "*Right", 325, 196, .5, bodies);
        View iso = ModelView(c, "*Isometric", 325, 93, .5, bodies);
        Frame(c, "Центральный узел C", "КУДМ.02.39.002");
        Text(c, "Вид по оси Y  (1:2)", 29, 257, 3.8, true);
        Text(c, "Торец коллектора  (1:2)", 278, 257, 3.8, true);
        Text(c, "Аксонометрия  (1:2)", 278, 147, 3.8, true);
        double[] c1 = Project(side, 1.11, 0, -.05), c2 = Project(side, 1.31, 0, -.05);
        double[] h1 = Project(side, 1.31, 0, -.05), h2 = Project(side, 1.31, 0, .05);
        double[] box = Outline(side);
        Dimension(c, c1, c2, box[1] - 10, .2, false);
        Dimension(c, h1, h2, box[2] + 10, .1, true);
        double[] e1 = Project(end, 1.21, -.03, -.05), e2 = Project(end, 1.21, .03, -.05);
        Dimension(c, e1, e2, Outline(end)[1] - 10, .06, false);
        // Short, broken representations of the six attached members. The
        // paired members coincide in the Y projection; the solid views show
        // the complete central block, pin, fork and retaining fastener.
        double[] leftFace=Project(side,1.11,0,0),rightFace=Project(side,1.31,0,0);
        foreach(double sign in new double[]{-1,1}) {
            Line(c,leftFace[0]-12,leftFace[1]+sign*5,leftFace[0],leftFace[1]+sign*5);
            Line(c,rightFace[0],rightFace[1]+sign*5,rightFace[0]+12,rightFace[1]+sign*5);
        }
        Line(c,leftFace[0]-12,leftFace[1]-5,leftFace[0]-10,leftFace[1]);
        Line(c,leftFace[0]-10,leftFace[1],leftFace[0]-12,leftFace[1]+5);
        Line(c,rightFace[0]+12,rightFace[1]-5,rightFace[0]+10,rightFace[1]);
        Line(c,rightFace[0]+10,rightFace[1],rightFace[0]+12,rightFace[1]+5);
        double[] lowerFace=Project(side,1.21,0,-.05);
        Line(c,lowerFace[0]-5,lowerFace[1],lowerFace[0]-5,lowerFace[1]-5);
        Line(c,lowerFace[0]+5,lowerFace[1],lowerFace[0]+5,lowerFace[1]-5);
        Line(c,lowerFace[0]-5,lowerFace[1]-5,lowerFace[0],lowerFace[1]-3);
        Line(c,lowerFace[0],lowerFace[1]-3,lowerFace[0]+5,lowerFace[1]-5);
        Text(c, "Коллектор 200×60×100: 15 отрезков трубы 20×20×2 длиной 200.", 28, 132, 3.0, false);
        Text(c, "Укладка: 3 по Y × 5 по Z; все отрезки направлены вдоль X.", 28, 123, 3.0, false);
        Text(c, "Отверстие Ø16,5; палец Ø16 по оси Y.", 28, 114, 3.0, false);
        Text(c, "Вилка передает силу в обоих направлениях; палец фиксируется от выпадения.", 28, 105, 3.0, false);
        Text(c, "Шесть стержней подрезаются по граням коллектора.", 28, 96, 3.0, false);
        Text(c, "Примыкания труб на виде по Y показаны условно.", 28, 88, 3.0, false);
        Text(c, "Геометрия вилки, зазоры и сварные соединения предварительные.", 28, 78, 3.0, false);
        Text(c, "Местная прочность, контакт и усталость узла требуют отдельной проверки.", 28, 69, 3.0, false);
        Text(c, "Схема узла по расчетной записке.", 28, 45, 3.0, false);
        Text(c, "Размеры не являются утвержденным заданием на изготовление.", 28, 37, 3.0, false);
        Finish(c, outputDir);
    }

    private static object[] SupportBodies(bool left)
    {
        return Bodies(delegate(Body2 b)
        {
            string n = b.Name;
            if (!n.StartsWith("Support") || n.EndsWith("_Pin") || n.IndexOf("Cap", StringComparison.OrdinalIgnoreCase) >= 0) return false;
            double[] bb = (double[])b.GetBodyBox();
            double x = (bb[0] + bb[3]) / 2, y = (bb[1] + bb[4]) / 2;
            return (left ? x < 1 : x > 1) && y < -.01;
        });
    }

    private static double[] Bounds(object[] bodies)
    {
        double[] b = new double[] { Double.MaxValue, Double.MaxValue, Double.MaxValue, Double.MinValue, Double.MinValue, Double.MinValue };
        foreach (object o in bodies)
        {
            double[] v = (double[])((Body2)o).GetBodyBox();
            for (int k = 0; k < 3; k++) { b[k] = Math.Min(b[k], v[k]); b[k + 3] = Math.Max(b[k + 3], v[k + 3]); }
        }
        return b;
    }

    private static void SupportDimensions(SheetContext c, View side, View plan, object[] bodies)
    {
        double[] b = Bounds(bodies); double yc = (b[1] + b[4]) / 2, xc = (b[0] + b[3]) / 2;
        Dimension(c, Project(side, b[0], yc, b[2]), Project(side, b[3], yc, b[2]), Outline(side)[1] - 8, b[3] - b[0], false);
        Dimension(c, Project(side, b[3], yc, b[2]), Project(side, b[3], yc, b[5]), Outline(side)[2] + 8, b[5] - b[2], true);
        Dimension(c, Project(plan, xc, b[1], b[2]), Project(plan, xc, b[4], b[2]), Outline(plan)[2] + 8, b[4] - b[1], true);
    }

    private static void MakeSupports(string outputDir)
    {
        object[] left = SupportBodies(true), right = SupportBodies(false);
        SheetContext c = NewSheet("Опоры.SLDDRW");
        View asv = ModelView(c, "*Bottom", 112, 219, 1, left);
        View apv = ModelView(c, "*Front", 112, 124, 1, left);
        View bsv = ModelView(c, "*Bottom", 306, 219, 1, right);
        View bpv = ModelView(c, "*Front", 306, 124, 1, right);
        Frame(c, "Опорные крепления A и B", "КУДМ.02.39.003");
        Line(c, 213, 76, 213, 260, true);
        Text(c, "A. Неподвижная по X опора", 28, 257, 3.8, true);
        Text(c, "B. Опора с продольным ходом", 223, 257, 3.8, true);
        Text(c, "Виды по Y и Z; масштаб 1:1", 28, 88, 3.0, false);
        Text(c, "Виды по Y и Z; масштаб 1:1", 223, 88, 3.0, false);
        SupportDimensions(c, asv, apv, left); SupportDimensions(c, bsv, bpv, right);
        Text(c, "Основание 80×40×5; стойка 50×8×60.", 28, 173, 2.9, false);
        Text(c, "Отверстие Ø12,5 под общую ось Ø12.", 28, 165, 2.9, false);
        Text(c, "Основание 80×40×5; стойка 50×8×60.", 223, 173, 2.9, false);
        Text(c, "Закрытый паз: длина 32,5; высота 12,5.", 223, 165, 2.9, false);
        Text(c, "Ход оси по X: ±10. Удержание вверх и вниз.", 223, 157, 2.9, false);
        // Supplementary dimensioned pin schematic, 1:4. This avoids a 376 mm-wide view.
        Rect(c, 28, 67, 94, 3, false);
        Line(c, 26, 68.5, 125, 68.5, true);
        Text(c, "Общая ось: Ø12 × 376; схема 1:4.", 135, 73, 3.0, false);
        Text(c, "Две наружные стойки на каждой опорной линии, Y = ±170.", 135, 64, 3.0, false);
        Text(c, "Фиксация осей: кольца с винтами М3; на A — упорные шайбы.", 28, 45, 3.0, false);
        Text(c, "Предварительная оснастка; ресурс креплений не подтвержден.", 28, 37, 3.0, false);
        Finish(c, outputDir);
    }

    private static void MakeComparison(string outputDir)
    {
        SheetContext c = NewSheet("Сравнение_вариантов.SLDDRW");
        Frame(c, "Сравнение конструктивных схем", "КУДМ.02.39.004");
        Line(c, 211, 72, 211, 260, true); Line(c, 26, 169, 404, 169, true);

        Text(c, "1. Составная балка", 28, 259, 3.8, true);
        Text(c, "15 труб 20×20×2; длина 2050.", 28, 249, 3.0, false);
        Rect(c, 40, 211, 145, 21.22, false);
        for (int k = 1; k < 15; k++) Line(c, 40, 211 + k * 21.22 / 15, 185, 211 + k * 21.22 / 15, true);
        Arrow(c, 125.59, 246, 125.59, 234, 2.8); Text(c, "F", 131, 244, 3.2, false);
        Dimension(c, new double[] { 40, 211 }, new double[] { 185, 211 }, 200, 2.05, false);
        Dimension(c, new double[] { 185, 211 }, new double[] { 185, 232.22 }, 193, .3, true);
        Text(c, "m = 34,76 кг;  f = 0,195 мм;  Δσ = 34,33 МПа.", 28, 188, 2.9, false);
        Text(c, "При совместной работе труб 1,35Δσ = 46,35 МПа < 50 МПа.", 28, 179, 2.8, false);

        Text(c, "2. Плоская треугольная ферма", 221, 259, 3.8, true);
        double ax = 232, bx = 382, cx = ax + 150 * 1210 / 2050, yt = 232, yb = yt - 150 * 500 / 2050;
        Line(c, ax, yt, cx, yt); Line(c, cx, yt, bx, yt);
        Line(c, ax, yt, cx, yb); Line(c, bx, yt, cx, yb); Line(c, cx, yt, cx, yb);
        SupportSymbol(c, ax, yt, false); SupportSymbol(c, bx, yt, true);
        Arrow(c, cx, 250, cx, 235, 2.8); Text(c, "F", cx + 5, 249, 3.2, false);
        Text(c, "500", 389, 218, 2.9, false);
        Dimension(c, new double[] { ax, yb }, new double[] { bx, yb }, 187, 2.05, false);
        Text(c, "m = 5,47 кг;  f = 0,665 мм;  Δσ = 60,10 МПа.", 221, 178, 2.8, false);

        Text(c, "3. Пространственная ферма", 28, 160, 3.8, true);
        Text(c, "7 узлов; 15 стержней; 2050×300×500.", 28, 150, 3.0, false);
        double[][] p = new double[][] {
            new double[]{38,123}, new double[]{51,133}, new double[]{172,123}, new double[]{185,133},
            new double[]{117,128}, new double[]{111,90}, new double[]{124,100} };
        int[,] links = new int[,] { {0,2},{1,3},{0,1},{2,3},{5,6},{0,4},{1,4},{4,2},{4,3},{0,5},{1,6},{2,5},{3,6},{4,5},{4,6} };
        for (int j = 0; j < links.GetLength(0); j++)
        { double[] u = p[links[j, 0]], v = p[links[j, 1]]; Line(c, u[0], u[1], v[0], v[1]); }
        Arrow(c, 117, 145, 117, 131, 2.8); Text(c, "±F", 123, 144, 3.0, false);
        Text(c, "Принята пространственная схема.", 28, 83, 3.0, true);
        Text(c, "m труб = 16,69 кг;  f = 0,281 мм;  Δσ = 30,05 МПа.", 28, 75, 2.8, false);

        Text(c, "4. Две рамы без раскосов", 221, 160, 3.8, true);
        Text(c, "Рамы Виренделя; расстояние между ними 300.", 221, 150, 2.9, false);
        double frameX = 232, frameW = 150, bottom = 99, top = 135;
        Line(c, frameX, bottom, frameX + frameW, bottom); Line(c, frameX, top, frameX + frameW, top);
        double[] xs = new double[] { 0, 400, 800, 1210, 1630, 2050 };
        for (int k = 0; k < xs.Length; k++) { double x = frameX + frameW * xs[k] / 2050; Line(c, x, bottom, x, top); }
        double fx = frameX + frameW * 1210 / 2050;
        Arrow(c, fx, 148, fx, top + 2, 2.8); Text(c, "F/2", fx + 5, 146, 3.0, false);
        SupportSymbol(c, frameX, bottom, false); SupportSymbol(c, frameX + frameW, bottom, true);
        Dimension(c, new double[] { frameX, bottom }, new double[] { frameX + frameW, bottom }, 87, 2.05, false);
        Text(c, "m = 16,05 кг;  f = 10,106 мм;  σmax = 245,74 МПа.", 221, 76, 2.8, false);
        Text(c, "Схемы показаны условно. Масса относится к основным трубам; результаты с собственным весом.", 28, 61, 2.9, false);
        Text(c, "F = ±3750 Н; цикл симметричный.", 28, 45, 3.0, false);
        Text(c, "Критерии усталости приняты для предварительного сравнения.", 28, 37, 3.0, false);
        Finish(c, outputDir);
    }

    private static void MakeDiagrams(string outputDir)
    {
        SheetContext c = NewSheet("Эпюры.SLDDRW");
        Frame(c, "Эпюры составной балки", "КУДМ.02.39.005");
        const double L = 2050, a = 1210, F = 3750, q = .166338;
        double ra = F * (L - a) / L + q * L / 2;
        const double x0 = 43, width = 338;
        double xf = x0 + width * a / L;
        Text(c, "15 труб 20×20×2. Расчетное сочетание: сила вниз и собственный вес.", 28, 258, 3.2, false);
        Line(c, x0, 242, x0 + width, 242);
        SupportSymbol(c, x0, 242, false); SupportSymbol(c, x0 + width, 242, true);
        Arrow(c, xf, 258, xf, 244, 2.8); Text(c, "3750 Н", xf + 6, 254, 3.0, false);
        Text(c, "q = 0,166338 Н/мм", 53, 252, 3.0, false);
        Text(c, "RA = 1707,08 Н", 47, 230, 2.9, false);
        Text(c, "RB = 2383,91 Н", 327, 230, 2.9, false);

        const double qBase = 190, vScale = .012;
        Line(c, x0, qBase, x0 + width, qBase, true);
        double v0 = ra, vm = ra - q * a, vp = vm - F, vl = ra - q * L - F;
        Line(c, x0, qBase, x0, qBase + v0 * vScale);
        Line(c, x0, qBase + v0 * vScale, xf, qBase + vm * vScale);
        Line(c, xf, qBase + vm * vScale, xf, qBase + vp * vScale);
        Line(c, xf, qBase + vp * vScale, x0 + width, qBase + vl * vScale);
        Line(c, x0 + width, qBase + vl * vScale, x0 + width, qBase);
        for (int k = 1; k < 29; k++)
        {
            double xm = L * k / 29, v = ra - q * xm - (xm > a ? F : 0), xp = x0 + width * xm / L;
            Line(c, xp, qBase, xp, qBase + v * vScale, true);
        }
        Text(c, "Q, Н", 28, 220, 3.5, true);
        Text(c, "+1707,08", 46, 217, 3.0, false);
        Text(c, "+1505,81", xf - 29, 214, 3.0, false);
        Text(c, "−2244,19", xf + 3, 160, 3.0, false);
        Text(c, "−2383,91", 352, 155, 3.0, false);

        const double mBase = 84, mScale = 25;
        Line(c, x0, mBase, x0 + width, mBase, true);
        double prevX = x0, prevY = mBase;
        for (int k = 1; k <= 70; k++)
        {
            double xm = L * k / 70, moment = ra * xm - q * xm * xm / 2 - F * Math.Max(0, xm - a);
            double xp = x0 + width * xm / L, yp = mBase + moment / 1000000 * mScale;
            Line(c, prevX, prevY, xp, yp); prevX = xp; prevY = yp;
        }
        double mmax = ra * a - q * a * a / 2;
        Line(c, xf, mBase, xf, mBase + mmax / 1000000 * mScale, true);
        for (int k = 1; k < 25; k++)
        {
            double xm = L * k / 25, moment = ra * xm - q * xm * xm / 2 - F * Math.Max(0, xm - a);
            double xp = x0 + width * xm / L;
            Line(c, xp, mBase, xp, mBase + moment / 1000000 * mScale, true);
        }
        Text(c, "M, кН·м", 28, 145, 3.5, true);
        Text(c, "Mmax = 1,94380 кН·м", xf - 28, 141, 3.2, true);
        Text(c, "0", x0 - 4, mBase - 3, 3.0, false); Text(c, "0", x0 + width + 2, mBase - 3, 3.0, false);
        Dimension(c, new double[] { x0, mBase }, new double[] { xf, mBase }, 73, 1.21, false);
        Dimension(c, new double[] { xf, mBase }, new double[] { x0 + width, mBase }, 73, .84, false);
        Text(c, "Q(x)=RA−qx−F·H(x−1210);  M(x)=RA·x−qx²/2−F·max(0;x−1210).", 28, 61, 2.9, false);
        Text(c, "При смене знака F меняется только ее составляющая.", 28, 45, 3.0, false);
        Text(c, "Собственный вес всегда направлен вниз.", 28, 37, 3.0, false);
        Finish(c, outputDir);
    }
}
