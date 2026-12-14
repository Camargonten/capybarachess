"""Beta 43: tempo personalizado validado no servidor."""
import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
from core.constants import parse_time_control
errors = []
def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition: errors.append(label)
check(parse_time_control('240,3') == (240, 3), 'personalizado 240+3')
check(parse_time_control('10,0') == (10, 0), 'mínimo 10s')
check(parse_time_control('7200,60') == (7200, 60), 'máximo 2h+60')
check(parse_time_control('5,0') is None, 'abaixo do mínimo recusado')
check(parse_time_control('240,61') is None, 'acréscimo acima de 60 recusado')
check(parse_time_control('abc') is None, 'texto recusado')
with open(os.path.join(BASE_DIR, 'templates', 'index.html', 'index.html'), encoding='utf-8') as h: html = h.read()
check('custom-time-minutes' in html and 'custom-time-seconds' in html and 'setCustomPreMatchTime' in html, 'opção personalizada na tela')
if errors: raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta43 ok')
