using System;
using SolidWorks.Interop.sldworks;

public static partial class Reducer
{
    // All lengths in GearShape and GP are in millimetres. Z=0 at the
    // underside of the teeth. Pinions point along X, wheels face a gap.
    struct GP
    {
        public double x, y;
        public GP(double X,double Y){ x=X; y=Y; }
        public static GP Polar(double r,double a){return new GP(r*Math.Cos(a),r*Math.Sin(a));}
    }

    class GearShape
    {
        public int z, n;
        public double rb, rf, ra, pitch, phase, bore, width, sigma, t0, t1;
        public double fillet, stem, beta;

        public GearShape(int pos)
        {
            double m, x, e;
            switch(pos)
            {
                // e is the midpoint of the cutter displacement tolerance.
                case 3:  m=.5; z=28;  bore=3;  e=.034;  break;
                case 4:  m=.5; z=70;  bore=6;  e=.041;  break;
                case 11: m=.3; z=28;  bore=0;  e=.030;  break;
                case 5:  m=.3; z=224; bore=10; e=.0485; break;
                default: throw new ArgumentOutOfRangeException("pos");
            }
            width=pos==11 ? 7 : 6;
            pitch=2*Math.PI/z;
            phase=z==28 ? 0 : pitch/2;
            double a=Math.PI/9, r=m*z/2;
            x=m==.5 ? .18486771683647732 : 0;
            double dy=m==.5 ? 2*x-.18/m : 0;
            rb=r*Math.Cos(a);
            ra=r+m*(1+x-dy);
            rf=r-m*((m==.5 ? 1.35 : 1.4)-x);
            sigma=(Math.PI/2+2*(x-e/m)*Math.Tan(a))/z+Math.Tan(a)-a;
            t1=Math.Sqrt(ra*ra-rb*rb)/rb;
            // The root blend touches the root circle and either the involute
            // or its radial continuation below the base circle.
            fillet=.20*m;
            double rc=rf+fillet;
            t0=(Math.Sqrt(Math.Max(0,rc*rc-rb*rb))-fillet)/rb;
            if(t0<=0) {
                t0=0;
                stem=Math.Sqrt(rc*rc-fillet*fillet);
            } else stem=rb*Math.Sqrt(1+t0*t0);
            double ap=Math.Atan(t0);
            beta=Half(t0)+Math.Atan2(fillet*Math.Cos(ap),stem+fillet*Math.Sin(ap));
            if(beta>=pitch/2 || Half(t1)<=0) throw new Exception("Invalid tooth width");
            n=z==28 ? 5 : (z==70 ? 3 : 2);
        }
        public double Half(double t){return sigma-(t-Math.Atan(t));}
        GP Flank(double th,int side,double t)
        {return GP.Polar(rb*Math.Sqrt(1+t*t),th+side*Half(t));}

        static void Arc(SketchManager s,GP c,GP a,GP b,int dir)
        {
            if(s.CreateArc(c.x/1000,c.y/1000,0,a.x/1000,a.y/1000,0,
                       b.x/1000,b.y/1000,0,(short)dir)==null)
                throw new Exception("Gear sketch arc failed");
        }
        static void Interpolate(SketchManager s,GP a,GP mid,GP b)
        {
            double x=mid.x-a.x,y=mid.y-a.y,u=b.x-a.x,v=b.y-a.y;
            double d=2*(x*v-y*u),k=x*x+y*y,l=u*u+v*v;
            GP c=new GP(a.x+(k*v-l*y)/d,a.y+(l*x-k*u)/d);
            Arc(s,c,a,b,d>0?1:-1);
        }
        public void Trace(SketchManager s)
        {
            GP origin=new GP(0,0);
            for(int j=0;j<z;j++)
            {
                double th=phase+j*pitch;
                foreach(int side in new int[]{-1,1})
                {
                    GP c=GP.Polar(rf+fillet,th+side*beta);
                    GP f=GP.Polar(rf,th+side*beta);
                    GP end=GP.Polar(stem,th+side*Half(t0));
                    GP start=Flank(th,side,t0);
                    Arc(s,c,f,end,side);
                    if(t0==0 && s.CreateLine(end.x/1000,end.y/1000,0,
                           start.x/1000,start.y/1000,0)==null)
                        throw new Exception("Gear root extension failed");
                    for(int i=0;i<n;i++)
                    {
                        double t=t0+(t1-t0)*(i+1)/n;
                        GP next=Flank(th,side,t);
                        GP mid=Flank(th,side,t0+(t1-t0)*(i+.5)/n);
                        Interpolate(s,start,mid,next);
                        start=next;
                    }
                }
                Arc(s,origin,Flank(th,-1,t1),Flank(th,1,t1),1);
                Arc(s,origin,GP.Polar(rf,th+beta),GP.Polar(rf,phase+((j+1)%z)*pitch-beta),1);
            }
        }
    }

    static void GearBoss(Feature plane,GearShape g,int pos,bool shaft)
    {
        SketchManager s=doc.SketchManager;
        doc.ClearSelection2(true);
        if(!plane.Select2(false,0)) throw new Exception("XY plane selection failed");
        s.InsertSketch(true);
        Feature sk=(Feature)s.ActiveSketch;
        bool db=s.AddToDB,show=s.DisplayWhenAdded;
        s.AddToDB=true;
        s.DisplayWhenAdded=false;
        try
        {
            if(!shaft) g.Trace(s);
            double dia=shaft?6:g.bore;
            if(dia>0 && s.CreateCircleByRadius(0,0,0,dia/2000)==null)
                throw new Exception("Gear centre circle failed");
            if(pos==5)
                for(int i=0;i<6;i++)
                {
                    double a=i*Math.PI/3;
                    if(s.CreateCircleByRadius(.025*Math.Cos(a),.025*Math.Sin(a),0,.005)==null)
                        throw new Exception("Wheel hole failed");
                }
        }
        finally
        {
            s.DisplayWhenAdded=show; s.AddToDB=db;
            s.InsertSketch(true);
        }
        doc.ClearSelection2(true);
        if(!sk.Select2(false,0)) throw new Exception("Gear profile selection failed");
        Feature boss=doc.FeatureManager.FeatureExtrusion2(true,false,shaft,0,0,
            shaft?.027:g.width/1000,0,false,false,false,false,0,0,false,false,false,false,
            true,true,true,0,0,false);
        if(boss==null) throw new Exception("Gear extrusion failed: "+pos);
        boss.Name=shaft ? "Шейка 6x27" : "Венец z"+g.z;
    }

    static void GearChamfer(double radius,double z1,double z2,double size)
    {
        doc.ClearSelection2(true);
        // Restrict the search to the two circular edges, even on a 224-tooth wheel.
        int count=0;
        foreach(double h in z1==z2 ? new double[]{z1} : new double[]{z1,z2})
        {
            double a=.58;
            if(doc.Extension.SelectByID2("","EDGE",radius*Math.Cos(a)/1000,
                radius*Math.Sin(a)/1000,h/1000,true,0,null,0)) count++;
        }
        if(count!=(z1==z2?1:2))
        {
            doc.ClearSelection2(true);
            count=0;
            Body2 body=(Body2)((Array)part.GetBodies2(0,false)).GetValue(0);
            foreach(Edge ed in (Array)body.GetEdges())
            {
                Curve cv=(Curve)ed.GetCurve();
                if(cv==null || !cv.IsCircle()) continue;
                double[] p=(double[])cv.CircleParams;
                if(Math.Abs(p[6]*1000-radius)<1e-5 && Math.Abs(p[0])+Math.Abs(p[1])<1e-8
                   && Math.Min(Math.Abs(p[2]*1000-z1),Math.Abs(p[2]*1000-z2))<1e-5
                   && ((Entity)ed).Select4(true,null)) count++;
                if(count==(z1==z2?1:2)) break;
            }
        }
        if(count!=(z1==z2?1:2) ||
            doc.FeatureManager.InsertFeatureChamfer(0,1,size/1000,Math.PI/4,0,0,0,0)==null)
            throw new Exception("Gear chamfer failed, z="+z1);
        doc.ClearSelection2(true);
    }

    static void Gear(int pos)
    {
        GearShape g=new GearShape(pos);
        Feature xy=(Feature)doc.FirstFeature();
        while(xy!=null && xy.GetTypeName2()!="RefPlane") xy=(Feature)xy.GetNextFeature();
        if(xy==null) throw new Exception("Missing Front plane");
        GearBoss(xy,g,pos,false);
        if(pos==11)
        {
            GearBoss(xy,g,pos,true);
            GearChamfer(3,-27,-27,.3);
            GearChamfer(3,0,0,.2);
        }
        else GearChamfer(g.bore/2,0,g.width,.2);
        Array solids=(Array)part.GetBodies2(0,false);
        if(solids==null || solids.Length!=1) throw new Exception("Expected a single gear body");
    }
}
