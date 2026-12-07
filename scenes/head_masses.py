"""Head macro as masses: cranium, maxilla, mandible, chin, zygomatics, brow, nose sweep, ears, neck, fused with fillets, carved
sockets/nostrils/mouth/ear cups. Returns (V,F). x right, y back (face at -y), z up. Only general calls (mass1.ellipsoid, sweep_field, fuse)."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core']
import core41 as C
from mass1 import ellipsoid as E

# MSC_PRIM: ONE RULE FOR ALL 451 MASSES. Every mass is an ellipsoid or a superellipsoid, so its curvature inside itself is
# fixed by its radii and the surface between the joins is flat by construction - which is the defect the frame shows. This
# gives every mass the primitive's two shape terms, derived from the mass's OWN radii and nothing else: the long axis is
# its longest radius, the perpendicular direction it bends along is its second-longest, the taper is a fixed fraction and
# the bend amplitude a fixed fraction of its smallest radius. No per-mass tuning, no table of numbers for this face.
PRIM = os.environ.get('MSC_PRIM', '0') == '1'
# THE TERMS ARE DISTANCES, NOT FRACTIONS. Measured at 04:55: a 35% taper is 25 mm on the cranium (70 mm radius) and 1.7 mm
# on a 5 mm mass, so one rule boxed the vault and barely touched the small masses. A form at a surface is a distance, so the
# taper is PRIM_D mm of radius change along the mass's own axis (k = PRIM_D / r_axis) and the bend is PRIM_DB mm.
PRIM_D = float(os.environ.get('MSC_PRIM_D', '3.0')) / 1000.0     # absolute taper distance, mm
PRIM_DB = float(os.environ.get('MSC_PRIM_DB', '2.0')) / 1000.0    # absolute bend, mm
PRIM_FRAC = float(os.environ.get('MSC_PRIM_FRAC', '0.18'))        # and never more than this fraction of the mass's own axis
# THE DISTANCE-FROM-JOIN RULE, 05:16. prof is a wedge: its largest effect sits at the ENDS of a mass's own axis, which is
# where the mass meets its neighbours, so the shape term adds a border exactly where the surface already has one. The
# parent's rule is the opposite - the border of a displacement must land where the surface already turns - so the term is
# a bulge: k*(1 - t^2) along the axis, zero at both ends of the mass, largest in the middle, no new border anywhere. Same
# cap as before (never more than BULGE_FRAC of the mass's own axis) and the same absolute distance in mm.
BULGE = float(os.environ.get('MSC_PRIM_BULGE', '0')) / 1000.0     # absolute bulge distance, mm
BULGE_F = float(os.environ.get('MSC_PRIM_BULGE_FRAC', '0.18'))    # capped at this fraction of the mass's own axis
# THE DISTANCE-FROM-JOIN RULE ON THE FINISHED SURFACE, 05:16. The parent's acceptance test is the upper lip, 13.7 deg/mm,
# which did not move across two builds of the wedge: a mass's own boundary is exactly where a per-mass shape term has to
# vanish, and the lip's seam is the boundary BETWEEN two masses, so no per-mass term can reach it. This one is applied
# after the fuse, as a function of distance from the join and nothing else: material added in the crease with a wide
# gentle ramp, JOINFILL at the join, falling off as exp(-(d/JOINL)^2). Far from a join the displacement is zero, so its
# border lands on surface that is already smooth and adds no edge of its own - the parent's rule for where a border goes.
JOINFILL = float(os.environ.get('MSC_JOINFILL', '0')) / 1000.0    # amplitude at the join, mm
JOINL = float(os.environ.get('MSC_JOINL', '4.0')) / 1000.0        # falloff length, mm
JOIN_MM = float(os.environ.get('MSC_JOIN_MM', '2.0'))             # a vertex is at a join when a second mass boundary is this close
if PRIM or BULGE > 0:
    _E0 = E
    def E(*a, **kw):
        rr = np.asarray(a[1] if len(a) > 1 else kw.get('radii'), float)
        ax = int(np.argmax(rr))
        perp = [i for i in range(3) if i != ax]
        sa = perp[int(np.argmax(rr[perp]))]
        kw = dict(kw)
        # THE SMALLER OF THE TWO, so a 70 mm cranium gets the fixed distance and a 5 mm mass gets a gentle relative one and
        # nothing is asked to deform by more than PRIM_FRAC of its own size. The ear is the test case: it is a compound of
        # small masses, and an uncapped distance broke it at 04:55.
        rax = max(float(rr[ax]), 1e-6)
        if PRIM:
            kw.setdefault('prof', (ax, min(PRIM_D, PRIM_FRAC * rax) / rax))
            kw.setdefault('bend', (ax, sa, min(PRIM_DB, PRIM_FRAC * rax)))
        if BULGE > 0:
            kw.setdefault('bulge', (ax, min(BULGE, BULGE_F * rax) / rax))
        return _E0(*a, **kw)

HEAD_OFF = {t.strip() for t in os.environ.get('MSC_HEAD_OFF', '').split(',') if t.strip()}   # bisection switch: zygomatic / buccal
NOSE_OFF = {t.strip() for t in os.environ.get('MSC_NOSE_OFF', '').split(',') if t.strip()}   # bisection switch: nostril / groove / crease / bridges / masses / all
# 'all' has to be expanded, because every test below names a specific token and nothing tests for 'all' itself. Without
# this, MSC_NOSE_OFF=all was a silent no-op: it measured the unmodified head and looked exactly like a cache collision.
if 'all' in NOSE_OFF: NOSE_OFF |= {'masses', 'nostril', 'groove', 'crease', 'bridges'}
if 'all' in HEAD_OFF: HEAD_OFF |= {'zygomatic', 'buccal', 'brow', 'temple'}
NOLID = os.environ.get('MSC_NO_LID_SHEET') == '1'      # diagnostic switches; in the cache key, or the cache
NOEYECARVE = os.environ.get('MSC_NO_EYE_CARVE') == '1'  # serves the full mesh back and the bisect tests nothing
BROW_Z, NOSE_BASE_Z = 0.032, -0.040
EYE_R = 0.0125
NECK_Z = -0.095 - 0.079 + 0.0   # shoulder line: visible neck 0.079 m below the chin (chin z about -0.095)
SHOULDER_HW = 0.165
ASYM = 0.0      # millimetres: independent small offsets of eye line, nose bridge, mouth, ear height. ZERO, and not settable from the
                # environment (parent's ruling): this is an EXAM body, and a symmetric body makes asymmetry a SIGNAL rather than a
                # parameter. At 1.5 mm the ears differed by 0.75 mm in z and a fault test spent a crop proving it was configured.
                # A presentation face that wants a human asymmetry is a separate, named body built for looking, not this one.
EARF = float(os.environ.get('MSC_EAR_FILLET', '4')) / 1000
CHIN = os.environ.get('MSC_CHIN', '1') == '1'
CHIN_F = float(os.environ.get('MSC_CHIN_FILLET', '14')) / 1000
CHIN_Y = -float(os.environ.get('MSC_CHIN_Y', '80')) / 1000
CHIN_Z = -float(os.environ.get('MSC_CHIN_Z', '72')) / 1000
CHIN_RX = float(os.environ.get('MSC_CHIN_RX', '17')) / 1000
CHIN_RY = float(os.environ.get('MSC_CHIN_RY', '16')) / 1000
CHIN_RZ = float(os.environ.get('MSC_CHIN_RZ', '15')) / 1000
MOUTH_DZ = float(os.environ.get('MSC_MOUTH_DZ', '10.3')) / 1000   # mm: the mouth complex moves DOWN by this much - the spec in LOG_nose_field.md
UP_DZ = float(os.environ.get('MSC_UP_DZ', '2.8')) / 1000       # mm: the upper lip's crest sits this much higher than the shift puts it
UP_SZ = float(os.environ.get('MSC_UP_SZ', '4.2')) / 1000       # mm: the upper lip's vertical sigma - 2.9 gave a 4 mm lip, a real one is 7-8
LIPROLL = os.environ.get('MSC_LIPROLL', '1') == '1'
LIPTUBE = os.environ.get('MSC_LIPTUBE', '0') == '1'   # OFF BY DEFAULT: the tube lip is not better yet (see LOG), so the tree's default build keeps the committed roll
LIPOFF = float(os.environ.get('MSC_LIP_OFF', '0.0')) / 1000   # mm: + is forward of the measured surface
LIPF = float(os.environ.get('MSC_LIP_FILLET', '0')) / 1000
LIP_RU = float(os.environ.get('MSC_LIP_RU', '2.4'))
LIP_RL = float(os.environ.get('MSC_LIP_RL', '2.8'))
LIP_HW = float(os.environ.get('MSC_LIP_HW', '21'))
CREASE = os.environ.get('MSC_CREASE', '1') == '1'
CREASE_D = float(os.environ.get('MSC_CREASE_D', '1.0')) / 1000     # mm: groove depth
CREASE_W = float(os.environ.get('MSC_CREASE_W', '4.0')) / 1000     # mm: groove width at the surface
CREASE_GAP = float(os.environ.get('MSC_CREASE_GAP', '1.2')) / 1000 # mm: how far outside the lip's own edge the groove runs
CREASE_T = float(os.environ.get('MSC_CREASE_TAPER', '0.3'))
# THE LID MARGIN. The eye slot is carved with a zero-radius fillet, which STOPS the surface instead of turning it:
# at h 1.7 the rim is smeared over two cells, so the aperture has no margin (LOG, 02:59: the sharpest border the
# mesh can show near the eye is 40-60 deg on 105-128 scattered edges, not a loop). A border needs curvature along a
# path, so the margin is put on with the crease operator, along the loop the carve itself makes.
LIDCREASE = os.environ.get('MSC_LIDCREASE', '1') == '1'
LID_D = float(os.environ.get('MSC_LID_D', '0.3')) / 1000        # mm: groove depth at the margin
LID_W = float(os.environ.get('MSC_LID_W', '0.9')) / 1000        # mm: groove width at the surface
LID_OFF = float(os.environ.get('MSC_LID_OFF', '0.45')) / 1000    # mm: groove centreline outside the aperture rim. It is W/2, so the
#                                                                  groove's INNER rim lands on the aperture edge: the surface turns there
LID_RIDGE = float(os.environ.get('MSC_LID_RIDGE', '0.0')) / 1000   # mm: roll outside the groove. OFF: one operator, one loop
LID_RW = float(os.environ.get('MSC_LID_RW', '2.6')) / 1000      # mm: the roll's width
LID_N = int(os.environ.get('MSC_LID_N', '28'))                  # samples around the loop
# THE LID AS A ROLL ON THE BALL. The fissure is 25.56 x 10.16 mm on a 25 mm ball, which can only be a LENS on that
# sphere: canthi at the equator (half-width 12.78 against R 12.5), centre 5.08 mm tall and 11.4 mm forward of it.
# A carve cannot make that edge because its rim is wherever the SKIN is, and the skin is 1 to 4.4 mm off the ball.
# So the margin is a tube of radius LID_RR whose centreline is that lens at radius R + LID_CLR, fused to the skin;
# the eye slot then cuts its inner half and the edge that survives is on the sphere, gap = the clearance.
LIDROLL = os.environ.get('MSC_LIDROLL', '0') == '1'
LID_REFINE_R = float(os.environ.get('MSC_LID_REFINE_R', '10')) / 1000   # mm: how far around the rim the refinement reaches. The stipple band sits above the lid, so 10 mm may be short of it
LID_REFINE = int(os.environ.get('MSC_LID_REFINE', '2'))   # 2: refine the eye band two 1-to-4 passes (cell 1.7 -> 0.43 mm) around the true rim before the margin crease is cut. The crease is sub-cell at h 1.7 and averages into a wash without this
LID_RR = float(os.environ.get('MSC_LID_RR', '1.2'))            # mm: the roll's radius
LID_CLR = float(os.environ.get('MSC_LID_CLR', '0.2')) / 1000   # mm: clearance between the roll's centreline and the ball
LID_FA = float(os.environ.get('MSC_LID_FA', '12.78'))          # mm: fissure half-width
LID_FB = float(os.environ.get('MSC_LID_FB', '5.08'))           # mm: fissure half-height
LID_ROLL_F = float(os.environ.get('MSC_LID_ROLL_F', '1.2')) / 1000
# THE CURVATURE TEST. Measured 03:53: the cheek turns at 3.8 deg/mm median where a real head's median is 14.4, and the
# large smooth areas are the deficit, not the features. This adds a turning profile INSIDE one mass as a field term -
# a ripple of amplitude A and wavelength L added to the mass's own field - so the question "can curvature live inside
# the form rather than at the joins" is answered by a measurement on the existing path, with no tracer and no mesh
# change other than the rebuild. A 0.35 mm ripple at 5 mm is 2.9 cells at h 1.7 and turns at about 9.4 deg/mm.
CURV = os.environ.get('MSC_CURV', '0') == '1'
# MSC_CURV_ALL: the same curvature question asked of the WHOLE surface at once, as one term on the finished union rather
# than a ripple on 451 masses. A per-mass term costs 3.25x the field time (451 evals on 200k points: 1.11 s -> 3.62 s,
# measured 03:58), which puts a build past this box's call cap; one term on the union costs about 2 percent.
CURV_ALL = os.environ.get('MSC_CURV_ALL', '0') == '1'
# MSC_FORM: THE SAME QUESTION ASKED WITH FORM INSTEAD OF A PERIOD. The corduroy at 04:24 raised the whole-head p50 5.2x and
# was still not a face, because a periodic term is a texture: its turning repeats at 5 mm whatever the anatomy is doing.
# This term is a sum of LOCALISED smooth swells at anatomical scale - brow ridge, cheekbones, chin, menton, nose bridge,
# temples - each a Gaussian of amplitude A and width sigma, added to the finished union. It is not periodic, its amplitude
# varies with position, and its correlation length is the width of the swells, not a wavelength. A positive A pushes the
# surface OUT (the field is negative inside, so subtracting A moves the zero set outward by A).
FORM = os.environ.get('MSC_FORM', '0') == '1'
_DERIVING = [False]   # True while the term-free build that the form term's parameters are measured on is running
FORM_K = float(os.environ.get('MSC_FORM_K', '1.0'))          # one scale on every amplitude, so the whole term can be swept
# THE PARAMETERS ARE MEASURED OFF THE HEAD, NOT TYPED. Every position below is a landmark the mesh itself reports - the
# frontmost point of the brow ridge on the midline, the widest point of the mid-face band, the frontmost point of the
# symphysis, the lowest point of the chin's front, the least-forward point between brow and nose bridge, the widest
# point of the temporal band - and every amplitude and width is scaled to the head's own measured height and width. No
# number here is a value chosen because it looked right on this one head.
def form_terms(V):
    """Derive the landmark terms from the head's own geometry. Returns [(x, y, z, A, sigma, name, measured_from)].

    THE HEAD'S OWN FRAME FIRST. The mesh carries the neck down to z -310 mm, so a band taken against the mesh's own
    z range lands on the neck and reports the nose tip as the brow (measured: it did, y -114.8 mm at z -12). The frame
    is therefore taken from the FACE: the chin is the lowest midline front vertex, the crown is the highest vertex, and
    every band below is a fraction of that chin-to-crown height. Widths come from the front half only, so the occiput
    cannot be reported as the cheekbone."""
    V = np.asarray(V, float)
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    # THE FACE'S OWN FRAME, ANCHORED ON THE EYE LINE. The neck reaches 60 mm behind the chin, so the mesh's own z range
    # lands on the neck (measured: it reported the neck bottom as the chin, z -310 mm, and the nose tip as the brow).
    # The eye line is a landmark this head already carries as a number (eye_center), and every band below is an
    # anatomical offset from it, not a fraction of a range that the neck can stretch. The face is the front 40 mm.
    y_front = y.min()
    front = y < y_front + 0.040
    midm = (np.abs(x) < 0.015) & front
    z_eye = eye_center(1)[2]
    z_chin = z[front].min(); z_crown = z.max(); H = z_crown - z_chin
    H_low = eye_center(1)[2] - z_chin            # chin to eye line: the frame every lower-face landmark is measured in
    W = x[front].max() - x[front].min()
    A = 0.012 * H                      # amplitude: 1.2% of the chin-to-crown height (about 2.5 mm here)
    sg = 0.090 * W                     # width: 9% of the face width
    T = []
    def pick(mask, want, key):
        i = (np.argmin if want == 'min' else np.argmax)(np.where(mask, key, np.inf if want == 'min' else -np.inf))
        return i
    i = pick(midm & (z > z_eye + 0.008) & (z < z_eye + 0.030), 'min', y)
    T.append((x[i], y[i], z[i], +A, sg, 'brow ridge', 'frontmost midline vertex 8-30 mm above the eye line'))
    j = pick(midm & (z > z_eye - 0.012) & (z < z_eye + 0.008), 'max', y)
    T.append((x[j], y[j], z[j], -A, 0.8 * sg, 'nasion dip', 'least-forward midline vertex 12 mm below to 8 mm above the eye line'))
    for s_ in (1, -1):
        # THE MALAR IS BELOW THE EYE. The widest point of the whole front band was the temporal region (z +20.3, above the
        # eye line), not the cheekbone, so the band is the lower half of the eye-to-chin height.
        k = pick(front & (np.sign(x) == s_) & (z > z_eye - 0.45 * H_low) & (z < z_eye - 0.10 * H_low), 'max', s_ * x)
        T.append((x[k], y[k], z[k], +A, sg, 'zygomatic %+d' % s_, 'widest front vertex in the lower half of the eye-to-chin height'))
    # THE CHIN IS BELOW THE LIP. "Frontmost in the chin band" measured the LOWER LIP (y -111.5, z -71.2) because on
    # this head the lip stands further forward than the chin - a real proportion defect in the committed head. The band
    # is therefore the bottom 18% of the chin-to-eye height, which is under the lip by construction.
    k = pick(midm & (z > z_chin) & (z < z_chin + 0.10 * H_low), 'min', y)   # 0.18 still caught the lip's underside
    T.append((x[k], y[k], z[k], +A, sg, 'symphysis', 'frontmost midline vertex in the bottom 10% of the chin-to-eye height, below the lip'))
    near = (np.abs(x - x[k]) < 0.020) & front & (z < z_chin + 0.020)
    m = pick(near, 'min', z)
    T.append((x[m], y[m], z[m], +0.6 * A, 0.7 * sg, 'menton', 'lowest front vertex within 20 mm of the symphysis'))
    for s_ in (1, -1):
        k = pick(front & (np.sign(x) == s_) & (z > z_eye + 0.012) & (z < z_eye + 0.045), 'max', s_ * x)
        T.append((x[k], y[k], z[k], -0.6 * A, sg, 'temple %+d' % s_, 'widest front vertex 12-45 mm above the eye line'))
    return T

def _form(P, terms=None):
    P = np.asarray(P, float); out = np.zeros(len(P))
    for x, y, z, a, sg, _n, _m in (terms if terms is not None else _FORM_CACHE[0]):
        d2 = (P[:, 0] - x) ** 2 + (P[:, 1] - y) ** 2 + (P[:, 2] - z) ** 2
        out = out - a * np.exp(-d2 / (2.0 * sg ** 2))
    return FORM_K * out
_FORM_CACHE = [None]
def _curv_all(P):
    P = np.asarray(P, float); k = 2.0 * np.pi / CURV_L
    return CURV_A * np.sin(k * P[:, 0]) * np.sin(k * P[:, 2])
CURV_A = float(os.environ.get('MSC_CURV_A', '0.35')) / 1000
CURV_L = float(os.environ.get('MSC_CURV_L', '5.0')) / 1000

def _curv(f, cz, L, A):
    """A turning profile carried by the FIELD: the mass's own distance plus a ripple along z. bmin/bmax are widened
    by A so the analytic box stays a bound."""
    def g(P):
        P = np.asarray(P, float)
        return f(P) + A * np.sin(2.0 * np.pi * (P[:, 2] - cz) / L)
    if hasattr(f, 'bmin'):
        g.bmin = f.bmin - A; g.bmax = f.bmax + A
    return g
SLOT_Z = float(os.environ.get('MSC_SLOT_Z', '5.0')) / 1000     # mm: the eye slot's z half-axis. 5.08 is the fissure's half-height,
#                                                               so at 5.0 the slot is narrower than the lid roll at the top and
#                                                               bottom of the aperture and cuts it in patches (LOG 03:33)
# THE MOUTH AS ONE MASS, 05:35 (parent's direction, the first construction fix). The default mouth is two Gaussian
# swells on the muzzle - an upper pad and a lower pad - so it has two hard rims and a seam between them, which is exactly
# what the diagnosis found: 91% of the upper lip's turning is INSIDE the lip, 3 to 5 mm from any join, at the crest and
# the rim. One swell covers both lips and the mouth line becomes a GROOVE inside it, so the mouth line is a valley in one
# continuous surface instead of a seam between two pads, and the vermilion border is the swell's own turn plus the crease.
MOUTH1 = os.environ.get('MSC_MOUTH1', '0') == '1'
M1_A = float(os.environ.get('MSC_MOUTH_A', '6.0')) / 1000.0     # mm: the swell at the centre of the mouth
M1_HW = float(os.environ.get('MSC_MOUTH_HW', '23.0')) / 1000.0  # mm: half width, the swell dies at the corners
LID_SHEET = int(os.environ.get('MSC_LID_SHEET', '0'))           # 1: the drape as ONE surface instead of ten tube rings
# The drape was ten closed capsule rings per eye, 1.0 mm apart across the canthus and 0.7 over the top, each tube 0.62 mm
# radius, so consecutive rings lap by 0.24 mm there. Measured: 879 edges over 35 deg and 108 over 100 at the outer
# canthus, against 108 / 29 over the upper lid and 3 / 2 under the lower lid - the same construction reading as a valley
# in one place and a fold in another, decided by the local radius of curvature (about 2.6 mm at the canthus end of the
# margin ellipse against a 1.0 mm ring spacing). One ellipsoid over the same footprint has no ring seam to fold.
LID_SHEET_T = float(os.environ.get('MSC_LID_SHEET_T', '0')) / 1000.0   # mm: the sheet's half-thickness; 0 = LID_TUBE_R
CORNER_REFINE = int(os.environ.get('MSC_CORNER_REFINE', '0'))       # 2: two 1-to-4 passes at the commissures. The mouth
# corner is a feature about 1 mm across and the mesh there is 4.48 mm median edge, so the border crease cannot turn around
# it: measured 11.6 deg at the left corner and 13.3 at the right against 60-95 through the body of the border. Same
# sub-cell fault as the lid crease, same operator.
CORNER_REFINE_R = float(os.environ.get('MSC_CORNER_REFINE_R', '4')) / 1000.0   # mm: how far around each commissure
M1_Z = float(os.environ.get('MSC_MOUTH_Z', '-64.5')) / 1000.0   # mm: centre of the mouth body
M1_SZ = float(os.environ.get('MSC_MOUTH_SZ', '11.0')) / 1000.0  # mm: vertical sigma of the whole mouth body
M1_G = float(os.environ.get('MSC_MOUTH_G', '1.8')) / 1000.0     # mm: depth of the mouth line groove
M1_GZ = float(os.environ.get('MSC_MOUTH_GZ', '1.9')) / 1000.0   # mm: its sigma
M1_AUP = float(os.environ.get('MSC_MOUTH_AUP', '0')) / 1000.0    # mm: extra body on the UPPER lip only
M1_ZUP = float(os.environ.get('MSC_MOUTH_ZUP', '-55.0')) / 1000.0  # mm: its centre
M1_SZUP = float(os.environ.get('MSC_MOUTH_SZUP', '4.6')) / 1000.0  # mm: its sigma
M1_ALO = float(os.environ.get('MSC_MOUTH_ALO', '0')) / 1000.0    # mm: extra body on the LOWER lip only
M1_ZLO = float(os.environ.get('MSC_MOUTH_ZLO', '-73.0')) / 1000.0  # mm: its centre
M1_SZLO = float(os.environ.get('MSC_MOUTH_SZLO', '4.8')) / 1000.0  # mm: its sigma
M1_PH = float(os.environ.get('MSC_MOUTH_PHIL', '0')) / 1000.0     # mm: the philtrum groove, depth. 0 = off
M1_PHW = float(os.environ.get('MSC_MOUTH_PHW', '2.2')) / 1000.0   # mm: its half width
M1_PZ0 = float(os.environ.get('MSC_MOUTH_PZ0', '-38.0')) / 1000.0  # mm: philtrum top, at the nose base
M1_PZ1 = float(os.environ.get('MSC_MOUTH_PZ1', '-53.0')) / 1000.0  # mm: philtrum bottom, at the upper border
M1_B = float(os.environ.get('MSC_MOUTH_BORDER', '0')) / 1000.0    # mm: the vermilion border crease, depth. 0 = off
M1_BW = float(os.environ.get('MSC_MOUTH_BW', '3.0')) / 1000.0     # mm: its width
M1_BT = float(os.environ.get('MSC_MOUTH_BTAPER', '0.25'))  # fraction of the border curve the depth fades over at each end
LIP_CREST = []      # 0 = SHARP: the join is a crease, which is the vermilion border
JAW_P = float(os.environ.get('MSC_JAW_POWER', '2.6'))
JAW_CY = -float(os.environ.get('MSC_JAW_CY', '43')) / 1000
JAW_CZ = -float(os.environ.get('MSC_JAW_CZ', '66')) / 1000
JAW_RX = float(os.environ.get('MSC_JAW_RX', '43')) / 1000
JAW_RY = float(os.environ.get('MSC_JAW_RY', '50')) / 1000
JAW_RZ = float(os.environ.get('MSC_JAW_RZ', '41')) / 1000
JAW_PITCH = float(os.environ.get('MSC_JAW_PITCH', '-16'))   # superellipse exponent of the mandible body: 2.6 is a rounded box, and its edge is the chin's hard border
EAR_Y = float(os.environ.get('MSC_EAR_Y', '30')) / 1000   # mm: ear group translation BACK (see the ear block)
EAR_X = float(os.environ.get('MSC_EAR_X', '6')) / 1000    # mm: ear group translation OUT
JAW_F = float(os.environ.get('MSC_JAW_FILLET', '6')) / 1000    # mm: the mandible's own blends (body and jaw angle). 8 pillow, 6 corner, 4 crease
ALAR_GY = os.environ.get('MSC_ALAR_GY', '0') == '1'       # a smooth gate in y on the swell, so its TAIL stops reaching the surface behind the wing (the collision at y -84.6) without narrowing the front or the outer edge
ALAR_GY0 = float(os.environ.get('MSC_ALAR_GY0', '-86.5')) / 1000
ALAR_GW = float(os.environ.get('MSC_ALAR_GW', '1.2')) / 1000
ALAR_SILL = os.environ.get('MSC_ALAR_SILL', '0') == '1'   # the groove UNDER the wing: the swell is additive and fills the sill shadow in, so the sill has to be cut back in
ALAR_SW = float(os.environ.get('MSC_ALAR_SW', '3.0')) / 1000
ALAR_SD = float(os.environ.get('MSC_ALAR_SD', '0.9')) / 1000
ALA_ONE = os.environ.get('MSC_ALA_ONE', '0') == '1'   # the wing built as a swell of the sidewall itself, not a mass with a fillet
ALAR_A = float(os.environ.get('MSC_ALAR_A', '3.0')) / 1000     # mm: how far the wing stands out
ALAR_Q0 = float(os.environ.get('MSC_ALAR_Q0', '0.55'))          # normalised radius where the swell peaks
ALAR_W = float(os.environ.get('MSC_ALAR_W', '0.55'))            # width of the swell in the same units; its border is a Gaussian tail, so it lands on smooth surface
AUC = os.environ.get('MSC_AUC', '1') == '1'    # the alar UNDERCUT, ON BY DEFAULT from 5ace05cf: the groove re-cut at the junction the mesh reports (y -85..-89, |x| 14..16, z -28..-32) instead of 7 mm forward of it. A mesh-space carve displaces along normals and can only ADD a discontinuity; an SDF carve removes material in three dimensions, which is the only way to get a surface that turns back under itself
AUC_CX = float(os.environ.get('MSC_AUC_CX', '14.5')) / 1000   # mm outboard from the nose axis
AUC_CY = float(os.environ.get('MSC_AUC_CY', '-86.5')) / 1000
AUC_CZ = float(os.environ.get('MSC_AUC_CZ', '-30.5')) / 1000
AUC_RX = float(os.environ.get('MSC_AUC_RX', '2.0')) / 1000    # mm: how far the carve eats inboard, i.e. how thin the free rim is left (wing outer edge is at |x| 17.2 at 0.80 scale)
AUC_RY = float(os.environ.get('MSC_AUC_RY', '4.0')) / 1000    # mm: along the junction line
AUC_RZ = float(os.environ.get('MSC_AUC_RZ', '3.0')) / 1000    # mm: up the sidewall
AUC_F = float(os.environ.get('MSC_AUC_FILLET', '0')) / 1000  # mm: 0 = SHARP, which is the only setting mass1.fillet_fuse allows at h 1.7 anyway (a rolled rim needs two cells = 3.4 mm). A rim is meant to be crisp; 3.5 on the old groove is what made it a dish
AUC_ROT = float(os.environ.get('MSC_AUC_ROT', '25'))           # deg about x, both sides the same sign: the junction runs back and up, so the carve tilts with it
ALA_SCALE = float(os.environ.get('MSC_ALA_SCALE', '0.80'))   # the wing's size relative to the ellipsoid that folds into the sidewall. 0.80 is the pair the undercut was measured with: at 1.00 the mass sets breadth 36.8 but folds at 156.7, at 0.65 the junction is sharper still (169.4) AND out of band
ALA_F = float(os.environ.get('MSC_ALA_FILLET', '7')) / 1000    # mm: the ala's blend into the sidewall. 7 on a mass whose smallest radius is 6.8 is a fillet wider than the form it blends - the mode that deletes a form; the wing/sidewall fold is at 156.7 deg
BROW_F = float(os.environ.get('MSC_BROW_FILLET', '12')) / 1000  # mm: brow ridge 46 x 14 x 13 mm - 22 was 1.7x its height; 12 clean, 10 creases at the lateral end, 8 clearly
ZYG_F  = float(os.environ.get('MSC_ZYG_FILLET', '20')) / 1000   # mm: zygomatic 22 mm wide - 32 was 1.5x; 20 with the buccal at 16 gives a plane with a turn, 16 alone a lump
BUC_F  = float(os.environ.get('MSC_BUC_FILLET', '16')) / 1000   # mm: buccal + masseter fills, 11-24 mm wide - 30 was up to 2.7x; 16 shows its own lower edge
CHEEK = os.environ.get('MSC_CHEEK', '0') == '1'   # 1: one cheek mass replaces the zygomatic+buccal pair (default 0, the shipped head)
# THE SET IS SOLVED AND NOT YET BUILT: cx 30 cy -28 cz -10, rx 40 ry 48 rz 50.3, fillet 14.
# rx 40 is measured (bizygomatic 142.9). rz 50.3 is arithmetic: rz 51 delivered bigonial 103.9 because
# the union sits 1.75 mm proud of the mass at the mandible. Three built sets and what each proved: scenes/CHEEK.md
CHEEK_C = (float(os.environ.get('MSC_CHEEK_CX', '30')) / 1000, float(os.environ.get('MSC_CHEEK_CY', '-28')) / 1000, float(os.environ.get('MSC_CHEEK_CZ', '-10')) / 1000)
CHEEK_R = (float(os.environ.get('MSC_CHEEK_RX', '40')) / 1000, float(os.environ.get('MSC_CHEEK_RY', '48')) / 1000, float(os.environ.get('MSC_CHEEK_RZ', '51')) / 1000)
CHEEK_F = float(os.environ.get('MSC_CHEEK_FILLET', '14')) / 1000
CHEEK_SWEEP = os.environ.get('MSC_CHEEK_SWEEP', '0') == '1'   # 1: the panel as ONE SWEPT SURFACE along its own diagonal (scenes/cheek_field.py), buried at both ends. Replaces CHEEK.
CHEEK_SWEEP_F = float(os.environ.get('MSC_CHEEK_SWEEP_FILLET', '10')) / 1000
NECK_HW = float(os.environ.get('MSC_NECK_HW', '56')) / 1000   # mm: neck half-width UNDER THE JAW (was 49 = 98 mm breadth at every band, a column)
NECK_HD = float(os.environ.get('MSC_NECK_HD', '54')) / 1000   # mm: neck half-depth under the jaw
NECK_F = float(os.environ.get('MSC_NECK_FILLET', '16')) / 1000  # mm: neck column into the head - 30 deleted the jaw-to-throat turn, 16 restores it
EAR_ONE = int(os.environ.get('MSC_EAR_ONE', '0'))        # 1: the pinna as continuous swept bodies (one helix roll, one concha plate,
# one antihelix fold, one tragus) instead of 3 masses + 3 carves + 4 posts. The shipped ear's rim alternates between the
# helix's own surface and a concha carve's wall 6.2 mm inside it, and its bowl has no owner at all (4.4 to 10.1 mm inside
# the nearest mass). Here nothing is carved: the bowl floor is one plate whose own surface IS the bowl, and the rim is one
# swept roll. Measured on the shipped ear at 4ae84d98, 13:47.
EAR_RIM_R = float(os.environ.get('MSC_EAR_RIM_R', '1.0'))   # mm: scale on the helix roll's radius table (1.0 = the table)
EAR_ONE_F = float(os.environ.get('MSC_EAR_ONE_FILLET', '3')) / 1000.0
EAR_REFINE = int(os.environ.get('MSC_EAR_REFINE', '2'))
EAR_REFINE_R = float(os.environ.get('MSC_EAR_REFINE_R', '40')) / 1000.0
# the pinna outline in the ear's own (y, z) plane, mm from the ear centre, and the roll's radius at each point
# (dx, dy, dz) mm from the ear centre. dx is OUTWARD. The first and last points sit 22 mm inboard, i.e. buried
# inside the vault, so the roll has no free edge: it grows out of the head at the lobe and returns into it at the
# helix root. The front of the ear stops at dy -3 (y 23.8 mm) so the width returns to the shipped 48.9.
EAR_RIM_PTS = [(-22, 7, -40), (-6, 4, -39), (2.5, 2, -34), (3.5, 8, -30), (4.5, 15, -25), (5.5, 21, -16),
               (6.9, 25, -5), (6.9, 25, 8), (5.5, 21, 18), (4.5, 14, 25), (3.5, 5, 27), (2.0, -3, 22),
               (-8, -6, 14), (-22, -8, 8)]
EAR_RIM_RAD = [3.2, 3.6, 3.8, 3.8, 3.6, 3.6, 3.4, 3.4, 3.4, 3.4, 3.4, 3.2, 3.2, 3.2]
# scapha: one closed roll inset from the rim and at the rim's inner wall, so the rim sits on a surface instead of
# standing off the head. This is the body the first one-surface ear was missing.
EAR_SC = float(os.environ.get('MSC_EAR_SC', '4.0'))       # mm: how far inboard of the rim the scapha roll runs
EAR_SC_R = float(os.environ.get('MSC_EAR_SC_R', '5.0'))
EAR_SC_X = float(os.environ.get('MSC_EAR_SC_X', '0.5'))    # mm: its crest sits this far OUTSIDE the rim's inner wall
EAR_SC_CY = float(os.environ.get('MSC_EAR_SC_CY', '8.0'))
EAR_SC_CZ = float(os.environ.get('MSC_EAR_SC_CZ', '-6.0'))
# concha plate: the bowl floor is its own surface
EAR_PLATE_X = float(os.environ.get('MSC_EAR_PLATE_X', '3.0')) / 1000.0
EAR_PLATE_RX = float(os.environ.get('MSC_EAR_PLATE_RX', '5.5')) / 1000.0
EAR_PLATE_CY = float(os.environ.get('MSC_EAR_PLATE_CY', '8.0')) / 1000.0
EAR_PLATE_RY = float(os.environ.get('MSC_EAR_PLATE_RY', '13.5')) / 1000.0
EAR_PLATE_CZ = float(os.environ.get('MSC_EAR_PLATE_CZ', '-8.0')) / 1000.0
EAR_PLATE_RZ = float(os.environ.get('MSC_EAR_PLATE_RZ', '21.0')) / 1000.0
ANTI_F = float(os.environ.get('MSC_ANTI_FILLET', '2.5')) / 1000   # mm: antihelix 3.2 mm - neither 3 nor 2.5 reads; the ear needs a field  # ear-to-head fillet radius, mm; the ear is a thin child on a thick parent      # millimetres: independent small offsets of eye line, nose bridge, mouth, ear height

# --- HEAD WIDTH PROFILE (MSC_CRANIUM). Adult male norms, measured on the mesh by scripts/head_norms.py:
#     bizygomatic 142.6 +- 6.2 (ANSUR II, n 6068), head breadth 152 +- 6 (facebase, males 21-25: 153.2),
#     bigonial 105 (Japanese 18-25: 96.1, ANSUR II higher), frontotemporal (forehead) 127.8, chin-level ~62.
#     The build before this profile measured: forehead 148, cheekbones 147, jaw 123, chin 99 - a barrel that
#     narrows by 24 mm from cheekbone to chin where a face narrows by 40. Nothing above the brow narrowed either.
#     A: lower-face taper only.  B: A + temporal fossa.  C: B + occipital base.  D: C + forehead/crown plane.
CRANIUM = os.environ.get('MSC_CRANIUM', 'D')            # off | A | B | C | D; D is the shipped profile, picked by Crets Dec 6
_CR = CRANIUM.upper()
TAPER = _CR in ('A', 'B', 'C', 'D')                      # lower-face taper: jaw angles, buccal, masseter, mandible
FOSSA = _CR in ('B', 'C', 'D')                           # temporal fossa carve: narrows the forehead, leaves the temporal line as its rim
OCCIP = _CR in ('D',)                                    # occipital base: pulls the skull base in below the occiput
PLANE = _CR in ('D',)                                    # forehead-to-crown plane change
VAULT = _CR in ('C', 'D')                                # vault: 2.5 mm narrower, 4 mm lower crown, front pulled in harder (taper 0.42)

def asym(a=None):
    """small independent offsets (metres / degrees), same on every call. s = +1 right, -1 left."""
    a = ASYM if a is None else a; mm = 0.001 * a
    return dict(eye_z={1: 0.55 * mm, -1: -0.35 * mm}, nose_x=0.45 * mm, mouth_x=0.5 * mm, mouth_roll=1.2 * a, ear_z={1: -0.5 * mm, -1: 0.9 * mm},
                eye_y={1: 0.0, -1: 0.25 * mm})

EYE_Y = float(os.environ.get('MSC_EYE_Y', '0.0')) / 1000.0    # mm: + moves both eyes BACK into the socket
LID_BU = float(os.environ.get('MSC_LID_BU', '4.0')) / 1000.0    # mm: the margin ring's centre above the eye axis
LID_BD = float(os.environ.get('MSC_LID_BD', '6.0')) / 1000.0    # mm: and below it. The ring's INNER edge is the aperture:
#                                                                  centre minus its 1.8 mm roll radius. So 5.8 / 7.8 put the
#                                                                  aperture's edges at the fissure's 4.0 / 6.0 mm and leave
#                                                                  the eye-slot carve (2.0 mm) cutting nothing but socket wall.
LID_BALL = int(os.environ.get('MSC_LID_BALL', '0'))
NOSE_WALL = int(os.environ.get('MSC_NOSE_WALL', '0'))      # 1: a rolled shoulder on each side of the dorsum
NOSE_TUBE = int(os.environ.get('MSC_NOSE_TUBE', '0'))      # 1: the dorsum is one swept capsule chain, not 13 spheres
NOSE_TIP = float(os.environ.get('MSC_NOSE_TIP', '0')) / 1000.0   # mm: the tip's own prominence. The front of the
# chain lies ON the nasion-tip chord by construction, so a straight dorsum is guaranteed and a tip is not: measured 13:16,
# the frontmost point of the nose is at z -10 in every build and the tip at z -5 sits 1.8 mm BEHIND it, so the ridge peaks
# above the tip and the nose ends without a tip. This pushes the chain's front forward over the last fifth of its run.
NOSE_ONE = int(os.environ.get('MSC_NOSE_ONE', '0'))        # 1: the WHOLE nose as one swept chain - the dorsum roll continues past the tip
# and turns down and out into each ala, so the tip and the alae are the ends of one surface instead of three ellipsoids
# with a 7 mm fillet on a form whose smallest radius is 6.8 mm. The ala points keep the old outer extent, 11.8 + 6.8 =
# 18.6 mm a side, so the alar breadth cannot move with the construction.
LID_TUBE = int(os.environ.get('MSC_LID_TUBE', '0'))          # 1: the margin is ONE closed capsule chain, not a ring of balls
LID_TR = float(os.environ.get('MSC_LID_TR', '1.6')) / 1000.0  # mm: the roll's radius at the middle of the margin
LID_TRC = float(os.environ.get('MSC_LID_TRC', '1.9')) / 1000.0  # mm: and at the corners, where the lids meet
LID_RINGS = int(os.environ.get('MSC_LID_RINGS', '6'))          # rings in the lid sheet, margin first
LID_SAMPLES = int(os.environ.get('MSC_LID_SAMPLES', '30'))   # per ring; 96 when the rings are tubes     # spheres per ring
LID_STEP = float(os.environ.get('MSC_LID_STEP', '2.2')) / 1000.0
LID_TUBE_R = float(os.environ.get('MSC_LID_TUBE_R', '0.55')) / 1000.0   # mm: the swept band's own radius. Tied to the radial step so consecutive rings overlap (step 0.9, radius 0.55)
LID_TUBE_TAU = float(os.environ.get('MSC_LID_TUBE_TAU', '3.0'))   # rings over which the band thins from the margin roll's radius to the band radius, so the sheet meets the roll without a step    # mm: radial step between rings
LID_BSTEP = float(os.environ.get('MSC_LID_BSTEP', '2.4')) / 1000.0  # mm: how fast the ring grows in height    # 1: the lid sheet rides the GLOBE (offset sphere), not a flat plane    # mm: + moves both eyes BACK into the socket


def eye_center(s, a=None):
    o = asym(a); return (s * 0.031, -0.0730 + o['eye_y'][s] + EYE_Y, 0.0205 + o['eye_z'][s])

def lid_loop(J, radii, s, n=None, off=0.0):
    """THE LID MARGIN LOOP, taken off the aperture this build actually cut, not typed in.

    The mesh cannot give it: the carve leaves no boundary edges (0 boundary edges, 0 boundary verts at h 1.7) and the
    dihedral search near each eye returns 105-128 scattered sharp edges over 29 x 27 x 17 mm, loop length 1310 mm,
    which is noise, not a rim. So the loop is the closed curve where the eye-slot ellipsoid crosses the SKIN, and the
    skin is the union of the masses BEFORE the carve, which is J. One sign change per azimuth, found by scanning u
    from the ellipsoid's centre (6 mm out in the air in front of the skin) back into the head and bisecting.

    off > 0 walks each rim point OUTWARD along the skin by that much and returns the surface normal there, so the
    groove can be cut along a curve that is on the skin and has true normals (see crease_field.crease(normals=...)).
    Returns (points, normals, rim, u_range)."""
    import skin1 as _sk1
    n = LID_N if n is None else n
    o = asym()
    c = np.array([eye_center(s)[0], -0.088, 0.0205 + o['eye_z'][s]], float)
    rx, ry, rz = 0.0130, 0.032, 0.0050
    th = np.deg2rad(s * 6.0)
    R = np.array([[np.cos(th), 0.0, np.sin(th)], [0.0, 1.0, 0.0], [-np.sin(th), 0.0, np.cos(th)]])
    ang = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)

    def U(Q):
        out = J[0][0](Q)
        for f, r in J[1:]:
            out = _sk1.fillet_union(out, f(Q), r)
        return out

    def pt(u):
        k = np.sqrt(np.maximum(1.0 - u * u, 0.0))
        loc = np.stack([rx * k * np.cos(ang), ry * np.asarray(u) * np.ones(n), rz * k * np.sin(ang)], 1)
        return c + loc @ R.T

    # FRONT IS -Y: u = 0 is air, u = +1 is solid. The rim is the crossing.
    us = np.linspace(0.0, 1.0, 41)
    vals = U(np.concatenate([pt(u) for u in us], 0)).reshape(len(us), n)
    ins = vals < 0.0
    first = np.argmax(ins, axis=0)
    first = np.where(first == 0, 1, first)
    lo = us[first - 1]; hi = us[first]                       # lo = air, hi = solid
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        inside = U(pt(mid)) < 0.0
        lo = np.where(inside, mid, lo); hi = np.where(inside, hi, mid)
    u = 0.5 * (lo + hi)
    rim = pt(u)
    if off <= 0.0:
        return rim, None, rim, (float(u.min()), float(u.max()))
    # OUTWARD ALONG THE SKIN: same azimuth, in-plane radius grown by `off`, then the skin's own y there, found by the
    # same front-to-back bisection on the mass union. Normals are grad U, so the tube axis sits on the real normal.
    cen = rim.mean(0)
    dirv = rim - cen; dirv[:, 1] = 0.0
    dirv = dirv / np.maximum(np.linalg.norm(dirv, axis=1, keepdims=True), 1e-12)
    xy = rim.copy(); xy[:, 0] += dirv[:, 0] * off; xy[:, 2] += dirv[:, 2] * off
    y0 = np.full(n, -0.140); y1 = np.full(n, -0.040)          # y0 air (front), y1 solid (back)
    for _ in range(30):
        mid = 0.5 * (y0 + y1)
        Q = np.stack([xy[:, 0], mid, xy[:, 2]], 1)
        out = U(Q) > 0.0
        y0 = np.where(out, mid, y0); y1 = np.where(out, y1, mid)
    P = np.stack([xy[:, 0], 0.5 * (y0 + y1), xy[:, 2]], 1)
    h = 2.0e-5
    g = np.zeros_like(P)
    for k in range(3):
        d = np.zeros(3); d[k] = h
        g[:, k] = (U(P + d) - U(P - d)) / (2.0 * h)
    nn = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
    return P, nn, rim, (float(u.min()), float(u.max()))


def head(h=float(os.environ.get('MSC_H', '0.0016')), ears=True):
    # THE CODE STAMP, NOT mass1.py ALONE. The head is built by mass1 through the same core/ the rest of the tree shares, so a key
    # that names one module reloads a body after an edit to any other (the law in core/scenecache.py). h, ears, ASYM and EARF stay
    # in the key: they are this function's INPUT, not its code.
    import hashlib, scenecache as _SC; key = hashlib.md5(open(__file__, 'rb').read() + repr(sorted((a, b) for a, b in _SC.code_stamp().items() if a != 'nfiles')).encode() + (str(h) + str(ears) + str(ASYM) + str(EARF) + CRANIUM + str(sorted(HEAD_OFF)) + str(sorted(NOSE_OFF)) + str(NOLID) + str(NOEYECARVE) + str(JAW_F) + str(BROW_F) + str(ALA_SCALE) + str(ALA_F) + str(ALA_ONE) + str(ALAR_GY) + str(ALAR_GY0) + str(ALAR_GW) + str(ALAR_SILL) + str(ALAR_SW) + str(ALAR_SD) + str(ALAR_A) + str(ALAR_Q0) + str(ALAR_W) + str(ZYG_F) + str(BUC_F) + str(CHEEK) + str(CHEEK_C) + str(CHEEK_R) + str(CHEEK_F) + str(CHEEK_SWEEP) + str(CHEEK_SWEEP_F) + hashlib.md5(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cheek_field.py'), 'rb').read()).hexdigest()[:8] + str(NECK_F) + str(ANTI_F) + str(EAR_Y) + str(EAR_X) + str(JAW_P) + str(JAW_CY) + str(JAW_CZ) + str(JAW_RX) + str(JAW_RY) + str(JAW_RZ) + str(JAW_PITCH) + str(int(os.environ.get('MSC_SLABS','1'))) + str(CREASE) + str(CREASE_D) + str(CREASE_W) + str(CREASE_GAP) + str(CREASE_T) + str(LIPTUBE) + str(LIPOFF) + str(LIPF) + str(LIP_RU) + str(LIP_RL) + str(LIP_HW) + str(CHIN) + str(CHIN_F) + str(CHIN_Y) + str(CHIN_Z) + str(CHIN_RX) + str(CHIN_RY) + str(CHIN_RZ) + str(NECK_HW) + str(NECK_HD) + str(LIDCREASE) + str(LID_D) + str(LID_W) + str(LID_OFF) + str(LID_RIDGE) + str(LID_RW) + str(LID_N) + str(LID_REFINE) + str(LID_REFINE_R) + str(LIDROLL) + str(LID_RR) + str(LID_CLR) + str(LID_FA) + str(LID_FB) + str(LID_ROLL_F) + str(SLOT_Z) + str(CURV) + str(CURV_ALL) + str(FORM) + str(FORM_K) + str(_DERIVING[0]) + str(PRIM) + str(PRIM_D) + str(PRIM_DB) + str(PRIM_FRAC) + str(BULGE) + str(BULGE_F) + str(JOINFILL) + str(JOINL) + str(JOIN_MM) + str(EYE_Y) + str(NOSE_WALL) + str(NOSE_TUBE) + str(LID_BALL) + str(LID_TUBE) + str(LID_TR) + str(LID_TRC) + str(LID_RINGS) + str(LID_SAMPLES) + str(LID_STEP) + str(LID_BSTEP) + str(LID_BU) + str(LID_BD) + str(MOUTH1) + str(M1_A) + str(M1_HW) + str(CORNER_REFINE) + str(CORNER_REFINE_R) + str(M1_Z) + str(M1_SZ) + str(M1_G) + str(M1_GZ) + str(M1_B) + str(M1_BW) + str(M1_BT) + str(M1_AUP) + str(M1_ZUP) + str(M1_SZUP) + str(M1_ALO) + str(M1_ZLO) + str(M1_SZLO) + str(M1_PH) + str(M1_PHW) + str(M1_PZ0) + str(M1_PZ1) + str(CURV_A) + str(CURV_L) + str(os.environ.get('MSC_VAULT_BLEND','0')) + str(AUC) + str(AUC_CX) + str(AUC_CY) + str(AUC_CZ) + str(AUC_F) + str(AUC_ROT) + str(AUC_RX) + str(AUC_RY) + str(AUC_RZ) + str(LID_TUBE_R) + str(LID_TUBE_TAU) + str(LID_SHEET) + str(LID_SHEET_T) + str(NOSE_ONE) + str(NOSE_TIP) + str(LIPROLL) + str(MOUTH_DZ) + str(UP_DZ) + str(UP_SZ) + hashlib.md5(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crease_field.py'), 'rb').read()).hexdigest()[:8]).encode()).hexdigest()[:8]; cf = '/tmp/head_cache_%s.npz' % key  # HEAD_CACHE
    if os.path.exists(cf): d = np.load(cf); return d['V'], d['F']
    V, Fc = _head(h, ears, key); np.savez(cf, V=V, F=Fc); return V, Fc

def _head(h, ears=True, key=None):
    import mass1
    sym = lambda f: [f(1), f(-1)]
    o = asym()
    J = []
    add = lambda f, r: J.append((f, r))
    # one head mass: the cranium narrows toward the face by its own falloff (taper), so there is no shelf where a wide sphere meets a narrow face
    # THE VAULT IS THE BASE MASS, so a fillet radius on it is discarded: mass1.fillet_fuse unions over radii[1:], and
    # radii[0] has nothing to blend against. That is why every radius tried on this line did nothing. MSC_VAULT_BLEND
    # (mm, default 0) instead DEFERS the vault and adds it after the brow, so it joins the union like every other mass
    # and its radius is used - the experiment for the orbital rim, where the vault meets the brow's 14 mm blend.
    _vault_f = E((0, 0.010, 0.045), (0.0690 if VAULT else 0.0715, 0.092, 0.0740 if VAULT else 0.078), power=2.15, taper=(1, 0, 0.42 if VAULT else 0.34))
    _vault_blend = float(os.environ.get('MSC_VAULT_BLEND', '0')) / 1000.0
    if _vault_blend <= 0:
        add(_vault_f, 0)
    add(E((0, -0.038, -0.028), (0.044, 0.046, 0.044), (0, -10, 0)), 0.030)                 # maxilla / midface
    # THE SYMPHYSIS IS THE MANDIBLE'S OWN SECTION, so it is reachable as numbers: with the section alone the front receded 11 mm from
    # z -66 to z -88 (measured with the chin mass off: -93.8, -92.3, -88.2 at z -66/-78/-86), and no added mass can turn that without
    # becoming a ball on the jaw. MSC_JAW_* moves the section's shape, not the face's.
    add(E((0, JAW_CY, JAW_CZ), (JAW_RX if not TAPER else JAW_RX * 0.837, JAW_RY, JAW_RZ), (0, JAW_PITCH, 0), power=JAW_P), JAW_F)      # mandible body, chin is its front
    for f in sym(lambda s: E((s * (0.031 if TAPER else 0.040), -0.004, -0.056), (0.011 if TAPER else 0.014, 0.034, 0.022), (s * 10, -8, s * 10))): add(f, JAW_F)   # jaw angles
    # THE CHIN HAS A MASS OF ITS OWN. Until now the chin WAS the front of the mandible body: a 2.6-power superellipsoid, so the chin's border was
    # the superellipse's own edge - a rounded box, which is what "a flat-bottomed pad with a hard border" is. No displacement can fix a base form's
    # edge; the chin needs a form standing on the mandible, with its border landing where the mandible already turns under to the submandibular surface.
    if CHIN:
        # THE POGONION IS A TURN, NOT A BALL. The boss was centred at y -80 with ry 16, so its front reached -96 while the mandible's
        # surface at z -72 is at -99.8: the mass never broke the surface at all, which is why the profile was monotonic. It now sits at
        # the pogonion's own height and reaches past the mandible, with a 12 mm blend so the surface turns under it instead of stepping.
        # MEASURED on the union field at the midline (probe: /tmp/scan.py, 0.3 s per combo against 120 s for a mesh), y of the front
        # surface in mm, tip b8839c42 -> here: z -66 -99.29 -> -94.34, z -78 -98.77 -> -98.40, z -86 -94.26 -> -99.09,
        # z -94 -83.74 -> -97.37, z -100 -69.91 -> -93.38. The maximum is now a TURN at z -86/-88 instead of a monotonic recession,
        # and the menton below it is filled by 23.5 mm at z -100, which the buried boss left empty.
        add(E((0, CHIN_Y, CHIN_Z), (CHIN_RX, CHIN_RY, CHIN_RZ)), CHIN_F)                                                # mental protuberance
    if 'brow' not in HEAD_OFF: add(E((0, -0.070, 0.030), (0.046, 0.014, 0.013)), BROW_F)                               # brow ridge: protrudes, so the nasion can be a dip. ry 22 -> 14 mm: at 22 its front reached y -92 against the lid mass front at -80, which is the shelf it stepped down onto the lid from
    if _vault_blend > 0:
        add(_vault_f, _vault_blend)      # EXPERIMENT: the vault joins the union instead of being it, so its radius is used
    if CHEEK_SWEEP:
        # THE PANEL AS ONE SWEPT SURFACE. An ellipsoid has two ends and has to narrow at both of them, and the gonial
        # band sits exactly where its lower pole lands: the solved ellipsoid widened bigonial 100.3 -> 105.4 and still
        # left blend-only surface at both ends of the line. A chain swept along the panel's own diagonal does not narrow
        # along its length, and its path is run past both ends of the visible panel so both ends are buried - below in
        # the mandible, above in the zygomatic and temporal - and there is no end on the visible surface to close.
        import cheek_field as _CF
        for _s in (1, -1):
            for _c, _r in _CF.sections():
                add(E((_s * _c[0], _c[1], _c[2]), _r), CHEEK_SWEEP_F)
    if CHEEK:
        # THE CHEEK AS ONE MASS. The panel between the malar and the jaw was owned by NOTHING - the nearest mass's own
        # surface sat 0.6 to 6.3 mm behind the delivered surface across it, and what was there was the fillet_union between
        # the zygomatic (20 mm) and the buccal (16 mm). A blend between two ellipsoids is a plane, and that plane is the flat
        # panel: 0.1-0.2 deg/mm over a 69 mm run, against 14.4 deg/mm for a real cheek. Halving the two fillets moved the
        # panel 8 mm deeper and left it exactly as flat, which is the rule this mass is built to: a fillet moves where a
        # plane sits, not whether it is a plane. So the panel gets an owner.
        for f in sym(lambda s: E((s * CHEEK_C[0], CHEEK_C[1], CHEEK_C[2]), CHEEK_R)): add(f, CHEEK_F)
    if 'zygomatic' not in HEAD_OFF and not (CHEEK or CHEEK_SWEEP):
        for f in sym(lambda s: E((s * 0.0455, -0.048, -0.008), (0.022, 0.028, 0.018), (-s * 30, 0, 0))): add(f, ZYG_F)       # zygomatics (broad, blended)
    if 'buccal' not in HEAD_OFF and not (CHEEK or CHEEK_SWEEP):
        for f in sym(lambda s: (_curv(E((s * (0.027 if TAPER else 0.034), -0.040, -0.034), (0.020 if TAPER else 0.024, 0.032, 0.030), (0, 0, s * 15)), -0.034, CURV_L, CURV_A) if CURV else E((s * (0.027 if TAPER else 0.034), -0.040, -0.034), (0.020 if TAPER else 0.024, 0.032, 0.030), (0, 0, s * 15)))): add(f, BUC_F)     # buccal fat + masseter: convex mass under the cheekbone
    for f in sym(lambda s: E((eye_center(s)[0], -0.073, 0.0055 + o["eye_z"][s]), (0.0200, 0.0135, 0.0085))): add(f, 0.010)   # infraorbital rise: the cheek meets the lower lid margin (surround, not a rim on a recess)
    for f in sym(lambda s: E((s * (0.034 if TAPER else 0.044), 0.000, -0.026), (0.011 if TAPER else 0.014, 0.030, 0.030))): add(f, BUC_F)
    if 'temple' not in HEAD_OFF:
        for f in sym(lambda s: E((s * 0.060, -0.0375, 0.020), (0.014, 0.030, 0.034))): add(f, 0.012)   # temple: front at y -71.5 mm, holds the surface behind the lateral orbital rim     # masseter / parotid fill between the cheekbone and the ear (the hollow behind the zygomatic)
    nx = o['nose_x']
    # THE DORSUM IS ONE STRAIGHT RUN, BUILT AS THE CURVE. Two crested wedges could not make a straight line: their union
    # has an inflection wherever one ends and the next begins, and an inflection is what the eye reads as a hump. The
    # dorsum is now a chain of spheres whose FRONT lies on the nasion-tip chord by construction, so there is no curve to
    # get wrong - the line is the input. Radius grows from 4 mm at the root to 9 mm at the tip, which is the dorsum's
    # own width, and the join to the face is lateral, where a nose is convex anyway.
    if not ({'bridges', 'masses'} & NOSE_OFF) and (NOSE_TUBE or NOSE_ONE):
        # THE DORSUM IS ONE SWEPT SOLID. Thirteen spheres with a 4 mm radius at the root and 4 mm between centres is a beaded
        # edge wherever the radius is smallest - the same fault the lid margin had, and it reads as a hard crease line down
        # each side of the nose. One capsule chain along the same chord with the radius per point: the front still lies on the
        # chord by construction, and the sidewall is one continuous turn instead of a union of balls.
        _pts, _rad = [], []
        for _i in range(25):
            _t = _i / 24.0
            _r = 0.0040 + 0.0050 * _t + 0.0022 * np.sin(np.pi * _t)
            _fy = -0.0905 - 0.0235 * _t
            if NOSE_TIP: _fy -= NOSE_TIP * np.exp(-((_t - 0.94) / 0.14) ** 2)
            _cz = 0.0300 - 0.0420 * _t
            _pts.append((nx, _fy + _r, _cz)); _rad.append(_r)
        if NOSE_ONE:
            # PAST THE TIP AND OUT INTO EACH ALA, on the same chain. The tip stays the widest point of the roll in
            # profile (9 mm at t 1, 8 mm below it), then the roll turns under and out: base, right ala, back through the
            # base, left ala. One polyline, one mass, one surface - the doubling at the base is overlap, not a seam.
            # THE ALA IS THE MIDDLE OF THE CHAIN, NOT ITS END. The first version ended the chain at each ala, so each
            # wing finished in a hemispherical cap - the ball again, moved to the tip of the wing, and it read as a notch
            # at the columella (measured in the 13:01 frame). The chain now passes through each ala and out to a thin
            # root on the cheek, 3.5 mm, so the wing ends where the surface meets the cheek and that root is the alar
            # crease: a fold at the end of a roll instead of a cap in the middle of the base. The root turns UP and IN to
            # (15.5, -90.5, -25), the alar crease, so the last thing the chain does is disappear into the cheek. The ala
            # radius drops 6.8 -> 5.8 mm because the measured alar breadth went 34.8 -> 36.8 mm, which is in band but
            # moved, and the widest point of the wing is 11.8 + r.
            # THE WING THINS TO ITS RIM. A constant radius along the alar leg is a tube, and a tube has to end in a cap:
            # the 13:16 crop shows that cap as a spherical knob at the wing's lower outer corner, the third time this
            # build has put a ball where a surface should thin out. The radius now falls 6.2 -> 5.0 -> 2.6 mm through
            # the leg, so the wing meets the cheek as a fold with almost nothing left to cap, and the alar crease
            # appears on its own as the surface turns under. The ala moves out to 12.6 + 5.0 = 17.6 mm a side to hold
            # the measured alar breadth at 35.2 mm while its radius falls.
            for _x, _y, _z, _r in ((0.0, -0.1115, -0.0165, 0.0082),
                                   (0.0, -0.1060, -0.0205, 0.0075),
                                   (0.0, -0.0977, -0.0300, 0.0075),
                                   (0.0080, -0.0985, -0.0300, 0.0062),
                                   (0.0115, -0.0977, -0.0310, 0.0050),
                                   (0.0155, -0.0905, -0.0250, 0.0026),
                                   (0.0115, -0.0977, -0.0310, 0.0050),
                                   (0.0080, -0.0985, -0.0300, 0.0062),
                                   (0.0, -0.0977, -0.0300, 0.0075),
                                   (-0.0080, -0.0985, -0.0300, 0.0062),
                                   (-0.0115, -0.0977, -0.0310, 0.0050),
                                   (-0.0155, -0.0905, -0.0250, 0.0026)):
                _pts.append((nx + _x, _y, _z)); _rad.append(_r)
        add(mass1.tube(np.array(_pts), np.array(_rad)), 0.006)
        # THE SHOULDER ROLL. The chain has to turn from a 10 mm tip roll into a 5 mm alar leg, and the two barely touch:
        # the tip ball's lower back surface and the ala's front-upper surface meet at a sliver, so the surface between
        # them dives back and the dive is the canyon the 13:16 frame shows (wing front y -104 against tip flank -118).
        # A second short roll bridges them, 8.0 -> 6.8 -> 5.0 mm, so the turn is spread over two segments instead of
        # one and there is nothing left to dive. Both ends terminate INSIDE existing masses (the first inside the tip
        # ball, the last at the ala's own centre), so the roll has no exposed end to cap - the fault that has moved three
        # times already tonight. The ala's centre and radius are untouched, so the 34.8 mm breadth cannot move.
        for _s in (1, -1):
            add(mass1.tube(np.array([(_s * 0.0045, -0.1105, -0.0215),
                                     (_s * 0.0095, -0.1055, -0.0265),
                                     (_s * 0.0115, -0.0995, -0.0310)]),
                           np.array([0.0072, 0.0060, 0.0046])), 0.006)
    elif not ({'bridges', 'masses'} & NOSE_OFF):
        for _i in range(13):
            _t = _i / 12.0
            # THE ROLL GROWS TO THE TIP. The radius used to rise to a mid-run swell and fall away to the tip, so the
            # widest part of the nose was the bridge and the tip was a taper: a ramp in profile. Measured 13:16, the
            # frontmost point of the whole nose sat at z -10 in every build and the tip at z -5 was 1.8 mm behind it.
            # Under MSC_NOSE_ONE the wedge goes the other way: narrowest at the nasion, widest at the tip, then the
            # chain turns under to the base.
            _r = (0.0040 + 0.0060 * _t ** 0.85) if NOSE_ONE else (0.0040 + 0.0050 * _t + 0.0022 * np.sin(np.pi * _t))
            _fy = -0.0905 - 0.0235 * _t              # the chord: nasion y -90.5 mm at z 30, tip y -114.0 mm at z -12
            _cz = 0.0300 - 0.0420 * _t
            add(E((nx, _fy + _r, _cz), (_r, _r, _r)), 0.006)
    # (the two crested wedges that used to be here: upper E((nx,-0.0705,0.002),(0.0075,0.016,0.018)) and lower
    #  E((nx,-0.091,-0.012),(0.010,0.016,0.020)), both power 3.2)

    if NOSE_WALL:
        # THE SIDEWALL IS THE FAULT, MEASURED. Turn rate on the current build, deg/mm: sidewall |x| 12-20 mm p90 39.3 and
        # max 143.4, against p90 4.1 on the forehead - the sharpest place on the nose, and NOT the nose-cheek join (|x|
        # 18-26, p90 14.3). The dorsum's lateral edge meets the maxilla at a hard dihedral. So each side gets a rolled
        # shoulder swept along the same chord: one continuous mass whose surface turns from the dorsum over the shoulder
        # and down onto the cheek instead of stopping at the dorsum's edge.
        for _s in (1, -1):
            _wp, _wr = [], []
            for _i in range(25):
                _t = _i / 24.0
                _r = 0.0040 + 0.0050 * _t + 0.0022 * np.sin(np.pi * _t)
                _fy = -0.0905 - 0.0235 * _t
                _cz = 0.0300 - 0.0420 * _t
                _wp.append((nx + _s * _r * 0.95, _fy + _r * 0.55, _cz)); _wr.append(_r * 0.75)
            add(mass1.tube(np.array(_wp), np.array(_wr)), 0.008)
    if 'masses' not in NOSE_OFF and not NOSE_ONE: add(E((nx, -0.099, -0.026), (0.0135, 0.014, 0.0125)), 0.010)                           # tip ball, above the alae
    if 'masses' not in NOSE_OFF and not ALA_ONE and not NOSE_ONE:
        for f in sym(lambda s: E((nx + s * 0.0118, -0.094, -0.031), (0.0068 * ALA_SCALE, 0.0105 * ALA_SCALE, 0.0092 * ALA_SCALE), (0, 0, s * 15))): add(f, ALA_F)   # alae: lateral to and below the tip. Outer edge 18.6 mm a side = 37.2 mm of alar breadth; at 17.0 + 8.5 they were 25.5 a side and set the nose breadth at 49.3
    if 'masses' not in NOSE_OFF: add(E((nx, -0.0895, -0.0390), (0.0030, 0.0070, 0.0060)), 0.003)                        # columella: ends AT the subnasale (z -45). It used to reach z -47.5 with its front at -98.5, which ran down the middle of the philtrum and was the single central ridge the profile showed
    mx, mr = o['mouth_x'], o['mouth_roll']
    # THE LIP AS A TAPERED CAPSULE CHAIN ALONG ITS OWN CREST, PLACED ON THE FACE THAT IS THERE.
    # Two things are different from every earlier lip attempt. (1) The crest is not at a y chosen from memory: the union of the masses
    # built so far is evaluated at each crest point and the tube is placed relative to the surface it finds, so the lip sits on this
    # face. (2) The join is SHARP (fillet 0, LIPF), which is the one thing a tube union can give that a displacement cannot: the
    # cylinder meets the face at a real angle, so the vermilion border is a curvature discontinuity instead of the place a displacement
    # happens to reach zero. The earlier tube attempt (see the note below) used a fillet at the join and got a convex rim and a bright
    # band, which is why the lip became a displacement; the difference here is the crease, not the primitive.
    if LIPTUBE:
        import skin1 as _sk1
        def _front_y(xz):
            P = np.stack([xz[:, 0], np.full(len(xz), -0.090), xz[:, 1]], 1)
            lo = np.full(len(P), -0.145); hi = np.full(len(P), -0.055)
            for _ in range(34):
                mid = 0.5 * (lo + hi); Q = P.copy(); Q[:, 1] = mid
                out = J[0][0](Q)
                for _f, _r in J[1:]: out = _sk1.fillet_union(out, _f(Q), _r)
                o_ = out > 0.0
                lo = np.where(o_, mid, lo); hi = np.where(o_, hi, mid)
            return 0.5 * (lo + hi)
        for _zc0, _amp, _r0, _bow, _hw in ((-58.6, 1.6, LIP_RU, 0.8, LIP_HW), (-70.5, 1.2, LIP_RL, 0.0, LIP_HW)):
            _xs = np.linspace(-_hw, _hw, 29) * 1e-3
            _zc = (_zc0 * 1e-3 + _amp * 1e-3 * np.cos(np.pi * _xs / (1.24 * _hw * 1e-3))
                   - _bow * 1e-3 * np.exp(-(_xs / 0.0035) ** 2))
            _yf = _front_y(np.stack([_xs, _zc], 1))
            _pts = np.stack([mx + _xs, _yf - LIPOFF, _zc], 1)
            _rr = _r0 * 1e-3 * (1.0 - (_xs / (_hw * 1e-3)) ** 2) ** 0.6
            add(mass1.tube(_pts, _rr), LIPF)                       # ONE tapered capsule chain: the taper is in the primitive
            LIP_CREST.append((_pts.copy(), float(np.max(_rr)), float(_zc0)))
    if LIPROLL:
        # THE LIP AS A ROLLED BODY. A chain of spheres dense enough to fuse into a roll along the crest line, radius tapering to nothing
        # at the corners, so the lip ENDS at the corner (an anatomical boundary) instead of fading on the cheek. Position is the spec in
        # LOG_nose_field.md: crest at z -60 upper and -72 lower, which are T2's numbers.
        for _zc, _rr, _yy, _zw in ((-0.0600, 0.0016, -0.1016, -0.0018), (-0.0720, 0.0019, -0.1034, -0.0022)):
            for _i in range(-11, 12):
                _t = _i / 11.0
                _r = _rr * (1.0 - _t * _t) ** 0.7
                if _r < 0.0004: continue
                add(E((mx + 0.0215 * _t, _yy + 0.0026 * _t * _t, _zc + _zw * _t * _t), (_r, _r, _r)), 0.0030)
    add(E((mx * 0.5, -0.0820, -0.0455), (0.0085, 0.0080, 0.0085)), 0.008)                  # subnasale floor: front y -88.5, so it is the valley floor between the two philtrum columns and 3 mm behind them
    # LIPS AS VOLUMES, NOT CARVES. A carve into the muzzle can only make a trough and a rim: it cannot make a roll,
    # because a roll needs material in FRONT of the surface that the surface does not have. So each lip is a chain of
    # spheres along its own arc, the radius falling to nothing at both ends so the lip tapers into the corner hollow.
    # The fullness is in the roll, not in the width.
    def lip_tube(pts, fillet):
        for px, py, pz, r in pts:
            add(E((px, py, pz), (r, r, r)), fillet)
    # lower lip: axis at z -63.5 mm (fullest just above the vermilion border), front at y -100.4 mm, tapering to
    # 0.9 mm radius at +-24 mm, corners rising 2.2 mm and pulling back 3.5 mm
    # THE LOWER LIP IS A BODY, NOT A RIDGE. Three changes, all of them volume: r 3.4 -> 4.5 mm at the crest, so the lip
    # stands 8 mm proud of the muzzle instead of 5 and has a round front across its whole width; the axis now FALLS at
    # the ends (-0.0022 m at xn 1) instead of rising, so the corners tuck back and down and the mouth line is not an
    # upturned bow; and the pull-back at the ends grew 8 -> 10 mm so the corner turns into the cheek instead of stopping.
    # THE LOWER LIP IS NO LONGER A TUBE. A tube joined to a muzzle is a union of two masses, and a union has a convex
    # join along its whole length whatever the relative depth - which is the bright band that survived every fillet and
    # every sulcus. A lip is a soft SWELLING of the face, so it is now a displacement of the fused surface: amplitude
    # peaking on the crest, falling smoothly to zero at the vermilion border above, at the sulcus below and at the
    # commissures. There is no join, so there is no rim; the border is where the displacement reaches zero.
    # (the tube that used to be here: 15 spheres, r 4.5 mm at the crest, +-31.4 mm, axis z -61.2 mm)
    _LIP_DISPLACE = True
    # upper lip: two lobes meeting at the tubercle. Each lobe's axis rises to a peak at x 0.30 of the half-width and
    # falls to the corners, so the cupid's bow is two lobes with a dip between them, not a notch in a flat edge.
    for sg in (1, -1):
        pts = []
        # the bow: peaks at xn 0.30, a 1.6 mm dip between them, and the whole lobe falls 2.4 mm into the corner so the
        # two lips meet low and back rather than meeting at the middle of the mouth line
        pass   # the upper lip is a displacement too, built in _upper_lip_swelling below; the tube that used to be here
               # was two lobes of 10 spheres at r 3.9 mm, +-31.1 mm, crest z -53.0 mm with a 1.8 mm bow
    # PHILTRUM AS TWO FORMS. A groove carved between two columns cannot make a philtrum; the columns have to be
    # material standing proud with the valley being the floor between them. Two chains of spheres, 7.6 mm apart,
    # r 2.4 mm, from the subnasale floor down to the upper vermilion border (z -46 to -37.5). Front y -91.5 mm,
    # 3 mm proud of the floor. The floor had to rise to -93.5 and the columns to -97.5: at -91.5 the columns sat
    # behind the upper lip's own top edge (-95.2 at z -44) and the profile showed no ridges at all
    # point of the lower face. At r 3.4 the two columns merged into one pad (7.6 mm centres with 6.8 mm width).
    # The columns have to follow the upper lip down: the lip's own surface runs from -95.2 at z -44 to -98.4 at
    # z -42, so a column at constant y stood proud only at its bottom end and read as two beads on the lip. Each
    # sphere's y is now the lip surface at that z plus 2 mm of stand-off.
    # ONE CONTINUOUS ROLL THROUGH THE VERMILION BORDER. The chain used to stop at z -40 with its front at -98.6 while
    # the upper lip's own surface is at -105 by z -38, so the last sphere of each column sat 6 mm behind the lip and
    # read as a bead ON the lip rather than as a ridge running into it. The chain now sweeps forward with the lip all
    # the way through the border and grows as it goes, so the column becomes the lip's crest instead of ending on it.
    # THE PHILTRUM IS A FALLOFF TOO. Two ridges of 2.2 mm radius were under the mesh floor, so they could only ever read as
    # bumps on the surface - a mass ending where the surface does not. Built in _philtrum_swelling below: two ridges 8 mm
    # apart, 1.6 mm proud, dying to zero at the nose base and again at the vermilion border, and to zero sideways.
    add(E((mx, -0.0893, -0.0516), (0.0040, 0.0046, 0.0032), (0, mr, 0)), 0.003)                # tubercle: the upper lip's centre stands proud, and the dip of the bow sits either side of it
    # (lid bulk ellipsoid removed: the sheet below is the lid, not a rim on a rim)
    # (lid bulk ellipsoid removed: the sheet below is the lid, not a rim on a rim)
    # LIDS SWEPT OVER THE GLOBE. The two thin ellipsoids above sat in front of the ball with nothing joining them to it,
    # so the aperture showed the socket wall between the lid edge and the globe - the marble-in-a-socket read. The margin
    # is now a ring of spheres at a constant distance from the globe centre: centre R + 2.4 mm, radius 2.0 mm, so the
    # lid's inner surface sits 0.4 mm clear of the ball all the way round instead of 2-6 mm off it in places.
    AP_A, AP_B = 0.0135, 0.0057          # ring centre half-width / half-height = the aperture plus the roll radius, so the
    #                                      roll's INNER edge is the aperture and the aperture carve clears it instead of cutting it
    for _s in (1, -1):
        _ec = np.array(eye_center(_s), float)
        # THE SHEET IS THE LID. No bulk ellipsoids behind it: they were deciding the aperture (their inner edges at
        # 3.6 mm above and below the axis = a 7.2 mm opening) and the sheet was a rim on a rim. Rings run from the
        # margin outward until they are inside the brow above and the cheek below, so there is no terminating edge
        # anywhere except at the margin. Margin at 4.0 mm above the axis / 6.0 mm below: the lid cuts the top 2 mm of
        # a 12.1 mm iris and the lower lid sits at the iris's bottom edge.
        # THE MARGIN IS AN ELLIPSE, NOT A CIRCLE. The previous block normalised the direction and then scaled it by a
        # constant radius, which put every sample at 13.0 mm from the globe centre whatever A and B were - the rings
        # were circles and a circle can only make a circular opening. The points are now the ellipse itself:
        # 26 mm wide, 4.0 mm above the axis and 6.0 mm below it, so the lid cuts the top 2 mm of a 12.1 mm iris and the
        # lower lid sits at the iris's bottom edge. The canthi taper past the globe's limb (13.0 > 12.5), which is why
        # the corners are lid meeting lid and the middle is eyeball. Each ring outward grows the ellipse and steps the
        # whole curve back in y, so the sheet drapes back into the brow above and the cheek below instead of floating.
        if LID_TUBE and not NOLID:
            # THE MARGIN IS ONE SURFACE, NOT A RING OF BALLS. Thirty spheres round the margin leave a row of scallops that
            # survives densification, because the scallops are geometry: a sphere every 1.9 mm with a 1.8 mm radius is a
            # beaded edge by construction. This is one closed capsule chain along the same margin curve, radius per point
            # (thicker at the corners where the lids meet, thinner over the iris), so the edge is a continuous roll.
            # SAMPLED BY ARC LENGTH, NOT BY PARAMETER. A fixed count of samples on the ellipse's parameter is spaced
            # evenly in ANGLE, so it thins exactly where the curve turns hardest - the canthi - and there the roll stops
            # overlapping itself and the surface drops onto whatever is behind it. The other lane's field read at 14:39:
            # at x +50 the ring's owners sit 4 mm apart and the surface is continuous with a mass 0.1-0.6 mm behind it;
            # at x +54 the same chain spreads to 4-7 mm because the margin is turning, and the surface drops 2.5 mm in
            # one 2 mm step. That step is the eye's outer edge and the orbital rim fault in one. Sampling the curve
            # densely and then taking equal lengths of it means the spacing cannot widen where the curve turns.
            _pts, _rad = [], []
            _NT, _ND = 96, 2048
            _C = []
            for _i in range(_ND + 1):
                _t = 2 * np.pi * (_i % _ND) / float(_ND)
                _B = LID_BU if np.sin(_t) >= 0 else LID_BD
                _dx = 0.0130 * np.cos(_t) - _s * 0.0015; _dz = _B * np.sin(_t)   # in the eye's own frame, not world x
                _rr = float(np.hypot(_dx, _dz)); _ang = float(np.arcsin(min(_rr / EYE_R, 1.0)))
                _sc = 1.0 + 0.12 * np.sqrt(max(1.0 - _ang / 0.51, 0.0))
                _yy = -np.sqrt(max(EYE_R ** 2 - _rr ** 2, 0.0)) * _sc - LID_CLR
                _C.append((_dx, _yy, _dz, LID_TRC if abs(np.cos(_t)) > 0.80 else LID_TR))
            _C = np.array(_C, float)
            _seg = np.linalg.norm(np.diff(_C[:, :3], axis=0), axis=1)
            _cum = np.concatenate([[0.0], np.cumsum(_seg)]); _Ltot = _cum[-1]
            for _i in range(_NT):
                _target = _Ltot * _i / float(_NT)
                _j = int(min(max(np.searchsorted(_cum, _target, side='right') - 1, 0), _ND - 1))
                _f = 0.0 if _seg[_j] <= 0 else float(np.clip((_target - _cum[_j]) / _seg[_j], 0.0, 1.0))
                _pts.append(_ec + (_C[_j, :3] * (1 - _f) + _C[_j + 1, :3] * _f))
                _rad.append(_C[_j, 3] * (1 - _f) + _C[_j + 1, 3] * _f)
            _sp = float(_Ltot / _NT) * 1e3
            print('lid tube: margin %.1f mm of arc, %d samples, %.2f mm apart, radius %.2f-%.2f mm' % (_Ltot * 1e3, _NT, _sp, 1e3 * min(_rad), 1e3 * max(_rad)))
            add(mass1.tube(np.array(_pts), np.array(_rad), closed=True), 0.002)
        if LID_SHEET and not NOLID:
            # ONE SHEET. The rings' flat part (every ring whose radius is past the globe's limb, which is the whole canthus
            # region) sits at y = -LID_CLR with a 0.62 mm tube, so the ladder is a flat annulus 1.24 mm thick. One ellipsoid
            # over the same footprint is that annulus as a single surface: same clearance, same thickness, no ring seams.
            _t = LID_SHEET_T or LID_TUBE_R
            _A = 0.0130 + LID_STEP * (LID_RINGS - 1)
            _Bu = LID_BU + LID_BSTEP * (LID_RINGS - 1); _Bd = LID_BD + LID_BSTEP * (LID_RINGS - 1)
            if LID_SHEET >= 2:
                # SHEET v2, A SHELL. v1 was a flat lens at y -LID_CLR, which is only the ladder's outer part: the inner
                # rings ride the globe to y -85.6 and close the aperture's rim against the ball, so removing them opened
                # the outer canthus (a pinhole and a hard plate, measured 12:47). A shell whose mid-surface is an
                # ellipsoid with the ladder's footprint and the globe's depth has the ball-riding front AND the flat
                # skirt in one surface, with no ring seam anywhere.
                add(mass1.shell((_ec[0] - _s * 0.0015, _ec[1], _ec[2] + 0.5 * (_Bu - _Bd)),
                                (_A, EYE_R + LID_CLR, 0.5 * (_Bu + _Bd)), 2 * _t), 0.002)
                print('lid sheet v2: shell %.1f x %.1f x %.1f mm, wall %.2f mm' % (_A * 1e3, (EYE_R + LID_CLR) * 1e3, 0.5 * (_Bu + _Bd) * 1e3, 2 * _t * 1e3))
            else:
                add(E((_ec[0] - _s * 0.0015, _ec[1] - LID_CLR + _t, _ec[2] + 0.5 * (_Bu - _Bd)), (_A, _t, 0.5 * (_Bu + _Bd))), 0.002)
                print('lid sheet: one ellipsoid %.1f x %.2f x %.1f mm at y %.1f, thickness %.2f mm' % (_A * 1e3, _t * 1e3, 0.5 * (_Bu + _Bd) * 1e3, (_ec[1] - LID_CLR + _t) * 1e3, 2 * _t * 1e3))
        for _k in range(0 if NOLID else (0 if LID_SHEET else LID_RINGS)):
            _A = 0.0130 + LID_STEP * _k
            _Bu = LID_BU + LID_BSTEP * _k
            _Bd = LID_BD + LID_BSTEP * _k
            _dy = -0.0080 + 0.0016 * _k
            _r = 0.0018 + 0.0005 * _k
            if LID_TUBE >= 2:
                # THE BAND'S RADIUS IS TIED TO THE RING SPACING, not grown per ring. Six rings of fat blobs (r 1.8 -> 4.3 mm)
                # were a lattice, and a lattice cannot carry a continuous feature. Thin, overlapping, continuous rings can.
                _r = max(LID_TUBE_R, LID_TR * max(0.0, 1.0 - _k / max(LID_TUBE_TAU, 1e-6)))
            if LID_TUBE >= 2:
                # A SWEPT BAND, NOT TWO CHAINS THAT NEARLY TOUCH. Every ring of the sheet becomes a closed capsule chain of
                # its own, so the lid is continuous BOTH ways round: along the margin (the roll) and outward across the
                # sheet (the drape). The pinholes were the gaps between sphere rings, which only a continuous ring can close.
                _P = []
                for _i in range(LID_SAMPLES):
                    _t = 2 * np.pi * _i / float(LID_SAMPLES)
                    _B = _Bu if np.sin(_t) >= 0 else _Bd
                    _dx = _A * np.cos(_t) - _s * 0.0015; _dz = _B * np.sin(_t)
                    if LID_BALL:
                        _rr = float(np.hypot(_dx, _dz)); _ang = float(np.arcsin(min(_rr / EYE_R, 1.0)))
                        _sc = 1.0 + 0.12 * np.sqrt(max(1.0 - _ang / 0.51, 0.0))
                        _yy = -np.sqrt(max(EYE_R ** 2 - _rr ** 2, 0.0)) * _sc - LID_CLR
                    else:
                        _yy = _dy
                    _P.append(_ec + np.array([_dx, _yy, _dz]))
                add(mass1.tube(np.array(_P), _r, closed=True), 0.002)
                continue
            for _i in range(LID_SAMPLES):
                _t = 2 * np.pi * _i / float(LID_SAMPLES)
                _B = _Bu if np.sin(_t) >= 0 else _Bd
                # THE 1.5 mm IS IN THE EYE'S FRAME, NOT IN WORLD X. Written as world x it pulled the right lid 1.5 mm
                # toward the midline and pushed the left lid 1.5 mm away, a 3 mm asymmetry between the two lids, in
                # every frame since the ladder went in. Measured on the other lane's field read at 14:50: D at
                # (+30,-75,+20) 3.273 mm against 6.647 at its mirror, 9,928 vertices in the eye band, and in the frame
                # the eye band was 6.56 luma mean on a mirrored difference against 1.30 on the forehead.
                _dx = _A * np.cos(_t) - _s * 0.0015; _dz = _B * np.sin(_t)
                if LID_BALL:
                    # THE SHEET MUST SIT ON THE BALL, NOT ON A PLANE. The margin was a flat ring at a constant 8 mm in front of
                    # the globe's CENTRE, which is 4.5 mm BEHIND the ball's front, so the lid was inside the head and the ball
                    # showed whole. Here each sample rides the eyeball's own surface (including the cornea's 12 percent bump at
                    # its radius) and holds LID_CLR in front of it, then steps back per ring so the sheet drapes into the brow.
                    _rr = float(np.hypot(_dx, _dz))
                    _ang = float(np.arcsin(min(_rr / EYE_R, 1.0)))
                    _sc = 1.0 + 0.12 * np.sqrt(max(1.0 - _ang / 0.51, 0.0))
                    _dy = -np.sqrt(max(EYE_R ** 2 - _rr ** 2, 0.0)) * _sc - LID_CLR + 0.0016 * _k
                _p = _ec + np.array([_dx, _dy, _dz])
                add(E(tuple(_p), (_r, _r, _r)), 0.002)
        # CANTHAL TISSUE. The fissure is wider than the globe at both corners - 26 mm against a 25 mm ball - and the
        # corners are closed by tissue, not by shrinking the opening. Inner: caruncle and plica. Outer: the two lid
        # rolls meet, so there is no gap between them at all.
        add(E((_ec[0] - _s * 0.0128, _ec[1] - 0.0035, _ec[2]), (0.0022, 0.0022, 0.0022)), 0.002)      # caruncle
        add(E((_ec[0] - _s * 0.0114, _ec[1] - 0.0062, _ec[2] + 0.0010), (0.0016, 0.0016, 0.0020)), 0.002)  # plica semilunaris, in front of the caruncle
        add(E((_ec[0] + _s * 0.0134, _ec[1] - 0.0030, _ec[2]), (0.0028, 0.0028, 0.0030)), 0.002)      # outer canthus: the lids meet here
    # neck into shoulders: one swept section. Neck 0.079 m visible below the chin (0.35 head height), then a quick flare to 2x head width over 1/3 head height
    ss = lambda t: t * t * (3 - 2 * t)
    zn, zf = NECK_Z, NECK_Z - 0.076; zb = zf - 0.060
    zz = np.concatenate([[0.0, zn], zn - 0.076 * np.linspace(0, 1, 9)[1:], [zf - 0.035, zb + 0.015, zb]])
    t = np.clip((zn - zz) / 0.076, 0, 1); sh = ss(t) ** 0.8
    # THE NECK'S SECTION HAS TO CHANGE ALONG ITS LENGTH. It was 97.98 mm at every band from z -70 to z -190: a column, not a neck. A neck is
    # narrowest just under the jaw, widens down the sternocleidomastoids, and then flares into the trapezius. So the half-width and half-depth
    # now run as a table: NECK_HW under the jaw -> +6 mm at the base of the visible neck -> the shoulder flare.
    tn = np.clip((NECK_Z + 0.079 - zz) / 0.079, 0, 1)   # 0 under the jaw, 1 at the base of the visible neck: t above is the SHOULDER blend, not the neck
    hw = NECK_HW + 0.006 * tn + (SHOULDER_HW - NECK_HW - 0.006) * sh
    hd = NECK_HD + 0.004 * tn + 0.024 * sh; yc = 0.026 + 0.006 * sh
    hw[-2:] *= (0.8, 0.45); hd[-2:] *= (0.9, 0.6)
    add(mass1.column(zz, hw, hd, yc), NECK_F)                                              # neck + shoulders
    carve = []; post = []
    # --- width profile, applied as carves so the vault stays one mass (a second vault mass would put a shelf where they meet)
    if FOSSA:                                              # temporal fossa: a lens cut into each temple. Its rim is the temporal line.
        carve += sym(lambda s: (E((s * 0.108, -0.030, 0.048), (0.050, 0.070, 0.058), (0, 0, s * 10)), 0.020))
    if OCCIP:                                              # skull base: pull the back in below the occiput so the head meets the neck, not the shoulder line
        carve.append((E((0, 0.140, -0.045), (0.115, 0.070, 0.075)), 0.025))
    if PLANE:                                              # forehead meets crown: a shallow lens that breaks the dome above the brow
        carve.append((E((0, -0.135, 0.108), (0.090, 0.060, 0.055)), 0.030))
    # the +-6 deg is a rotation about Y, so the fissure tilts in the image plane (outer canthus up, the canthal tilt).
    # It used to be about Z, which swung the 32 mm-deep tube sideways and displaced the visible opening laterally by
    # about 3 mm at the far end - that is what put both irises out toward the outer corners and made him look away.
    if not NOEYECARVE:
        carve += sym(lambda s: (E((eye_center(s)[0], -0.088, 0.0205 + o['eye_z'][s]), (0.0130, 0.032, SLOT_Z), (0, s * 6, 0)), 0.0))   # SHARP: the lid margin is a CREASE, not a rim   # eye slot: a tube through the lid along y, 25.6 x 8.0 mm at the surface, opening past the cornea apex so the ball fills the aperture.
    # y half-axis 20 -> 32 mm: at 20 the socket floor sat at y -66.0 mm and the 12.5 mm globe's rear pole is at y -60.5, so the ball's rear 5.5 mm
    # was buried in the head's solid (scripts/eye_interpenetration.py, h 0.4: 6,130 verts of 24,933 inside the ball). At 32 the floor is at y -55.6,
    # an orbit 39 mm deep against a real 40, and clears the rear pole by 4.9 mm, about 3 cells at h 1.6. The globe does not shrink: R 12.5 is anatomical and the lids,
    # the aperture and the corneal apex are all built off it.
    if 'nostril' not in NOSE_OFF: carve += sym(lambda s: (E((nx + s * 0.0078, -0.0955, -0.0385), (0.0028, 0.0085, 0.0060), (0, 0, s * 30)), 0.0035))     # nostrils: slits on the underside, long axis back and out about 30 deg
    if 'groove' not in NOSE_OFF and not AUC: carve += sym(lambda s: (E((nx + s * 0.0125, -0.089, -0.0325), (0.0014, 0.0060, 0.0060), (0, 0, s * 25)), 0.0035))  # alar groove
    if AUC: carve += sym(lambda s: (E((nx + s * AUC_CX, AUC_CY, AUC_CZ), (AUC_RX, AUC_RY, AUC_RZ), (AUC_ROT, 0, 0)), AUC_F))  # the undercut: one 3D bite out of the wing/wall junction, leaving the wing's outer 0.7 mm as a free rim over a shadow
    if 'crease' not in NOSE_OFF: carve += sym(lambda s: (E((nx + s * 0.0205, -0.0885, -0.0290), (0.0030, 0.0070, 0.0090), (0, 0, s * 12)), 0.0035))  # alar crease: wing meets cheek
    for sg in (1, -1): carve.append((E((mx + sg * 0.0324, -0.0880, -0.0570), (0.0060, 0.0035, 0.0045)), 0.0035))
    # MENTOLABIAL SULCUS: the hollow between the lower lip and the chin, and the reason the lower lip reads as a body with
    # an underside instead of as a shelf. 26 mm wide, 8.4 mm tall, cut 7 mm into the chin at 3.8 mm of fillet - a trough,
    # which is the one thing a carve CAN make, and the lip above it is a mass so the two do not fight.
    # TEST, uncommitted: no sulcus carve at all. The chin mass is already 10 mm behind the lip's front, so the hollow may
    # not need a carve - and a carve's rim is convex by construction, which is the bright crescent under the lip.
    # carve.append((E((mx, -0.0850, -0.0750), (0.0210, 0.0100, 0.0065)), 0.0045))   # mouth corners: a hollow 3-4 mm deep over 8-10 mm of run (it was 10 mm over 4, which read as a cliff), at +-25.5 mm so corner-to-corner is 51 mm, inside 1.4-1.6 x nose_breadth
    if ears:
        # EAR: POSITION FIRST. Measured against the head's depth (glabella -92 to occiput +102 = 194 mm), the pinna's leading edge sat at
        # y -7.2 mm = 44% of the depth; a real ear's leading edge is at 60-62%. The head behind the ear was 78 mm deep where it should be ~45.
        # That is the whole of "the ear is too far forward", and it is a translation, not a shape. So the ear group moves BACK by MSC_EAR_Y mm
        # and OUT by MSC_EAR_X mm: moved back alone it would be swallowed by the skull, which at y +40 mm is 149.6 mm across and leaves only
        # 4 mm of a flap standing proud. The vertical placement was already right by the stated test (top at the brow z 28 vs brow centre 30,
        # bottom at the nose base z -45) and is not touched here. Shape (73 mm tall x 28 mm deep where a male ear is 60-65 x 30-35) is the bowl step.
        for s in (1, -1):
            ez = -0.002 + o['ear_z'][s]; ex = s * (0.0690 + EAR_X); ey = EAR_Y; yw = (0, 0, s * 12)
            add(E((ex, ey + 0.010, ez + 0.004), (0.0100, 0.0140, 0.0260), yw), EARF)                       # helix rim, upper part (35 mm front-to-back)
            add(E((ex, ey + 0.011, ez - 0.014), (0.0105, 0.0150, 0.0175), yw), EARF)                       # rim thickens going down
            add(E((s * (0.0680 + EAR_X), ey + 0.012, ez - 0.030), (0.0070, 0.0110, 0.0130)), EARF)         # lobe, down to the nose base
            carve.append((E((s * (0.0780 + EAR_X), ey + 0.004, ez - 0.001), (0.0070, 0.0090, 0.0200), yw), 0.0035))       # concha: front half, deeper
            carve.append((E((s * (0.0770 + EAR_X), ey + 0.014, ez + 0.000), (0.0055, 0.0075, 0.0170), yw), 0.0035))       # concha: rear half, shallower
            carve.append((E((s * (0.0800 + EAR_X), ey + 0.0005, ez - 0.004), (0.0040, 0.0040, 0.0045)), 0.0035))          # ear canal recess
            # antihelix: Y ridge inside the bowl (added after the carve)
            post.append((E((s * (0.0710 + EAR_X), ey + 0.0155, ez - 0.0075), (0.0032, 0.0032, 0.0105), (-s * 6, 0, 0)), ANTI_F))     # stem
            post.append((E((s * (0.0710 + EAR_X), ey + 0.0100, ez + 0.0115), (0.0030, 0.0030, 0.0075), (35, 0, 0)), ANTI_F))        # superior crus (to front-up)
            post.append((E((s * (0.0710 + EAR_X), ey + 0.0185, ez + 0.0125), (0.0030, 0.0030, 0.0070), (-25, 0, 0)), ANTI_F))       # inferior crus (to rear-up)
            post.append((E((s * (0.0725 + EAR_X), ey - 0.0030, ez - 0.0040), (0.0034, 0.0042, 0.0058)), 0.0025))          # tragus
    if LIDROLL:
        for s in (1, -1):
            bc = np.array(eye_center(s), float); Rp = EYE_R + LID_CLR
            a = LID_FA * 1e-3; b = LID_FB * 1e-3
            t = np.linspace(0.0, 2.0 * np.pi, 21)
            xs = a * np.cos(t); zs = b * np.sin(t); rr = xs * xs + zs * zs
            ok = rr < Rp * Rp
            ys = -np.sqrt(np.maximum(Rp * Rp - rr, 0.0))
            pts = np.stack([bc[0] + xs, bc[1] + ys, bc[2] + zs], 1)[ok]
            pts = np.vstack([pts, pts[:1]])
            add(mass1.tube(pts, np.full(len(pts), LID_RR * 1e-3)), LID_ROLL_F)      # the lid margin as a body on the ball
    # THE FORM TERM'S PARAMETERS COME FROM THE HEAD ITSELF, so the term-free build of the same head is made first (it is
    # cached, so this costs a load) and the landmarks are measured on it. _DERIVING stops the recursion.
    if FORM and _FORM_CACHE[0] is None and not _DERIVING[0]:
        _DERIVING[0] = True
        try: _Vc, _Fc = head(h, ears)
        finally: _DERIVING[0] = False
        _FORM_CACHE[0] = form_terms(_Vc)
        import hashlib as _hl
        print('form terms derived from the head (%d): %s' % (len(_FORM_CACHE[0]), _hl.md5(repr([(round(t[0],6), round(t[1],6), round(t[2],6), round(t[3],6), round(t[4],6)) for t in _FORM_CACHE[0]]).encode()).hexdigest()[:8]))
    _wd = os.environ.get('MSC_SLABDIR') or None
    if _wd:
        # THE SLAB WORKDIR IS KEYED ON THE SAME IDENTITY AS THE HEAD CACHE. slab1's plan identity carries h, coarse, pad,
        # slabs, axis, bounds and edges and NOTHING about the field, so a warm directory silently returns the previous
        # geometry: measured 14:23, MSC_EAR_ONE flipped 1 -> 0 stitched the ear's chunks in 14.4 s and reported the ear's
        # numbers, and MSC_ALA_SCALE 1.6 returned the same mesh. A geometry edit must never share a slab dir with the
        # build before it. key is the head-cache key: the source file, the code stamp and every build flag.
        _wd = os.path.join(_wd, key or 'nokey')
    if _wd and (PRIM or BULGE > 0 or (FORM and _FORM_CACHE[0] is not None) or CURV_ALL):
        # THE CHUNKS MUST BELONG TO THIS FIELD. slab1's plan identity carries the grid, not the field, so two different
        # terms on the same grid would share chunks: measured at 04:29, five chunks built with a typed-in term were
        # reused for a measured one. The term's own signature is part of the directory instead.
        import hashlib as _hl
        # THE FILLET RADII ARE FIELD INPUTS. A chunk built with 20 mm zygomatic blends must never be reused for one built
        # with 24 mm, and the slab plan identity carries the grid, not the field. Fifth silent-fault class prevented.
        if PRIM or BULGE > 0: _payload = repr(('prim', PRIM_D, PRIM_DB, PRIM_FRAC, PRIM, BULGE, BULGE_F, ZYG_F, BUC_F, CHIN_F, BROW_F, JAW_F, NECK_F, EARF, ANTI_F)).encode()
        elif FORM: _payload = repr([(round(t[0],6), round(t[1],6), round(t[2],6), round(t[3],6), round(t[4],6)) for t in _FORM_CACHE[0]]).encode()
        else: _payload = b'curv_all'
        _sig = _hl.md5(_payload).hexdigest()[:8]
        _wd = os.path.join(_wd, _sig)
    V, F = mass1.fillet_fuse([f for f, _ in J], [r for _, r in J], h=h, carve=carve, post=post, slabs=int(os.environ.get('MSC_SLABS', '1')), term=(None if _DERIVING[0] else (_form if FORM else (_curv_all if CURV_ALL else None))), workdir=_wd)
    if MOUTH1:
        V = _mouth_one(V, F, mx)
        if CORNER_REFINE > 0:
            # DENSITY BEFORE THE CREASE, the lid's lesson applied to the mouth corner. The border crease is cut AFTER this,
            # so its ends land on the finer mesh instead of averaging across a cell. The features are the crease's OWN two
            # ends, taken from the same curve the crease block below walks (z0 -0.0530, rise 0.0045, half-width scaled
            # with the mouth): the first attempt put them at |x| = M1_HW, which is the swell's half-width and 6 mm out on
            # the bare cheek, and refined nothing at the corner (faces +1572, zero vertices added in the corner box).
            import refine1 as _RF
            _feats = []
            _hwu = 0.0215 * (M1_HW / 0.027)
            for _s in (1, -1):
                _m = (np.abs(V[:, 0] - (mx + _s * _hwu)) < 0.0022) & (np.abs(V[:, 2] + 0.0485) < 0.0022)
                if _m.any():
                    _feats.append(V[np.where(_m)[0][np.argmin(V[_m, 1])]])
            if _feats:
                _n0 = len(F)
                V, F, _inf = _RF.refine(V, F, np.array(_feats), base_cell=h, target_cell=h / 2 ** CORNER_REFINE,
                                        radius=CORNER_REFINE_R, max_level=CORNER_REFINE + 1, allow_unsound=True)
                print('corner refine: level %d, %d features at |x| %.1f mm, faces %d -> %d, verts %d' % (
                    CORNER_REFINE, len(_feats), _hwu * 1e3, _n0, len(F), len(V)))
        if M1_B > 0:
            # THE VERMILION BORDER ON THE ONE BODY. One groove along the upper border and one along the lower, each on the
            # surface the swell just made, so the border is a place where the surface TURNS - a rim - instead of the smooth
            # falloff of a Gaussian. The curve rises at the corners and dips at the philtrum, the way a border does.
            import crease_field as _CF
            _Nv = _CF.mesh_normals(V, F)
            def _front(_x, _z):
                m = (np.abs(V[:, 0] - (mx + _x)) < 0.0022) & (np.abs(V[:, 2] - _z) < 0.0022)
                if not m.any(): return None
                return V[np.where(m)[0][np.argmin(V[m, 1])]]
            for _z0, _hw, _rise, _dip in ((-0.0530, 0.0215, 0.0045, 0.0016), (-0.0762, 0.0195, 0.0035, 0.0)):
                # THE BORDER WIDTH IS A FRACTION OF THE MOUTH, not a constant: the two half-widths above are the ones
                # measured at MSC_MOUTH_HW 27, so they scale with the swell. Without this a wider mouth has its border
                # crease stop short and the corners are bare swell - the border has to be a scale of the one mass, not
                # a second shape drawn on top of it.
                _hw = _hw * (M1_HW / 0.027)
                _pts = []
                for _x in np.linspace(-_hw, _hw, 15):
                    _u = _x / _hw
                    _z = _z0 + _rise * _u * _u - _dip * np.exp(-(_x / 0.0028) ** 2)
                    _p = _front(_x, _z)
                    if _p is not None: _pts.append(_p)
                if len(_pts) >= 3:
                    V = _CF.crease(V, _Nv, np.array(_pts), width=M1_BW, depth=M1_B, spacing=0.004, taper=M1_BT)
    else:
        V = _lower_lip_swelling(V, F, mx, zc=-0.0612 - MOUTH_DZ)
        V = _upper_lip_swelling(V, F, mx, zc=-0.0530 - MOUTH_DZ + UP_DZ, sz=UP_SZ)
        V = _philtrum_swelling(V, F, mx, z0=-0.0495 - MOUTH_DZ, z1=-0.0380 - MOUTH_DZ)
    if CREASE and LIP_CREST:
        # THE VERMILION BORDER, as the crease operator: a groove whose tube axis sits outside the surface, so the
        # rim is where the tube crosses the skin and the surface TURNS there. Fillet 0 gave a step (LOG, 01:52);
        # this is the same border done with the geometry that turns. One groove runs just outside the upper lip's
        # own edge and one just below the lower's, leaving the raised band between groove and lip that reads as
        # the white roll.
        import crease_field as _CF
        _Nv = _CF.mesh_normals(V, F)
        for _cp, _cr, _cz in LIP_CREST:
            _sg = 1.0 if _cz > -0.065 else -1.0
            _ctrl = _cp.copy(); _ctrl[:, 2] += _sg * (_cr + CREASE_GAP)
            V = _CF.crease(V, _Nv, _ctrl, width=CREASE_W, depth=CREASE_D, spacing=0.006, taper=CREASE_T)
    if LIDCREASE and not NOEYECARVE:
        # ONE OPERATOR, ONE LOOP, PER EYE. A groove whose inner rim lands on the aperture edge, so the skin turns
        # there and the aperture has a margin instead of a stopped surface.
        import crease_field as _CF
        if LID_REFINE > 0:
            # DENSITY BEFORE THE CREASE. At h 1.7 mm the band's median edge is 1.70 mm (p90 2.32) and the crease is
            # 0.55 mm deep and 1.6 mm wide - narrower than one edge - so it cannot survive as a groove: it lands on a
            # single row of vertices and averages into a wash (LoG flat at sigma 2, 4 and 6; frame difference 0.84 grey
            # levels spread over the whole crop). Refine locally around the true rim first, then cut the same crease.
            import refine1 as _RF
            _feats = []
            for _s in (1, -1):
                _P, _Nn, _rim, _u = lid_loop(J, [r for _, r in J], _s, off=LID_OFF)
                _feats.append(_P[::max(1, len(_P) // 32)])
            _V2, _F2, _inf = _RF.refine(V, F, np.vstack(_feats), base_cell=h, target_cell=h / 2 ** LID_REFINE,
                                        radius=LID_REFINE_R, max_level=LID_REFINE + 1, allow_unsound=True)
            V, F = _V2, _F2
            print('lid refine: level %d, faces %d -> %d, verts %d -> %d'
                  % (LID_REFINE, _inf['faces_before'], _inf['faces_after'], _inf['verts_before'], _inf['verts_after']), flush=True)
        _Nv = _CF.mesh_normals(V, F)
        for _s in (1, -1):
            _P, _Nn, _rim, _u = lid_loop(J, [r for _, r in J], _s, off=LID_OFF)
            V = _CF.crease(V, _Nv, _P, width=LID_W, depth=LID_D, spacing=0.003, closed=True, normals=_Nn)
            if LID_RIDGE > 0:
                _Nv = _CF.mesh_normals(V, F)
                _P2, _N2, _, _ = lid_loop(J, [r for _, r in J], _s, off=LID_OFF + LID_W / 2 + LID_RW / 2)
                V = _CF.crease(V, _Nv, _P2, ridge=LID_RIDGE, ridge_width=LID_RW, spacing=0.003, closed=True, normals=_N2)
    if ALA_ONE:
        V = _ala_one(V, F, nx)
    if ALAR_SILL:
        # THE SHADOW LINE UNDER THE WING. A normal-direction swell can only push surface out, so it fills the sill and the
        # ala reads as a bulb: measured on sweep1 at 1:1 the under-wing line was gone on both sides while the crease table
        # was the best of the night. So the sill is cut back in as a groove along the wing's lower edge - the same
        # crease operator the mouth line uses, run along a curve under the wing.
        import crease_field as _CF
        _Nv = _CF.mesh_normals(V, F)
        _sill = ((0.0050, -0.0955, -0.0385), (0.0100, -0.0945, -0.0375), (0.0140, -0.0930, -0.0360), (0.0170, -0.0915, -0.0345))
        for _s in (1, -1):
            _pts = np.array([[nx + _s * _x, _y, _z] for _x, _y, _z in _sill])
            V = _CF.crease(V, _Nv, _pts, width=ALAR_SW, depth=ALAR_SD, spacing=0.003)
    if JOINFILL > 0:
        V = _join_fill(V, F, J, amp=JOINFILL, L=JOINL, join_mm=JOIN_MM)
    import multiscale1; return multiscale1.weld_short(V, F, 0.15 * h)


def _ala_one(V, F, nx):
    """THE WING AS ONE SURFACE. The ala has been an ellipsoid mass blended into the nose column, and the blend is the
    cliff: 156.7 deg across a single 1.7 mm edge at the wing-to-sidewall junction, on BOTH sides once the fillet stops
    deciding which one folds (7 mm: left 156.7/right 93.0; 4.5 mm: left 145.6/right 147.2). A fillet is a parameter of
    a blend between two parts, so no radius removes it. This is the mouth's move instead: the wing is a SWELL of the
    sidewall, a displacement along the normal with a Gaussian falloff in the mass's own normalised radius, so its
    border is a tail that lands on surface that is already smooth and there is no junction to blend. The alar crease
    stays a groove cut inside the swell."""
    n = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3): np.add.at(n, F[:, i], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    A = np.zeros(len(V))
    gy = (0.5 * (1.0 - np.tanh((V[:, 1] - ALAR_GY0) / ALAR_GW))) if ALAR_GY else 1.0
    for s in (1, -1):
        c = np.array([nx + s * 0.0118, -0.094, -0.031]); r = np.array([0.0068, 0.0105, 0.0092])
        t = np.radians(s * 15); R = np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]])
        q = (V - c) @ R.T
        qq = np.sqrt(((q / r) ** 2).sum(1))
        A += ALAR_A * np.exp(-((qq - ALAR_Q0) / ALAR_W) ** 2) * gy
    return V + n * A[:, None]


def _mouth_one(V, F, mx):
    """THE MOUTH AS ONE MASS. One swell over the whole mouth, with the mouth line cut into it as a groove, instead of an
    upper pad and a lower pad with a seam between them. Nothing here is a per-mass term and nothing is blended at a join:
    the mouth line is a valley INSIDE one continuous surface, and the vermilion border is where that surface turns over
    (plus the crease operator, if CREASE is on). Width taper (1-u^2)^2 kills the swell at the corners so the mouth ends
    in the cheek the way a mouth does, and the front-of-head gate keeps it off the sides of the muzzle."""
    n = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3): np.add.at(n, F[:, i], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    x, y, z = V[:, 0] - mx, V[:, 1], V[:, 2]
    u = np.clip(x / M1_HW, -1.0, 1.0)
    ax = np.clip(1.0 - u * u, 0.0, None) ** 2
    body = np.exp(-((z - M1_Z) / M1_SZ) ** 2)
    groove = np.exp(-((z - M1_Z) / M1_GZ) ** 2)
    front = np.clip((-y - 0.070) / 0.012, 0.0, 1.0)
    A = (M1_A * body - M1_G * groove) * ax * front
    if M1_AUP > 0:
        # THE UPPER LIP NEEDS MORE BODY THAN THE LOWER, which one symmetric swell cannot give: a real upper lip is 7 to 8 mm
        # deep against the lower's 8 to 9, and the first one-body build came out thin and flat across its width.
        A = A + M1_AUP * np.exp(-((z - M1_ZUP) / M1_SZUP) ** 2) * ax * front
    if M1_ALO > 0:
        A = A + M1_ALO * np.exp(-((z - M1_ZLO) / M1_SZLO) ** 2) * ax * front
    if M1_PH > 0:
        # THE PHILTRUM AS A GROOVE, not a notch: a narrow valley from the nose base down to the upper border, tapering to
        # nothing at both ends so it does not cut the nose or the lip.
        _t = np.clip((z - M1_PZ1) / (M1_PZ0 - M1_PZ1), 0.0, 1.0)
        A = A - M1_PH * np.exp(-(x / M1_PHW) ** 2) * np.sin(np.pi * _t) * front
    return V + n * A[:, None]


def _join_fill(V, F, J, amp=5e-5, L=0.004, join_mm=2.0):
    """THE DISTANCE-FROM-JOIN RULE on the finished surface. Every seam between two masses is a rounded union with h = 1.7 mm,
    so the surface turns at about 1/h there, and that is where the head reads as parts rather than one surface. A shape term
    applied to a mass's own axis cannot reach it, because the mass's own boundary is exactly where such a term must vanish.
    So: a vertex is AT a join when a second mass's boundary lies within join_mm of it; the displacement is amp * exp(-(d/L)^2)
    along the vertex normal, d being the distance to the nearest join vertex. Material is added in the crease with a wide
    gentle ramp, and the displacement is zero away from every join, so its border lands on surface that is already smooth.
    """
    from scipy.spatial import cKDTree
    d1 = np.full(len(V), np.inf); d2 = np.full(len(V), np.inf)
    for _it in J:
        f = _it[0] if isinstance(_it, (tuple, list)) else _it
        a = np.abs(np.asarray(f(V), float))
        upd = a < d1
        d2 = np.where(upd, d1, np.minimum(d2, a)); d1 = np.where(upd, a, d1)
    jm = d2 < join_mm / 1000.0
    if jm.sum() < 10: return V
    d, _ = cKDTree(V[jm]).query(V)
    n = np.zeros_like(V); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3): np.add.at(n, F[:, i], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    w = np.exp(-(d / L) ** 2)
    print('join fill: %d join verts (%.1f%% of the surface), amp %.4f mm, L %.1f mm, max displacement %.4f mm' % (
        jm.sum(), 100.0 * jm.sum() / len(V), amp * 1e3, L * 1e3, (amp * w).max() * 1e3))
    return V + n * (amp * w)[:, None]


def _lower_lip_swelling(V, F, mx, A0=0.0055, xc=0.0314, zc=None, sz=0.0033):
    zc = -0.0612 - MOUTH_DZ if zc is None else zc
    """The lower lip as a displacement of the muzzle's own surface. Peak 5.5 mm on the crest, zero at the border above,
    the sulcus below and the commissures, and the crest line falls 2.2 mm at the corners the way the tube's axis did.
    Displaced along the vertex normal, so the swelling follows the surface it belongs to."""
    n = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3): np.add.at(n, F[:, i], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    x, y, z = V[:, 0] - mx, V[:, 1], V[:, 2]
    u = np.clip(x / xc, -1.0, 1.0)
    ax = np.clip(1.0 - u * u, 0.0, None) ** 2                     # zero at the commissures, flat across the middle
    zc = zc - 0.0022 * u * u                                       # the crest falls at the corners
    az = np.exp(-((z - zc) / sz) ** 2)                             # zero at the vermilion border and at the sulcus
    front = np.clip((-y - 0.070) / 0.012, 0.0, 1.0)                # the front of the head only
    d = A0 * ax * az * front
    return V + n * d[:, None]


def _philtrum_swelling(V, F, mx, A0=0.0016, sep=0.0040, z0=None, z1=None, sx=0.0017):
    z0 = -0.0495 - MOUTH_DZ if z0 is None else z0
    z1 = -0.0380 - MOUTH_DZ if z1 is None else z1
    """The philtrum as two ridges in the surface itself: 1.6 mm proud, 8 mm apart, dying to zero at the nose base, at the
    vermilion border and sideways. No mass, so no end for the eye to find."""
    n = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3): np.add.at(n, F[:, i], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    x, y, z = V[:, 0] - mx, V[:, 1], V[:, 2]
    t = np.clip((z - z0) / (z1 - z0), 0.0, 1.0)
    taper = np.sin(np.pi * t) ** 0.7
    lateral = np.exp(-((np.abs(x) - sep) / sx) ** 2)
    front = np.clip((-y - 0.070) / 0.012, 0.0, 1.0)
    return V + n * (A0 * taper * lateral * front)[:, None]


def _upper_lip_swelling(V, F, mx, A0=0.0048, xc=0.0311, zc=None, sz=0.0029):
    zc = -0.0530 - MOUTH_DZ + UP_DZ if zc is None else zc
    """The upper lip, same primitive: a swelling of the muzzle. Its crest carries the bow - two peaks 1.8 mm above the
    dip at the centre - and falls at the corners, and its falloff is tighter than the lower lip's so the two swells do not
    merge across the mouth line."""
    n = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for i in range(3): np.add.at(n, F[:, i], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    x, y, z = V[:, 0] - mx, V[:, 1], V[:, 2]
    u = np.clip(x / xc, -1.0, 1.0)
    ax = np.clip(1.0 - u * u, 0.0, None) ** 2
    bow = 0.0018 * np.exp(-((np.abs(u) - 0.30) / 0.20) ** 2)
    zc = zc + bow - 0.0024 * u * u
    az = np.exp(-((z - zc) / sz) ** 2)
    front = np.clip((-y - 0.070) / 0.012, 0.0, 1.0)
    d = A0 * ax * az * front
    return V + n * d[:, None]

if __name__ == '__main__':
    V, F = head(); print(len(V), len(F)); np.savez('/tmp/head.npz', V=V, F=F)
