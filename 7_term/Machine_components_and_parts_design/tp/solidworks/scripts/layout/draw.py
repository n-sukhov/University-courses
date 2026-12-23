"""ЕСКД. Лист в миллиметрах, начало в левом нижнем углу.

Геометрия в PDF и DXF задаётся в размерах бумаги. Поле scale заполняет
основную надпись; фактический масштаб каждой проекции задаёт её автор.
В DXF размеры и выноски состоят из редактируемых примитивов.
"""
from io import BytesIO
from math import cos, sin, radians, hypot, sqrt, ceil
import os
from pathlib import Path
import warnings

os.environ.setdefault("XDG_CACHE_HOME", str(Path(__file__).resolve().parents[1]/"tmp"/"cache"))
import ezdxf
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

_FILE = Path(os.environ.get("GOST_FONT", "C:/Windows/Fonts/GOST_BU.ttf"))
_FONT = TTFont("GOST-B", str(_FILE))
pdfmetrics.registerFont(_FONT)
_EM = 1000 / _FONT.face.capHeight
_FORMATS = {"A4": (210,297), "A3": (420,297), "A2": (594,420),
            "A1": (841,594), "A0": (1189,841)}
# Порядок в словаре задаёт слои DXF. Толщина на бумаге в мм.
_STYLE = {"main": (.70, ()), "thin": (.25, ()),
          "dash": (.25, (4,1.5)), "axis": (.25, (12,2.2,.5,2.2)),
          "thick": (1., ()), "hatch": (.25, ()), "text": (.25, ()),
          "frame": (.7, ()), "grid": (.25, ()), "dim": (.25, ())}


class Sheet:
    def __init__(self, fmt='A3', code='КУДМ.38.001', name='Название',
                 scale='2:1', material='', mass='', page=1, pages=1,
                 frame=True):
        self.fmt = fmt.upper().replace("А", "A")
        self.w, self.h = _FORMATS[self.fmt]
        self.W, self.H = self.w, self.h
        self.code, self.name = str(code), str(name)
        self.scale, self.material, self.mass = str(scale), str(material), str(mass)
        self.page, self.pages = int(page), int(pages)
        self._buf = BytesIO()
        self.c = Canvas(self._buf, pagesize=(self.w*mm,self.h*mm), pageCompression=1,
                        initialFontName="GOST-B", invariant=True)
        self.c.setTitle((self.code+"   "+self.name).replace("\n"," "))
        self.c.setAuthor("Сухов Николай Михайлович")
        self.c.setSubject("ИТМО • Конструирование узлов и деталей машин")
        self.c.scale(mm,mm)
        self.c.setLineCap(0)
        self.c.setLineJoin(0)
        self.doc = ezdxf.new('R2010',units=ezdxf.units.MM)
        self.doc.header['$MEASUREMENT'] = 1
        self.doc.header['$LWDISPLAY'] = 1
        self.msp = self.doc.modelspace()
        self.msp.dxf.extmin = (0,0,0)
        self.msp.dxf.extmax = (self.w,self.h,0)
        self.doc.header['$EXTMIN'] = (0,0,0)
        self.doc.header['$EXTMAX'] = (self.w,self.h,0)
        self.msp.reset_limits((0,0),(self.w,self.h))
        self.doc.set_modelspace_vport(height=self.h*1.1,center=(self.w/2,self.h/2))
        fontstyle = self.doc.styles.add('GOST_BU', font=_FILE.name)
        fontstyle.set_extended_font_data(_FONT.face.familyName.decode('utf-8'))
        for key,(lw,pattern) in _STYLE.items():
            lt = "Continuous"
            if pattern:
                lt = key.upper()
                self.doc.linetypes.add(lt,pattern=[sum(pattern)]+
                                       [v*(-1)**i for i,v in enumerate(pattern)])
            self.doc.layers.add(key.upper(), color=7, linetype=lt,
                                lineweight=round(100*lw))
        self._style = None
        self._framing = bool(frame)
        if frame:
            self._frame("1" if frame is True else str(frame).lower().replace("а","a"))
        self._framing = False

    def save(self,base):
        """Сохранить лист в base.pdf и base.dxf, не отбрасывая точки в обозначении."""
        base = Path(base)
        base.parent.mkdir(parents=True,exist_ok=True)
        self.c.showPage()
        self.c.save()
        Path(str(base)+'.pdf').write_bytes(self._buf.getvalue())
        self.doc.saveas(str(base)+'.dxf')

    def _pen(self,style):
        if self._framing:
            style = {'main':'frame','thin':'grid'}.get(style,style)
        if self._style!=style:
            self._style = style
            lw,dash = _STYLE[style]
            self.c.setLineWidth(lw)
            self.c.setDash(list(dash))
        return {"layer":style.upper()}

    def line(self,x1,y1,x2,y2,style='main'):
        length = hypot(x1-x2,y1-y2)
        if length<1e-7: return
        if style=='axis':
            # Штрихи по концам линии и в середине, где пересекаются оси.
            # У малых окружностей используется сплошная тонкая осевая.
            if length<19:
                return self.line(x1,y1,x2,y2,'thin')
            count = max(1,round(length/32))
            pitch = length/(count*2)
            gap,dot = min(2.2,pitch*.18),.45
            def segment(u,v):
                def pt(t): return x1+(x2-x1)*t/length,y1+(y2-y1)*t/length
                d = self._pen('thin')
                a,b = pt(u),pt(v)
                self.c.line(*a,*b)
                self.msp.add_line(a,b,dxfattribs={'layer':'AXIS','linetype':'Continuous'})
            last = 0
            for i in range(count*2):
                m = (i+.5)*pitch
                segment(last,m-dot/2-gap)
                segment(m-dot/2,m+dot/2)
                last = m+dot/2+gap
            segment(last,length)
            return
        d = self._pen(style)
        self.c.line(x1,y1,x2,y2)
        self.msp.add_line((x1,y1),(x2,y2),dxfattribs=d)

    def rect(self,x,y,w,h,style='main'):
        self.poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],style,True)

    def poly(self,points,style='main',close=False):
        pts = list(points)
        if len(pts)<2: return
        d = self._pen(style)
        p = self.c.beginPath()
        p.moveTo(*pts[0])
        for pt in pts[1:]: p.lineTo(*pt)
        if close: p.close()
        self.c.drawPath(p)
        self.msp.add_lwpolyline(pts, close=close,dxfattribs=d)

    def circle(self,x,y,r,style='main'):
        d = self._pen(style)
        self.c.circle(x,y,r)
        self.msp.add_circle((x,y),r,dxfattribs=d)

    def arc(self,x,y,r,a1,a2,style='main'):
        span = (a2-a1)%360
        if span==0: return self.circle(x,y,r,style)
        d = self._pen(style)
        self.c.arc(x-r,y-r,x+r,y+r,a1,span)
        self.msp.add_arc((x,y),r,a1,a2,dxfattribs=d)

    @staticmethod
    def width(txt,h=3.5):
        return max(pdfmetrics.stringWidth(t,"GOST-B",h*_EM)
                   for t in str(txt).split('\n'))

    def requirements(self,items,top,step=6.5,bottom=67,left=None,width=179):
        """ГОСТ Р 2.316–2023, разд. 6. Переносы без уменьшения шрифта."""
        left=self.w-187 if left is None else left
        lines=[]
        for i,txt in enumerate(items,1):
            indent=5
            row=str(i)+'.'
            for word in txt.split():
                trial=row+' '+word
                if self.width(trial,3.5)>width-indent:
                    lines.append((indent,row))
                    indent,row=0,word
                else:row=trial
            lines.append((indent,row))
        y=bottom+step*(len(lines)-1)
        if y>top:raise ValueError((self.code,len(lines),top,y))
        for dx,row in lines:
            assert self.width(row,3.5)<=width-dx
            self.text(left+dx,y,row,3.5,'left')
            y-=step

    def fit(self,x,y,txt,w,h=3.5,align='center',angle=0):
        tw = self.width(txt,h)
        # ГОСТ 2.304–81, п. 2.2. Не применять произвольное сжатие текста.
        sizes=(40,28,20,14,10,7,5,3.5,2.5,1.8)
        size=next((q for q in sizes if q<=h+1e-6 and tw*q/h<=w+1e-5),None)
        if size is None: raise ValueError(f'Текст выходит за пределы графы {w}: {txt}')
        self.text(x,y,txt,size,align,angle)

    def text(self,x,y,txt,h=3.5,align='center',angle=0):
        """Высота прописной буквы h. Точка привязки по центру высоты текста."""
        if txt is None or str(txt)=="": return
        rows = str(txt).split('\n')
        ca,sa = cos(radians(angle)),sin(radians(angle))
        adj = {'center':-.5, 'left':0, 'right':-1}[align]
        self.c.saveState()
        self.c.translate(x,y)
        self.c.rotate(angle)
        self.c.setFont("GOST-B",h*_EM)
        for i,row in enumerate(rows):
            if not row: continue
            missing = set(ch for ch in row if ord(ch) not in _FONT.face.charWidths)
            if missing: warnings.warn(f"{self.code}: нет глифов {missing} в {row}")
            dx = adj*self.width(row,h)
            dy = ((len(rows)-1)/2-i)*1.65*h-h/2
            self.c.drawString(dx,dy,row)
            self.msp.add_text(row,height=h,rotation=angle,
                dxfattribs={"style":"GOST_BU","layer":"TEXT",
                            "insert":(x+dx*ca-dy*sa,y+dx*sa+dy*ca)})
        self.c.restoreState()

    def arrow(self,x,y,angle,length=3.5,width=1):
        """Заполненная стрелка. Угол в градусах направлен к её кончику (x,y)."""
        ca,sa = cos(radians(angle)),sin(radians(angle))
        a,b = x-length*ca,y-length*sa
        pt1,pt2 = (a+width*sa/2,b-width*ca/2),(a-width*sa/2,b+width*ca/2)
        p = self.c.beginPath()
        p.moveTo(x,y)
        p.lineTo(*pt1)
        p.lineTo(*pt2)
        p.close()
        self.c.drawPath(p,fill=1,stroke=0)
        self.msp.add_solid([(x,y),pt1,pt2],dxfattribs={'layer':'DIM'})

    def dot(self,x,y,r=.85):
        self.c.circle(x,y,r,fill=1,stroke=0)
        self.msp.add_lwpolyline([(x-r/2,y,1),(x+r/2,y,1)],format='xyb',
                   close=True,dxfattribs={'layer':'DIM','const_width':r})

    # ГОСТ 2.307, п. 6.4. Числовое отклонение в скобках
    # над или под основной строкой. Нулевое отклонение опущено.
    fit_limits={'⌀15,175 h9':'–0,043','⌀36,175 h9':'–0,062',
                '⌀67,800 h9':'–0,074','⌀6,8 h6':'–0,009',
                '⌀6,8 H7':'+0,015','⌀6,5 h11':'–0,090',
                '⌀14,8 h11':'–0,110','⌀10,2 H11':'+0,110',
                '⌀8,4 H13':'+0,220'}

    def numwidth(self,txt,h):
        dev=self.fit_limits.get(txt)
        return self.width(txt,h)+(self.width(' ( )',h)+self.width(dev,2.5) if dev else 0)

    def dimtext(self,x,y,txt,h,angle=0):
        dev=self.fit_limits.get(txt)
        if dev is None:
            self.text(x,y,txt,h,angle=angle)
            return
        def at(t,d=0):
            return (x-d,y+t) if angle==90 else (x+t,y+d)
        t=-self.numwidth(txt,h)/2
        self.text(*at(t),txt+' (',h,'left',angle)
        t+=self.width(txt+' (',h)+.55
        self.text(*at(t,1.2 if dev[0]=='+' else -1.2),dev,2.5,'left',angle)
        self.text(*at(t+self.width(dev,2.5)+.55),')',h,'left',angle)

    def dimx(self,x1,x2,yref,y,txt,side=1,h=3.5):
        self._dim(x1,x2,yref,y,txt,side,h,False)

    def dimy(self,y1,y2,xref,x,txt,side=1,h=3.5):
        self._dim(y1,y2,xref,x,txt,side,h,True)

    def _dim(self,a,b,ref,pos,txt,side,h,vertical):
        # Для разнесённых начальных точек выносных линий ref может быть парой.
        ra,rb = ref if isinstance(ref,(tuple,list)) else (ref,ref)
        if a>b: a,b,ra,rb = b,a,rb,ra
        def xy(u,v): return (v,u) if vertical else (u,v)
        for at,r in [(a,ra),(b,rb)]:
            if r is None: continue
            direction = 1 if pos>r else -1
            self.line(*xy(at,r),*xy(at,pos+direction*2),'dim')
        tw = self.numwidth(txt,h)
        outside = b-a<9
        inner = b-a>=tw+(2.2 if outside else 4)
        if not inner: outside = True
        lo,hi = (a-5,b+5) if outside else (a,b)
        t = (a+b)/2
        if not inner:
            if side<0:
                t,lo = a-4.3-tw/2,a-5.3-tw
            else:
                t,hi = b+4.3+tw/2,b+5.3+tw
        self.line(*xy(lo,pos),*xy(hi,pos),'dim')
        angle = 90 if vertical else 0
        self.arrow(*xy(a,pos),angle+(0 if outside else 180))
        self.arrow(*xy(b,pos),angle+(180 if outside else 0))
        self.dimtext(*xy(t,pos+(-1 if vertical else 1)*(h/2+(1.75 if txt in self.fit_limits else 1.05))),txt,h,angle=angle)

    def lead(self,x1,y1,x2,y2,txt,side=1,h=5):
        w = max(10,self.width(txt,h)+3)
        self.poly([(x1,y1),(x2,y2),(x2+side*w,y2)],'dim')
        self.dot(x1,y1)
        self.text(x2+side*w/2,y2+h/2+1.1,txt,h)

    def hatch(self,points,step=3,reverse=False):
        """Штриховка ±45° с единым началом на всём листе, шаг по нормали."""
        if step<=0: raise ValueError('Шаг штриховки должен быть положительным')
        k = -1 if reverse else 1
        pts = [(x,y-k*x) for x,y in points]
        if len(pts)<3: return
        lo,hi = min(v for u,v in pts),max(v for u,v in pts)
        spacing = step*sqrt(2)
        for i in range(ceil(lo/spacing),ceil(hi/spacing)):
            v = spacing*i
            hits = sorted(x1+(x2-x1)*(v-v1)/(v2-v1) for
                     (x1,v1),(x2,v2) in zip(pts,pts[1:]+pts[:1])
                     if min(v1,v2)<=v<max(v1,v2))
            for xa,xb in zip(hits[::2],hits[1::2]):
                self.line(xa,v+k*xa,xb,v+k*xb,'hatch')

    def _frame(self,form):
        # Формы 1, 2, 2а. ГОСТ Р 2.104–2023, приложение Б.
        graphical = form=='1'
        cont = form=='2a'
        ht = {'1':55,'2':40,'2a':15}[form]
        self.rect(20,5,self.w-25,self.h-10)
        if graphical:
            self.poly([(20,self.h-19),(90,self.h-19),(90,self.h-5)])
            self.fit(55,self.h-12,self.code,66,5,angle=180)
        # Дополнительные графы 19–23.
        self.poly([(20,5),(8,5),(8,150),(20,150)])
        self.line(13,5,13,150)
        yy = 5
        for full,length in [('Инв. № подл.',25),('Подп. и дата',35),
                            ('Взам. инв. №',25),('Инв. № дубл.',25),
                            ('Подп. и дата',35)]:
            self.fit(10.5,yy+length/2,full,length-1.4,2.5,angle=90)
            yy += length
            if yy<150: self.line(8,yy,20,yy)
        if not cont:
            # Дополнительные графы 24 и 25 (справочный номер и первое применение).
            self.poly([(8,150),(8,270),(20,270)])
            self.line(13,150,13,270)
            self.line(8,210,20,210)
            self.text(10.5,180,'Справ. №',2.5,angle=90)
            self.text(10.5,240,'Перв. примен.',2.5,angle=90)
            if graphical and self.material: self.text(16.5,240,'КУДМ.38.000',3.5,angle=90)
        left = self.w-190
        def line(x,y,u,v,style='main'):
            self.line(left+x,5+y,left+u,5+v,style)
        def label(x,y,t,w,h=2.5,align='center'):
            self.fit(left+x,5+y,t,w,h,align)
        line(0,ht,185,ht)
        if left>20: line(0,0,0,ht)
        base = ht-15 if not graphical else 30
        line(7,base,7,ht)
        for x in (17,40,55,65): line(x,0,x,ht)
        for y in range(5,ht,5):
            line(0,y,65,y,'main' if y in (base,base+5) else 'thin')
        for x,w,t in [(3.5,6.75,'Изм.'),(12,9,'Лист'),(28.5,22,'№ докум.'),
                      (47.5,14,'Подп.'),(60,9,'Дата')]:
            label(x,base+2.5,t,w)
        # Графа 35, номер данной электронно выпущенной редакции.
        line(165 if cont else 175,ht-15,165 if cont else 175,ht)
        line(165 if cont else 175,ht-5,175 if cont else 185,ht-5)
        label(170 if cont else 180,ht-2.5,'Вер.',9)
        label(170 if cont else 180,ht-10,'02',9,3.5)
        if not cont:
            titles = ['Разраб.','Пров.','Т. контр.','','Н. контр.','Утв.'] if graphical else [
                      'Разраб.','Пров.','','Н. контр.','Утв.']
            for j,t in enumerate(titles):
                label(1,base-2.5-5*j,t,15,align='left')
            label(18,base-2.5,'Сухов',21,align='left')
            label(18,base-7.5,'Колганов',21,align='left')
            line(65,ht-15,185,ht-15)
            line(135,0,135,ht-15)
            line(135,15,185,15)
            line(135,ht-20,185,ht-20)
            for x in (140,145): line(x,20 if graphical else 15,x,ht-20,'thin')
            line(150,20 if graphical else 15,150,ht-15)
            label(142.5,ht-17.5,'Лит.',13)
            label(160,7.5,'ИТМО   R3435',46,3.5)
            nrows = self.name.count('\n')+1
            name_h = 5 if nrows<=2 else 3.5
            if graphical:
                scheme = not self.material
                if not scheme: line(65,15,135,15)
                line(135,20,185,20)
                line(167,20,167,40)
                line(155,15,155,20)
                label(158.5,37.5,'Масса',15)
                label(176,37.5,'Масштаб',17)
                label(158.5,27.5,self.mass,15,3.5)
                label(176,27.5,self.scale,16,5)
                label(145,17.5,f'Лист  {self.page}' if self.pages>1 else 'Лист',18)
                label(170,17.5,f'Листов  {self.pages}',27)
                label(100,20 if scheme else 27.5,self.name,66,name_h)
                if not scheme:
                    material=self.material
                    if self.width(material)>66: material=material.replace(' ГОСТ ','\nГОСТ ')
                    label(100,7.5,material,66,3.5)
            else:
                line(165,15,165,25)
                label(157.5,22.5,'Лист',13)
                label(175,22.5,'Листов',18)
                label(157.5,17.5,self.page,13)
                label(175,17.5,self.pages,18)
                label(100,12.5,self.name,66,name_h)
        else:
            line(175,0,175,15)
            line(175,10,185,10)
            label(180,12.5,'Лист',9)
            label(180,5,self.page,9,3.5)
        label(115 if cont else 120,ht-7.5,self.code,97 if cont else 107,7)
        label(100,-2.5,'Копировал',45)
        label(160,-2.5,'Формат '+self.fmt,48)
