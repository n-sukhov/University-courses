"""Рабочие чертежи 003, 004, 005, 011. Размеры в мм."""
from math import cos,sin,pi
from draw import Sheet
from housing import rough
from calc import g1,g2,g3,g4

# Объёмы SolidWorks из Parts.log в мм³. Для поз. 11 учитывается и шейка.
VOLUME = {3: 884.462, 4: 5617.606, 5: 17911.329, 11: 1139.563}
def mass(n):
    return fmt(VOLUME[n] * 7.85e-6)

def fmt(v,n=3):return f'{v:.{n}f}'.replace('.',',')
def spec(s,g,other):
    rough(s,262,271,'3,2',5,True)
    # Параметры зубчатого венца
    rows=[('Модуль','m',fmt(g['m'],1)),('Число зубьев','z',g['z']),
          ('Исходный контур','','ГОСТ 9587–81'),
          ('Коэф. смещения','x',('+' if g['x']>0 else '')+fmt(g['x'],5) if g['x'] else '0'),
          ('Степень точности','','7-G ГОСТ 9178–81'),
          ('Диаметр ролика','D',fmt(g['D'])),('Размер по роликам','M',fmt(g['Mmin'])+'…'+fmt(g['Mmax'])),
          ('Радиальное биение','Fr',fmt(g['Fr']/1000)+' max'),
          ('Делит. диаметр','d',fmt(g['d'],1)),
          ('Диаметр впадин','df',fmt(g['df'])),('Парное колесо','','КУДМ.38.'+other)]
    for i,(name,sym,val) in enumerate(rows):
        y=292-i*10
        s.line(305,y,305,y-10)
        s.line(356,y,356,y-10,'thin')
        s.line(367,y,367,y-10,'thin')
        s.line(305,y-10,415,y-10,'main' if i in (4,7,10) else 'thin')
        s.fit(307,y-5,name,47,3.5,'left')
        s.fit(361.5,y-5,sym,9)
        s.fit(391,y-5,str(val),45)
def notes(s,no):
    rows=['Улучшить до 269…302 HB. Предел текучести от 650 МПа.',
          'Общие допуски H14, h14, ±IT14/2.',
          'Кромки зубьев скруглить R0,05…0,1 мм. Заусенцы удалить.']
    if no==11:
        rows+=['Допуск круглости шейки ⌀6 k6 равен 0,003 мм.',
               'Венец нарезать до чистовой обработки шейки.',
               'Биение венца контролировать относительно оси шейки.']
        s.requirements(rows,127,7.6,bottom=69)
        return
    rows=['269…302 HB. Предел текучести от 650 МПа.',
          'Общие допуски H14, h14, ±IT14/2.',
          'Кромки зубьев скруглить R0,05…0,1 мм.',
          'База контроля венца — ось отверстия.',
          'На поверхности отверстия Ra 0,8.']
    if no==5:
        rows+=['Торцы в зоне ⌀20…⌀36 — Ra 0,8.',
               'Допуск параллельности торцов 0,01 мм.',
               'Допуск торцового биения 0,015 мм.',
               'Шаг отверстий облегчения 60°.']
    else:rows+=['Допуск торцового биения 0,01 мм.']
    s.requirements(rows,136,7.1,bottom=68,left=283,width=129)

def front(s,x,y,g,k,bore,cut=True,light=False):
    R=g['da']*k/2
    for d,style in [(g['da'],'main'),(g['d'],'axis'),(g['df'],'thin')]:
        s.circle(x,y,k*d/2,style)
    if bore:s.circle(x,y,bore*k/2)
    s.line(x-R-5,y,x+R+5,y,'axis')
    s.line(x,y-R-5,x,y+R+5,'axis')
    if cut:
        for z in [-1,1]:
            Y=y+z*(R+7)
            s.line(x,Y,x,Y+z*10,'thick')
            s.line(x-15,Y+z*3,x,Y+z*3,'thin')
            s.arrow(x,Y+z*3,0)
            s.text(x-20,Y+z*4,'А',5)
    if light:
        s.circle(x,y,25*k,'axis')
        for j in range(6):
            u,v=cos(j*pi/3),sin(j*pi/3)
            X,Y=x+25*k*u,y+25*k*v
            s.circle(X,Y,5*k)
            s.line(X-13*u,Y-13*v,X+13*u,Y+13*v,'axis')
        s.lead(x-25*k-6,y+6,57,248,'6 отв. ⌀10',-1,3.5)
        s.dimx(x-25*k,x+25*k,y-10,71,'⌀50 ±0,05')
    return R
def gear(no,g,bore,tol,other,k):
    s=Sheet('A3',f'КУДМ.38.{no:03}','Шестерня' if no==3 else 'Колесо зубчатое',f'{k}:1','Сталь 40Х ГОСТ 4543–2016',mass(no))
    spec(s,g,other)
    y=175
    x=112
    r=front(s,x,y,g,k,bore,light=no==5)
    b=k*6
    X=249-b/2
    s.text(249,270,'А–А',5)
    s.line(X-13,y,X+b+13,y,'axis')
    for sg in (-1,1):
        hf=bore/2*k
        rf=g['df']/2*k
        pitch=g['d']/2*k
        c=.2*k
        def pt(u,v):return (X+u,y+sg*v)
        pts=[pt(0,hf+c),pt(c,hf),pt(b-c,hf),pt(b,hf+c),pt(b,rf),pt(0,rf)]
        s.poly(pts,close=True)
        s.hatch(pts,2.7)
        s.poly([pt(0,rf),pt(0,r),pt(b,r),pt(b,rf)])
        s.line(*pt(-3,pitch),*pt(b+3,pitch),'axis')
    rough(s,249,y+pitch,'1,25')
    s.dimx(X,X+b,y-r,81,'6 ±0,02')
    s.dimy(y-r,y+r,X,204,'⌀'+fmt(g['da'])+' h9')
    s.dimy(y-hf,y+hf,X+b,293,'⌀'+str(bore)+' '+tol)
    s.lead(X+b-.1*k,y-hf-.1*k,309,149,'2 фаски 0,2×45°',1,3.5)
    notes(s,no)
    s.save(f'tmp/sheets/{no:03}')
def shaft():
    s=Sheet('A3','КУДМ.38.011','Вал-шестерня','5:1','Сталь 40Х ГОСТ 4543–2016',mass(11))
    spec(s,g3,'005')
    X,Y=53,202
    for sg in [-1,1]:
        def pt(u,v):return X+u*5,Y+sg*v*5
        s.poly([pt(0,2.7),pt(.3,3),pt(26.8,3),pt(27,3.2),pt(27,4.5),pt(34,4.5)])
        s.line(*pt(26.2,4.2),*pt(34.8,4.2),'axis')
        s.line(*pt(27,3.78),*pt(34,3.78),'thin')
    s.line(*pt(0,-2.7),*pt(0,2.7))
    s.line(*pt(34,-4.5),*pt(34,4.5))
    s.line(X-6,Y,X+178,Y,'axis')
    rough(s,114,Y+15,'0,4')
    rough(s,195,Y+21,'1,25')
    s.dimx(X,X+170,(Y+13.5,Y+22.5),261,'34 ±0,05')
    s.dimx(X+135,X+170,Y+22.5,244,'7 ±0,02')
    s.dimy(Y-15,Y+15,X+1.5,38,'⌀6 k6')
    s.dimy(Y-22.5,Y+22.5,X+170,238,'⌀9 h9')
    s.lead(X+.8,Y-14.2,72,155,'0,3×45°',1,3.5)
    front(s,273,Y,g3,5,0,False)
    s.circle(187.5,217,5,'thin')
    s.lead(187.5,222,169,229,'Б',-1,5)
    s.text(104,122,'Б (20:1)',5)
    s.poly([(54,78),(107,78),(111,82),(111,108),(155,108)])
    s.line(107,102,157,102,'axis')
    s.line(111,93.6,155,93.6,'thin')
    s.poly([(54,78),(50,63),(58,42),(155,42),(159,71),(152,91),(155,108)],'thin')
    s.lead(109,80,87,101,'0,2×45°',-1,3.5)
    notes(s,11)
    s.save('tmp/sheets/011')
if __name__=='__main__':
    gear(3,g1,3,'H7','004',10)
    gear(4,g2,6,'H7','003',4)
    gear(5,g4,10,'H7','011',2)
    shaft()
