using System;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;

// Every geometric length in this helper is in METRES.
// Creating temporary bodies does not change a document. InsertBody does.
public static class SwTempGeometry
{
    public const int Intersect = 15901;
    public const int Cut = 15902;
    public const int Add = 15903;

    public static double[] V(double x, double y, double z)
    {
        return new double[] { x, y, z };
    }

    public static double[] Sub(double[] a, double[] b)
    {
        return V(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
    }

    public static double Norm(double[] a)
    {
        return Math.Sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]);
    }

    public static double[] Unit(double[] a)
    {
        double n = Norm(a);
        if (n < 1e-12) throw new ArgumentException("Zero-length vector");
        return V(a[0] / n, a[1] / n, a[2] / n);
    }

    public static double[] Cross(double[] a, double[] b)
    {
        return V(a[1] * b[2] - a[2] * b[1],
                 a[2] * b[0] - a[0] * b[2],
                 a[0] * b[1] - a[1] * b[0]);
    }

    // faceCenter is the centre of the first end face. z is extrusion axis;
    // x and y explicitly control rectangular cross-section orientation.
    public static Body2 OrientedBox(Modeler modeler, MathUtility math,
        double[] faceCenter, double[] x, double[] y, double[] z,
        double width, double breadth, double length)
    {
        if (width <= 0 || breadth <= 0 || length <= 0)
            throw new ArgumentException("Box dimensions must be positive");
        Body2 body = modeler.CreateBodyFromBox3(new double[] {
            0, 0, 0, 0, 0, 1, width, breadth, length });
        if (body == null) throw new InvalidOperationException("CreateBodyFromBox3 failed");
        // SOLIDWORKS uses row vectors: first three rows are local X, Y, Z
        // expressed in world coordinates; translation occupies indices 9..11.
        MathTransform transform = (MathTransform)math.CreateTransform(new double[] {
            x[0], x[1], x[2],
            y[0], y[1], y[2],
            z[0], z[1], z[2],
            faceCenter[0], faceCenter[1], faceCenter[2],
            1, 0, 0, 0 });
        if (transform == null || !body.ApplyTransform(transform))
            throw new InvalidOperationException("ApplyTransform failed");
        return body;
    }

    // Outside envelope of a tube between end-centre points p and q.
    public static Body2 BoxBetween(Modeler modeler, MathUtility math,
        double[] p, double[] q, double width, double breadth)
    {
        double[] delta = Sub(q, p);
        double length = Norm(delta);
        double[] z = Unit(delta);
        double[] reference = Math.Abs(z[2]) < 0.99 ? V(0, 0, 1) : V(1, 0, 0);
        double[] x = Unit(Cross(reference, z));
        double[] y = Cross(z, x);
        return OrientedBox(modeler, math, p, x, y, z, width, breadth, length);
    }

    // Axis-aligned solid box specified by opposite corners.
    public static Body2 BoundsBox(Modeler modeler, double[] min, double[] max)
    {
        Body2 body = modeler.CreateBodyFromBox3(new double[] {
            (min[0] + max[0]) / 2, (min[1] + max[1]) / 2, min[2],
            0, 0, 1,
            max[0] - min[0], max[1] - min[1], max[2] - min[2] });
        if (body == null) throw new InvalidOperationException("BoundsBox failed");
        return body;
    }

    // Operations2 destroys its two argument temp bodies. ALWAYS pass copies.
    // Source bodies remain reusable even when bodies are disjoint.
    public static Body2[] Boolean(Body2 target, Body2 tool, int operation)
    {
        int error;
        Body2 targetCopy = (Body2)target.Copy();
        Body2 toolCopy = (Body2)tool.Copy();
        object result = targetCopy.Operations2(operation, toolCopy, out error);
        return DecodeResult(result, error, operation, target);
    }

    private static Body2[] DecodeResult(object result, int error, int operation, Body2 original)
    {
        if (result != null)
        {
            Array array = result as Array;
            if (array == null) throw new InvalidOperationException("Unexpected Boolean result type");
            List<Body2> bodies = new List<Body2>();
            foreach (object item in array)
                if (item != null) bodies.Add((Body2)item);
            return bodies.ToArray();
        }
        // Disjoint/no-intersection CUT leaves the original target unchanged.
        if (operation == Cut && (error == 5 || error == 1067) && original != null)
            return new Body2[] { (Body2)original.Copy() };
        // An empty intersection or a wholly removed target is legitimate.
        if (error == 0 || error == 6 || (operation == Intersect && (error == 5 || error == 1067)))
            return new Body2[0];
        throw new InvalidOperationException("Body Boolean failed: error=" + error);
    }

    public static Body2 Single(Body2[] result, string context)
    {
        if (result == null || result.Length != 1)
            throw new InvalidOperationException(context + ": expected one solid; actual=" +
                (result == null ? -1 : result.Length));
        return result[0];
    }

    public static Body2 TubeBetween(Modeler modeler, MathUtility math,
        double[] p, double[] q, double outside, double wall)
    {
        if (wall <= 0 || 2 * wall >= outside) throw new ArgumentException("Invalid wall");
        double[] delta = Sub(q, p);
        double length = Norm(delta);
        double[] z = Unit(delta);
        double[] reference = Math.Abs(z[2]) < 0.99 ? V(0, 0, 1) : V(1, 0, 0);
        double[] x = Unit(Cross(reference, z));
        double[] y = Cross(z, x);
        Body2 outer = OrientedBox(modeler, math, p, x, y, z, outside, outside, length);
        const double extension = 0.001;
        double[] innerStart = V(p[0] - extension * z[0],
            p[1] - extension * z[1], p[2] - extension * z[2]);
        Body2 inner = OrientedBox(modeler, math, innerStart, x, y, z,
            outside - 2 * wall, outside - 2 * wall, length + 2 * extension);
        return Single(Boolean(outer, inner, Cut), "Tube hollow cut");
    }

    public static Body2 Cylinder(Modeler modeler, double[] faceCenter,
        double[] direction, double radius, double length)
    {
        double[] d = Unit(direction);
        Body2 body = (Body2)modeler.CreateBodyFromCyl(new double[] {
            faceCenter[0], faceCenter[1], faceCenter[2], d[0], d[1], d[2], radius, length });
        if (body == null) throw new InvalidOperationException("CreateBodyFromCyl failed");
        return body;
    }

    // The only helper method that changes a document. Call after all cuts.
    public static Feature InsertBody(PartDoc part, Body2 body, string name)
    {
        Feature feature = (Feature)part.CreateFeatureFromBody3(body.Copy(), false, 2);
        if (feature == null) throw new InvalidOperationException("Insert body failed: " + name);
        feature.Name = name;
        return feature;
    }
}
