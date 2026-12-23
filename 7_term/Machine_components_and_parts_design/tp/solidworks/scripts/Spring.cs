using System;
using SolidWorks.Interop.sldworks;

public static partial class Reducer
{
    // Поз. 008. Ось Z, длины на входе в миллиметрах. API работает в метрах.
    const string SpringFree = "Свободная 24 мм";

    static void Spring()
    {
        ConfigurationManager configs = doc.ConfigurationManager;
        Configuration working = configs.ActiveConfiguration;
        string original = working.Name;
        bool oldSuppress = working.SuppressNewFeatures;
        working.Description = "В сборке, длина 19 мм";
        // swConfigOption_DontActivate | swConfigOption_SuppressByDefault.
        Configuration free = configs.AddConfiguration2(SpringFree, "", "", 128 | 4,
            "", "Пружина без нагрузки", true);
        if (free == null) throw new InvalidOperationException("008: AddConfiguration");
        string second = free.Name;
        working.SuppressNewFeatures = true;
        free.SuppressNewFeatures = true;
        try
        {
            SpringActivate(original);
            SpringState(19);
            SpringActivate(second);
            SpringState(24);
        }
        finally
        {
            doc.ClearSelection2(true);
            if (configs.ActiveConfiguration.Name != original) doc.ShowConfiguration2(original);
            working.SuppressNewFeatures = oldSuppress;
            free.SuppressNewFeatures = oldSuppress;
        }
        if (configs.ActiveConfiguration.Name != original)
            throw new InvalidOperationException("008: ShowConfiguration2 (19)");
        SpringCheck(19);
    }

    static void SpringActivate(string requested)
    {
        string before = doc.ConfigurationManager.ActiveConfiguration.Name;
        if (before == requested) return;
        bool switched = doc.ShowConfiguration2(requested);
        string after = doc.ConfigurationManager.ActiveConfiguration.Name;
        if (after != requested)
            throw new InvalidOperationException("008: ShowConfiguration2 " + before +
                " => " + requested + " (" + switched + ") active=" + after);
    }

    // Интеграл линейного перехода между шагом опорного и рабочего витков.
    static double SpringRamp(double t)
    {
        const double half = 1.0 / 6;
        if (t <= -half) return 0;
        if (t >= half) return t;
        return (t + half) * (t + half) / (4 * half);
    }

    static double SpringZ(double t, double length)
    {
        const double endPitch = 2.52; // малый зазор исключает касание смежных граней
        double slope = endPitch / (2 * Math.PI * 9);
        // Высота проекции радиуса проволоки для шлифовки на 3/4 оборота.
        double z0 = 1.25 / Math.Sqrt(1 + slope * slope) - .75 * endPitch;
        double activePitch = (length - 2 * z0 - 2 * endPitch) / 4;
        return z0 + endPitch * t + (activePitch - endPitch) *
            (SpringRamp(t - 1) - SpringRamp(t - 5));
    }

    static void SpringState(int length)
    {
        string label = " (" + length + " мм)";
        doc.ClearSelection2(true);
        // Кривая через точки XYZ хранится внутри SLDPRT без внешнего файла.
        const int samples = 36;
        doc.InsertCurveFileBegin();
        bool ok = true;
        for (int i = 0; i <= 6 * samples; ++i)
        {
            double t = (double)i / samples;
            double angle = 2 * Math.PI * t;
            ok &= doc.InsertCurveFilePoint(.009 * Math.Cos(angle), .009 * Math.Sin(angle),
                .001 * SpringZ(t, length));
        }
        if (!doc.InsertCurveFileEnd() || !ok)
            throw new InvalidOperationException("008: InsertCurveFileEnd" + label);
        Feature path = doc.IFeatureByPositionReverse(0);
        path.Name = "Правая навивка, 6 витков" + label;
        doc.ClearSelection2(true);
        if (!path.Select2(false, 4))
            throw new InvalidOperationException("008: Select2 (curve)" + label);
        FeatureManager fm = doc.FeatureManager;
        Feature sweep = fm.InsertProtrusionSwept4(false, false, 0, false, false,
            0, 0, false, 0, 0, 0, 0, false, true, true, 0, true, true, .0025, 0);
        if (sweep == null)
            throw new InvalidOperationException("008: InsertProtrusionSwept4" + label);
        sweep.Name = "Проволока Ø2,5" + label;
        doc.ClearSelection2(true);
        if (path.Select2(false, 0)) doc.BlankRefGeom();
        doc.ClearSelection2(true);

        // Плоскость справа (YZ) — третья базовая плоскость независимо от локали.
        int planes = 0;
        Feature plane = doc.IFirstFeature();
        while (plane != null)
        {
            if (plane.GetTypeName2() == "RefPlane" && ++planes == 3) break;
            plane = plane.IGetNextFeature();
        }
        if (plane == null || !plane.Select2(false, 0))
            throw new InvalidOperationException("008: YZ" + label);
        SketchManager sm = doc.SketchManager;
        sm.InsertSketch(true);
        Sketch sketch = sm.ActiveSketch;
        if (sketch == null) throw new InvalidOperationException("008: sketch" + label);
        bool old = sm.AddToDB;
        try
        {
            sm.AddToDB = true;
            MathTransform toSketch = sketch.ModelToSketchTransform;
            SpringRectangle(sm, toSketch, -.004, 0);
            SpringRectangle(sm, toSketch, .001 * length, .001 * length + .004);
        }
        finally
        {
            sm.AddToDB = old;
            sm.InsertSketch(true);
        }
        doc.ClearSelection2(true);
        Feature outline = (Feature)sketch;
        outline.Name = "Границы шлифования" + label;
        if (!outline.Select2(false, 0))
            throw new InvalidOperationException("008: Select2 (sketch)" + label);
        // swEndCondMidPlane, 30 мм симметрично относительно YZ.
        Feature cut = fm.FeatureCut4(true, false, false, 6, 0, .030, 0,
            false, false, false, false, 0, 0, false, false, false, false, false,
            true, true, false, false, false, 0, 0, false, true);
        if (cut == null) throw new InvalidOperationException("008: FeatureCut4" + label);
        cut.Name = "Шлифование торцов" + label;
        doc.ClearSelection2(true);
        SpringCheck(length);
    }

    static void SpringRectangle(SketchManager sm, MathTransform xf, double z1, double z2)
    {
        MathPoint a = (MathPoint)math.CreatePoint(new double[] { 0, -.013, z1 });
        MathPoint b = (MathPoint)math.CreatePoint(new double[] { 0,  .013, z2 });
        double[] p = (double[])a.IMultiplyTransform(xf).ArrayData;
        double[] q = (double[])b.IMultiplyTransform(xf).ArrayData;
        if (sm.CreateCornerRectangle(p[0], p[1], 0, q[0], q[1], 0) == null)
            throw new InvalidOperationException("008: CreateCornerRectangle");
    }

    static void SpringCheck(int length)
    {
        doc.ForceRebuild3(false);
        Array solids = part.GetBodies2(0, false) as Array;
        if (solids == null || solids.Length != 1)
            throw new InvalidOperationException("008: L=" + length + ", solid bodies=" +
                (solids == null ? 0 : solids.Length));
        Body2 body = (Body2)solids.GetValue(0);
        double x, y, zMin, zMax;
        bool ok = body.GetExtremePoint(0, 0, -1, out x, out y, out zMin);
        ok &= body.GetExtremePoint(0, 0, 1, out x, out y, out zMax);
        if (!ok || Math.Abs(zMin) > 1e-6 || Math.Abs(zMax - .001 * length) > 1e-6)
            throw new InvalidOperationException("008: L=" + length + ", z=" +
                (1000 * zMin) + ".." + (1000 * zMax));
    }
}
