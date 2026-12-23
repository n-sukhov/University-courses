using System;
using SolidWorks.Interop.sldworks;

public static partial class Reducer
{
    // Local Z is the shaft axis. All input dimensions are in mm.
    static Feature ClutchSketch(bool transverse, Action<SketchManager, Sketch> draw)
    {
        Feature plane=(Feature)doc.FirstFeature();
        int skip=transverse ? 1 : 0;
        while(plane!=null) {
            if(plane.GetTypeName2()=="RefPlane" && skip--==0) break;
            plane=(Feature)plane.GetNextFeature();
        }
        doc.ClearSelection2(true);
        if(plane==null || !plane.Select2(false,0)) throw new Exception("Clutch sketch plane");
        SketchManager sm=doc.SketchManager;
        sm.InsertSketch(true);
        Sketch sk=sm.ActiveSketch;
        bool db=sm.AddToDB, show=sm.DisplayWhenAdded;
        sm.AddToDB=true;
        sm.DisplayWhenAdded=false;
        try{draw(sm,sk);}
        finally{
            sm.DisplayWhenAdded=show;
            sm.AddToDB=db;
            sm.InsertSketch(true);
        }
        doc.ClearSelection2(true);
        Feature profile=(Feature)sk;
        if(!profile.Select2(false,0)) throw new Exception("Clutch sketch selection");
        return profile;
    }

    static void ClutchContour(SketchManager sm,double radius)
    {
        if(radius==0) return;
        if(radius>0) {
            if(sm.CreateCircleByRadius(0,0,0,radius/1000)==null)
                throw new Exception("Clutch sketch circle");
            return;
        }
        // D10 with two opposed flats 8 mm across. The shaft and the disc
        // use the same sketch contour, oriented along X in both parts.
        if(sm.CreateArc(0,0,0,.003,-.004,0,.003,.004,0,1)==null ||
           sm.CreateLine(.003,.004,0,-.003,.004,0)==null ||
           sm.CreateArc(0,0,0,-.003,.004,0,-.003,-.004,0,1)==null ||
           sm.CreateLine(-.003,-.004,0,.003,-.004,0)==null)
            throw new Exception("Clutch flats sketch");
    }

    static void ClutchBoss(string name,double start,double end,double outer,double inner,bool dog=false)
    {
        ClutchSketch(false,delegate(SketchManager sm,Sketch sketch){
            ClutchContour(sm,outer);
            ClutchContour(sm,inner);
            if(dog && (sm.CreateCircleByRadius(-.010,0,0,.002)==null ||
                       sm.CreateCircleByRadius( .010,0,0,.002)==null))
                throw new Exception("Drive pin holes");
        });
        Feature boss=doc.FeatureManager.FeatureExtrusion2(true,false,end<start,0,0,
            Math.Abs(end-start)/1000,0,false,false,false,false,0,0,false,false,false,false,
            true,true,true,start==0?0:3,Math.Abs(start)/1000,start<0);
        if(boss==null) throw new Exception("Clutch boss: "+name);
        boss.Name=name;
    }

    static void ClutchDrill(double z)
    {
        ClutchSketch(true,delegate(SketchManager sm,Sketch sk){
            double[] tr=(double[])sk.ModelToSketchTransform.ArrayData;
            if(Math.Abs(tr[5])<.99999) throw new Exception("Expected XZ sketch plane");
            if(sm.CreateCircleByRadius(tr[6]*z/1000+tr[9], tr[7]*z/1000+tr[10],0,.001)==null)
                throw new Exception("Cross hole sketch");
        });
        // Blind cut in both directions from XZ, clearing both halves of the hub.
        Feature cut=doc.FeatureManager.FeatureCut3(false,false,false,0,0,.020,.020,
            false,false,false,false,0,0,false,false,false,false,false,true,true,false,
            false,false,0,0,false);
        if(cut==null) throw new Exception("Cross drill failed at Z="+z);
        cut.Name="Отверстие под штифт 2 H7";
    }

    static Body2 ClutchBody()
    {
        Array bodies=(Array)part.GetBodies2(0,false);
        if(bodies==null || bodies.Length!=1) throw new Exception("Expected a single clutch body");
        return (Body2)bodies.GetValue(0);
    }

    // Select physical edges independently of the current view and localization.
    // Each triplet is (X of centre, Z of centre, radius), Y=0 for all these edges.
    static void ClutchRound(bool fillet,double size,params double[] xyz)
    {
        doc.ClearSelection2(true);
        int count=0;
        foreach(Edge edge in (Array)ClutchBody().GetEdges()) {
            Curve curve=(Curve)edge.GetCurve();
            if(curve==null || !curve.IsCircle()) continue;
            double[] p=(double[])curve.CircleParams;
            for(int j=0;j<xyz.Length;j+=3) {
                if(Math.Abs(p[0]*1000-xyz[j])<1e-5 && Math.Abs(p[1])<1e-8 &&
                   Math.Abs(p[2]*1000-xyz[j+1])<1e-5 && Math.Abs(p[6]*1000-xyz[j+2])<1e-5) {
                    if(((Entity)edge).Select4(true,null)) count++;
                    break;
                }
            }
        }
        if(count*3!=xyz.Length) throw new Exception("Clutch circular edge count "+count+" at Z="+xyz[1]);
        if(fillet) {
            if(doc.FeatureManager.FeatureFillet3(2,size/1000,0,0,0,0,0,null,null,null,null,null,null,null)==null)
                throw new Exception("Root radii of the thread relief");
        } else if(doc.FeatureManager.InsertFeatureChamfer(0,1,size/1000,Math.PI/4,0,0,0,0)==null)
            throw new Exception("Clutch chamfer at Z="+xyz[1]);
        doc.ClearSelection2(true);
    }

    static void Clutch(int pos)
    {
        switch(pos) {
        case 6:
            ClutchBoss("Опорный бурт",0,8,6,0);
            ClutchBoss("Шейка 8 k6",0,-16,4,0);
            ClutchBoss("Фланец",8,11.2,18,0);
            ClutchBoss("Поясок трения",11.2,11.5,18,10);
            ClutchBoss("Шейка 10 g6",11.2,17.3,5,0);
            ClutchBoss("Лыски 8 h6",17.3,22,-1,0);
            ClutchBoss("Проточка 6,5",22,23.5,3.25,0);
            ClutchBoss("М8х1-6g по наружному диаметру",23.5,53,4,0);
            ClutchRound(false,.6,0,53,4);
            ClutchBoss("Хвостовик 6,8 h6",53,61,3.4,0);
            ClutchRound(false,.3,0,-16,4, 0,61,3.4);
            ClutchRound(true,.2,0,22,3.25, 0,23.5,3.25);
            ClutchDrill(57);
            break;
        case 7:
            ClutchBoss("Диск с профильным отверстием",.3,4.5,18,-1);
            ClutchBoss("Поясок трения",0,.3,18,10);
            ClutchBoss("Буртик под пружину",4.5,6,7.4,5.1);
            break;
        case 9:
            ClutchBoss("Буртик под пружину",0,1.5,7.4,4.2);
            ClutchBoss("Опорная шайба",1.5,3.5,11,4.2);
            break;
        case 10:
            ClutchBoss("Ступица с отверстиями под пальцы",0,8,14,3.4,true);
            ClutchRound(false,.2,0,0,3.4, 10,0,2, -10,0,2);
            ClutchDrill(4);
            break;
        default: throw new ArgumentOutOfRangeException("pos");
        }
        ClutchBody();
    }
}
