using System;
using SolidWorks.Interop.sldworks;

public static partial class Reducer
{
    static void Housing(int pos)
    {
        if (pos == 1) CaseParts.Plate();
        else if (pos == 2) CaseParts.Cover();
        else throw new ArgumentOutOfRangeException("pos");
    }

    // Плоскость стыка деталей 001, 002 совпадает с XY. Все размеры в мм.
    static class CaseParts
    {
        const double A = 20, B = A + 24.68, C = B + 37.80;
        const double mm = .001, pi = Math.PI;
        static Feature XY()
        {
            for (Feature p = doc.IFirstFeature(); p != null; p = p.IGetNextFeature())
                if (p.GetTypeName2() == "RefPlane") return p;
            throw new InvalidOperationException("Missing XY plane");
        }

        static Feature BackPlane(Feature xy, double distance, string label)
        {
            doc.ClearSelection2(true);
            if (!xy.Select2(false, 0)) throw new InvalidOperationException(label);
            // Distance | OptionFlip. На обеих смещённых плоскостях нормаль проверяется в Profile.
            RefPlane rp = (RefPlane)doc.FeatureManager.InsertRefPlane(8 | 256,
                distance * mm, 0, 0, 0, 0);
            if (rp == null) throw new InvalidOperationException("InsertRefPlane " + label);
            Feature f = (Feature)rp;
            f.Name = label;
            double[] m = (double[])rp.Transform.ArrayData;
            if (Math.Abs(m[11] + distance * mm) > 1e-7)
                throw new InvalidOperationException(label + " z=" + (m[11] / mm));
            if (f.Select2(false, 0)) doc.BlankRefGeom();
            doc.ClearSelection2(true);
            return f;
        }

        // Возвращает направление нормали к плоскости эскиза.
        static bool Profile(Feature plane, string title, Action<SketchManager> draw)
        {
            doc.ClearSelection2(true);
            if (!plane.Select2(false, 0)) throw new InvalidOperationException("Plane " + title);
            SketchManager s = doc.SketchManager;
            s.InsertSketch(true);
            Sketch sk = s.ActiveSketch;
            if (sk == null) throw new InvalidOperationException("Sketch " + title);
            bool db = s.AddToDB, visible = s.DisplayWhenAdded;
            bool up;
            try
            {
                s.AddToDB = true;
                s.DisplayWhenAdded = false;
                double[] m = (double[])sk.ModelToSketchTransform.ArrayData;
                up = m[8] > 0;
                draw(s);
            }
            finally
            {
                s.DisplayWhenAdded = visible;
                s.AddToDB = db;
                s.InsertSketch(true);
            }
            Feature f = (Feature)sk;
            f.Name = "Контур " + title;
            doc.ClearSelection2(true);
            if (!f.Select2(false, 0)) throw new InvalidOperationException("Profile " + title);
            return up;
        }

        static void Stock(Feature plane, string title, double width, double h)
        {
            bool up = Profile(plane, title, delegate(SketchManager s)
            {
                if (s.CreateCornerRectangle(0, -width * mm / 2, 0, .125, width * mm / 2, 0) == null)
                    throw new InvalidOperationException(title);
            });
            Feature f = doc.FeatureManager.FeatureExtrusion3(true, false, (h > 0) != up,
                0, 0, Math.Abs(h) * mm, 0, false, false, false, false, 0, 0, false,
                false, false, false, true, true, true, 0, 0, false);
            if (f == null) throw new InvalidOperationException("Stock " + title);
            f.Name = title;
            doc.ClearSelection2(true);
        }

        // Положительная высота означает вырез по +Z, отрицательная по -Z.
        static void Cut(Feature plane, string title, double h, Action<SketchManager> draw,
            double taper = 0)
        {
            bool up = Profile(plane, title, draw);
            Feature f = doc.FeatureManager.FeatureCut4(true, false, (h > 0) == up,
                0, 0, Math.Abs(h) * mm, 0, taper > 0, false, false, false,
                taper, 0, false, false, false, false, false, true, true, false, false,
                false, 0, 0, false, false);
            if (f == null) throw new InvalidOperationException("FeatureCut4 " + title);
            f.Name = title;
            doc.ClearSelection2(true);
        }

        static void Bore(SketchManager s, double x, double y, double diameter)
        {
            // Перенос координат осей в локальную систему смещённого эскиза.
            double[] m = (double[])s.ActiveSketch.ModelToSketchTransform.ArrayData;
            double u = mm * (x * m[0] + y * m[3]) + m[9];
            double v = mm * (x * m[1] + y * m[4]) + m[10];
            if (s.CreateCircleByRadius(u, v, 0, diameter * mm / 2) == null)
                throw new InvalidOperationException("Bore " + diameter);
        }

        static void ScrewGrid(SketchManager s, double diameter)
        {
            foreach (double x in new double[] { 2.5, 62.5, 122.5 })
            {
                Bore(s, x, -37.5, diameter);
                Bore(s, x,  37.5, diameter);
            }
        }

        static void MotorGrid(SketchManager s, double diameter)
        {
            for (int i = 0; i < 3; ++i)
            {
                double angle = pi / 2 + i * 2 * pi / 3;
                Bore(s, A + 8.5 * Math.Cos(angle), 8.5 * Math.Sin(angle), diameter);
            }
        }

        static void CheckVolume(string title, double expected)
        {
            doc.ForceRebuild3(false);
            Array solids = part.GetBodies2(0, false) as Array;
            if (solids == null || solids.Length != 1)
                throw new InvalidOperationException(title + ": expected 1 body");
            Body2 body = (Body2)solids.GetValue(0);
            double volume = ((double[])body.GetMassProperties(1.0))[3] * 1e9;
            if (Math.Abs(volume - expected) > .2)
                throw new InvalidOperationException(title + ": volume=" + volume +
                    ", expected " + expected + " mm3");
        }

        public static void Plate()
        {
            Feature xy = XY();
            Stock(xy, "Плата 125×96×16", 96, -16);
            Feature back = BackPlane(xy, 16, "Тыльная плоскость платы");
            Cut(xy, "Крепление платы, 4 отв. Ø4,5", -16, s =>
            {
                foreach (double x in new double[] { 10, 115 })
                {
                    Bore(s, x, 44, 4.5);
                    Bore(s, x, -44, 4.5);
                }
            });
            Cut(xy, "Отверстия по осям A, B, C", -16, s =>
            {
                Bore(s, A, 0, 10);
                Bore(s, B, 0, 15);
                Bore(s, C, 0, 17.5);
            });
            Cut(back, "Гнездо двигателя Ø26", 12, s => Bore(s, A, 0, 26));
            Cut(xy, "Переднее гнездо Ø19 H7", -6, s => Bore(s, B, 0, 19));
            Cut(back, "Заднее гнездо Ø19 H7", 6, s => Bore(s, B, 0, 19));
            Cut(xy, "Переднее гнездо Ø22 H7", -7, s => Bore(s, C, 0, 22));
            Cut(back, "Заднее гнездо Ø22 H7", 7, s => Bore(s, C, 0, 22));
            Cut(xy, "Под винты М2, 3 отв. Ø2,4", -4, s => MotorGrid(s, 2.4));
            Cut(xy, "Зенковки Ø4,6×90°", -1.1, s => MotorGrid(s, 4.6), pi / 4);
            double v = 125 * 96 * 16 - 4 * pi * 2.25 * 2.25 * 16
                - pi * (13 * 13 * 12 + 5 * 5 * 4)
                - pi * (9.5 * 9.5 * 12 + 7.5 * 7.5 * 4)
                - pi * (11 * 11 * 14 + 8.75 * 8.75 * 2)
                - 3 * pi * (1.2 * 1.2 * 2.9 + (1.2 * 1.2 + 1.2 * 2.3 + 2.3 * 2.3) * 1.1 / 3);
            CheckVolume("001, зенковки", v);

            Cut(xy, "Сверление Ø2,5 на 14 мм", -14, s => ScrewGrid(s, 2.5));
            // Номинальный диаметр резьбы на длине свинчивания в сборке.
            Cut(xy, "6 отв. M3-6H на 12 мм", -12, s => ScrewGrid(s, 3));
            Feature drill = BackPlane(xy, 14, "Начало конуса сверла");
            // Радиус последнего сечения 0,001 мм исключает вырожденную кромку.
            Cut(drill, "Конусы сверления до 14,75 мм", -.75, s => ScrewGrid(s, 2.5),
                Math.Atan(1.249 / .75));
            v -= 6 * pi * (1.5 * 1.5 * 12 + 1.25 * 1.25 * 2 +
                (1.25 * 1.25 + 1.25 * .001 + .001 * .001) * .75 / 3);
            CheckVolume("001", v);
        }

        public static void Cover()
        {
            Feature xy = XY();
            Stock(xy, "Кожух 125×80×26", 80, 26);
            Cut(xy, "Карман 115×70×23,5 R3", 23.5, s =>
            {
                s.CreateLine(.008, -.035, 0, .117, -.035, 0);
                s.CreateArc(.117, -.032, 0, .117, -.035, 0, .120, -.032, 0, 1);
                s.CreateLine(.120, -.032, 0, .120,  .032, 0);
                s.CreateArc(.117,  .032, 0, .120,  .032, 0, .117,  .035, 0, 1);
                s.CreateLine(.117,  .035, 0, .008,  .035, 0);
                s.CreateArc(.008,  .032, 0, .008,  .035, 0, .005,  .032, 0, 1);
                s.CreateLine(.005,  .032, 0, .005, -.032, 0);
                s.CreateArc(.008, -.032, 0, .005, -.032, 0, .008, -.035, 0, 1);
            });
            Cut(xy, "Выходное отверстие Ø24", 26, s => Bore(s, C, 0, 24));
            Cut(xy, "Крепление кожуха, 6 отв. Ø3,4", 26, s => ScrewGrid(s, 3.4));
            CheckVolume("002", 125 * 80 * 26 - (115 * 70 - (4 - pi) * 9) * 23.5
                - pi * 12 * 12 * 2.5 - 6 * pi * 1.7 * 1.7 * 26);
        }
    }
}
