"""Independent 2D check of Gears.cs. Run with Python 3 and NumPy.

All dimensions are in millimetres. The two axes are on the X axis. Sweep
one pinion pitch (all other positions repeat). Wheel radial interpolation
is valid because the complete active wheel profile lies above its base.
"""
import numpy as np
from math import atan, atan2, cos, pi, sin, sqrt, tan


def arc(center, a, b, n=128):
    delta = np.angle((b-center)/(a-center))
    assert abs(delta) < pi
    return center+(a-center)*np.exp(1j*np.linspace(0, delta, n+1))


def profile(m, z, dev, parts, limits):
    a = pi/9
    x = .18486771683647732 if m == .5 else 0.
    r, fillet, pitch = m*z/2, .2*m, 2*pi/z
    rb = r*cos(a)
    ra = r + m*(1+x) - (2*x*m-.18 if x else 0.)
    rf = r - m*((1.35 if x else 1.4)-x)
    sigma = (pi/2+2*(x-dev/m)*tan(a))/z+tan(a)-a
    t0 = max(0., (sqrt(max(0., (rf+fillet)**2-rb**2))-fillet)/rb)
    t1 = sqrt((ra/rb)**2-1)

    def flank(t):
        return rb*(1+1j*t)*np.exp(1j*(sigma-t))

    # Sweep the right-hand half of one tooth from root to crest.
    stem = rb*sqrt(1+t0**2) if t0 else sqrt(rf**2+2*rf*fillet)
    beta = np.angle(flank(t0))+atan2(fillet*cos(atan(t0)), stem+fillet*sin(atan(t0)))
    start = stem*np.exp(1j*np.angle(flank(t0)))
    root = rf*np.exp(1j*beta)
    contour = [arc(0, rf*np.exp(1j*pitch/2), root),
               arc((rf+fillet)*np.exp(1j*beta), root, start),
               np.linspace(start, flank(t0), 32)]
    error = 0.
    for i in range(parts):
        pts = flank(t0+(t1-t0)*(i+np.linspace(0, 1, 513))/parts)
        p, q, u = pts[0], pts[256], pts[-1]
        v = np.array([q-p, u-p])
        cx, cy = np.linalg.solve(np.stack([v.real, v.imag], axis=1)*2, abs(v)**2)
        center = p+cx+1j*cy
        error = max(error, np.max(abs(abs(pts-center)-abs(p-center))))
        contour.append(arc(center, p, u))
    contour.append(arc(0, flank(t1), ra))
    half = np.concatenate(contour)
    assert abs(np.min(abs(half))-rf) < 1e-8
    assert abs(np.max(abs(half))-ra) < 1e-8
    assert np.max(np.diff(np.angle(half))) < 1e-9

    # Place a roller on the gap bisector until it first touches either flank.
    roller_dia, lower, upper = limits
    u = half*np.exp(-1j*pitch/2)
    u = u[abs(u.imag) <= roller_dia/2]
    extent = u.real+np.sqrt((roller_dia/2)**2-u.imag**2)
    span = 2*max(extent)+roller_dia
    outline = np.r_[np.conj(half), half[::-1]]
    area = z/2*np.sum((np.conj(outline[:-1])*outline[1:]).imag)
    if m == .3 and z == 28:
        # Integral shaft, end chamfer and the blend against the pinion.
        volume = 7*area+pi*(9*27-3*.3**2+.3**3/3+3*.2**2+.2**3/3)
    else:
        bore = {28: 1.5, 70: 3., 224: 5.}[z]
        holes = pi*6*5**2 if z == 224 else 0.
        volume = 6*(area-pi*bore**2-holes)-2*pi*(bore*.2**2+.2**3/3)
    print(f'm={m}, z={z:3d}, profile deviation {error*1000:.4f} um, '
          f'over pins {span:.5f} mm ({lower:.5f} ... {upper:.5f}), '
          f'volume {volume:.3f} mm3, mass {volume*.00785:.4f} g')
    assert lower < span < upper
    assert error < .001
    return outline


def check(m, center, zw, d1, d2, limits1, limits2):
    p = profile(m, 28, d1, 5, limits1)
    w = profile(m, zw, d2, 3 if zw == 70 else 2, limits2)
    tp, tw = 2*pi/28, 2*pi/zw
    p = np.concatenate([p*np.exp(1j*k*tp) for k in range(-5, 6)])
    min_gap = float('inf')
    for phase in np.linspace(0, tp, 361):
        v = p*np.exp(1j*phase)-center
        v = v[abs(v) < max(abs(w))+.05]
        wheel_angle = tw/2 - phase*(28/zw)
        theta = (np.angle(v)-wheel_angle+tw/2) % tw-tw/2
        radial_gap = abs(v)-np.interp(theta, np.angle(w), abs(w))
        min_gap = min(min_gap, np.min(radial_gap))
    print(f'28/{zw}, minimum radial clearance relative to wheel '
          f'{1000*min_gap:.3f} um, nominal normal backlash {2000*sin(pi/9)*(d1+d2):.3f} um')
    assert min_gap > .005


if __name__ == '__main__':
    check(.5, 24.68, 70, .034, .041, (.866, 15.282451, 15.335493), (.866, 36.286688, 36.356278))
    check(.3, 37.8, 224, .030, .0485, (.511, 9.017464, 9.067936), (.511, 67.768163, 67.857155))
