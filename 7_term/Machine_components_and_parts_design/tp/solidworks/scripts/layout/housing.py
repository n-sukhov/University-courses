"""Рабочие чертежи деталей 001 и 002. Запуск через сценарий layout.ps1."""
from math import atan2, cos, sin, degrees, radians, pi, sqrt
from draw import Sheet

MATERIAL = "Д16 ГОСТ 4784–2019"
RHO = 2.78e-6  # кг/мм³
A, B = 20., 20.+24.68
C = B + 37.80
Xs = (2.5,62.5,122.5)
Ys = (-37.5,37.5)


def masses():
    """Номинальный профиль М3 и конус сверла соответствуют Housing.cs."""
    V = 125*96*16
    V -= 4*pi*2.25**2*16
    V -= 6*pi*(1.5**2*12 + 1.25**2*2 + (1.25**2 + 1.25*.001 + .001**2)*.75/3)
    V -= pi*(13**2*12+5**2*4)
    V -= 3*pi*(1.2**2*2.9+(1.2**2+1.2*2.3+2.3**2)*1.1/3)
    V -= pi*(9.5**2*12+7.5**2*4)
    V -= pi*(11**2*14+8.75**2*2)
    W = 125*80*26-(115*70-(4-pi)*3**2)*23.5
    W -= pi*12**2*2.5+6*pi*1.7**2*26
    return tuple(f'{n*RHO:.3f}'.replace('.',',') for n in (V,W))


def cross(s,x,y,l):
    s.line(x-l,y,x+l,y,'axis')
    s.line(x,y-l,x,y+l,'axis')


def leader(s,x,y,tx,ty,text,side=1,sub='',h=3.5,arrow=True):
    w=max(s.width(t,h) for t in [text,sub])+2.6
    s.poly([(x,y),(tx,ty),(tx+side*w,ty)],'thin')
    if arrow:
        s.arrow(x,y,degrees(atan2(y-ty,x-tx)))
    s.text(tx+side*w/2,ty+1.05+h/2,text,h)
    if sub: s.text(tx+side*w/2,ty-1.3-h/2,sub,h)


def diameter(s,x,y,r,tx,ty,text,side=1,sub=''):
    a=atan2(ty-y,tx-x)
    leader(s,x+r*cos(a),y+r*sin(a),tx,ty,text,side,sub)


def rough(s,x,y,val='3,2',h=3.5,other=False):
    """Знак с полкой по ГОСТ 2.309, точка x,y лежит на поверхности."""
    label='Ra '+val
    step=h/sqrt(3)
    w=s.width(label,h)+2
    s.poly([(x-step,y+h),(x,y),(x+2.25*step,y+2.25*h),
            (x+2.25*step+w,y+2.25*h)],'thin')
    s.text(x+2.25*step+w/2,y+3*h,label,h)
    if other:
        u=x+2.25*step+w+6
        s.text(u-4.5,y+1.4*h,'(',h)
        s.poly([(u-2,y+1.65*h),(u,y+1.65*h-3.5),(u+3.5,y+1.65*h+2.56)],'thin')
        s.text(u+6,y+1.4*h,')',h)


def hor_cut(s,x1,x2,y,letter):
    for x,sign in ((x1,-1),(x2,1)):
        s.line(x+sign*3,y,x+sign*12,y,'thick')
        u=x+sign*9
        s.line(u,y+10,u,y,'thin')
        s.arrow(u,y,270,5,1.8)
        s.text(u-4*sign,y+9,letter,5)


def section(s,points,step=3):
    s.hatch(points,step)
    s.poly(points,'main',True)


def motor(s,x,y,k):
    s.circle(x,y,13*k,'dash')
    s.circle(x,y,5*k)
    s.circle(x,y,8.5*k,'axis')
    for a in (90,210,330):
        u,v=cos(radians(a)),sin(radians(a))
        cx,cy=x+8.5*k*u,y+8.5*k*v
        s.circle(cx,cy,1.2*k)
        s.circle(cx,cy,2.3*k)
        if a!=90:
            r=2.3*k+3
            s.line(cx-r*u,cy-r*v,cx+r*u,cy+r*v,'axis')


def plate():
    s=Sheet('A2','КУДМ.38.001','Плата','2:1',MATERIAL,masses()[0])
    rough(s,540,390,'3,2',5,True)
    # Главный вид со стороны зубчатых колёс. Базовая плоскость z = 0.
    x0,y0=86,254
    a,b,c=[x0+2*x for x in (A,B,C)]
    s.rect(x0,y0-96,250,192)
    for x in (106,316):
        for y in (166,342):
            s.circle(x,y,4.5)
            cross(s,x,y,7)
    for xv in Xs:
        x=x0+2*xv
        for yv in Ys:
            y=y0+2*yv
            s.circle(x,y,2.5)
            s.arc(x,y,3.,22,292,'thin')
            cross(s,x,y,5)
    # Размеры двух координатных сеток.
    s.dimx(86,106,(350,342),364,'10')
    s.dimx(106,316,342,364,'105')
    s.dimx(86,336,350,377,'125 ±0,1')
    s.dimy(158,166,(86,106),71,'4',side=-1)
    s.dimy(166,342,106,57,'88')
    s.dimy(158,350,86,44,'96')
    s.dimy(158,179,(336,331),354,'10,5 ±0,05',side=-1)
    s.dimy(179,329,331,384,'75 ±0,05')
    s.dimy(158,254,336,368,'48 ±0,05')
    s.dimx(86,91,(158,179),145,'2,5 ±0,05',side=-1)
    s.dimx(91,211,179,145,'60 ±0,05')
    s.dimx(211,331,179,145,'60 ±0,05')
    diameter(s,316,342,4.5,296,316,'4 отв. ⌀4,5',-1)
    diameter(s,211,329,3,227,316,'6 отв. M3-6H')
    # Взаимное расположение осей. Расстояния получены непосредственно из зубчатых пар.
    s.line(82,y0,340,y0,'axis')
    for x,r in ((a,26),(b,19),(c,22)):
        s.line(x,y0-r-4,x,y0+r+4,'axis')
    motor(s,a,y0,2)
    for x,r,q in ((b,19,15),(c,22,17.5)):
        s.circle(x,y0,r)
        s.circle(x,y0,q)
    s.dimx(86,a,(282,284),299,'20 ±0,05')
    s.dimx(a,b,(284,277),299,'24,68 ±0,016')
    s.dimx(b,c,(277,280),299,'37,80 ±0,018')
    s.circle(a,y0,27.5,'thin')
    r=27.5/sqrt(2)
    leader(s,a-r,y0-r,101,220,'Б',-1,h=5,arrow=False)
    diameter(s,b,y0,19,b-28,207,'2 отв. ⌀19 H7',-1)
    diameter(s,c,y0,22,c+31,207,'2 отв. ⌀22 H7')
    hor_cut(s,86,336,y0,'А')
    # Разрез по трём осям со стороны +y. Плоскость z=0 внизу.
    s.text(211,128,'А–А',5)
    for x in (a,b,c):
        s.line(x,59,x,104,'axis')
    section(s,[(86,65),(a-10,65),(a-10,73),(a-26,73),(a-26,97),(86,97)])
    section(s,[(a+10,65),(b-19,65),(b-19,77),(b-15,77),(b-15,85),
               (b-19,85),(b-19,97),(a+26,97),(a+26,73),(a+10,73)])
    section(s,[(b+19,65),(c-22,65),(c-22,79),(c-17.5,79),(c-17.5,83),
               (c-22,83),(c-22,97),(b+19,97),(b+19,85),(b+15,85),
               (b+15,77),(b+19,77)])
    section(s,[(c+22,65),(336,65),(336,97),(c+22,97),(c+22,83),
               (c+17.5,83),(c+17.5,79),(c+22,79)])
    # Видимые кромки гнёзд за секущей плоскостью.
    for x,r,inner,q,l in ((a,26,10,73,65),(b,19,15,85,77),(c,22,17.5,83,79)):
        s.line(x-r,97,x+r,97)
        s.line(x-inner,q,x+inner,q)
        if x!=a: s.line(x-inner,l,x+inner,l)
        s.line(x-(inner if x==a else r),65,x+(inner if x==a else r),65)
    s.dimx(a-26,a+26,97,110,'⌀26')
    s.dimx(b-15,b+15,85,110,'⌀15')
    s.dimx(c-17.5,c+17.5,83,110,'⌀17,5')
    s.dimy(73,97,(a-26,a-26),71,'12 ±0,05')
    s.dimy(65,97,336,351,'16 ±0,03')
    s.dimy(65,77,b+19,208,'6 ±0,02',side=-1)
    s.dimy(65,79,c+22,290,'7 ±0,02',side=-1)
    rough(s,306,97,'1,6')
    # Выносной элемент Б. Вершины треугольника отверстий на окружности.
    X,Y=480,317
    s.text(X,401,'Б (5:1)',5)
    motor(s,X,Y,5)
    cross(s,X,Y,70)
    diameter(s,X,Y,25,547,349,'⌀10 H7')
    diameter(s,X,Y,42.5,416,350,'⌀17 ±0,04',-1)
    diameter(s,X+42.5*sqrt(3)/2,Y-21.25,11.5,541,273,'3 отв. ⌀2,4',1,'⌀4,6 × 90°')
    # Фрагмент В по оси резьбового отверстия.
    s.circle(211,179,7.5,'thin')
    leader(s,211-7.5/sqrt(2),179+7.5/sqrt(2),190,200,'В',-1,h=5,arrow=False)
    s.text(478,240,'В (5:1)',5)
    xx,yy=478,221
    # Вид сверху, глубина сверления 14 и полный профиль на глубину 12.
    for k in (-1,1):
        side=xx+23*k
        pts=[(xx+k*6.25,yy),(side,yy),(side-2*k,yy-20),
             (side+1.5*k,yy-40),(side-2*k,yy-60),(side,yy-80),
             (xx,yy-80),(xx,yy-73.75),(xx+k*6.25,yy-70)]
        s.hatch(pts,3)
        s.line(xx+k*6.25,yy,side,yy)
        s.poly(pts[1:6],'thin')
        s.line(side,yy-80,xx,yy-80)
        s.poly(pts[7:]+[pts[0]])
        s.line(xx+k*7.5,yy,xx+k*7.5,yy-60,'thin')
    s.line(xx-7.5,yy-60,xx+7.5,yy-60)
    s.line(xx,yy+5,xx,yy-85,'axis')
    s.dimy(yy-60,yy,xx+7.5,xx+38,'12')
    s.dimy(yy-70,yy,xx-6.25,xx-38,'14')
    s.dimx(xx-6.25,xx+6.25,yy,yy+10,'⌀2,5',side=-1)
    s.requirements([
        'Заготовка из сплава Д16 в состоянии Т по ГОСТ 17232–2023.',
        'Общие допуски по ГОСТ 30893.1–2002, класс m.',
        'Размеры глубины гнёзд ⌀19 и ⌀22 относятся к обеим сторонам.',
        'Допуск соосности гнёзд каждой пары относительно их общей оси в диаметральном выражении 0,01 мм.',
        'Допуск перпендикулярности осей отверстий H7 к тыльной плоскости 0,01 мм на длине 16 мм. Для отверстий H7 Ra 0,8.',
        'Отверстия ⌀2,4 расположить через 120° по элементу Б.',
        'Скругления R0,2 max. Кромки притупить на 0,1…0,2 мм. Заусенцы удалить.',
        'Снаружи, кроме отверстий и опорных торцов, покрытие Ан.Окс.нв толщиной 15 мкм. Размеры после покрытия.'
    ],137,6.65)
    s.save('tmp/sheets/001')


def cover():
    s=Sheet('A3','КУДМ.38.002','Кожух','2:1',MATERIAL,masses()[1])
    # Главный вид с открытой стороны. Положение отверстия по оси С.
    x0,y0=65.,169.
    xc=x0+2*C
    s.rect(x0,y0-80,250,160)
    # Карман 115 × 70 с четырьмя сопряжениями R3.
    x1,x2=x0+10,x0+240
    y1,y2=y0-70,y0+70
    for x in (x1,x2): s.line(x,y1+6,x,y2-6)
    for y in (y1,y2): s.line(x1+6,y,x2-6,y)
    for x,y,a in [(x1+6,y1+6,180),(x2-6,y1+6,270),
                  (x2-6,y2-6,0),(x1+6,y2-6,90)]:
        s.arc(x,y,6,a,a+90)
    for xv in Xs:
        for yv in Ys:
            x,y=x0+2*xv,y0+2*yv
            s.circle(x,y,3.4)
            cross(s,x,y,5.5)
    s.circle(xc,y0,24)
    cross(s,xc,y0,29)
    diameter(s,190,244,3.4,174,220,'6 отв. ⌀3,4',-1)
    diameter(s,xc,y0,24,267,195,'⌀24')
    leader(s,x1+6-6/sqrt(2),y2-6+6/sqrt(2),99,213,'4 R3')
    s.dimx(x0,x0+5,(249,244),263,'2,5 ±0,05',side=-1)
    s.dimx(70,190,244,263,'60 ±0,05')
    s.dimx(190,310,244,263,'60 ±0,05')
    s.dimx(x0,x0+250,249,273,'125 ±0,1')
    s.dimy(89,94,(65,70),52,'2,5 ±0,05',side=-1)
    s.dimy(94,244,70,42,'75 ±0,05')
    s.dimy(89,249,65,29,'80 ±0,1')
    s.dimx(x0,xc,(89,140),70,'82,48 ±0,1')
    s.dimy(89,169,(315,xc+29),327,'40 ±0,1')
    s.dimx(x1,x2,110,123,'115 ±0,1')
    s.dimy(y1,y2,94,116,'70 ±0,1')
    # Вынесенный угол Б.
    s.circle(70,94,14,'thin')
    leader(s,70+14/sqrt(2),94+14/sqrt(2),96,114,'Б',h=5,arrow=False)
    # Сечение по оси выходного вала, направление взгляда от левого торца.
    for y,sgn in ((249,1),(89,-1)):
        s.line(xc,y+3*sgn,xc,y+12*sgn,'thick')
        s.line(xc-10,y+9*sgn,xc,y+9*sgn,'thin')
        s.arrow(xc,y+9*sgn,0,4.5,1.6)
        s.text(xc-9,y+5*sgn,'А',5)
    u=348.
    for sign in (-1,1):
        y=y0+sign*80
        wall=y0+sign*70
        bore=y0+sign*24
        section(s,[(u,bore),(u,y),(u+52,y),(u+52,wall),(u+5,wall),(u+5,bore)])
    s.line(u+52,y1,u+52,y2)
    s.line(u+5,y0-24,u+5,y0+24)
    s.line(u-4,y0,u+56,y0,'axis')
    s.text(346,281,'А–А',5)
    s.dimx(u+5,u+52,(239,249),260,'23,5 ±0,1')
    s.dimx(u,u+52,249,270,'26 ±0,1')
    rough(s,378,277,'3,2',3.5,True)
    s.dot(288,244)
    s.poly([(288,244),(272,217),(244,217)],'thin')
    rough(s,250,217,'1,6')
    # Элемент Б с двумя размерами стенок.
    s.text(76,42,'Б (5:1)',5)
    x,y=107,10
    s.poly([(x,y+40),(x,y),(x+50,y)])
    s.poly([(x,y+40),(x+6,y+38),(x+12,y+41),(x+20,y+39),(x+25,y+40)],'thin')
    s.poly([(x+50,y),(x+48,y+6),(x+51,y+12),(x+49,y+20),(x+50,y+25)],'thin')
    s.line(x+40,y+25,x+50,y+25)
    s.arc(x+40,y+40,15,180,270)
    s.circle(x+12.5,y+12.5,8.5)
    cross(s,x+12.5,y+12.5,11)
    s.dimx(x,x+25,y+40,y+50,'5 ±0,1')
    s.dimy(y,y+25,x+50,x+63,'5 ±0,1')
    s.requirements([
        'Заготовка из сплава Д16 в состоянии Т по ГОСТ 17232–2023.',
        'Общие допуски по ГОСТ 30893.1–2002, класс m. Заусенцы удалить.',
        'Допуск плоскостности торца прилегания к плате 0,1 мм.',
        'Снаружи Ан.Окс.нв 15 мкм, кроме отверстий и торца прилегания.'
    ],83,5.8,bottom=65)
    s.save('tmp/sheets/002')


if __name__=='__main__':
    plate()
    cover()
