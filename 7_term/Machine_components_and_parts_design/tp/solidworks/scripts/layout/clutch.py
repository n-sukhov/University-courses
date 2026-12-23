"""Рабочие чертежи выходного вала, муфты и поводка КУДМ.38.006–010.

Запуск через сценарий layout.ps1.
Размеры в миллиметрах. В продольных проекциях направление оси вала вправо.
"""
from math import atan2, degrees, cos, sin, pi, acos, sqrt
from pathlib import Path
from draw import Sheet
from housing import rough

OUT=Path(__file__).resolve().parents[1]/'tmp'/'sheets'
STEEL='Сталь 45 ГОСТ 1050–2013'
WIRE='Проволока А-1-П-2,5 ГОСТ 9389–75'


# Объёмы в мм³ из геометрии SolidWorks. Пружина показана в свободном состоянии.
VOLUME = {6: 7783.195, 7: 4326.143, 8: 1519., 9: 824.354, 10: 4366.695}

def blank(n,name,m=4,paper='A3',material=STEEL):
    mass = f'{VOLUME[n]*7.85e-6:.4f}'.replace('.',',')
    return Sheet(paper, f'КУДМ.38.{n:03}',name, f'{m}:1',material,mass)


def callout(s,base,end,caption,side=1,h=3.5):
    """Выноска со стрелкой к образующей."""
    x1,y1=base
    x2,y2=end
    w=s.numwidth(caption,h)+4
    s.poly([base,end,(x2+w*side,y2)],'dim')
    s.arrow(x1,y1,degrees(atan2(y1-y2,x1-x2)))
    s.dimtext(x2+side*w/2,y2+1.7+h/2,caption,h)


def mark(s,x,y1,y2,side=1):
    """Линия сечения, направление взгляда и буквы."""
    for y,sign in [(y1,-1),(y2,1)]:
        s.line(x,y,x,y+sign*9,'thick')
        yp=y+sign*6
        s.line(x-side*10,yp,x,yp,'dim')
        s.arrow(x,yp,0 if side==1 else 180,5,1.6)
        s.text(x-side*6,yp+sign*5,'А',5)


def axis(s,x,y,r):
    s.line(x-r,y,x+r,y,'axis')
    s.line(x,y-r,x,y+r,'axis')


def section(s,points,step=3):
    s.hatch(points,step)
    s.poly(points,'main',True)


def flattened(s,x,y,m,solid):
    """Номинальный профиль с двумя лысками 8 на цилиндре диаметром 10."""
    theta=degrees(acos(3/5))
    for a1,a2 in [(-theta,theta),(180-theta,180+theta)]:
        s.arc(x,y,5*m,a1,a2)
    for sign in (-1,1):
        s.line(x-3*m,y+sign*4*m,x+3*m,y+sign*4*m)
    if solid:
        points=[]
        for a in (-theta,180-theta):
            for i in range(61):
                t=(a+2*theta*i/60)*pi/180
                points.append((x+5*m*cos(t),y+5*m*sin(t)))
        s.hatch(points,2.5)


def shaft():
    s=blank(6,'Вал выходной')
    rough(s,373,271,'3,2',5,True)
    # Плоскость крепления платы z=0. Между -16 и 0 располагаются подшипники.
    X=lambda z: 115+4*z
    cy=173
    for d in (-1,1):
        Y=lambda r: cy+d*4*r
        contour=[(-16,3.7),(-15.7,4),(0,4),(0,6),(8,6),(8,18),
                 (11.5,18),(11.5,10),(11.2,10),(11.2,5),(17.3,5),
                 (17.3,4),(22,4),(22,3.25),(23.5,3.25),(23.5,4),
                 (52.4,4),(53,3.4),(60.7,3.4),(61,3.1)]
        s.poly([(X(z),Y(r)) for z,r in contour])
        s.line(X(23.5),Y(3.39),X(53),Y(3.39),'thin')
    for z,r in [(-16,3.7),(-15.7,4),(0,4),(8,6),(11.2,5),(17.3,4),
                (22,3.25),(23.5,3.25),(52.4,4),(53,3.4),(60.7,3.4),(61,3.1)]:
        s.line(X(z),cy-4*r,X(z),cy+4*r)
    for left,right in [(44,124),(131,168),(175,232),(239,280),(287,366)]:
        s.line(left,cy,right,cy,'axis')
    s.circle(X(57),cy,4)
    s.line(X(57),cy-7,X(57),cy+7,'axis')
    # Продольные размеры.
    s.dimx(X(-16),X(61),(cy+14.8,cy+12.4),269,'77*')
    s.dimx(X(-16),X(0),(cy+14.8,cy+24),220,'16±0,05')
    s.dimx(X(0),X(8),(cy+24,cy+72),220,'8±0,05')
    s.dimx(X(8),X(11.5),cy+72,255,'3,5±0,03')
    s.dimx(X(11.5),X(17.3),(cy+40,cy+20),226,'5,8±0,04')
    s.dimx(X(11.5),X(22),(cy+40,cy+16),241,'10,5±0,05')
    s.dimx(X(22),X(53),(cy+16,cy+13.6),241,'31±0,1')
    s.dimx(X(53),X(61),(cy+13.6,cy+12.4),241,'8±0,05')
    s.dimx(X(57),X(61),(cy-7,cy-12.4),137,'[4±0,05]')
    s.dimx(X(11.2),X(11.5),(cy-40,cy-72),89,'0,3±0,05')
    # Диаметры.
    s.dimy(cy-72,cy+72,X(8),30,'⌀36')
    s.dimy(cy-16,cy+16,X(-15.7),42,'⌀8 k6')
    s.dimy(cy-24,cy+24,None,130,'⌀12')
    s.dimy(cy-20,cy+20,None,174,'⌀10 g6')
    s.dimy(cy-40,cy+40,X(11.5),238,'⌀20')
    s.dimy(cy-13.6,cy+13.6,X(60.7),405,'⌀6,8 h6')
    s.dimy(cy-16,cy+16,None,286,'М8×1-6g')
    callout(s,(X(57)+2.4,cy+3.2),(364,211),'[⌀2 H7]')
    callout(s,(X(-15.85),cy-15.4),(72,126),'0,3×45°   2 фаски')
    callout(s,(X(52.7),cy+14.8),(303,211),'0,6×45°',-1)
    mark(s,196,149,197)
    s.text(65,80,'А–А',5)
    flattened(s,65,48,4,True)
    axis(s,65,48,24)
    s.dimy(32,64,(77,77),96,'8 h6')
    # Выносной элемент Б — проточка под резьбу. Радиусы 0,2 мм.
    s.circle(206,188,7,'thin')
    callout(s,(208.7,194.46),(219,221),'Б',1,5)
    s.text(161,80,'Б (20:1)',5)
    s.poly([(121,60),(145,60),(145,49)])
    s.arc(149,49,4,180,270)
    s.line(149,45,171,45)
    s.arc(171,49,4,270,360)
    s.poly([(175,49),(175,60),(201,60)])
    s.line(175,47.8,201,47.8,'thin')
    for x in (121,201):
        s.poly([(x,60),(x,51),(x-1.5,49),(x+1.5,47),(x,45),(x,32)],'thin')
    s.dimx(145,175,60,69,'1,5')
    callout(s,(146.17,46.17),(137,21),'R0,2   2 места',-1)
    callout(s,(165,45),(185,25),'⌀6,5 h11')
    rough(s,77,189,'0,8')
    rough(s,165,193,'0,8')
    rough(s,332,186.6,'0,8')
    rough(s,59,64,'1,6')
    s.requirements([
        'Улучшить до 235…269 НВ. Предел текучести не менее 540 МПа.',
        'Общие допуски по ГОСТ 30893.1–2002, класс m.',
        'Допуск радиального биения шеек ⌀10 g6 и ⌀6,8 h6 относительно оси ⌀8 k6 равен 0,015 мм.',
        'Допуск торцового биения пояска ⌀20…36 относительно той же оси 0,02 мм. На пояске Ra 0,8.',
        'Кромки лысок притупить на 0,15 мм. Радиусы переходов до 0,2 мм.',
        'Обработку по размерам в квадратных скобках производить совместно с поводком КУДМ.38.010. Детали применять совместно.',
        '* Размер для справок.'
    ],130,6.4)
    s.save(OUT/'006')


def disc():
    s=blank(7,'Диск нажимной')
    cx,cy=117,193
    rough(s,373,271,'3,2',5,True)
    axis(s,cx,cy,77)
    for r in (72,40):
        s.circle(cx,cy,r)
    # Вид со стороны кольца трения; скрытые кромки показаны в разрезе.
    flattened(s,cx,cy,4,False)
    mark(s,cx,114,272)
    callout(s,(cx+16,cy-12),(174,140),'⌀10 H7')
    callout(s,(cx+12,cy+16),(167,260),'R0,05 наиб.   4 места')
    # Разрез по оси симметрии отверстия.
    s.text(292,285,'А–А',5)
    for sign in (1,-1):
        section(s,[(280+4*z,cy+sign*4*r) for z,r in (
            (0,18),(4.5,18),(4.5,7.4),(6,7.4),(6,5.1),(4.5,5.1),
            (4.5,4),(.3,4),(.3,10),(0,10))])
    s.line(269,cy,315,cy,'axis')
    s.dimx(280,298,265,277,'4,5±0,03',-1)
    s.dimx(298,304,(121,163.4),108,'1,5')
    s.dimx(280,281.2,(121,153),108,'0,3±0,05',-1)
    s.dimy(cy-16,cy+16,281.2,248,'8 H7')
    s.dimy(cy-40,cy+40,280,221,'⌀20')
    s.dimy(cy-20.4,cy+20.4,304,334,'⌀10,2 H11')
    s.dimy(cy-29.6,cy+29.6,304,364,'⌀14,8 h11')
    s.dimy(cy-72,cy+72,298,393,'⌀36')
    s.requirements([
        'Общие допуски по ГОСТ 30893.1–2002, класс m.',
        'Допуск симметричности лысок относительно оси ⌀10 H7 равен 0,01 мм.',
        'Относительно оси ⌀10 H7 допуск торцового биения пояска ⌀20…36 равен 0,02 мм, радиального биения буртика ⌀14,8 h11 — 0,05 мм.',
        'На пояске трения Ra 0,8, по контуру отверстия с лысками Ra 1,6.',
        'Кромки притупить на 0,1 мм. Заусенцы удалить.'
    ],99,6.25)
    s.save(OUT/'007')


def washer():
    s=blank(9,'Шайба опорная',5,'A4')
    cx,cy=108,197
    rough(s,163,271,'3,2',5,True)
    # Пилот с левой стороны центрирует опорный виток.
    for sign in (-1,1):
        section(s,[(cx+5*z,cy+5*r*sign) for z,r in (
            (-1.5,4.2),(-1.5,7.4),(0,7.4),(0,11),(2,11),(2,4.2))],2.7)
    s.line(86,cy,130,cy,'axis')
    s.dimx(cx,cx+10,cy+55,265,'2±0,05')
    s.dimx(cx-7.5,cx,(cy-37,cy-55),130,'1,5',-1)
    s.dimy(cy-37,cy+37,cx-7.5,61,'⌀14,8 h11')
    s.dimy(cy-21,cy+21,cx+10,150,'⌀8,4 H13')
    s.dimy(cy-55,cy+55,cx+10,176,'⌀22')
    s.requirements([
        'Общие допуски по ГОСТ 30893.1–2002, класс m.',
        'Допуск параллельности опорных торцов 0,03 мм.',
        'Допуск радиального биения буртика ⌀14,8 h11 относительно оси отверстия ⌀8,4 равен 0,05 мм.',
        'На опорных торцах Ra 1,6.',
        'Кромки притупить на 0,1…0,2 мм. Заусенцы удалить.'
    ],111,7)
    s.save(OUT/'009')


def dog():
    s=blank(10,'Поводок',5)
    cx,cy=125,192
    rough(s,373,271,'3,2',5,True)
    # На торцевом виде отверстия пальцев расположены на вертикальном диаметре.
    s.circle(cx,cy,70)
    s.circle(cx,cy,17)
    s.circle(cx,cy,50,'axis')
    axis(s,cx,cy,77)
    for sign in (1,-1):
        y=cy+sign*50
        s.circle(cx,y,10)
        s.line(cx-14,y,cx+14,y,'axis')
        # Отверстие под радиальный штифт.
        s.line(cx+sign*sqrt(70**2-25),cy+5,cx+sign*sqrt(17**2-25),cy+5,'dash')
        s.line(cx+sign*sqrt(70**2-25),cy-5,cx+sign*sqrt(17**2-25),cy-5,'dash')
    s.dimy(cy-50,cy+50,cx-14,37,'⌀20±0,02')
    callout(s,(cx+6,cy+58),(166,279),'2 отв. ⌀4 H7')
    callout(s,(cx+10.2,cy+13.6),(197,236),'⌀6,8 H7')
    # Боковая проекция с видимой поперечной сверловкой.
    x=283
    s.rect(x,cy-70,40,140)
    for offset in (50,0,-50):
        y=cy+offset
        r=10 if offset else 17
        s.line(x-6,y,x+46,y,'axis')
        s.line(x,y-r,x+40,y-r,'dash')
        s.line(x,y+r,x+40,y+r,'dash')
    s.circle(x+20,cy,5)
    s.line(x+20,cy-8,x+20,cy+8,'axis')
    s.dimx(x,x+40,cy+70,277,'8±0,05')
    s.dimx(x,x+20,(cy-70,cy-8),109,'[4±0,05]',-1)
    s.dimy(cy-70,cy+70,x+40,386,'⌀28')
    callout(s,(x+23,cy+4),(338,231),'[⌀2 H7]   сквоз.')
    s.requirements([
        'Общие допуски по ГОСТ 30893.1–2002, класс m.',
        'Оси ⌀4 H7 относительно оси ⌀6,8 H7. Допуск симметричности 0,02 мм, параллельности 0,01 мм на длине 8 мм.',
        'В отверстиях Ra 1,6. Фаски на входе 0,2×45°. Кромки притупить на 0,1 мм.',
        'Обработку по размерам в квадратных скобках производить совместно с валом КУДМ.38.006. Детали применять совместно.',
        'Ось ⌀2 H7 перпендикулярна плоскости осей отверстий ⌀4 H7.'
    ],100,5.8,bottom=65)
    s.save(OUT/'010')


def spring():
    s=blank(8,'Пружина',4,'A4',WIRE)
    left,top=54,261
    right,bottom=150,189
    # Осевой разрез. Показаны опорные и крайние рабочие витки.
    for y in (top,bottom):
        s.line(left-5,y,right+5,y,'axis')
    s.line(left-7,225,right+7,225,'axis')
    def turn(x,y,start=-90,angle=360):
        a=start*pi/180
        b=angle*pi/180
        cut=[(x+5*cos(a+i*b/96),y+5*sin(a+i*b/96)) for i in range(97)]
        s.hatch(cut,1.95)
        s.arc(x,y,5,start,start+angle)
        if angle<360:
            s.line(*cut[0],*cut[-1])
    # Прямые касательные изображают наклон витка. Кромки задних
    # полувитков обрываются там, где их закрывает передняя ветвь.
    front=[(left,left+5),(left+10,left+19.5),
           (right-29,right-19.5),(right-10,right-5)]
    rear=[(left+10,left+5),(left+29,left+19.5),
          (right-10,right-19.5),(right,right-5)]
    for a,b in front:
        for off in (-5,5):
            s.line(max(a+off,left),top,b+off,bottom)
    for a,b in rear:
        for off in (-5,5):
            def at(t):
                return min(a+off+(b-a)*t,right),top+(bottom-top)*t
            cuts={0.,1.}
            for c,d in front:
                for edge in (-5,5):
                    if (a+off-c-edge)*(b+off-d-edge)<0:
                        cuts.add((c+edge-a-off)/((b-a)-(d-c)))
            cuts=sorted(cuts)
            for lo,hi in zip(cuts,cuts[1:]):
                t=(lo+hi)/2
                if all(abs(at(t)[0]-c-(d-c)*t)>=5 for c,d in front):
                    s.line(*at(lo),*at(hi))
    turn(left,top,-90,180)
    turn(right,top,90,180)
    for x in (left+29,right-29):
        turn(x,top)
    for x in (left+10,right-10):
        s.arc(x,top,5,0,180)
    for x in (left+5,left+19.5,right-19.5,right-5):
        s.arc(x,bottom,5,180,360)
    s.dimy(184,266,(left+5,left),35,'⌀20,5±0,2')
    s.dimx(left,right,(256,256),172,'24*')
    callout(s,(right-7,265),(157,275),'⌀2,5*')
    # Характеристика P(L) при заданных монтажных высотах.
    x0,y0=81,118
    x1,y1=96,151.33333
    x2,y2=81,158
    s.line(x0-2,y0,191,y0,'dim')
    s.arrow(191,y0,0)
    s.line(x0,y0-2,x0,y2+9,'dim')
    s.arrow(x0,y2+9,90)
    s.text(x0-5,y2+5,'F, Н',3.5,'right')
    s.text(191,y0-5,'l, мм',3.5,'right')
    s.line(171,y0,x2,y2)
    s.text(171,y0-5,'24*')
    for x,y,h,p in ((x1,y1,'19','84,8±4,2'),(x2,y2,'18','101,7±5,1')):
        s.line(x0-2,y,x,y,'thin')
        s.line(x,y,x,y0-2,'thin')
        s.dot(x,y,.8)
        s.text(x0-5,y,p,3.5,'right')
        s.text(x,y0-5,h)
    s.requirements([
        '* Размеры и параметры для справок. G* = 81 000 МПа. При длине 18 мм расчётное напряжение 360 МПа*.',
        'Навивка правая. Число витков 6, в том числе рабочих 4.',
        'Поджать по одному витку с каждого конца. Опорные торцы шлифовать на 3/4 окружности. Ra 1,6. Допуск параллельности торцов 0,15 мм.',
        'Снять остаточные напряжения. Риски и трещины не допускаются.',
        'Силы контролировать по диаграмме при длине 19 и 18 мм.'
    ],104,6.3,bottom=65)
    s.save(OUT/'008')


if __name__=='__main__':
    shaft()
    disc()
    spring()
    washer()
    dog()

