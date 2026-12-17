"""Генерация Analysis.pdf. Python 3.10+, reportlab, pypdf и шрифты Segoe UI.
Исходные таблицы лежат в analysis и check. Выдержки из протокола BO приведены в коде.
"""
import csv
import math
import re
import os
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/pdf/Analysis.pdf'
OUT.parent.mkdir(exist_ok=True, parents=True)
W, H = A4
X, END = 40, W-40
WIDTH = END-X
NAVY = '#17354D'
INK = '#223D51'
MUTED = '#486274'
GREEN = '#006F72'
LIGHT = '#E5F4F2'
GRID = '#CBD7DE'
PALE = '#F1F5F7'
WHITE = '#FFFFFF'
ALERT = '#A33A21'
S = ['#426AA2','#168D9B','#F09C2A','#D33A28']
for key, name in [('r','segoeui'),('m','seguisb'),('b','segoeuib')]:
    fonts.registerFont(TTFont(key, str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/f'{name}.ttf')))

def read(name):
    with (ROOT/name).open(encoding='utf-8-sig') as file:
        return list(csv.DictReader(file, delimiter=';'))

e = {r['variable']:float(r['value']) for r in read('equations.csv')}
bodies = read('bodies.csv')
assert len(e)==205 and len(bodies)==54 and e['F_N']==3750
mass = {key:sum(float(b['mass_kg']) for b in bodies if b['category']==key)
        for key in ['tube','hub','support','loading']}
bars = read('check/members.csv')
truss = {(r['case'],r['node']): r for r in read('check/nodes.csv')}
frame = {(r['case'],r['node']): r for r in read('check/frame_nodes.csv')}
rigid = read('check/frame_stress.csv')
checks = read('check/checks.csv')
peak_truss = max(float(r['sigma_star_MPa']) for r in checks)
range_truss = max(float(r['range_MPa']) for r in checks)
assert abs(peak_truss-e['Star_AO'])<1e-8 and abs(range_truss-e['Range_BO'])<1e-8
crit = max(rigid,key=lambda r: float(r['range_MPa']))
assert crit['member'].startswith('BO')
for row in bars:
    if row['case'] in ('G+F','G-F'):
        key = ('Ndn_' if row['case']=='G+F' else 'Nup_') + row['member'].rstrip('+-')
        assert abs(float(row['axial_N'])-e[key]) < 1e-8
for case, suffix in (('G+F','dn'),('G-F','up')):
    assert abs(float(truss[case,'C']['Uz_mm'])-e['Uz_'+suffix]) < 1e-8
    for node in ('A-','A+','B-','B+'):
        for data, key in [(truss,'Rz_N'),(frame,'Fz_N')]:
            assert abs(float(data[case,node][key])-e['R'+node[0]+'_'+suffix]) < 1e-8

# BO_check-Static 1.OUT и .LOG до упаковки файлов в CWR, вывод в единицах СИ.
ne, nn = 7788, 15636
ux = 7.17019e-5 * 1000
vm = 0.16388e8 * 1e-6
rx = 0.2219e4
energy = 0.795678e-1
du = e['Ndn_BO']*e['L_BO']/e['EA_N']
sn = e['Ndn_BO']/e['Area']
assert 0.999<ux/du<1 and 1<vm/sn<1.10

def fmt(v,k=2,plus=False):
    return (('+' if plus and v>0 else '')+f'{v:.{k}f}').replace('.',',').replace('-','−')

def eq(key,k=2,plus=False):
    return fmt(e[key],k,plus)

def width(s,sz,f):
    return fonts.stringWidth(s,f,sz)

c = Canvas(str(OUT),pagesize=A4,pageCompression=1)
c.setTitle('Лабораторная работа № 2. Пространственная ферма')
c.setAuthor('Инженерный анализ в SOLIDWORKS')
c.setSubject('Проверка прогиба, прочности и усталости конструкции при знакопеременной нагрузке')

def text(x,y,s,sz=10,f='r',color=INK,align='l',limit=None):
    if limit is not None and width(s,sz,f)>limit+.01:
        raise ValueError(f'На {width(s,sz,f)-limit:.2f} пт превышена ширина {s}')
    assert 20 <= y <= H-18
    assert all(ord(ch) in fonts.getFont(f).face.charWidths for ch in s),[ord(ch) for ch in s if ord(ch) not in fonts.getFont(f).face.charWidths]
    c.setFont(f,sz)
    c.setFillColor(HexColor(color))
    {'l':c.drawString,'r':c.drawRightString,'c':c.drawCentredString}[align](x,H-y,s)

def para(x,y,s,w=WIDTH,sz=10.4,lh=14.2,f='r',color=INK,stop=None):
    s = re.sub(r'(?<=\d) (?=(?:ГПа|МПа|мм|Н|кг|%|млн|рад))', '\u00a0', s)
    s = s.replace('α = 0,49', 'α\u00a0=\u00a00,49')
    line = ''
    for word in s.split(' '):
        if line and width(line+' '+word,sz,f)>w:
            text(x,y,line,sz,f,color,limit=w)
            y += lh
            line = ''
        line = (line+' '+word).lstrip()
    if line:
        text(x,y,line,sz,f,color,limit=w)
    if stop and y>stop:
        raise ValueError(f'До {stop}, по факту {y:.2f}, текст {s[:32]}')
    return y

def box(x,y,w,h,color):
    c.setFillColor(HexColor(color))
    c.rect(x,H-y-h,w,h,stroke=0,fill=1)

def line(a,b,x,y,color=GRID,lw=.6):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(lw)
    c.line(a,H-b,x,H-y)

def arrow(x1,y1,x2,y2,color=GREEN,lw=1.2,r=4):
    line(x1,y1,x2,y2,color,lw)
    a = math.atan2(y2-y1,x2-x1)
    for t in (a-.5,a+.5):
        line(x2,y2,x2-r*math.cos(t),y2-r*math.sin(t),color,lw)

def dot(x,y,r=2.2,color=NAVY):
    c.setFillColor(HexColor(color))
    c.circle(x,H-y,r,fill=1,stroke=0)

def heading(y,s):
    text(X,y,s,14.4,'b',NAVY,limit=WIDTH)

def page(i,title,strap):
    c.bookmarkPage(str(i))
    c.addOutlineEntry(title,str(i))
    box(X,28,21,3.8,GREEN)
    text(X+29,33,'ЛАБОРАТОРНАЯ РАБОТА № 2',8.4,'b',GREEN)
    text(END,33,strap,8.4,'m',MUTED,'r')
    line(X,46,END,46)
    text(X,80,title,23.5,'b',NAVY,limit=WIDTH)
    line(X,797,END,797)
    text(X,815,'Конструирование узлов и деталей машин     /     Расчётное приложение',8.3,'m',MUTED)
    text(END,815,f'{i}   /   6',9,'b',GREEN,'r')

def table(y,wds,header,rows,rh=21,sz=10,hs=9.4,accent=(),swatches=None):
    wds = [w*WIDTH/sum(wds) for w in wds]
    for j,row in enumerate([header]+rows):
        bg = NAVY if j==0 else LIGHT if j-1 in accent else (PALE if j%2==0 else WHITE)
        box(X,y,WIDTH,rh,bg)
        x = X
        assert len(wds)==len(row)
        for col,(s,w) in enumerate(zip(row,wds)):
            ink = WHITE if j==0 else GREEN if j-1 in accent else INK
            font = 'm' if not j or not col or j-1 in accent else 'r'
            size = hs if j==0 else sz
            pad = 8
            if not col and j and swatches:
                box(x+8,y+(rh-7)/2,7,7,swatches[j-1])
                pad = 21
            text((x+w-8 if col else x+pad),y+rh/2+size*.35,s,size,font,ink,
                 'r' if col else 'l',w-pad-7)
            x += w
        y += rh
    line(X,y,END,y)
    return y

def note(y,h,s,sz=10.4):
    box(X,y,WIDTH,h,LIGHT)
    box(X,y,3,h,GREEN)
    para(X+13,y+16,s,WIDTH-25,sz,14,'m',NAVY,stop=y+h-7)


# 1. Каркас и реакции.
page(1,'Пространственная ферма','SOLIDWORKS 2026     /     РАСЧЁТНАЯ СХЕМА')
para(X,106,'При силе 3750 Н вниз SOLIDWORKS Simulation даёт прогиб узла C 0,282 мм и максимум перемещения 0,706 мм на трубе AB. Предел L/400 равен 5,125 мм. Запас пальца вилки по статической прочности 1,52 близок к принятому минимуму 1,50.',
     sz=11.2,lh=15.3,f='m',stop=139)
c.drawImage(str(ROOT/'Truss_39.png'),X,H-349,258,200,preserveAspectRatio=True,mask='auto')
text(318,163,'Боковая проекция по осям',11.4,'b',NAVY)
xa,xb,xc=329,540,329+211*1210/2050
yt,yo=223,223+211*500/2050
for a,b,d,g in ((xa,yt,xb,yt),(xa,yt,xc,yo),(xb,yt,xc,yo),(xc,yt,xc,yo)):
    line(a,b,d,g,NAVY,1.4)
for x,y,t,dx,dy in ((xa,yt,'A',-3,-8),(xb,yt,'B',-3,-8),(xc,yt,'C',7,-7),(xc,yo,'O',7,5)):
    dot(x,y)
    text(x+dx,y+dy,t,9.5,'b',NAVY)
for x in [xa,xb]:
    arrow(x,248,x,228,GREEN)
arrow(xc,181,xc,217,ALERT,1.55)
text(xc+7,189,'± F',10.2,'b',ALERT)
for a,b,t in ((xa,xc,'1210'),(xc,xb,'840')):
    line(a,279,a,294,MUTED)
    line(b,279,b,294,MUTED)
    line(a,288,b,288,MUTED)
    mid = (a+b)/2
    box(mid-15,282,30,11,WHITE)
    text(mid,291,t,9.1,'m',MUTED,'c')
para(318,312,'Размеры по осям 2050 × 300 × 500 мм. Семь узлов, 15 труб 20 × 20 × 2 мм. Сталь S235, E = 210 ГПа, ν = 0,30, плотность 7850 кг/м³.',237,10.1,13.4,stop=356)
text(X,371,'Размах Δσ, МПа',9.4,'b',NAVY)
for x,s,color in zip((146,237,345,455),('до 10','от 10 до 25','от 25 до 30','от 30'),S):
    box(x,363,10,9,color)
    text(x+16,371,s,9.4,'m',INK)
text(X,389,'Цвет труб соответствует шарнирной модели при силе ±3750 Н. Вилка и опоры в шкалу не входят.',9.2,'r',MUTED,limit=WIDTH)
heading(419,'Реакции и перемещения в шарнирной модели')
para(X,439,'В узле A− заблокированы смещения по X, Y, Z, в A+ по X и Z, в B± только по Z. Вертикальные связи работают в обе стороны. Ось Z направлена вверх. Сила F в точке C меняет знак, вес G постоянен. Для A и B приведена реакция на каждый опорный узел.',stop=469)
rows = []
for k,name in [('dn','G + F, сила вниз'),('up','G − F, сила вверх')]:
    a,b = e['RA_'+k], e['RB_'+k]
    rows.append([name,fmt(a,2,True),fmt(b,2,True),fmt(2*(a+b),2,True),eq('Uz_'+k,5,True)])
table(483,[142,87,87,105,95],['Сочетание','A±, Н','B±, Н','Сумма, Н','Uz(C), мм'],rows,22.5)
para(X,569,'Сумма реакций уравновешивает нагрузку с учётом веса 206,785 Н. При силе вверх каждое крепление B должно воспринимать усилие отрыва 1052,59 Н.',stop=585)
heading(615,'Масса каркаса и полной модели')
para(X,636,'В шарнирной схеме вес труб поровну распределён по концам. В C задан вес 15 отрезков по 200 мм, на четырёх опорах распределён резерв 1 кг. Модель из 54 тел учитывает подрезки, отверстия и крепёж.',stop=667)
table(675,[149,81,91,117,78],['Масса, кг','Трубы','Блок C','Прочие детали','Всего'],[
    ['По осям стержней',fmt(e['Mass_kg']-3.3912-1,3),'3,391','1,000',eq('Mass_kg',3)],
    ['Геометрия CAD',fmt(mass['tube'],3),fmt(mass['hub'],3),fmt(mass['loading']+mass['support'],3),fmt(sum(mass.values()),3)]
],21)
para(X,757,f'В CAD на опоры приходится {fmt(mass["support"],3)} кг, на вилку с пальцем и фиксатором {fmt(mass["loading"],3)} кг. Вес всей модели с внешними опорами нельзя целиком прикладывать к пролёту.',sz=9.7,lh=13.7,color=MUTED,stop=785)
c.showPage()

# 2 и 3. Одинаковая сетка в двух исследованиях SOLIDWORKS Simulation.
mesh = read('check/sw_nodes.csv')
states = ('G+F','G-F')
peaks = {r['case']:r for r in mesh if int(r['peak_Ures'])}
joints = {(r['case'],r['joint']):r for r in read('check/sw_compare.csv')}
stresses = read('check/sw_stress.csv')
worst = max(stresses, key=lambda a:float(a['range_MPa']))
delta = float(worst['range_MPa'])
assert len(mesh)==992 and len(stresses)==15 and worst['member'].startswith('BO')
assert max(float(r['norm_delta_U_mm']) for r in mesh) < .001
assert abs(delta-32.254802725)<1e-6
for k in states:
    assert abs(float(joints[k,'C']['dUz_mm']))<4.e-6
    assert peaks[k]['members']=='AB-'
    total = sum(float(joints[k,j]['Fz_N']) for j in ('A+','A-','B+','B-'))
    assert abs(total-e['Mass_kg']*9.81-(3750 if k=='G+F' else -3750))<.001

def plotrow(y,case,kind,value,label,detail):
    down = case=='G+F'
    fname = ('Down' if down else 'Up')+'_'+kind+'.png'
    c.drawImage(str(ROOT/'Simulation'/fname),X,H-y-198,314,198,preserveAspectRatio=True,mask='auto')
    x = X+329
    text(x,y+17,'STATIC 1    /    СИЛА ВНИЗ' if down else 'STATIC 2    /    СИЛА ВВЕРХ',9.4,'b',GREEN)
    text(x,y+52,value,18.3,'b',NAVY,limit=END-x)
    text(x,y+69,label,9.5,'m',MUTED,limit=END-x)
    line(x,y+82,END,y+82)
    para(x,y+101,detail,END-x,10.15,13.4,stop=y+171)
    text(x,y+192,'Масштаб деформации ×'+('294,49' if down else '547,52'),9,'m',MUTED)
    
page(2,'Перемещения каркаса','SOLIDWORKS SIMULATION     /     FRAME39')
para(X,104,'В отдельной модели Frame39.SLDPRT 15 труб соединены в семи жёстких узлах. Повороты опор свободны. Для обоих знаков силы принята одна сетка из 504 балочных элементов. Из 511 узлов 496 задают перемещения, 15 задают ориентацию сечений. Решено 2969 уравнений.',stop=134)
for i,k in enumerate(states):
    p = peaks[k]
    j = joints[k,'C']
    plotrow(149+i*212,k,'Ures',fmt(float(p['Ures_mm']),5)+' мм','Максимум URES на трубе AB−',
            'Узел '+p['node_id']+' расположен в '+fmt(float(p['X_mm']),2)+' мм от A−. По вертикали он сместился на '+fmt(float(p['Uz_mm']),5)+' мм. В точке C вертикальное перемещение равно '+fmt(float(j['Uz_mm']),5,True)+' мм.')
heading(591,'Как заданы нагрузки')
para(X,612,'Сила тяжести труб направлена вдоль −Z, ускорение 9,81 м/с². В узле C к внешней силе добавлен вес коллектора 33,268 Н. На каждую опору действует ещё 2,4525 Н вниз от крепежа. В таблице приведены реакции из файлов результатов CWR и полный модуль перемещения точки C.',stop=644)
table(655,[112,99,97,96,112],['Исследование','Сила в C, Н','Сумма Rz, Н','Uz(C), мм','URES(C), мм'],[
    ['Static '+str(i+1),fmt((3750 if i else -3750)-33.267672,3,True),
     fmt(sum(float(joints[k,j]['Fz_N']) for j in ('A+','A-','B+','B-')),3,True),
     fmt(float(joints[k,'C']['Uz_mm']),5,True),fmt(float(joints[k,'C']['Ures_mm']),5)] 
    for i,k in enumerate(states)],21.3)
note(737,45,'Невязка равновесия меньше 0,001 Н. При смене знака силы точка C поднимается, а середина длинной трубы AB по-прежнему прогибается вниз под собственным весом.',10.25)
c.showPage()

page(3,'Напряжения и размах за цикл','SOLIDWORKS SIMULATION     /     FRAME39')
para(X,104,'Эпюры STRMAX показывают верхнюю оценку модуля нормального напряжения от осевой силы и изгиба в двух плоскостях. Каждая шкала имеет свой максимум. Для расчёта размаха сохранены знаки напряжений в одних и тех же волокнах сечения при обоих направлениях нагрузки.',stop=134)
for i,k in enumerate(states):
    peak=max(float(s['peak_up_MPa' if i else 'peak_down_MPa']) for s in stresses)
    plotrow(149+i*212,k,'stress',fmt(peak,3)+' МПа','Пик STRMAX на раскосах BO',
            'Наибольшее сжатие возникает у узлов O±. Запас относительно текучести S235 по нормальному напряжению равен 12,79.' if i else
            'Максимум находится при x = 1897,27 мм. В точке, которая определяет размах у узла O, напряжение равно +13,885 МПа.')
heading(591,'Проверка усталости при постоянной амплитуде')
para(X,612,'На торцах элементов проверены четыре угла профиля. У узлов O± на раскосах BO напряжение меняется от +13,8854 до −18,3694 МПа. Размах равен 32,2548 МПа. Для 2 млн циклов при коэффициенте 1,35 требуется категория не ниже 43,54 МПа.',stop=644)
table(655,[155,121,119,121],['Категория детали','Доп. Δσ, МПа','Использование','Критерий'],[
    ['FAT '+str(fat),fmt(fat/1.35),fmt(1.35*delta/fat,3),'Выполнен' if fat>=1.35*delta else 'Не выполнен']
    for fat in (36,50,71)],19.5,9.8,9.2,(1,))
note(745,40,'Это оценка по двум статическим состояниям. FAT 50 принят условно. Для подтверждения ресурса нужны сведения о швах, отверстиях и фактическом спектре нагружения.',9.95)
c.showPage()


# 4. Уравнения в детали и контроль методом жёсткости.
page(4,'Проверка расчётной схемы','РАВНОВЕСИЕ     /     ПРОЧНОСТЬ     /     УСТАЛОСТЬ')
para(X,103,'В Truss_39.SLDPRT заданы 205 глобальных переменных SOLIDWORKS. Усилия найдены методом сил. По принципу виртуальных работ Uz(C) = −Σ Nᵢ nᵢ Lᵢ / (EA), где nᵢ получены от единичной силы вниз в C. Растяжение положительно, площадь сечения 144 мм².',stop=133)
rows,sw = [],[]
for key in ('AC','CB','AO','BO','CO','AB','AA','BB','OO'):
    rows.append([key+(' ±' if key[0]!=key[1] else ''),eq('Ndn_'+key,1),eq('Nup_'+key,1),
                 eq('Star_'+key),eq('Range_'+key),eq('EtaBM_'+key,3)])
    r = e['Range_'+key]
    sw.append(S[int(r>=10)+int(r>=25)+int(r>=30)])
table(149,[81,89,89,86,86,85],['Группа','N вниз, Н','N вверх, Н','σ*, МПа','Δσ, МПа','η с изгибом'],rows,19.5,9.9,9.3,(3,),sw)
para(X,361,'В каждой паре ± показано усилие в одной трубе. В σ* к большему |N|/A добавлено напряжение изгиба qL²/(8W) от поперечной составляющей веса q. Размах Δσ = |N вниз − N вверх|/A. Наибольшее σ* равно 17,12 МПа у AO при допустимых 156,67 МПа.',sz=9.8,lh=13.5,color=MUTED,stop=391)
heading(417,'Устойчивость сжатых стержней')
para(X,438,'При расчётной длине, равной длине трубы, критичны стержни AB. По кривой c (α = 0,49) допустимое сжатие равно 2209 Н. С учётом изгиба от веса коэффициент использования η растёт с 0,439 до 0,487. Для общей потери устойчивости при неизменном весе множители внешней силы равны 351,3 вниз и 84,4 вверх. Эти оценки не учитывают выпучивание отдельных труб.',stop=483)
heading(510,'Как жёсткость стыков влияет на результат')
para(X,531,'Внешний расчёт методом конечных элементов (МКЭ) проверяет две идеализации. Шарнирная модель воспроизводит уравнения детали. В раме Эйлера и Бернулли трубы имеют общие повороты в узлах, на опорах повороты свободны. Учтены распределённый вес и кручение с J = 11 664 мм⁴.',stop=563)
rows = [
    ['SOLIDWORKS, уравнения',eq('Uz_dn',5),eq('Uz_up',5),eq('Star_AO'),eq('Range_BO')],
    ['МКЭ, шарниры',*[fmt(float(truss[k,'C']['Uz_mm']),5) for k in ('G+F','G-F')],fmt(peak_truss),fmt(range_truss)],
    ['МКЭ, жёсткие стыки',*[fmt(float(frame[k,'C']['Uz_mm']),5) for k in ('G+F','G-F')],
     fmt(float(crit['abs_max_MPa'])),fmt(float(crit['range_MPa']))],
    ['SOLIDWORKS Simulation',*[fmt(float(joints[k,'C']['Uz_mm']),5) for k in states],
     fmt(max(float(r['peak_up_MPa']) for r in stresses)),fmt(delta)]]
table(574,[161,95,95,85,80],['Метод','Uz вниз, мм','Uz вверх, мм','|σ|, МПа','Δσ, МПа'],rows,17.7,9.8,9.1,(3,))
para(X,680,'Относительно шарнирной схемы Simulation даёт на 0,44 % больший прогиб вниз и на 7,33 % больший размах. Жёсткие стыки передают изгибающие моменты, вес распределён по длине труб. В шарнирной схеме изгиб от веса добавлен только при проверке сечения.',sz=9.95,lh=13.4,stop=710)
note(723,59,'Для моделей с жёсткими стыками расхождение размаха составляет 0,022 %. По всем узлам сетки модуль разности векторов перемещения меньше 0,001 мм. Сравнение подтверждает согласованность двух балочных расчётов в рамках линейной модели.',10.1)
c.showPage()


# 5. Расчёт изолированного стержня и деталировка.
page(5,'Проверка трубы BO и пальца вилки','SOLIDWORKS SIMULATION     /     УЗЕЛ C')
heading(111,'Осевое растяжение одной трубы')
para(X,132,'В SOLIDWORKS Simulation 2026 выполнено статическое исследование BO_check / Static 1. Это отдельная труба без подрезок и отверстий. Один торец полностью закреплён, на другом равномерно распределено усилие из сочетания G + F. Вес повторно не задан.',stop=164)
# Условная схема растяжения, ось X направлена вправо.
x1,x2,y=156,411,209
box(x1,y-12,x2-x1,24,PALE)
for h in (-12,12):
    line(x1,y+h,x2,y+h,NAVY,1.25)
    line(x1,y+h*.8,x2,y+h*.8,MUTED,.65)
line(x1,y-12,x1,y+12,NAVY,1.25)
line(x2,y-21,x2,y+21,NAVY,2.1)
for t in range(-18,20,6):
    line(x2,y+t,x2+7,y+t-5,MUTED,.7)
for t in (-10,-5,0,5,10):
    arrow(x1,y+t,x1-27,y+t,GREEN,.93,3.5)
text(116,212,eq('Ndn_BO')+' Н',10.6,'b',GREEN,'r')
text((x1+x2)/2,y+3.4,'L = '+eq('L_BO',3)+' мм',10.3,'m',NAVY,'c')
text(x2+17,212,'Заделка',10.3,'m',MUTED)
text(X,247,f'Сетка содержит {ne:,} элементов и {nn:,} узлов. Реакция по X равна {int(rx)} Н с точностью вывода решателя.'.replace(',',' '),9.6,'m',MUTED,limit=WIDTH)
table(262,[183,120,105,108],['Величина','Стержень','Simulation','Разница'],[
    ['Осевое удлинение, мм',fmt(du,7),fmt(ux,7),fmt((ux/du-1)*100,3,True)+' %'],
    ['Напряжение, МПа',fmt(sn,3),fmt(vm,3),fmt((vm/sn-1)*100,2,True)+' %'],
    ['Энергия деформации, Дж',fmt(e['Ndn_BO']*du/2000,6),fmt(energy,6),fmt((energy/(e['Ndn_BO']*du/2000)-1)*100,3,True)+' %']
],21.5)
para(X,369,'Удлинение по формуле NL/(EA) и энергия N²L/(2EA) близки к результатам объёмной модели. В таблице сопоставлены среднее N/A и узловой максимум по Мизесу. Заделка сдерживает поперечное сужение. Локальный пик зависит от сетки и закрепления, переносить его на сварной стык фермы нельзя.',stop=415)
heading(442,'Палец Ø16 мм в узле C')
para(X,463,'В модели центры щёк вилки расположены на расстоянии 66 мм друг от друга. В записке предварительно принято 60 мм. При сосредоточенной силе посередине пролёта пальца оценка статического запаса снижается с 1,67 до 1,52.',stop=494)
# Расчётная схема пальца.
xx,xx2,ym=X+15,X+169,544
mid=(xx+xx2)/2
box(xx-7,ym-3,xx2-xx+14,6,NAVY)
for h in (xx,xx2):
    arrow(h,ym+27,h,ym+4,GREEN,1.3,4)
    text(h,ym+40,'F / 2',9,'m',GREEN,'c')
arrow(mid,ym-33,mid,ym-5,ALERT,1.4,5)
text(mid+8,ym-22,'F',10,'b',ALERT)
text(mid,ym+21,'s = 66 мм',10.2,'m',NAVY,'c')
text(249,522,'Изгиб     8Fs / (πd³)',10.6,'m',INK)
text(END,522,eq('PinBend')+' МПа',10.6,'b',NAVY,'r')
text(249,543,'Двойной срез     2F / (πd²)',10.6,'m',INK)
text(END,543,eq('PinShear')+' МПа',10.6,'b',NAVY,'r')
line(249,553,END,553)
text(249,571,'Оценка по Мизесу     √(σ² + 3τ²)',10.4,'m',INK)
text(END,571,eq('PinEq')+' МПа',10.6,'b',ALERT,'r')
para(X,611,'Для стали S235 при запасе 1,5 допустимо 156,67 МПа. Предельное расстояние между реакциями равно 66,84 мм. Изгиб и средний срез совмещены условно. Размах изгибных напряжений достигает 307,74 МПа. Для оценки ресурса пальца нужны расчёт контакта и данные об усталости детали.',stop=655)
heading(681,'Смятие стенок коллектора и срез шва')
para(X,702,'Если работают только две внешние стенки толщиной 2 мм, среднее давление F/(2td) равно '+eq('HubBearing')+' МПа. Для шва раскоса BO с расчётной толщиной 1,4 мм и длиной 60 мм среднее напряжение среза от осевой силы равно '+eq('WeldShear')+' МПа. Эти оценки не учитывают концентрацию напряжений.',stop=734)
note(748,37,'От отверстия Ø16,5 мм до грани ряда труб остаётся 1,75 мм. Для проверки на вырыв нужно учесть совместную работу соседних стенок и соединяющих их швов.',9.9)
c.showPage()

# 6. Сравнение из записки и независимое чтение результатов по длине AB.
page(6,'Сравнение конструкций','ВЫБОР СХЕМЫ')
para(X,104,'Конструкции из записки сопоставлены при пролёте 2050 мм и силе ±3750 Н. Во всех схемах использованы трубы 20 × 20 × 2 мм. В таблице приведены масса основных труб, прогиб в точке приложения силы и результат проверки по FAT 50 на 2 млн циклов.',stop=134)
variants = read('check/comparison.csv')
rows=[]
for i,row in enumerate(variants):
    name,mass_t,max_s,range_s,uz,ok=list(row.values())
    rows.append([name,mass_t,max_s,range_s,uz,'Да' if ok=='Условно' else 'Нет'])
table(149,[162,68,76,74,73,63],['Конструкция','Масса, кг','|σ|, МПа','Δσ, МПа','|Uz|, мм','FAT 50'],rows,20.7,9.4,9.2,(5,))
para(X,333,'Для пространственной фермы в таблице дана шарнирная схема. В Simulation с жёсткими стыками прогиб C равен 0,282 мм, размах 32,25 МПа. Выбор схемы сохраняется. При превышении предела текучести линейный расчёт применялся только для отсева схем.',sz=9.9,lh=13.4,color=MUTED,stop=362)
heading(392,'Прогиб трубы AB− по данным SOLIDWORKS')
text(X,413,'Uz, мм',9.4,'m',MUTED)
for x,col,lab in ((248,NAVY,'Static 1, сила вниз'),(414,GREEN,'Static 2, сила вверх')):
    line(x,410,x+16,410,col,2)
    text(x+21,413,lab,9.1,'m',INK)
gx=lambda x: X+34+x*(WIDTH-50)/2050
gy=lambda z: 436-z*173
for i in range(5):
    u=-i*.2
    line(gx(0),gy(u),gx(2050),gy(u),GRID if i else MUTED,.7)
    text(gx(0)-7,gy(u)+3,fmt(u,1) if i else '0',8.8,'m',MUTED,'r')
for x in (0,500,1000,1500,2050):
    line(gx(x),gy(0),gx(x),gy(-.8),GRID,.5)
    text(gx(x),591,str(x),9.2,'m',MUTED,'c')
for k,col in zip(states,(NAVY,GREEN)):
    pts=[(0.,0.)]+sorted((float(n['X_mm']),float(n['Uz_mm'])) for n in mesh if n['case']==k and n['members']=='AB-')+[(2050.,0.)]
    assert len(pts)==71
    for (x,z),(b,d) in zip(pts,pts[1:]):
        line(gx(x),gy(z),gx(b),gy(d),col,1.8)
    x,z=min(pts,key=lambda p:p[1])
    dot(gx(x),gy(z),2.9,col)
    text(gx(x),gy(z)-10,fmt(z,4),9.6,'b',col,'c')
text(END,608,'Координата от опоры A−, мм',9.2,'m',MUTED,'r')
heading(635,'Почему выбрана пространственная ферма')
para(X,657,'Среди рассмотренных балок минимальная стопка, проходящая FAT 50, содержит 15 труб. Плоская ферма легче, но её размах превышает допустимые 37,04 МПа. Рамы без раскосов не проходят по прогибу и прочности. У пространственной фермы масса труб на 52 % меньше, чем у выбранной балки. Раскосы воспринимают основную нагрузку осевыми усилиями.',stop=702)
note(717,65,'Для раскосов BO размах 32,25 МПа ниже допустимых 37,04 МПа при FAT 50. Запас пальца Ø16 мм в узле C составляет 1,52 при требуемом значении 1,50. Отдельной проверки требуют контакт, усталость пальца и швов, а также крепления опор на отрыв.',10.25)
c.showPage()
c.save()
pdf = PdfReader(OUT)
assert len(pdf.pages)==6 and all(len(p.extract_text())>950 for p in pdf.pages)
print('Analysis.pdf', OUT.stat().st_size, [len(p.extract_text()) for p in pdf.pages])
