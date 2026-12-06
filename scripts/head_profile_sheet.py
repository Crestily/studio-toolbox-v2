#!/usr/bin/env python3
"""scripts/head_profile_sheet.py: one labelled contact sheet of the head width-profile variants.
usage: python3 scripts/head_profile_sheet.py render VARIANT [SIZE]   -> renders front + three-quarter, prints the measured widths
       python3 scripts/head_profile_sheet.py compose OUT.png          -> assembles the sheet with each variant's numbers
Every caption is the measurement, not a description."""
import sys, os, subprocess, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = '/tmp/hsheet'
VARIANTS = ['off', 'A', 'B', 'C', 'D']
NOTE = {'off': 'current build', 'A': 'A: lower-face taper', 'B': 'B: A + temporal fossa',
        'C': 'C: B + occipital base', 'D': 'D: C + forehead/crown plane'}

def render(v, size='600'):
    os.makedirs(OUT, exist_ok=True)
    for view in ('front', 'three'):
        pre = f'{OUT}/{v}_{view}'
        env = dict(os.environ, MSC_CRANIUM=v, MSC_LAYERS='macro,meso,micro', MSC_VIEW=view)
        subprocess.run(['python3', ROOT + '/scripts/render2.py', ROOT + '/scenes/skin_face.py', pre, size, size,
                        '--old', '--no-match', '--flat-bg', '--no-bloom', '--ss', '2', '--no-densify', '--clay'],
                       env=env, check=True, stdout=subprocess.DEVNULL)
        os.replace(pre + '_new.png', pre + '.png')
    env = dict(os.environ, MSC_CRANIUM=v)
    r = json.loads(subprocess.run(['python3', ROOT + '/scripts/head_norms.py', '--json'], env=env,
                                  capture_output=True, text=True).stdout)
    json.dump(r['measured'], open(f'{OUT}/{v}.json', 'w'), indent=1)
    print(v, {k: round(r['measured'][k], 1) for k in ('head_breadth', 'bizygomatic', 'bigonial', 'temple')},
          'failed:', r['failed'])

def compose(out):
    from PIL import Image, ImageDraw, ImageFont
    S = 600; pad = 8; lab = 62
    W = 2 * S + 3 * pad; H = len(VARIANTS) * (S + lab + pad) + pad
    sheet = Image.new('RGB', (W, H), (26, 26, 28)); d = ImageDraw.Draw(sheet)
    try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 17); fb = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 19)
    except Exception: f = fb = ImageFont.load_default()
    y = pad
    for v in VARIANTS:
        m = json.load(open(f'{OUT}/{v}.json'))
        d.text((pad + 2, y + 4), f'{NOTE[v]}   front / three-quarter', font=fb, fill=(240, 240, 240))
        d.text((pad + 2, y + 28), 'widths mm:  head %.1f   bizygomatic %.1f   bigonial %.1f   temple %.1f   nose %.1f (%.2f IPD)   forehead-to-chin %.0f'
               % (m['head_breadth'], m['bizygomatic'], m['bigonial'], m['temple'], m['nose_breadth'], m['nose_over_ipd'], m['crown_chin']),
               font=f, fill=(176, 176, 180))
        for i, view in enumerate(('front', 'three')):
            im = Image.open(f'{OUT}/{v}_{view}.png').convert('RGB').resize((S, S), Image.LANCZOS)
            sheet.paste(im, (pad + i * (S + pad), y + lab))
        y += S + lab + pad
    sheet.save(out); print(out, sheet.size)

if __name__ == '__main__':
    if sys.argv[1] == 'render': render(sys.argv[2], *(sys.argv[3:]))
    else: compose(sys.argv[2])
