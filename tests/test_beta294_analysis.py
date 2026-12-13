"""Beta 294: tela de resultado da analise (relato 18:41).

Prova sem navegador, executando as funcoes reais do template no
Node: contagem por mineral soma os lances de cada lado, precisao
por fase (abertura/meio/final) sai dos lances reais, performance
estimada e monotona na precisao e as descricoes dos minerais
existem nos 11 idiomas.

python tests/test_beta294_analysis.py
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


with open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
          encoding='utf-8') as fh:
    html = fh.read()

# Extrai as funcoes puras do resultado (sem DOM).
start = html.index('const MINERAL_ORDER')
end = html.index('function showMineralMeaning')
block = html[start:end]

harness = block + r'''
const assert = (cond, label) => { if (!cond) { console.error('FALHA JS', label); process.exit(1); } };
// Partida sintetica: 24 lances, abertura cheia de material,
// final com pouco material (FEN so com reis e torres).
const startFen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const endFen = '8/5k2/8/8/8/8/5K2/R7 w - - 0 40';
const cats = ['livro','melhor','bom','ok','imprecisao','erro','gafe','capivara','brilhante','excelente','super_brilhante','bom'];
const moves = [];
for (let i = 0; i < 24; i++) {
  moves.push({ color: i % 2 ? 'black' : 'white',
               category: cats[i % cats.length],
               accuracy: i < 20 ? 90 : 50 });
}
const fens = moves.map((_, i) => i < 20 ? startFen : endFen);
const data = analysisResultData(moves, fens, { white: 85, black: 50 });
const sum = side => Object.values(data.counts[side]).reduce((a, b) => a + b, 0);
assert(sum('white') === 12 && sum('black') === 12, 'contagens somam os lances');
assert(data.counts.white.livro === 2 && data.counts.white.gafe === 2 && data.counts.black.erro === 2, 'mineral por lado');
assert(data.phases.white.opening === 90 && data.phases.black.opening === 90, 'abertura 90');
assert(data.phases.white.end === 50 && data.phases.black.end === 50, 'final 50');
assert(data.phases.white.middle === null, 'sem meio-jogo = null');
assert(data.performance.white === 2000 && data.performance.black === 800, 'ancoras performance');
assert(performanceFromAccuracy(95) > performanceFromAccuracy(85)
       && performanceFromAccuracy(85) > performanceFromAccuracy(70), 'performance monotona');
assert(performanceFromAccuracy(null) === null, 'sem precisao sem performance');
assert(analysisPhaseOf(1, startFen) === 'opening'
       && analysisPhaseOf(30, startFen) === 'middle'
       && analysisPhaseOf(30, endFen) === 'end', 'fases por material/ply');
console.log('JS OK');
'''
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as fh:
    fh.write(harness)
    path = fh.name
try:
    proc = subprocess.run(['node', path], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0 and 'JS OK' in proc.stdout,
          'harness Node do resultado da analise'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)

# Descricoes + textos da tela nos 11 idiomas (REVIEW_TEXTS).
for lang in ('pt', 'en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk',
             'tr', 'ar'):
    m = re.search(r'\n\s+%s: \{ analyze:' % lang, html)
    trecho = html[m.start():html.index(', cats:{', m.start())] if m else ''
    check('result:' in trecho and 'performance:' in trecho
          and trecho.count("desc:{") == 1
          and all(cat + ':' in trecho.split('desc:{')[1]
                  for cat in ('livro', 'super_brilhante', 'brilhante',
                              'excelente', 'melhor', 'bom', 'ok',
                              'imprecisao', 'erro', 'gafe', 'capivara')),
          'textos/descricoes do resultado em ' + lang)

check('renderAnalysisResult();' in html
      and 'showMineralMeaning' in html
      and 'mineralSvg(cat)' in html,
      'tela de resultado ligada ao fim da analise, mineral clicavel')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
