"""Beta 348: contagem de material nas barras de jogador (+ replay).

- materialSummary puro a partir do FEN: valores 1/3/3/5/9, vantagem
  so do lider, promocao/subpromocao/captura com promocao/promovida
  capturada/en passant/troca igual, FEN invalido sem excecao;
- faixa de capturadas nas duas barras (miniatura SVG via resolvedor
  de skin da partida, +N so no lider, rotulo acessivel, assinatura
  anti-repintura), linha antiga #beta-material/glifos fora;
- replay/analise com as mesmas faixas (fens[replayIndex] e explorar);
- refreshMatchPieceSkins com pieceCode (letra solta virava wP);
- ETA da analise nao vaza ao trocar de partida (QA-A2), sem
  cancelar o calculo da Beta 347;
- frases novas nos 10 idiomas.

Rode com: python3 tests/test_beta348_material.py
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)
    return cond


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')
beta = read('static', 'capybara-beta.js')
css = read('static', 'capybara-beta.css')

# --- Estrutura: faixas nas barras, linha antiga fora -----------------
for strip, bar in (('captured-opponent', 'match-opp-bar'),
                   ('captured-player', 'match-player-bar')):
    check(f'id="{strip}" class="captured-strip" role="img"' in tpl,
          f'faixa #{strip} com role=img')
    check(tpl.index(f'id="{bar}"') < tpl.index(f'id="{strip}"'),
          f'#{strip} dentro da barra #{bar}')
check(tpl.index('id="captured-opponent"') < tpl.index('class="board-wrap'),
      'faixa de cima antes do tabuleiro')
check(tpl.index('class="board-wrap') < tpl.index('id="captured-player"'),
      'faixa de baixo depois do tabuleiro')
check('beta-material' not in tpl and 'beta-material' not in beta
      and 'beta-material' not in css,
      'linha antiga #beta-material removida (html/js/css)')
check('PIECE_GLYPHS' not in beta, 'glifos Unicode de material fora')
check('id="beta-opening"' in tpl, 'linha de abertura continua')

# --- Layout celular: grade 2 linhas, altura reservada ----------------
check('.match-bar { display: grid; grid-template-columns: auto '
      'minmax(0, 1fr) auto; grid-template-rows: 20px 20px;' in css,
      'barra em grade nome+rating / capturadas (20+20px)')
check('.match-bar > button, .match-bar .clock-display '
      '{ grid-row: 1 / span 2; }' in css,
      'avatar e relogio ocupam as 2 linhas (barra nao cresce)')
check('.captured-strip {' in css and 'min-height: 20px' in css,
      'faixa com altura reservada de 20px desde o inicio')
check('.captured-piece { width: 20px; height: 20px; flex: 0 1 auto;' in css,
      'miniatura 20x20 que encolhe no pior caso (faixa ~148px em 360px)')
check('.captured-adv { flex: none;' in css,
      'vantagem +N nunca encolhe/corta')
mobile = css[css.index('@media (max-width: 767px) {\n  #game-screen'):]
mobile = mobile[:mobile.index('}\n', mobile.index('#in-game-controls button'))]
check('#beta-immersion, #illegal-warning { display: none; }' in mobile
      and 'captured-strip' not in mobile,
      'celular esconde imersao antiga, nao as faixas das barras')
focus = [ln for ln in css.splitlines() if 'body.beta-focus' in ln
         and 'display: none' in ln]
check(focus and all('captured' not in ln for ln in focus),
      'modo foco nao esconde as faixas')

# --- Ponte partida -> beta.js ----------------------------------------
for trecho in ('spectatorMode: isSpectatorMode()',
               'bottomColor: playerColorChoice',
               'pieceSrc: matchPieceSrc',
               'skinSignature: currentSkinSignature()',
               'pieceNames: currentPieceNames()'):
    check(trecho in tpl, f'ponte entrega {trecho.split(":")[0]}')
check('renderCapturedMaterial(state, material)' in beta,
      'refreshImmersion pinta as faixas')
check('materialSummary: materialSummary' in beta
      and 'renderCapturedStrip: renderCapturedStrip' in beta,
      'materialSummary/renderCapturedStrip exportados p/ teste e replay')

# --- Skin: armadilha da letra solta + troca repinta ------------------
seg = tpl[tpl.index('function refreshMatchPieceSkins()'):]
seg = seg[:seg.index('function updateMatchSkins')]
check('matchPieceSrc(pieceCode(code))' in seg,
      'refreshMatchPieceSkins usa pieceCode (nao letra solta)')
check('matchPieceSrc(code)' not in seg,
      'sem matchPieceSrc(letra) que caia no reserva wP')
toggle = tpl[tpl.index('function toggleOpponentPieceSkin'):]
toggle = toggle[:toggle.index('const rarityClasses')]
check('CapybaraBeta.refreshImmersion()' in toggle,
      'alternar skin do adversario repinta as miniaturas')
equip = tpl[tpl.index('function equipItem'):]
equip = equip[:equip.index('function renderAchievements')]
check('refreshMatchPieceSkins()' in equip
      and 'CapybaraBeta.refreshImmersion()' in equip,
      'equipar skin repinta tabuleiro e miniaturas')

# --- Replay/analise ---------------------------------------------------
check(tpl.index('id="captured-replay-top"')
      < tpl.index('id="replay-board-wrap"')
      < tpl.index('id="captured-replay-bottom"'),
      'faixas do replay acima/abaixo do tabuleiro')
check('renderReplayMaterial(replayData.fens[replayIndex])' in tpl,
      'replay pinta material de fens[replayIndex]')
check('renderReplayMaterial(exploreGame.fen())' in tpl,
      'explorar pinta material da posicao explorada')
replay_seg = tpl[tpl.index('function renderReplayMaterial'):]
replay_seg = replay_seg[:replay_seg.index('function renderReplay()')]
check('pieceSrc' in replay_seg and 'replayOrientation' in replay_seg,
      'replay usa pieceSrc (skin do usuario) e orientacao')

# --- ETA (QA-A2): para antes do descarte, sem cancelar calculo -------
analyze = tpl[tpl.index('async function analyzeReplayGame()'):]
analyze = analyze[:analyze.index('function replayGo')]
check('let etaTimer = null;' in analyze
      and 'if (replayEtaTimer === etaTimer) replayEtaTimer = null;' in analyze,
      'ETA capturado por analise (nao mata timer da analise nova)')
check('if (replayGameId !== analyzedGameId) { stopEta(); return; }' in analyze,
      'tick do ETA para de pintar ao trocar de partida')
sucesso = analyze[analyze.index('const data = await res.json();'):]
check(sucesso.index('stopEta();')
      < sucesso.index('if (replayGameId !== analyzedGameId) return;'),
      'sucesso de outra partida para o ETA antes de descartar')
check('.abort()' not in analyze,
      'calculo da analise nao e cancelado (Beta 347 intacta)')

# --- i18n: frases novas nos 10 idiomas --------------------------------
KEYS = ('Peças capturadas por {name}: {pieces}',
        'nenhuma peça capturada',
        'vantagem de material de +{n}')
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    raw = read('static', 'i18n', f'{lang}.js')
    data = json.loads(raw[raw.index('={') + 1:].rstrip().rstrip(';'))
    merged = {}
    for section in data.values():
        merged.update(section)
    for key in KEYS:
        value = merged.get(key, '')
        placeholders = sorted(p for p in ('{name}', '{pieces}', '{n}')
                              if p in key)
        check(bool(value) and all(p in value for p in placeholders),
              f'i18n {lang}: {key[:34]}')

# --- Comportamental via Node (beta.js real com DOM falso) -------------
node = shutil.which('node')
check(node is not None, 'node disponivel p/ prova comportamental')
if node:
    script = r'''
const fs = require('fs'); const vm = require('vm'); const R = process.argv[1];
let fails = 0;
const ok = (c, l) => { console.log((c ? 'ok   ' : 'FALHA') + ' [node] ' + l); if (!c) fails++; };
class El {
  constructor(tag) { this.tagName = tag; this.children = []; this.dataset = {};
    this.style = {}; this.attrs = {}; this.className = ''; }
  setAttribute(k, v) { this.attrs[k] = v; }
  getAttribute(k) { return this.attrs[k] ?? null; }
  appendChild(c) { this.children.push(c); return c; }
  set textContent(v) { this.children = []; this._text = v; }
  get textContent() { return this._text || ''; }
}
const registry = {};
const documentStub = {
  querySelector: () => null,
  getElementById: id => registry[id] || null,
  createElement: tag => new El(tag),
  addEventListener: () => {},
  body: { dataset: { pieceAssetBase: '/static/pieces/' },
          classList: { toggle: () => {}, contains: () => false } },
};
const windowStub = { fetch: () => Promise.reject(new Error('sem rede')),
  location: { href: 'http://localhost/', origin: 'http://localhost' },
  localStorage: { getItem: () => null, setItem: () => {} },
  addEventListener: () => {} };
const sandbox = { window: windowStub, document: documentStub,
  navigator: {}, localStorage: windowStub.localStorage,
  console, setTimeout, clearTimeout, URL };
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(R + '/static/capybara-beta.js', 'utf8'), sandbox);
const CB = windowStub.CapybaraBeta;
ok(!!CB && typeof CB.materialSummary === 'function'
   && typeof CB.renderCapturedStrip === 'function', 'exports do material');
const M = CB.materialSummary;
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Posicoes conhecidas
let m = M('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1');
ok(eq(m.capturedByWhite, []) && eq(m.capturedByBlack, []) && m.diff === 0
   && m.leader === null && m.advantage === 0 && m.valid, 'posicao inicial');
m = M('rnbqkbnr/ppp1pppp/8/3P4/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2'); // exd5
ok(eq(m.capturedByWhite, ['p']) && eq(m.capturedByBlack, [])
   && m.diff === 1 && m.leader === 'w' && m.advantage === 1, '1.e4 d5 2.exd5: +1 brancas');
m = M('rnbqk1nr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKB1R w - - 0 1'); // cavalo x bispo
ok(eq(m.capturedByWhite, ['b']) && eq(m.capturedByBlack, ['n'])
   && m.diff === 0 && m.leader === null, 'troca igual cavalo/bispo: sem lider');
m = M('rnbqkbnr/1pp1pppp/p2P4/8/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 3'); // exd6 e.p.
ok(eq(m.capturedByWhite, ['p']) && m.diff === 1 && m.leader === 'w',
   'en passant: peao capturado, +1');
m = M('rnbqkbnr/pppppppp/8/8/8/7Q/PPPPPPP1/RNBQKBNR w - - 0 1'); // promocao
ok(eq(m.capturedByBlack, []) && eq(m.capturedByWhite, [])
   && m.diff === 8 && m.leader === 'w' && m.advantage === 8,
   'promocao simples: sem peao fantasma, +8');
m = M('1nbqkbnr/pppppppp/8/8/8/7Q/PPPPPPP1/RNBQKBNR w - - 0 1'); // captura+promocao
ok(eq(m.capturedByWhite, ['r']) && eq(m.capturedByBlack, []) && m.diff === 13,
   'captura com promocao: torre capturada, +13');
m = M('rnbqkbnr/pppppppp/8/8/8/7N/PPPPPPP1/RNBQKBNR w - - 0 1'); // subpromocao
ok(eq(m.capturedByBlack, []) && m.diff === 2 && m.advantage === 2,
   'subpromocao p/ cavalo: +2 sem peao fantasma');
m = M('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPP1/RNBQKBNR w - - 0 1'); // promovida capturada
ok(eq(m.capturedByBlack, ['p']) && m.diff === -1 && m.leader === 'b',
   'promovida capturada: convencao mostra 1 peao, diff exato');
m = M('rnbqkbnr/pppppppp/8/8/8/6QQ/PPPPPP2/RNBQKBNR w - - 0 1'); // 2 promocoes
ok(eq(m.capturedByBlack, []) && m.diff === 16, 'duas promocoes vivas: +16');
m = M('7k/8/8/8/8/8/8/K7 w - - 0 1'); // so reis
ok(m.capturedByWhite.length === 15 && m.capturedByBlack.length === 15
   && m.capturedByWhite[0] === 'q' && m.diff === 0 && m.leader === null,
   'so reis: 15 capturadas de cada lado, rei fora, diff 0');
for (const bad of ['', 'lixo', null, undefined, '8/8/8/8/8/8/8/8',
                   'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBN w - -']) {
  m = M(bad);
  ok(!m.valid && eq(m.capturedByWhite, []) && eq(m.capturedByBlack, [])
     && m.diff === 0 && m.leader === null, 'FEN invalido limpo: ' + JSON.stringify(bad));
}

// Pintura da faixa
const skin = code => '/static/skins/capy/' + code + '.svg?v=beta350';
const stripW = new El('div'), stripB = new El('div');
const fen = 'rnbqkbnr/ppp1pppp/8/3P4/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2';
CB.renderCapturedStrip(stripW, { fen, color: 'w', name: 'Ana', pieceSrc: skin });
CB.renderCapturedStrip(stripB, { fen, color: 'b', name: 'Beto', pieceSrc: skin });
ok(stripW.children.length === 2 && stripW.children[0].src === skin('bP')
   && stripW.children[0].width === 20 && stripW.children[0].alt === ''
   && stripW.children[1].textContent === '+1',
   'lider: miniatura bP na skin + vantagem +1');
ok(stripW.attrs['aria-label'].includes('Ana')
   && stripW.attrs['aria-label'].includes('peão')
   && stripW.attrs['aria-label'].includes('+1'),
   'rotulo acessivel do lider: ' + stripW.attrs['aria-label']);
ok(stripB.children.length === 0 && stripB.style.background === 'transparent'
   && stripB.attrs['aria-label'].includes('nenhuma peça capturada')
   && !stripB.attrs['aria-label'].includes('+'),
   'quem esta atras: sem numero, faixa vazia transparente');
const firstImg = stripW.children[0];
CB.renderCapturedStrip(stripW, { fen, color: 'w', name: 'Ana', pieceSrc: skin });
ok(stripW.children[0] === firstImg, 'assinatura: poll sem mudanca nao recria img');
CB.renderCapturedStrip(stripW, { fen, color: 'w', name: 'Ana',
  pieceSrc: code => '/static/skins/neon/' + code + '.svg' });
ok(stripW.children[0].src.includes('/neon/bP.svg'),
   'troca de skin repinta a miniatura');
// Troca igual: um de cada lado, nenhum +N
const eqFen = 'rnbqk1nr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKB1R w - - 0 1';
const s1 = new El('div'), s2 = new El('div');
CB.renderCapturedStrip(s1, { fen: eqFen, color: 'w', name: 'Ana', pieceSrc: skin });
CB.renderCapturedStrip(s2, { fen: eqFen, color: 'b', name: 'Beto', pieceSrc: skin });
ok(s1.children.length === 1 && s1.children[0].src === skin('bB')
   && s2.children.length === 1 && s2.children[0].src === skin('wN'),
   'troca igual: bispo preto x cavalo branco, sem +N');
// Pior caso cabe em 360px (faixa ~278px): 15 pecas sobrepostas + +N
const kings = new El('div');
CB.renderCapturedStrip(kings, { fen: '7k/8/8/8/8/8/8/K7 w - - 0 1',
  color: 'w', name: 'Ana', pieceSrc: skin });
const width = kings.children.reduce((sum, img) =>
  sum + 20 + parseInt(img.style.marginLeft || '0', 10), 12) + 28;
// Coluna real em 360px: 360 - padding 28 - avatar 44 - relogio 120
// - gaps 20 = 148px; a base (~202px) encolhe via flex (CSS acima).
ok(kings.children.length === 15 && width > 148 && width <= 210,
   'pior caso 15 pecas: base ~' + width + 'px encolhe p/ faixa de 148px');
// Resolvedor quebrado/ausente cai na peca padrao; onerror tambem
const fb = new El('div');
CB.renderCapturedStrip(fb, { fen, color: 'w', name: 'Ana',
  pieceSrc: () => { throw new Error('skin quebrada'); } });
ok(fb.children[0].src === '/static/pieces/bP.svg',
   'resolvedor quebrado cai na peca padrao');
const fb2 = new El('div');
CB.renderCapturedStrip(fb2, { fen, color: 'w', name: 'Ana', pieceSrc: skin });
fb2.children[0].onerror();
ok(fb2.children[0].src === '/static/pieces/bP.svg' && !fb2.children[0].onerror,
   'onerror da miniatura cai na peca padrao uma vez');
// FEN invalido limpa a faixa
CB.renderCapturedStrip(fb2, { fen: 'lixo', color: 'w', name: 'Ana', pieceSrc: skin });
ok(fb2.children.length === 0 && fb2.attrs['aria-label'] === '',
   'FEN invalido limpa faixa e rotulo');
process.exit(fails ? 1 : 0);
'''
    result = subprocess.run([node, '-e', script, ROOT],
                            capture_output=True, text=True)
    print(result.stdout, end='')
    if result.returncode != 0:
        print(result.stderr, end='')
    check(result.returncode == 0, 'prova comportamental Node (material)')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
