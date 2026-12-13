"""Beta 42: rating recorde, contra o tempo e peças caindo."""
import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
from core.constants import MISSION_DEFINITIONS
errors = []
def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition: errors.append(label)
peak = [m for m in MISSION_DEFINITIONS if m[5] == 'rating_peak']
check(len(peak) == 16 and peak[0][2] == 500 and peak[-1][2] == 2000, 'rating recorde 500-2000 de 100 em 100')
fast = [m for m in MISSION_DEFINITIONS if m[5] == 'study_fast']
check(len(fast) == 5, '5 missões contra o tempo')
with open(os.path.join(BASE_DIR, 'static', 'capybara-beta.css'), encoding='utf-8') as h: css = h.read()
check('beta-piece-fall' in css, 'animação das peças caindo')
with open(os.path.join(BASE_DIR, 'templates', 'index.html', 'index.html'), encoding='utf-8') as h: html = h.read()
check('beta-loser-white' in html and 'beta-loser-black' in html, 'perdedor marcado no fim')
if errors: raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta42 ok')
