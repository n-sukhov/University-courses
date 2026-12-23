using System;
using SolidWorks.Interop.sldworks;
using G=SwTempGeometry;

public static partial class Reducer
{
    // Габаритные модели покупных и стандартных изделий. Размеры в миллиметрах.
    static double[] Pt(double x,double y,double z){return G.V(x*.001,y*.001,z*.001);}
    static Body2 Block(double x,double y,double z,double u,double v,double h){
        return G.BoundsBox(modeler,Pt(x,y,z),Pt(u,v,h));
    }
    static Body2 Rod(double d,double a,double b,double x=0,double y=0){
        return G.Cylinder(modeler,Pt(x,y,a),G.V(0,0,1),d*.0005,(b-a)*.001);
    }
    static Body2 Cone(double d1,double d2,double a,double b){
        Body2 body=(Body2)modeler.CreateBodyFromCone(new double[]{0,0,a*.001,0,0,1,d1*.0005,d2*.0005,(b-a)*.001});
        if(body==null)throw new Exception("Cone");
        return body;
    }
    static Body2 Union(Body2 a,Body2 b){return G.Single(G.Boolean(a,b,G.Add),"Union");}
    static Body2 Sub(Body2 a,Body2 b){return G.Single(G.Boolean(a,b,G.Cut),"Cut");}
    static Body2 Hexagon(double across,double a,double b){
        Body2 hex=Rod(across*1.18,a,b);
        for(int i=0;i<6;i++){
            double t=i*Math.PI/3, c=Math.Cos(t),s=Math.Sin(t);
            Body2 tool=G.OrientedBox(modeler,math,Pt(c*across,s*across,a-1),G.V(c,s,0),G.V(-s,c,0),
                G.V(0,0,1),across*.001,across*.002,(b-a+2)*.001);
            hex=Sub(hex,tool);
        }
        return hex;
    }
    static void Piece(Body2 b,string name, double r=0,double g=0,double blue=0){
        Feature f=G.InsertBody(part,b,name);
        if(r>0) f.SetMaterialPropertyValues2(new double[]{r,g,blue,.40,.74,.36,.29,0,0},2,null);
    }
    static void Hardware(int n){
        Body2 b;
        switch(n){
            case 12:
                b=Union(Rod(2,0,4.9),Cone(2,4.2,4.9,6));
                b=Sub(b,Block(-.23,-1.13,5.33,.23,1.13,6.2));
                b=Sub(b,Block(-1.13,-.23,5.33,1.13,.23,6.2));
                Piece(b,"М2 с крестообразным шлицем"); break;
            case 13:
                b=Union(Rod(3,0,35),Rod(5.5,35,37.8));
                b=Union(b,Cone(5.5,5.1,37.8,38));
                Piece(Sub(b,Hexagon(2.5,36.5,39)),"М3 с гнездом под ключ 2,5"); break;
            case 14:
                b=Union(Cone(12.8,15.2,0,.72),Rod(15.2,.72,6.08));
                b=Union(b,Cone(15.2,12.8,6.08,6.8));
                b=G.Single(G.Boolean(b,Hexagon(13,-1,8),G.Intersect),"Nut");
                Piece(Sub(b,Rod(8,-1,8)),"М8×1 под ключ 13");break;
            case 15:
                b=Union(Union(Cone(1.6,2,-13.8,-13.6),Rod(2,-13.6,13.6)),Cone(2,1.6,13.6,13.8));
                b.ApplyTransform((MathTransform)math.CreateTransform(new double[]{1,0,0,0,0,-1,0,1,0,0,0,0,1,0,0,0}));
                Piece(b,"Штифт после подгонки до 27,6");break;
            case 16:
                Piece(Union(Union(Cone(3.2,4,0,.4),Rod(4,.4,15.6)),Cone(4,3.2,15.6,16)),"Палец 4×16");break;
            case 17: case 18:
                double h=(n==17?6:7),di=(n==17?6:8),D=(n==17?19:22);
                Piece(Sub(Rod(D,0,h),Rod(D-3,-1,h+1)),"Наружное кольцо");
                Piece(Sub(Rod(di+3.5,0,h),Rod(di,-1,h+1)),"Внутреннее кольцо");
                Piece(Sub(Rod(D-3.05,.24,h-.24),Rod(di+3.55,-1,h+1)),"Закрытая полость 2Z",.32,.39,.45);break;
            case 19:
                Piece(Rod(25,-56.5,-9),"Корпус привода",.15,.28,.43);
                b=Union(Rod(25,-9,-4),Rod(10,-4,-2.9));
                b=Union(b,Rod(4.8,-2.9,-1.1));
                for(int i=0;i<3;i++){
                    double t=(.5+i*2.0/3)*Math.PI;
                    b=Sub(b,Rod(2,-7,-3,8.5*Math.Cos(t),8.5*Math.Sin(t)));
                }
                Piece(b,"Фланец и центрирующий поясок",.62,.69,.76);
                Piece(Rod(3,-1.1,8.8),"Рабочий конец вала",.66,.71,.78);
                b=Union(Union(Rod(25,-58.5,-56.5),Rod(8,-59.85,-58.5)),Rod(5,-61.2,-59.85));
                Piece(b,"Торцевая крышка",.26,.29,.35);
                Piece(Rod(3,-74.2,-61.2),"Задний конец вала",.66,.71,.78);
                foreach(int j in new int[]{-1,1}){
                    b=Block(8*j-.7,-.2,-67.2,8*j+.7,.2,-58.5);
                    b=Sub(b,G.Cylinder(modeler,Pt(8*j,-1,-65),G.V(0,1,0),.0004,.002));
                    Piece(b,"Вывод "+(j==1?"А":"Б"),.84,.59,.26);
                }
                break;
        }
    }
}
