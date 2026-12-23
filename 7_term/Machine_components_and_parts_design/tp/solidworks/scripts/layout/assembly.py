"""Продольный разрез, вид на плату и местные разрезы узлов крепления."""
from math import sin,cos,pi,sqrt,acos,degrees
from draw import Sheet
from calc import g1,g2,g3,g4
s=Sheet('A1','КУДМ.38.000СБ','Редуктор с\nэлектродвигателем\nСборочный чертёж','2,5:1',mass='1,21')
k=2.5
ox,oy=80,331
X=lambda v:ox+k*v
Z=lambda v:oy+k*v
A,B,C=20,44.68,82.48
def seg(x,y,u,v,style='main'):s.line(X(x),Z(y),X(u),Z(v),style)
def box(x,y,w,h,style='main'):s.rect(X(x),Z(y),w*k,h*k,style)
def part(pts,d=0):
    p=[(X(x),Z(y)) for x,y in pts]
    if d:s.hatch(p,2.65 if abs(d)==1 else 3.6, d<0)
    s.poly(p,close=True)
def cut(a,b,z0,z1,d=1):part([(a,z0),(b,z0),(b,z1),(a,z1)],d)
def pos(x,z,u,v,n,side=1):
    s.lead(X(x),Z(z),u,v,str(n),side,7)
# Разрез по осям. Тело несущей платы, перемычки подшипников.
for i,j in ((0,7),(33,B-9.5),(B+9.5,C-11),(C+11,125)):cut(i,j,-16,0)
for r in [-1,1]:
    cut(A+r*5,A+r*13,-4,0)
    cut(B+r*7.5,B+r*9.5,-10,-6)
    cut(C+r*8.75,C+r*11,-9,-7)
    # Кожух
    side=lambda t:62.5+r*t
    part([(side(62.5),0),(side(62.5),26),(C+r*12,26),(C+r*12,23.5),
          (side(57.5),23.5),(side(57.5),0)],-2)
# Электродвигатель, видимые контуры и хвостовики
box(A-12.5,-58.5,25,54.5)
for z in [-56.5,-9,-6]:seg(A-12.5,z,A+12.5,z,'thin')
box(A-5,-4,10,1.1)
box(A-2.4,-2.9,4.8,1.8)
box(A-1.5,-1.1,3,9.9)
box(A-4,-59.85,8,1.35)
box(A-2.5,-61.2,5,1.35)
box(A-1.5,-74.2,3,13)
for r in [-1,1]:
    box(A+8*r-.7,-67.2,1.4,8.7)
    s.circle(X(A+8*r),Z(-65),1,'thin')
# Опоры
def bearing(x,r,R,depth):
    for sign in [-1,1]:
        for z in [-16,-depth]:
            x0,x1=x+sign*r,x+sign*R
            box(min(x0,x1),z,R-r,depth)
            seg(x0,z,x1,z+depth,'thin')
            seg(x0,z+depth,x1,z,'thin')
bearing(B,3,9.5,6)
bearing(C,4,11,7)
box(B-3,-16,6,27)
box(B-4.5,11,9,7)
for t in [-1,1]:
    seg(B+4.2*t,10.3,B+4.2*t,18.7,'axis')
    seg(B+3.78*t,11,B+3.78*t,18)
# Колёса, в зоне зацепления ведомый зуб за ведущим
def gear(x,z,g,r,style,inner):
    for sg in (-1,1):
        R=x+sg*g['da']/2
        Rf=x+sg*g['df']/2
        p=x+sg*g['d']/2
        a=x+sg*r
        if g==g4:
            cut(a,x+sg*20,z,z+6,style)
            cut(x+sg*30,Rf,z,z+6,style)
            for zz in (z,z+6):seg(x+sg*20,zz,x+sg*30,zz,'thin')
            seg(x+sg*25,z-.8,x+sg*25,z+6.8,'axis')
        else:cut(a,Rf,z,z+6,style)
        if sg==inner:
            seg(R,z,R,z+6,'dash')
            for zz in [z,z+6]:seg(Rf,zz,R,zz,'thin')
        else:
            seg(R,z,R,z+6)
            for zz in [z,z+6]:seg(Rf,zz,R,zz)
        seg(p,z-1,p,z+7,'axis')
gear(A,1,g1,1.5,2,0)
gear(B,1,g2,3,-1,-1)
gear(C,11.5,g4,5,1,-1)
# Выходной вал и муфта в меридиональной плоскости
for r in [-1,1]:
    def Q(z):return C+r*z
    path=[(4,-16),(4,0),(6,0),(6,8),(18,8),(18,11.5),(10,11.5),(10,11.2),
          (5,11.2),(5,22),(3.25,22),(3.25,23.5),(4,23.5),(4,52.4),(3.4,53),(3.4,61)]
    s.poly([(X(Q(a)),Z(b)) for a,b in path])
    seg(Q(3.4),23.5,Q(3.4),52.9,'thin')
    part([(Q(5),17.8),(Q(10),17.8),(Q(10),17.5),(Q(18),17.5),
          (Q(18),22),(Q(7.4),22),(Q(7.4),23.5),(Q(5.1),23.5),(Q(5.1),22),(Q(5),22)],-1)
    part([(Q(4.2),39.5),(Q(7.4),39.5),(Q(7.4),41),(Q(11),41),(Q(11),43),(Q(4.2),43)],2)
    for aa,bb in [(3.4,8),(12,14)]:cut(Q(aa),Q(bb),53,61,-1)
    part([(Q(8),53),(Q(12),53),(Q(12),68.6),(Q(11.6),69),(Q(8.4),69),(Q(8),68.6)])
    for z in (23.25,26.55,29.85,33.15,36.45,39.75):
        s.circle(X(Q(9)),Z(z),1.25*k)
        # Штриховка сечения проволоки
        for off in (-.8,0,.8):
            l=sqrt(1.25**2-off**2)/sqrt(2)
            seg(Q(9)+off/sqrt(2)-l,z-off/sqrt(2)-l,Q(9)+off/sqrt(2)+l,z-off/sqrt(2)+l,'hatch')
    # Видимые части витков в осевом разрезе
for j in range(5):
    z=23.25+3.3*j
    for dz in [-1.25,1.25]:
        seg(C-9,z+dz,C-4,z+dz+5/18*3.3,'thin')
        seg(C+4,z+dz+13/18*3.3,C+9,z+dz+3.3,'thin')
seg(C-4,-16,C+4,-16)
seg(C-3.4,61,C+3.4,61)
s.circle(X(C),Z(57),k)
for sg in [-1,1]:
    seg(C+sg,53,C+sg,61,'dash')
# Гайка, наружный вид
part([(C-6.5,44),(C-5.5,43),(C+5.5,43),(C+6.5,44),(C+6.5,48.8),
      (C+5.5,49.8),(C-5.5,49.8),(C-6.5,48.8)])
for rr in [-3.25,3.25]:seg(C+rr,43.1,C+rr,49.7,'thin')
for x,lo,hi in [(A,-77,12),(B,-19,21),(C,-19,73),(C-10,51,71),(C+10,51,71)]:
    seg(x,lo,x,hi,'axis')
# Подписи и выноски
s.text(228,561,'А–А',10)
pos(10,-46,65,187,19,-1)
pos(4,-9,65,271,1,-1)
pos(4,24.5,65,436,2,-1)
pos(A-5,4,122,470,3,-1)
pos(B-12,4,160,470,4,-1)
pos(B,15.6,193,470,11,1)
pos(B+6,-13,237,243,17,1)
pos(C+7,-13,338,243,18,1)
pos(C-31,15,232,470,5,-1)
pos(C+15,9.5,408,402,6,1)
pos(C+16,20,408,437,7,1)
pos(C+9,33.15,408,469,8,1)
pos(C+10,42,408,493,9,1)
pos(C+4.8,47,408,517,14,1)
pos(C+6,57,408,542,10,1)
pos(C+10,65,408,562,16,1)
pos(C,57,260,539,15,-1)
s.dimx(X(A),X(B),(Z(-58.5),Z(-17)),215,'24,68 ±0,016',h=3.5)
s.dimx(X(B),X(C),Z(-17),215,'37,80 ±0,018',h=3.5)
s.dimy(Z(-74.2),Z(69),(X(A-1.5),X(C-10)),39,'143,2*',h=5)
s.dimy(Z(22),Z(41),(X(C-8),X(C-9)),246,'19*',h=5)
s.dimx(X(C-10),X(C+10),Z(69),525,'20 ±0,05',h=5)
s.dimy(Z(61),Z(69),X(C-12),231,'8 ±0,1',h=3.5)
s.dimy(Z(0),Z(61),(X(125),X(C+14)),438,'61*',h=5)
# Вид с открытой передачей
fx,fy=472,409
U=lambda v:fx+k*v
V=lambda v:fy+k*v
s.text(U(62.5),571,'Вид со стороны поводка',7)
s.text(U(62.5),558,'Кожух, поз. 2, и детали поз. 8, 9, 13, 14 не показаны',5)
s.rect(fx,V(-48),125*k,96*k)
for i in [10,115]:
    for j in [-44,44]:
        s.circle(U(i),V(j),2.25*k)
        s.line(U(i)-9,V(j),U(i)+9,V(j),'axis')
        s.line(U(i),V(j)-9,U(i),V(j)+9,'axis')
for i in [2.5,62.5,122.5]:
    for j in [-37.5,37.5]:
        s.circle(U(i),V(j),1.25*k)
        s.arc(U(i),V(j),1.5*k,25,295,'thin')
for i in range(3):
    t=pi/2+2*pi*i/3
    x=A+8.5*cos(t)
    y=8.5*sin(t)
    # Часть головки скрыта шестерней
    s.circle(U(x),V(y),2.1*k,'dash')
    s.line(U(x)-3,V(y),U(x)+3,V(y),'thin')
    s.line(U(x),V(y)-3,U(x),V(y)+3,'thin')
for x,g in [(A,g1),(B,g2),(B,g3),(C,g4)]:
    for f,sty in [('da','main'),('d','axis'),('df','thin')]:
        r=g[f]/2
        if g is g2:
            end=degrees(acos((r*r+37.8**2-(g4['da']/2)**2)/(2*r*37.8)))
            s.arc(U(x),fy,r*k,end,360-end,sty)
        else:s.circle(U(x),fy,r*k,sty)
for i in range(6):
    t=i*pi/3
    s.circle(U(C+25*cos(t)),V(25*sin(t)),5*k)
for x,r in [(A,1.5),(C,18),(C,14),(C,3.4),(C-10,2),(C+10,2)]:
    s.circle(U(x),fy,r*k)
for x,r in [(A,23),(B,27),(C,37),(C-10,5),(C+10,5)]:
    s.line(U(x),V(-r),U(x),V(r),'axis')
s.line(U(-3),fy,U(128),fy,'axis')
for d in [-1,1]:
    x=U(62.5+d*66)
    s.line(x,fy,x+d*13,fy,'thick')
    s.line(x+7*d,fy-17,x+7*d,fy,'thin')
    s.arrow(x+7*d,fy,90,5,1.5)
    s.text(x+7*d,fy-24,'А',7)
s.dimx(U(10),U(115),V(-44),274,'105',h=5)
s.dimx(U(0),U(125),V(-48),259,'125*',h=5)
s.dimy(V(-44),V(44),U(115),816,'88',h=5)
s.dimy(V(-48),V(48),U(125),830,'96*',h=5)
s.lead(U(10),V(44),530,541,'4 отв. ⌀4,5',1,5)
s.lead(U(C+10),fy+3,717,493,'2 пальца ⌀4 m6',1,5)
def detail(x,y,r,u,v,letter):
    s.circle(x,y,r,'thin')
    l=sqrt((u-x)**2+(v-y)**2)
    s.poly([(x+(u-x)*r/l,y+(v-y)*r/l),(u,v),(u+14,v)],'thin')
    s.text(u+7,v+4,letter,5)
detail(U(A),V(8.5),8,491,483,'Б')
detail(U(62.5),V(-37.5),10,585,330,'В')
# Местные разрезы по крепежу
s.text(260,185,'Б (5:1)',7)
def slab(x,y,w,h,d=1):
    poly=[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]
    s.hatch(poly,2.7,d<0)
    s.poly(poly,close=True)
def platejoint(x,y):
    for d in (-1,1):
        def pt(q,v):return (x+d*q*5,y+v*5)
        poly=[pt(1.2,0),pt(1.2,2.9),pt(2.3,4),pt(8,4),pt(8,0)]
        s.poly(poly,close=True)
        s.hatch(poly,2.7)
        poly=[pt(8,0),pt(8,-5),pt(0,-5),pt(0,-3.5),pt(1,-2.9),pt(1,0)]
        s.poly(poly,close=True)
        s.hatch(poly,3.3,True)
    # М2×6. Головка утоплена на 0,20 мм, ввинчивание 2,20 мм.
    s.poly([pt(-2.1,3.8),pt(-1,2.7),pt(-1,-2.2),pt(1,-2.2),pt(1,2.7),pt(2.1,3.8)],close=True)
    for a in (-.8,.8):s.line(*pt(a,2.7),*pt(a,-2.2),'thin')
    s.line(x,y-30,x,y+26,'axis')
    s.lead(x+2,y+16,x+22,y+34,'12',1,7)
    s.dimy(y-11,y,(x-5,x-40),x-54,'2,2*',-1)
    s.dimy(y,y+20,x-40,x-54,'4*')
platejoint(260,128)
s.text(441,185,'В',7)
def lidjoint(x,y):
    for d in (-1,1):
        slab(x+d*1.7*k,y,d*.8*k,26*k,-1)
        def w(t,v):return x+d*t*k,y+v*k
        profile=[w(1.25,0),w(7.5,0),w(7.5,-16),w(0,-16),w(0,-14.75),w(1.25,-14)]
        s.hatch(profile,2.7)
        s.poly(profile[:4])
        s.poly([w(0,-14.75),w(1.25,-14),w(1.25,-9)])
        s.line(*w(1.5,0),*w(1.5,-12),'thin')
        s.line(*w(1.25,-12),*w(1.5,-12))
    s.rect(x-1.5*k,y-22.5,3*k,87.5)
    s.rect(x-2.75*k,y+65,5.5*k,7.5)
    s.line(x,y-45,x,y+79,'axis')
    for a in (-1.22,1.22):s.line(x+a*k,y-22.5,x+a*k,y+65,'thin')
    s.lead(x+2,y+69,x+33,y+74,'13',1,7)
    s.dimy(y-22.5,y,x-19,x-32,'9*')
lidjoint(441,90)
# Пункты 6.2, 6.6, 6.8–6.10 ГОСТ Р 2.316–2023. Колонка 185 мм над формой 1.
def requirements(y,title,rows):
    s.text(743.5,y,title,3.5)
    y-=9
    for n,row in enumerate(rows,1):
        line=''
        x=659
        for word in (str(n)+' '+row).split():
            attempt=(line+' '+word).strip()
            if s.width(attempt)>832-x:
                s.text(x,y,line,3.5,'left')
                x=654
                y-=6.15
                line=word
            else:line=attempt
        s.text(x,y,line,3.5,'left')
        y-=6.5
    return y
y=requirements(243,'Техническая характеристика',[
    'Две ступени, передаточное отношение 20. Точность 7-G ГОСТ 9178–81.',
    'Частота вращения входного вала 3000 об/мин, выходного 150 об/мин.',
    'Номинальный момент 0,33 Н·м. Момент срабатывания (0,475 ± 0,020) Н·м.',
    'Габаритные размеры с крепежом 125,5 × 96 × 143,2 мм*.'])
bottom=requirements(y-4,'Технические требования',[
    'Посадки обезжирить. Поз. 3 и 4 закрепить на валах LOCTITE 648.',
    'Опоры поз. 17 и 18 установить на валы по k6, в гнёзда H7. Передние наружные кольца закрепить LOCTITE 648, задние оставить подвижными.',
    'Зазор от платы до поз. 3 и 4 (1,00 ± 0,05) мм. Винты поз. 12 утопить.',
    'Смещение уступа вала поз. 6 от плоскости платы не более 0,10 мм.',
    'Зубья смазать ЦИАТИМ-201 по ГОСТ 6267–2021. Рабочие пояски муфты оставить сухими.',
    'Проверить вращение от руки и пятно контакта. Кожух установить до монтажа пружины и поводка.',
    'Сжать пружину поз. 8 до длины 19 мм. Отрегулировать муфту по п. 3 технической характеристики. Длина пружины не менее 18 мм.',
    'Резьбу поз. 12, 13 и 14 стопорить составом LOCTITE 243. Проверить момент после отверждения.',
    'Отверстие ⌀2 H7 под штифт поз. 15 обработать совместно в поз. 6 и 10. Натяг штифтов поз. 15 и 16 обеспечить подбором в пределах 0,002…0,004 мм. Штифт поз. 15 укоротить до 27,5…27,8 мм и центрировать.',
    'Проверить частоту под нагрузкой. Длительное скольжение исключить.',
    '* Размеры для справок.'])
assert bottom>=57,bottom
s.save('tmp/sheets/SB')
