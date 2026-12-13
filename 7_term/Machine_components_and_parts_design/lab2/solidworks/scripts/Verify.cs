using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

public static class Lab2Verify
{
    public static string Check(string outputDir)
    {
        ISldWorks app=(ISldWorks)Marshal.GetActiveObject("SldWorks.Application");
        StringBuilder report=new StringBuilder();
        int failures=0;
        string[] names={"Ферма.SLDPRT","Общий_вид.SLDDRW","Центральный_узел.SLDDRW","Опоры.SLDDRW","Сравнение_вариантов.SLDDRW","Эпюры.SLDDRW"};
        foreach(string name in names) {
            string path=Path.Combine(outputDir,name);
            if(!File.Exists(path)) { report.AppendLine("MISSING "+name);failures++;continue; }
            app.CloseDoc(name);
            int errors=0,warnings=0;
            ModelDoc2 doc=app.OpenDoc6(path,name.EndsWith("SLDPRT")?1:3,1,"",ref errors,ref warnings);
            if(doc==null || errors!=0) { report.AppendLine("OPEN ERROR "+name+": "+errors);failures++;continue; }
            doc.ForceRebuild3(false);
            doc.SetUserPreferenceIntegerValue(263,5);
            doc.SetUserPreferenceIntegerValue(47,0);
            doc.SetUserPreferenceIntegerValue(49,1);
            report.AppendLine(name+" | bytes="+new FileInfo(path).Length+" | open_errors="+errors+" | open_warnings="+warnings);
            if(name.EndsWith("SLDPRT")) {
                PartDoc part=(PartDoc)doc;
                object[] bodies=(object[])part.GetBodies2(0,false);
                report.AppendLine("SOLID BODIES: "+bodies.Length);
                if(bodies.Length!=54) failures++;
                foreach(object item in bodies) {
                    Body2 body=(Body2)item;
                    int check=body.Check2();
                    double[] mass=(double[])body.GetMassProperties(7850);
                    if(check!=0 || mass[3]<=0) { report.AppendLine("INVALID BODY "+body.Name+": check="+check);failures++; }
                }
                // Check solid intersections on copies; touching faces are allowed.
                for(int i=0;i<bodies.Length;i++) for(int j=i+1;j<bodies.Length;j++) {
                    Body2 a=(Body2)bodies[i],b=(Body2)bodies[j];
                    double[] x=(double[])a.GetBodyBox(),y=(double[])b.GetBodyBox();
                    bool overlap=true;
                    for(int k=0;k<3;k++) if(Math.Min(x[k+3],y[k+3])-Math.Max(x[k],y[k])<1e-7) overlap=false;
                    if(!overlap) continue;
                    int booleanError=0;
                    object result=((Body2)a.Copy()).Operations2(15901,b.Copy(),out booleanError);
                    if(result==null) continue;
                    double volume=0;
                    foreach(object common in (Array)result) volume+=((double[])((Body2)common).GetMassProperties(1))[3];
                    if(volume>1e-11) { report.AppendLine("INTERSECTION "+a.Name+" / "+b.Name+": "+(volume*1e9).ToString("F4")+" mm3");failures++; }
                }
            } else {
                DrawingDoc drawing=(DrawingDoc)doc;
                int viewCount=drawing.GetViewCount();
                report.AppendLine("VIEWS: "+viewCount);
                if(viewCount<1) failures++;
                object[] sheets=(object[])drawing.GetViews();
                foreach(object sheetViews in sheets) {
                    Array views=(Array)sheetViews;
                    // The first item is the sheet view, not a model view.
                    for(int i=1;i<views.Length;i++) {
                        SolidWorks.Interop.sldworks.View view=(SolidWorks.Interop.sldworks.View)views.GetValue(i);
                        double[] box=(double[])view.GetOutline();
                        if(box!=null && box.Length>=4 && (box[2]-box[0]<1e-8 || box[3]-box[1]<1e-8))
                            report.AppendLine("NOTICE zero-size view: "+view.GetName2());
                    }
                }
                doc.ViewZoomtofit2();
                string preview=Path.Combine(outputDir,"previews",Path.GetFileNameWithoutExtension(name)+".pdf");
                errors=0;warnings=0;
                if(!doc.Extension.SaveAs(preview,0,1,null,ref errors,ref warnings) || errors!=0) {
                    report.AppendLine("PREVIEW EXPORT ERROR "+name+": "+errors);failures++;
                }
            }
            errors=0;warnings=0;
            if(!doc.Extension.SaveAs(path,0,1,null,ref errors,ref warnings) || errors!=0) { report.AppendLine("SAVE ERROR "+name+": "+errors);failures++; }
        }
        report.AppendLine("FAILURES: "+failures);
        string text=report.ToString();
        File.WriteAllText(Path.Combine(outputDir,"scripts","verification.log"),text,Encoding.UTF8);
        Console.WriteLine(text);
        return "Verified 6 native files; failures="+failures;
    }
}
