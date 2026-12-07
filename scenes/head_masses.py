"""Head macro as masses: cranium, maxilla, mandible, chin, zygomatics, brow, nose sweep, ears, neck, fused with fillets, carved
sockets/nostrils/mouth/ear cups. Returns (V,F). x right, y back (face at -y), z up. Only general calls (mass1.ellipsoid, sweep_field, fuse)."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core']
import core41 as C
from mass1 import ellipsoid as E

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
MOUTH_DZ = float(os.environ.get('MSC_MOUTH_DZ', '10.3')) / 1000   # mm: the mouth complex moves DOWN by this much - the spec in LOG_nose_field.md
UP_DZ = float(os.environ.get('MSC_UP_DZ', '2.8')) / 1000       # mm: the upper lip's crest sits this much higher than the shift puts it
UP_SZ = float(os.environ.get('MSC_UP_SZ', '4.2')) / 1000       # mm: the upper lip's vertical sigma - 2.9 gave a 4 mm lip, a real one is 7-8
LIPROLL = os.environ.get('MSC_LIPROLL', '1') == '1'
JAW_P = float(os.environ.get('MSC_JAW_POWER', '2.6'))   # superellipse exponent of the mandible body: 2.6 is a rounded box, and its edge is the chin's hard border
EAR_Y = float(os.environ.get('MSC_EAR_Y', '30')) / 1000   # mm: ear group translation BACK (see the ear block)
EAR_X = float(os.environ.get('MSC_EAR_X', '6')) / 1000    # mm: ear group translation OUT
JAW_F = float(os.environ.get('MSC_JAW_FILLET', '6')) / 1000    # mm: the mandible's own blends (body and jaw angle). 8 pillow, 6 corner, 4 crease
BROW_F = float(os.environ.get('MSC_BROW_FILLET', '12')) / 1000  # mm: brow ridge 46 x 14 x 13 mm - 22 was 1.7x its height; 12 clean, 10 creases at the lateral end, 8 clearly
ZYG_F  = float(os.environ.get('MSC_ZYG_FILLET', '20')) / 1000   # mm: zygomatic 22 mm wide - 32 was 1.5x; 20 with the buccal at 16 gives a plane with a turn, 16 alone a lump
BUC_F  = float(os.environ.get('MSC_BUC_FILLET', '16')) / 1000   # mm: buccal + masseter fills, 11-24 mm wide - 30 was up to 2.7x; 16 shows its own lower edge
NECK_HW = float(os.environ.get('MSC_NECK_HW', '56')) / 1000   # mm: neck half-width UNDER THE JAW (was 49 = 98 mm breadth at every band, a column)
NECK_HD = float(os.environ.get('MSC_NECK_HD', '54')) / 1000   # mm: neck half-depth under the jaw
NECK_F = float(os.environ.get('MSC_NECK_FILLET', '16')) / 1000  # mm: neck column into the head - 30 deleted the jaw-to-throat turn, 16 restores it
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

def eye_center(s, a=None):
    o = asym(a); return (s * 0.031, -0.0730 + o['eye_y'][s], 0.0205 + o['eye_z'][s])

def head(h=0.0016, ears=True):
    # THE CODE STAMP, NOT mass1.py ALONE. The head is built by mass1 through the same core/ the rest of the tree shares, so a key
    # that names one module reloads a body after an edit to any other (the law in core/scenecache.py). h, ears, ASYM and EARF stay
    # in the key: they are this function's INPUT, not its code.
    import hashlib, scenecache as _SC; key = hashlib.md5(open(__file__, 'rb').read() + repr(sorted((a, b) for a, b in _SC.code_stamp().items() if a != 'nfiles')).encode() + (str(h) + str(ears) + str(ASYM) + str(EARF) + CRANIUM + str(sorted(HEAD_OFF)) + str(sorted(NOSE_OFF)) + str(NOLID) + str(NOEYECARVE) + str(JAW_F) + str(BROW_F) + str(ZYG_F) + str(BUC_F) + str(NECK_F) + str(ANTI_F) + str(EAR_Y) + str(EAR_X) + str(JAW_P) + str(CHIN) + str(CHIN_F) + str(NECK_HW) + str(NECK_HD)).encode()).hexdigest()[:8]; cf = '/tmp/head_cache_%s.npz' % key  # HEAD_CACHE
    if os.path.exists(cf): d = np.load(cf); return d['V'], d['F']
    V, Fc = _head(h, ears); np.savez(cf, V=V, F=Fc); return V, Fc

def _head(h, ears=True):
    import mass1
    sym = lambda f: [f(1), f(-1)]
    o = asym()
    J = []
    add = lambda f, r: J.append((f, r))
    # one head mass: the cranium narrows toward the face by its own falloff (taper), so there is no shelf where a wide sphere meets a narrow face
    add(E((0, 0.010, 0.045), (0.0690 if VAULT else 0.0715, 0.092, 0.0740 if VAULT else 0.078), power=2.15, taper=(1, 0, 0.42 if VAULT else 0.34)), 0)
    add(E((0, -0.038, -0.028), (0.044, 0.046, 0.044), (0, -10, 0)), 0.030)                 # maxilla / midface
    add(E((0, -0.043, -0.066), (0.036 if TAPER else 0.043, 0.050, 0.041), (0, -16, 0), power=JAW_P), JAW_F)      # mandible body, chin is its front
    for f in sym(lambda s: E((s * (0.031 if TAPER else 0.040), -0.004, -0.056), (0.011 if TAPER else 0.014, 0.034, 0.022), (s * 10, -8, s * 10))): add(f, JAW_F)   # jaw angles
    # THE CHIN HAS A MASS OF ITS OWN. Until now the chin WAS the front of the mandible body: a 2.6-power superellipsoid, so the chin's border was
    # the superellipse's own edge - a rounded box, which is what "a flat-bottomed pad with a hard border" is. No displacement can fix a base form's
    # edge; the chin needs a form standing on the mandible, with its border landing where the mandible already turns under to the submandibular surface.
    if CHIN:
        add(E((0, -0.0800, -0.0720), (0.0170, 0.0160, 0.0150)), CHIN_F)                                                # mental protuberance
    if 'brow' not in HEAD_OFF: add(E((0, -0.070, 0.030), (0.046, 0.014, 0.013)), BROW_F)                               # brow ridge: protrudes, so the nasion can be a dip. ry 22 -> 14 mm: at 22 its front reached y -92 against the lid mass front at -80, which is the shelf it stepped down onto the lid from
    if 'zygomatic' not in HEAD_OFF:
        for f in sym(lambda s: E((s * 0.0455, -0.048, -0.008), (0.022, 0.028, 0.018), (-s * 30, 0, 0))): add(f, ZYG_F)       # zygomatics (broad, blended)
    if 'buccal' not in HEAD_OFF:
        for f in sym(lambda s: E((s * (0.027 if TAPER else 0.034), -0.040, -0.034), (0.020 if TAPER else 0.024, 0.032, 0.030), (0, 0, s * 15))): add(f, BUC_F)     # buccal fat + masseter: convex mass under the cheekbone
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
    if not ({'bridges', 'masses'} & NOSE_OFF):
        for _i in range(13):
            _t = _i / 12.0
            _r = 0.0040 + 0.0050 * _t + 0.0022 * np.sin(np.pi * _t)   # +2.2 mm across the middle: the ridge was a blade there
            _fy = -0.0905 - 0.0235 * _t              # the chord: nasion y -90.5 mm at z 30, tip y -114.0 mm at z -12
            _cz = 0.0300 - 0.0420 * _t
            add(E((nx, _fy + _r, _cz), (_r, _r, _r)), 0.006)
    # (the two crested wedges that used to be here: upper E((nx,-0.0705,0.002),(0.0075,0.016,0.018)) and lower
    #  E((nx,-0.091,-0.012),(0.010,0.016,0.020)), both power 3.2)

    if 'masses' not in NOSE_OFF: add(E((nx, -0.099, -0.026), (0.0135, 0.014, 0.0125)), 0.010)                           # tip ball, above the alae
    if 'masses' not in NOSE_OFF:
        for f in sym(lambda s: E((nx + s * 0.0118, -0.094, -0.031), (0.0068, 0.0105, 0.0092), (0, 0, s * 15))): add(f, 0.007)   # alae: lateral to and below the tip. Outer edge 18.6 mm a side = 37.2 mm of alar breadth; at 17.0 + 8.5 they were 25.5 a side and set the nose breadth at 49.3
    if 'masses' not in NOSE_OFF: add(E((nx, -0.0895, -0.0390), (0.0030, 0.0070, 0.0060)), 0.003)                        # columella: ends AT the subnasale (z -45). It used to reach z -47.5 with its front at -98.5, which ran down the middle of the philtrum and was the single central ridge the profile showed
    mx, mr = o['mouth_x'], o['mouth_roll']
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
        for _k in range(0 if NOLID else 6):
            _A = 0.0130 + 0.0022 * _k
            _Bu = 0.0040 + 0.0024 * _k
            _Bd = 0.0060 + 0.0024 * _k
            _dy = -0.0080 + 0.0016 * _k
            _r = 0.0018 + 0.0005 * _k
            for _i in range(30):
                _t = 2 * np.pi * _i / 30.0
                _B = _Bu if np.sin(_t) >= 0 else _Bd
                _p = _ec + np.array([_A * np.cos(_t) - 0.0015, _dy, _B * np.sin(_t)])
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
        carve += sym(lambda s: (E((eye_center(s)[0], -0.088, 0.0205 + o['eye_z'][s]), (0.0130, 0.032, 0.0050), (0, s * 6, 0)), 0.0))   # SHARP: the lid margin is a CREASE, not a rim   # eye slot: a tube through the lid along y, 25.6 x 8.0 mm at the surface, opening past the cornea apex so the ball fills the aperture.
    # y half-axis 20 -> 32 mm: at 20 the socket floor sat at y -66.0 mm and the 12.5 mm globe's rear pole is at y -60.5, so the ball's rear 5.5 mm
    # was buried in the head's solid (scripts/eye_interpenetration.py, h 0.4: 6,130 verts of 24,933 inside the ball). At 32 the floor is at y -55.6,
    # an orbit 39 mm deep against a real 40, and clears the rear pole by 4.9 mm, about 3 cells at h 1.6. The globe does not shrink: R 12.5 is anatomical and the lids,
    # the aperture and the corneal apex are all built off it.
    if 'nostril' not in NOSE_OFF: carve += sym(lambda s: (E((nx + s * 0.0078, -0.0955, -0.0385), (0.0028, 0.0085, 0.0060), (0, 0, s * 30)), 0.0035))     # nostrils: slits on the underside, long axis back and out about 30 deg
    if 'groove' not in NOSE_OFF: carve += sym(lambda s: (E((nx + s * 0.0125, -0.089, -0.0325), (0.0014, 0.0060, 0.0060), (0, 0, s * 25)), 0.0035))  # alar groove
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
    V, F = mass1.fillet_fuse([f for f, _ in J], [r for _, r in J], h=h, carve=carve, post=post)
    V = _lower_lip_swelling(V, F, mx, zc=-0.0612 - MOUTH_DZ)
    V = _upper_lip_swelling(V, F, mx, zc=-0.0530 - MOUTH_DZ + UP_DZ, sz=UP_SZ)
    V = _philtrum_swelling(V, F, mx, z0=-0.0495 - MOUTH_DZ, z1=-0.0380 - MOUTH_DZ)
    import multiscale1; return multiscale1.weld_short(V, F, 0.15 * h)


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
