"""Воспроизводимый расчёт. Длины в мм, силы в Н, моменты в Н·мм, инерция в кг·м²."""
from math import pi, tan, acos, cos, sin, sqrt, hypot, degrees
from pathlib import Path
import json
root=Path(__file__).resolve().parent
a=pi/9
def inv(t):return tan(t)-t
def solve_inv(rhs):
    lo,hi=0,1
    for _ in range(65):
        mid=(lo+hi)/2
        if inv(mid)<rhs:lo=mid
        else:hi=mid
    return (lo+hi)/2

def pair(m,p,q,delta,roll,fr,ehs,th,fa,jn,fi,k,em):
    center=m*(p+q)/2
    aw=center+delta
    angle=acos(center*cos(a)/aw)
    x=(p+q)*(inv(angle)-inv(a))/(4*tan(a))
    dy=2*x-delta/m
    gears=[]
    for j,z in enumerate((p,q)):
        d=m*z
        db=d*cos(a)
        da=d+2*m*(1+x-dy)
        df=d-2*m*(1+(0.35 if m>=.5 else .4)-x)
        def pins(dev):
            r=inv(a)+roll/db-pi/(2*z)+2*(x-dev/1000/m)*tan(a)/z
            return roll+db/cos(solve_inv(r))
        gears.append(dict(z=z,m=m,d=d,da=da,df=df,db=db,dw=d*aw/center,
                          x=x,D=roll,M=pins(0),Mmax=pins(ehs[j]),Mmin=pins(ehs[j]+th[j]),Fr=fr[j]))
    eps=(sum(sqrt(t['da']**2-t['db']**2)/2 for t in gears)-aw*sin(angle))/(pi*m*cos(a))
    jmax=.7*sum(ehs)+sqrt(.5*(sum(t*t for t in th)+2*fa**2)+sum(t*t for t in fr))
    ferr=k*sum(hypot(f,e) for f,e in zip(fi,em))
    toarc=21.6/pi/(m*q)
    return dict(aw=aw,alpha=degrees(angle),u=q/p,dy=dy,eps=eps,gears=gears,jmax=jmax,jmin=jn/cos(a),
                jarcmax=toarc*jmax,jarcmin=toarc*jn/cos(a),ferr=ferr,farc=toarc*ferr)
one=pair(.5,28,70,.18,.866,[18,22],[18,22],[32,38],16,9,[33,39],.83,[25,12])
two=pair(.3,28,224,0,.511,[16,26],[16,26],[28,45],18,11,[31,44],.98,[12,30])
pairs=[one,two]
g1,g2,g3,g4=[g for pair_ in pairs for g in pair_['gears']]
def eta(pair_,M):
    u,v=pair_['gears']
    fn=2*M/(v['d']*cos(pair_['alpha']*pi/180))
    return 1-pi*.08*(1/u['z']+1/v['z'])*(fn+3)/(fn+.2)
def train(M):
    out=M+1.92
    e2=eta(two,out)
    mid=out/(8*e2)+1.08
    e1=eta(one,mid)
    inp=mid/(2.5*e1)
    return dict(out=out,e2=e2,mid=mid,e1=e1,inp=inp,eff=M/(20*inp))
nom=train(330)
check=train(550)
start=train(0)
def tooth(pair_,n,T,b,kb,kf):
    p=pair_['gears'][0]
    u=pair_['u']
    ft=2*T/p['dw']
    fr=ft*tan(pair_['alpha']*pi/180)
    v=pi*p['d']*n/60000
    w=.06*4.7*v*sqrt(pair_['aw']/u)
    f=2*T/p['d']
    kv=1+w*b/f
    h=sqrt(.175*206000)*2.5*.95*sqrt((f+w*b)*(u+1)*kb/(b*p['d']*u))
    y=.484-2.87/p['z']
    s=(f+w*b)*kf/(b*p['m']*y)
    return dict(ft=ft,fr=fr,fn=hypot(ft,fr),v=v,w=w,kv=kv,H=h,F=s)
t1=tooth(one,3000,check['inp'],6,1.23,1.47)
t2=tooth(two,1200,check['mid'],6,1.45,1.75)
def shaft(d,L,loads,T,n,C):
    # Консервативное сечение постоянного диаметра. Ось от задней опоры.
    def plane(i):
        B=-sum(z*p[i] for z,*p in loads)/L
        A=-sum(p[i] for z,*p in loads)-B
        def M(x):
            return A*x+B*max(0,x-L)+sum(p[i]*max(0,x-z) for z,*p in loads)
        def f(x):
            return (A*(x**3-L**2*x)+B*max(0,x-L)**3+sum(p[i]*max(0,x-z)**3 for z,*p in loads))/(6*206000*pi*d**4/64)
        return A,B,M,f
    ax,bx,mx,fx=plane(0)
    ay,by,my,fy=plane(1)
    ra,rb=hypot(ax,ay),hypot(bx,by)
    M=hypot(mx(L),my(L))
    s,t=32*M/(pi*d**3),16*T/(pi*d**3)
    P=1.3*max(ra,rb)
    return dict(ax=ax,ay=ay,bx=bx,by=by,A=ra,B=rb,M=M,deflections=[1000*hypot(fx(x),fy(x)) for x,*_ in loads],
                sigma=s,tau=t,vm=hypot(s,sqrt(3)*t),SF=1/hypot(2.2*s/220,1.8*t/310),
                theta=32*T/(pi*8e4*d**4),P=P,Creq=P*(60*n*1e4/1e6)**(1/3),Lh=(C/P)**3*1e6/(60*n))
middle=shaft(6,10,[(17,t1['fr'],t1['ft']),(27.5,-t2['fr'],t2['ft'])],check['mid'],1200,2340)
output=shaft(8,9,[(27,t2['fr'],t2['ft'])],550,150,3450)

# Объёмы деталей в мм³ по позициям спецификации из моделей SOLIDWORKS.
# Для пружины взято приближение объёма в свободном состоянии после шлифования.
volumes=[173737.332,68459.224,884.462,5617.606,17911.329,7783.195,
         4326.143,1519,824.354,4366.695,1139.563]
masses={i:v*(2780 if i<=2 else 7850)*1e-9 for i,v in enumerate(volumes,1)}
# Габаритные модели покупных изделий не используют для определения массы.
b17,b18=.017,.0242  # масса пары подшипников, кг
# Винты в модели имеют номинальный профиль. Для оценки массы берём
# резьбу на всей длине стержня. У гайки материал при пересчёте добавляется.
def threaded_mass(v,d,p,length):
    d2=d-.649519*p
    return (v-pi/4*(d*d-d2*d2)*length)*7850e-9
fasteners=(3*threaded_mass(22.793,2,.4,4.9)+6*threaded_mass(310.219,3,.5,35)+
           threaded_mass(646.598,8,1,-6.8)+(86.473+2*199.185)*7850e-9)
mass=dict(volume_mm3=volumes,parts_kg=masses,housing_kg=masses[1]+masses[2],
          custom_kg=sum(masses.values()),bearings_kg=b17+b18,motor_kg=.130,
          estimated_fasteners_kg=fasteners)
mass['total_kg']=sum(mass[k] for k in ('custom_kg','bearings_kg','motor_kg','estimated_fasteners_kg'))

# Только для инерции зубчатые венцы заменены дисками по делительному диаметру.
def disc(D,d,L):
    m=pi/4*(D**2-d**2)*L*7.85e-6
    return m,m*(D**2+d**2)/8e6
m1,J1=disc(14,3,6)
m2,J2=disc(35,6,6)
m3,J3=disc(8.4,0,7)
ms,Js=disc(6,0,27)
m4,J4=disc(67.2,10,6)
mh,Jh=disc(10,0,6)
m4-=6*mh
J4-=6*(Jh+mh*.025**2)
# Для верхней оценки берём массы деталей выходного узла с точностью до 0,1 г.
mv,md,mp,mw,ml=(round(masses[i],4) for i in range(6,11))
JI=1.08e-6+J1
JII=J2+J3+Js+b17*.0095**2
Jdown=(mv+md)*.018**2+mp*.01025**2+mw*.011**2+ml*.014**2+.012*.011**2
JIII=J4+Jdown+5e-5+b18*.011**2
Jred=JI+JII/2.5**2+JIII/20**2
T3=330+1.92+260000*JIII
T2=T3/(8*eta(two,T3))+1.08+2080000*JII
T1=T2/(2.5*eta(one,T2))+5200000*JI
dyn=dict(m1=m1,m2=m2,m3=m3,ms=ms,m4=m4,J1=J1,J2=J2,J3=J3,Js=Js,J4=J4,Jdown=Jdown,
         JI=JI,JII=JII,JIII=JIII,Jred=Jred,T3=T3,T2=T2,T1=T1,Tclutch=343+1.92+260000*(Jdown+b18*.011**2),
         I=T1/23.4+.0369,U=3000/408+2.32*(T1/23.4+.0369),tr=pi*5/260)
c=81000*2.5**4/(8*4*18**3)
w=18/2.5
K=(4*w-1)/(4*w-4)+.615/w
clutch=dict(c=c,F2=5*c,F3=6*c,K=K,M=2*.2*5*c*14,p=5*c/(pi*(18**2-10**2)),tau=K*8*6*c*18/(pi*2.5**3))
# Для расчёта мёртвого хода в контрольном режиме приняты номинальные диаметры.
torsion=[10800/pi*32*T*l/(pi*8e4*d**4)/i for T,l,d,i in [(check['inp'],8,3,20),(check['mid'],10.5,6,8),(550,45.5,6.5,1)]]
accuracy=dict(fminarc=.71*21.6/pi*(.75*(33+39)/35/8+.99*(31+44)/67.2),jmin=one['jarcmin']/8+two['jarcmin'],jmax=one['jarcmax']/8+two['jarcmax'],
              ferr=one['farc']/8+two['farc'],torsion=torsion,total=sum(torsion)+one['jarcmax']/8+two['jarcmax'])
# Пределы по табл. 9 ГОСТ 9178-81 и на чертеже поз. 1 (мкм).
accuracy.update(fa_gost=[16,20],fa_drawing=[16,18],
                reversal=2*sum(torsion)+accuracy['jmax'],
                flat_clearance=0.015+0.009,diametric_clearance=0.015+0.014)

# Учитываем нижний предельный диаметр проточки и верхний допуск усилия.
dslot=6.5-.090
Fmax=101.7+5.1
def torsion_rate(T,d,area=1):
    return T/(80000*area*pi*d**4/32)
def thread(d,p,z,Q):
    d3=d-1.22687*p
    D1=d-1.08253*p
    return dict(d3=d3,D1=D1,pitch=p,z=z,Q=Q,sigma=1.3*Q/(pi*d3*d3/4),
                tau=Q/(.75*pi*d3*z*p),pressure=4*Q/(pi*(d*d-D1*D1)*z))
threads=[thread(2,.4,4,70),thread(3,.5,15,90),thread(8,1,5,107)]
sigma_slot=4*Fmax/(pi*dslot**2)
tau_slot=16*550/(pi*dslot**3)
tau_hole=1.514*16*550/(.746*pi*6.8**3)
critical=dict(slot_d=dslot,spring_load_max=Fmax,sigma_slot=sigma_slot,tau_slot=tau_slot,
              yield_slot=540/(3*hypot(sigma_slot,2*tau_slot)),
              fatigue_slot=1/hypot(3*sigma_slot/220,3*tau_slot/130),
              tau_hole=tau_hole,yield_hole=540/(2*tau_hole),
              theta_slot=torsion_rate(550,dslot),theta_hole=torsion_rate(550,6.8,.746),
              theta_motor=torsion_rate(check['inp'],2.993))
for result,T,s_y,C0 in [(middle,check['mid'],650,950),(output,550,540,1370)]:
    result.update(d_tau=(16*T/(pi*16))**(1/3),d_theta=(32*T/(pi*80000*5e-5))**.25,
                  yield_shoulder=s_y/(2*hypot(result['sigma'],2*result['tau'])),
                  SF_reversed=1/hypot(2.2*result['sigma']/220,1.8*result['tau']/130),
                  safety_static_bearing=C0/result['P'])
spring_index_max=(20.7-2.48)/2.48
Kmax=(4*spring_index_max-1)/(4*spring_index_max-4)+.615/spring_index_max
clutch.update(Fmax=Fmax,K_extreme=Kmax,
              tau_extreme=Kmax*8*Fmax*(20.7-2.48)/(pi*2.48**3),
              tau_allow=.25*1810,F_required=475/(2*.2*14),
              friction_for_setting=475/(28*(101.7-5.1)),
              moment_turn=2*.2*14*c)
joint=dict(bond_stress=[2*T/(pi*d**2*5.6) for T,d in [(35,3),(75,6)]],
           pin_shear=4*(550/6.8)/(pi*2**2),pin_bearing=2*(550/6.8)/(2*6.8),
           finger_bending=32*55*8/(pi*4**3),finger_shear=4*55/(pi*4**2),
           flat_pressure=3*550/(2*4*2.7**2))
clearance=dict(min_axial=7.95-.10-1.05-6.02,max_axial=8.05+.10-.95-5.98,
               lid_disk=23.4-(.1+8.05+3.53+6.02+4.53),
               flat_margin=5.98-5.84,spring_radial=(24-20.7)/2)
Irun=.0369+nom['inp']/23.4
dyn.update(Irun=Irun,Urun=3000/408+2.32*Irun,
           duty_max=(1.16**2-Irun**2)/(dyn['I']**2-Irun**2),
           Irms_one_sec=sqrt(dyn['tr']*dyn['I']**2+(1-dyn['tr'])*Irun**2))
if __name__=='__main__':
    assert one['u']*two['u']==20 and all(p['eps']>1 for p in pairs)
    assert 550/(8e4*.746*pi*6.8**4/32)<5e-5
    assert 6<g3['df'] and 37.8-3-g4['da']/2>0
    assert 35-g4['da']/2>1 and 24.68>13+9.5
    assert dyn['Tclutch']<455<clutch['M']<495<550
    assert dyn['I']<2 and dyn['U']<24 and nom['inp']<26.3
    assert max(t1['H'],t2['H'])<(2*269+70)/1.25 and max(t1['F'],t2['F'])<120
    assert all(s['theta']<5e-5 and s['Lh']>1e4 for s in [middle,output])
    assert max(middle['deflections']+output['deflections'])<.03*.3*1000
    assert all(v>=7 for v in (critical['yield_slot'],critical['yield_hole'],
                              middle['yield_shoulder'],output['yield_shoulder']))
    assert max(critical[k] for k in ('theta_slot','theta_hole','theta_motor'))<5e-5
    assert min(critical['fatigue_slot'],middle['SF_reversed'],output['SF_reversed'])>1.5
    assert clutch['tau_extreme']<clutch['tau_allow'] and min(clearance.values())>0
    assert all(t['sigma']<160 and t['tau']<120 and t['pressure']<64 for t in threads)
    assert max(joint['bond_stress'])<2.7 and joint['flat_pressure']<60
    assert all(x<=y for x,y in zip(accuracy['fa_drawing'],accuracy['fa_gost']))
    assert dyn['Irms_one_sec']<1.16 and 0<dyn['duty_max']<1
    values={k:globals()[k] for k in 'pairs nom check start t1 t2 middle output mass dyn clutch accuracy threads critical joint clearance'.split()}
    data=json.dumps(values,ensure_ascii=False,indent=2)
    (root/'calculation.json').write_text(data,encoding='utf8')
    print(data)
