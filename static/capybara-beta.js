/* Capybara Chess Beta — CSRF, navegação mobile e 10 recursos de imersão.
   Carrega antes do script principal: só embrulha o fetch e expõe
   window.CapybaraBeta; o resto roda no DOMContentLoaded. */
(function () {
  'use strict';

  /* ---------- CSRF: token da meta tag, atualizado a cada resposta ---------- */
  var csrfToken = '';
  var meta = document.querySelector('meta[name="csrf-token"]');
  if (meta) csrfToken = meta.getAttribute('content') || '';
  var nativeFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    init = init || {};
    var method = String(init.method || (input && input.method) || 'GET').toUpperCase();
    var url = typeof input === 'string' ? input : (input && input.url) || '';
    var sameOrigin = true;
    try { sameOrigin = new URL(url, window.location.href).origin === window.location.origin; } catch (e) { sameOrigin = false; }
    if (sameOrigin && method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS' && csrfToken) {
      var headers = new Headers(init.headers || (input && input.headers) || {});
      if (!headers.has('X-CSRF-Token')) headers.set('X-CSRF-Token', csrfToken);
      init = Object.assign({}, init, { headers: headers });
    }
    return nativeFetch(input, init).then(function (response) {
      // Beta 113 (300#270): só resposta da MESMA origem pode trocar o token;
      // aceitar de qualquer origem deixava um fetch externo envenenar o CSRF
      // e quebrar (ou fixar) o token das próximas requisições do jogo.
      if (sameOrigin) {
        // Beta 115 (MELHORIAS_500 #45): header presente e vazio = sessão
        // acabou (logout/401): limpa o token em vez de reusar o da
        // conta anterior. Header ausente mantém o atual.
        var fresh = response.headers.get('X-CSRF-Token');
        if (fresh !== null) csrfToken = fresh;
        if (response.status === 403 && typeof window.showBanNoticeModal === 'function') {
          try {
            response.clone().json().then(function (data) {
              if (data && data.banned) {
                window.showBanNoticeModal(data.ban_reason || '', data.ban_expires_at || '');
              }
            }).catch(function () {});
          } catch (e) {}
        }
      }
      return response;
    });
  };

  /* ---------- Utilidades ---------- */
  function $(id) { return document.getElementById(id); }
  function store(key, value) {
    try {
      if (value === undefined) return window.localStorage.getItem(key);
      window.localStorage.setItem(key, value);
    } catch (e) { return null; }
    return null;
  }
  /* Imersão 1: vibração tátil contextual (desligável). */
  var hapticsOn = store('capybara-beta-haptics') !== 'false';
  function vibrate(pattern) {
    if (!hapticsOn || !navigator.vibrate) return;
    try { navigator.vibrate(pattern); } catch (e) { /* sem suporte */ }
  }

  /* ---------- Estado do jogo (lido das globais do script principal) ---------- */
  function gameState() {
    var provided = typeof window.__capybaraBetaState === 'function' ? window.__capybaraBetaState() : null;
    var g = provided && provided.game;
    if (!g || typeof g.fen !== 'function') return null;
    return {
      fen: g.fen(),
      turn: g.turn(),
      history: Array.isArray(provided.history) ? provided.history : [],
      // Beta 113 (300#271): cor indefinida não vira brancas em silêncio;
      // null faz a faixa mostrar os dois lados sem "você" errado.
      myColor: provided.playerColorChoice === 'black' ? 'b'
        : (provided.playerColorChoice === 'white' ? 'w' : null),
      myTurn: typeof window.isMyTurnNow === 'function' ? window.isMyTurnNow() : false,
      inCheck: typeof g.in_check === 'function' ? g.in_check() : false,
      over: typeof g.game_over === 'function' ? g.game_over() : false,
      playerTime: Number(provided.playerTime),
      matchActive: !!provided.matchActive,
      // Beta 348 (material): orientacao/skin/nomes vem da ponte;
      // ponte antiga (cache misturado) cai nos valores de sempre.
      spectatorMode: !!provided.spectatorMode,
      bottomColor: provided.bottomColor === 'black' ? 'b'
        : (provided.bottomColor === 'white' ? 'w'
          : (provided.playerColorChoice === 'black' ? 'b' : 'w')),
      pieceSrc: typeof provided.pieceSrc === 'function' ? provided.pieceSrc : null,
      skinSignature: String(provided.skinSignature || ''),
      pieceNames: provided.pieceNames || null
    };
  }

  /* Imersão 2: material capturado + vantagem. */
  var PIECE_VALUES = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
  var INITIAL_COUNTS = { p: 8, n: 2, b: 2, r: 2, q: 1, k: 1 };
  // Beta 348: funcao pura a partir do FEN (partida sempre parte da
  // posicao inicial; sem Chess960/handicap). Convencao da promocao:
  // peca acima do inicial desconta dos peoes faltantes do mesmo
  // lado, entao promover nao vira "peao capturado" e captura com
  // promocao mostra a peca capturada. Dama promovida capturada com
  // a dama original viva e indistinguivel de peao capturado pelo
  // FEN: aparece 1 peao nas capturadas e o diff segue exato (mesma
  // convencao dos sites grandes). En passant nao precisa de caso
  // especial: o peao capturado simplesmente nao esta no FEN.
  function materialSummary(fen) {
    var empty = { capturedByWhite: [], capturedByBlack: [], diff: 0,
      leader: null, advantage: 0, valid: false };
    var boardPart = String(fen || '').split(' ')[0];
    var rows = boardPart.split('/');
    if (rows.length !== 8) return empty;
    for (var r = 0; r < 8; r++) {
      var squares = 0;
      for (var i = 0; i < rows[r].length; i++) {
        var ch = rows[r][i];
        if (ch >= '1' && ch <= '8') squares += Number(ch);
        else if ('pnbrqkPNBRQK'.indexOf(ch) !== -1) squares += 1;
        else return empty;
      }
      if (squares !== 8) return empty;
    }
    var counts = { w: {}, b: {} };
    boardPart.split('').forEach(function (ch) {
      var lower = ch.toLowerCase();
      if (!PIECE_VALUES.hasOwnProperty(lower)) return;
      var color = ch === lower ? 'b' : 'w';
      counts[color][lower] = (counts[color][lower] || 0) + 1;
    });
    function capturedBy(color) {
      var foe = color === 'w' ? 'b' : 'w';
      var pieces = [];
      // Beta 113 (300#271): peão promovido some da contagem de peões e era
      // contado como capturado pelo adversário; peça promovida capturada
      // também sumia. Peças acima do inicial (promoções vivas) descontam
      // dos peões "faltantes" do mesmo lado.
      var promotedAlive = ['q', 'r', 'b', 'n'].reduce(function (sum, type) {
        return sum + Math.max(0, (counts[foe][type] || 0) - INITIAL_COUNTS[type]);
      }, 0);
      ['q', 'r', 'b', 'n', 'p'].forEach(function (type) {
        var missing = Math.max(0, INITIAL_COUNTS[type] - (counts[foe][type] || 0));
        if (type === 'p') missing = Math.max(0, missing - promotedAlive);
        for (var i = 0; i < missing; i++) pieces.push(type);
      });
      return pieces;
    }
    function score(color) {
      return Object.keys(PIECE_VALUES).reduce(function (sum, type) {
        return sum + PIECE_VALUES[type] * (counts[color][type] || 0);
      }, 0);
    }
    if ((counts.w.k || 0) !== 1 || (counts.b.k || 0) !== 1) return empty;
    var diff = score('w') - score('b');
    return { capturedByWhite: capturedBy('w'), capturedByBlack: capturedBy('b'),
      diff: diff, leader: diff > 0 ? 'w' : (diff < 0 ? 'b' : null),
      advantage: Math.abs(diff), valid: true };
  }

  /* Imersão 3: nome da abertura ao vivo (por prefixo de SAN). */
  var OPENINGS = [
    [['e4', 'e5', 'Nf3', 'Nc6', 'Bb5'], 'Ruy Lopez'],
    [['e4', 'e5', 'Nf3', 'Nc6', 'Bc4'], 'Abertura Italiana'],
    [['e4', 'e5', 'Nf3', 'Nc6', 'd4'], 'Abertura Escocesa'],
    [['e4', 'e5', 'Nf3', 'd6'], 'Defesa Philidor'],
    [['e4', 'e5', 'Nf3', 'Nf6'], 'Defesa Petrov'],
    [['e4', 'e5', 'Nc3'], 'Abertura Vienense'],
    [['e4', 'e5', 'Bc4'], 'Abertura do Bispo'],
    [['e4', 'e5', 'f4'], 'Gambito do Rei'],
    [['e4', 'c5'], 'Defesa Siciliana'],
    [['e4', 'e6'], 'Defesa Francesa'],
    [['e4', 'c6'], 'Defesa Caro-Kann'],
    [['e4', 'd5'], 'Defesa Escandinava'],
    [['e4', 'd6'], 'Defesa Pirc'],
    [['e4', 'Nf6'], 'Defesa Alekhine'],
    [['e4', 'g6'], 'Defesa Moderna'],
    [['d4', 'd5', 'c4'], 'Gambito da Dama'],
    [['d4', 'd5', 'Bf4'], 'Sistema Londres'],
    [['d4', 'd5'], 'Jogo do Peão da Dama'],
    [['d4', 'Nf6', 'c4', 'e6'], 'Defesa Índia'],
    [['d4', 'Nf6', 'c4', 'g6'], 'Defesa Índia do Rei'],
    [['d4', 'Nf6'], 'Defesa Índia'],
    [['d4', 'f5'], 'Defesa Holandesa'],
    [['c4'], 'Abertura Inglesa'],
    [['Nf3'], 'Abertura Réti'],
    [['e4', 'e5'], 'Abertura do Peão do Rei'],
    [['e4'], 'Abertura do Peão do Rei'],
    [['d4'], 'Abertura do Peão da Dama']
  ];
  // Beta 80: textos visíveis da partida traduzidos pelo dicionário do
  // script principal (featurePhrases); sem ele, volta o português.
  function L(text) { return typeof window.localizeStaticPhrase === 'function' ? window.localizeStaticPhrase(text) : text; }

  /* Beta 348 (material): faixa de capturadas na barra de cada
     jogador (e no replay). Miniatura = mesmo SVG/skin do tabuleiro,
     resolvido pelo resolvedor da ponte (matchPieceSrc na partida,
     pieceSrc no replay); vantagem +N so na faixa de quem lidera. */
  var PIECE_NAMES_PT = { p: 'peão', n: 'cavalo', b: 'bispo', r: 'torre', q: 'dama',
    pp: 'peões', np: 'cavalos', bp: 'bispos', rp: 'torres', qp: 'damas' };
  function TF(source, values) {
    if (typeof window.translateFeaturePhrase === 'function') {
      return window.translateFeaturePhrase(source, values || {});
    }
    var text = L(source);
    Object.keys(values || {}).forEach(function (key) {
      text = text.split('{' + key + '}').join(String(values[key]));
    });
    return text;
  }
  function defaultPieceSrc(code) {
    var base = document.body && document.body.dataset
      ? document.body.dataset.pieceAssetBase : '';
    return (base || '/static/pieces/') + code + '.svg';
  }
  function resolvePieceSrc(resolver, code) {
    try {
      var src = typeof resolver === 'function' ? resolver(code) : '';
      if (typeof src === 'string' && src) return src;
    } catch (e) { /* resolvedor quebrado cai na peca padrao */ }
    return defaultPieceSrc(code);
  }
  function capturedLabel(name, color, pieces, advantage, pieceNames) {
    var names = pieceNames || PIECE_NAMES_PT;
    var groups = [];
    pieces.forEach(function (type) {
      var last = groups[groups.length - 1];
      if (last && last.type === type) last.count++;
      else groups.push({ type: type, count: 1 });
    });
    var text = groups.length ? groups.map(function (group) {
      var singular = names[group.type] || PIECE_NAMES_PT[group.type];
      var plural = names[group.type + 'p'] || PIECE_NAMES_PT[group.type + 'p'] || singular;
      return group.count > 1 ? group.count + ' ' + plural : singular;
    }).join(', ') : L('nenhuma peça capturada');
    var label = TF('Peças capturadas por {name}: {pieces}', {
      name: name || L(color === 'w' ? 'Brancas' : 'Pretas'), pieces: text });
    if (advantage > 0) {
      label += '. ' + TF('vantagem de material de +{n}', { n: advantage });
    }
    return label + '.';
  }
  function renderCapturedStrip(el, opts) {
    if (!el || !opts) return;
    var material = opts.material || materialSummary(opts.fen);
    if (!material.valid) {
      if (el.dataset.capturedSig !== 'invalid') {
        el.dataset.capturedSig = 'invalid';
        el.textContent = '';
        el.setAttribute('aria-label', '');
        el.style.background = 'transparent';
      }
      return;
    }
    var color = opts.color === 'b' ? 'b' : 'w';
    var foe = color === 'w' ? 'b' : 'w';
    var pieces = color === 'w' ? material.capturedByWhite : material.capturedByBlack;
    var advantage = material.leader === color ? material.advantage : 0;
    var codes = pieces.map(function (type) { return foe + type.toUpperCase(); });
    var srcs = codes.map(function (code) { return resolvePieceSrc(opts.pieceSrc, code); });
    var label = capturedLabel(opts.name, color, pieces, advantage, opts.pieceNames);
    // Assinatura por faixa: poll sem mudanca nao recria os <img>
    // (piscaria no celular); skin/idioma/nome entram via srcs/label.
    var sig = [pieces.join(''), advantage, srcs.join(','), label].join('|');
    if (el.dataset.capturedSig === sig) return;
    el.dataset.capturedSig = sig;
    el.setAttribute('aria-label', label);
    el.textContent = '';
    el.style.background = (pieces.length || advantage) ? '' : 'transparent';
    pieces.forEach(function (type, index) {
      var img = document.createElement('img');
      img.className = 'captured-piece';
      img.width = 20; img.height = 20;
      img.alt = ''; img.setAttribute('aria-hidden', 'true');
      img.decoding = 'async'; img.draggable = false;
      img.style.marginLeft = index === 0 ? '0'
        : (pieces[index - 1] === type ? '-11px' : '-7px');
      img.onerror = function () {
        img.onerror = null;
        var fallback = defaultPieceSrc(codes[index]);
        if (img.getAttribute('src') !== fallback) img.src = fallback;
      };
      img.src = srcs[index];
      el.appendChild(img);
    });
    if (advantage > 0) {
      var adv = document.createElement('span');
      adv.className = 'captured-adv';
      adv.setAttribute('aria-hidden', 'true');
      adv.textContent = '+' + advantage;
      el.appendChild(adv);
    }
  }
  function barName(id) {
    var el = $(id);
    return el ? el.textContent.trim() : '';
  }
  function renderCapturedMaterial(state, material) {
    var bottom = state.bottomColor === 'b' ? 'b' : 'w';
    var top = bottom === 'w' ? 'b' : 'w';
    renderCapturedStrip($('captured-opponent'), { material: material, color: top,
      name: barName('match-opponent-name'), pieceSrc: state.pieceSrc,
      pieceNames: state.pieceNames });
    renderCapturedStrip($('captured-player'), { material: material, color: bottom,
      name: barName('match-player-name'), pieceSrc: state.pieceSrc,
      pieceNames: state.pieceNames });
  }

  function openingName(history) {
    var sans = (history || []).map(function (entry) {
      return String((entry && entry.san) || '').replace(/[+#]$/, '');
    });
    if (!sans.length) return L('Posição inicial');  // Beta 80
    var best = null;
    OPENINGS.forEach(function (pair) {
      var prefix = pair[0];
      if (prefix.length > sans.length) return;
      for (var i = 0; i < prefix.length; i++) if (sans[i] !== prefix[i]) return;
      if (!best || prefix.length > best[0].length) best = pair;
    });
    return best ? L(best[1]) : L('Abertura livre');  // Beta 80
  }

  /* Imersão 8: dica contextual da capivara. */
  function capyTip(state, material) {
    if (!state || !state.matchActive) return L('Toque numa peça e depois na casa de destino. Arrastar também funciona.');  // Beta 80
    if (state.over) return L('Partida encerrada. Que tal uma revanche?');  // Beta 80
    if (state.inCheck && state.myTurn) return L('Xeque! Proteja o rei antes de qualquer plano.');  // Beta 80
    if (state.inCheck && !state.myTurn) return L('Xeque no adversário. Continue pressionando.');  // Beta 80
    if (isFinite(state.playerTime) && state.playerTime <= 20 && state.playerTime > 0) {
      return L('Tempo baixo: jogue lances simples e seguros.');  // Beta 80
    }
    var myDiff = state.myColor === 'b' ? -material.diff : material.diff;  // Beta 113 (300#271)
    if (myDiff <= -3) return L('Material atrás: procure trocas e contra-jogo, sem pânico.');  // Beta 80
    if (myDiff >= 3) return L('Vantagem de material: simplifique e converta com calma.');  // Beta 80
    var pieces = state.fen.split(' ')[0].replace(/[^a-zA-Z]/g, '').length;
    if (pieces <= 10) return L('Final de jogo: ative o rei e empurre peões passados.');  // Beta 80
    if (state.history.length < 10) return L('Abertura: desenvolva peças, controle o centro e faça o roque.');  // Beta 80
    return state.myTurn ? L('Sua vez: procure xeques, capturas e ameaças.') : L('Adversário pensando: prepare um pré-lance tocando na peça e no destino.');  // Beta 80
  }

  /* Imersões 6 e 7: ambiente dinâmico + rastro do último lance/rei em xeque. */
  function paintBoardMarks(state) {
    var boardEl = $('board');
    if (!boardEl || !state) return;
    boardEl.querySelectorAll('.beta-last-move, .beta-check-square').forEach(function (el) {
      el.classList.remove('beta-last-move', 'beta-check-square');
    });
    var last = state.history[state.history.length - 1];
    if (last && last.uci && last.uci.length >= 4) {
      [last.uci.slice(0, 2), last.uci.slice(2, 4)].forEach(function (square) {
        var el = boardEl.querySelector('[data-square="' + square + '"]');
        if (el) el.classList.add('beta-last-move');
      });
    }
    if (state.inCheck) {
      var kingColor = state.turn;
      var rows = state.fen.split(' ')[0].split('/');
      for (var r = 0; r < 8; r++) {
        var file = 0;
        var row = rows[r] || '';
        for (var i = 0; i < row.length; i++) {
          var ch = row[i];
          if (/\d/.test(ch)) { file += Number(ch); continue; }
          if (ch === (kingColor === 'w' ? 'K' : 'k')) {
            var square = String.fromCharCode(97 + file) + (8 - r);
            var kingEl = boardEl.querySelector('[data-square="' + square + '"]');
            if (kingEl) kingEl.classList.add('beta-check-square');
          }
          file++;
        }
      }
    }
  }
  function updateAmbience(state) {
    state = state || gameState();
    if (!state) return;
    document.body.classList.toggle('beta-check', !!(state.matchActive && state.inCheck));
    document.body.classList.toggle('beta-low-time',
      !!(state.matchActive && isFinite(state.playerTime) && state.playerTime <= 20 && state.playerTime > 0));
  }

  /* Imersão 9: destaques da partida. */
  function highlightsText(state) {
    if (!state || !state.history.length) return '';
    var captures = 0, checks = 0, promotions = 0;
    state.history.forEach(function (entry) {
      var san = String((entry && entry.san) || '');
      if (san.indexOf('x') !== -1) captures++;
      if (san.indexOf('+') !== -1 || san.indexOf('#') !== -1) checks++;
      if (san.indexOf('=') !== -1) promotions++;
    });
    var parts = [state.history.length + L(' lances'), captures + L(' capturas'), checks + L(' xeques')];  // Beta 80
    if (promotions) parts.push(promotions + L(' promoção(ões)'));
    return L('Destaques: ') + parts.join(' · ') + ' · ' + openingName(state.history);
  }

  var lastImmersionSig = '';
  function refreshImmersion() {
    var state = gameState();
    if (!state) return;
    // Beta 138 (500#471): refreshImmersion roda varias vezes por lance
    // (e a cada segundo pelo relogio). Com a mesma assinatura, so o
    // ambiente (classes de xeque/tempo baixo) e os toggles sao
    // conferidos; material/abertura/dica/destaques/marcas nao repintam.
    var last = state.history[state.history.length - 1] || {};
    var lowTime = isFinite(state.playerTime) && state.playerTime <= 20 && state.playerTime > 0;
    var sig = [state.fen, state.history.length, last.uci || '', last.san || '',
      state.myColor, state.myTurn, state.inCheck, state.over, state.matchActive,
      lowTime, state.bottomColor, state.spectatorMode, state.skinSignature,
      barName('match-opponent-name'), barName('match-player-name'),
      L('Peças capturadas por {name}: {pieces}')].join('|');
    if (sig === lastImmersionSig) {
      updateAmbience(state);
      // Tabuleiro remontado com a mesma posicao perde as marcas: repinta so elas.
      var boardEl = $('board');
      if (boardEl && last.uci && !boardEl.querySelector('.beta-last-move')) paintBoardMarks(state);
      syncToggleButtons();
      return;
    }
    lastImmersionSig = sig;
    var material = materialSummary(state.fen);
    var openingEl = $('beta-opening');
    if (openingEl) {
      // Beta 348: atualiza so o texto; o <img> do peao fica.
      var openingText = openingEl.querySelector('span');
      if (openingText) openingText.textContent = openingName(state.history);
      else openingEl.textContent = openingName(state.history);
    }
    renderCapturedMaterial(state, material);
    var tipEl = $('beta-tip');
    if (tipEl) tipEl.textContent = capyTip(state, material);
    var highlightsEl = $('beta-highlights');
    if (highlightsEl) highlightsEl.textContent = state.over ? highlightsText(state) : '';
    updateAmbience(state);
    paintBoardMarks(state);
    syncToggleButtons();
  }

  /* Imersões 4 e 5: coordenadas alternáveis e modo foco. */
  var coordsOn = store('capybara-beta-coords') !== 'false';
  var focusOn = false;
  function applyCoords() { document.body.classList.toggle('beta-hide-coords', !coordsOn); }
  function applyFocus() { document.body.classList.toggle('beta-focus', focusOn); }
  function syncToggleButtons() {
    var coordsBtn = $('beta-toggle-coords');
    if (coordsBtn) coordsBtn.setAttribute('aria-pressed', String(coordsOn));
    var focusBtn = $('beta-toggle-focus');
    if (focusBtn) focusBtn.setAttribute('aria-pressed', String(focusOn));
    var hapticsBtn = $('beta-toggle-haptics');
    if (hapticsBtn) hapticsBtn.setAttribute('aria-pressed', String(hapticsOn));
    var cfg = { 'cfg-toggle-coords': coordsOn, 'cfg-toggle-focus': focusOn, 'cfg-toggle-haptics': hapticsOn };
    Object.keys(cfg).forEach(function (id) { var el = $(id); if (el) el.checked = cfg[id]; });
  }

  /* Imersão 10: cartão de compartilhamento. */
  function shareSummary() {
    var state = gameState();
    var banner = $('match-result-banner');
    var result = banner && banner.textContent.trim() ? banner.textContent.trim() : L('Partida no Capybara Chess Beta');  // Beta 125 (300#272)
    var text = 'Capybara Chess Beta\n' + result + '\n' +
      (state ? highlightsText(state) + '\n' : '') + window.location.origin;
    if (navigator.share) {
      navigator.share({ title: 'Capybara Chess Beta', text: text }).catch(function () { /* cancelado */ });
      return;
    }
    // Beta 100: textos do resumo no idioma escolhido (antes sempre em português).
    var done = function () { if (window.uiToast) window.uiToast(L('Resumo copiado para compartilhar.'), 'ok'); };
    // Beta 140: sem prompt do navegador — aviso do app + area de
    // texto do ui-dialog ja selecionada para copiar na mao.
    var manualCopy = function () {
      if (window.uiToast) window.uiToast(L('Copie o resumo:'), 'warn');
      if (typeof window.uiDialog === 'function') {
        window.uiDialog({ message: 'Copie o resumo:', textarea: true, defaultValue: text });
      }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(manualCopy);
    } else {
      manualCopy();
    }
  }


  /* ---------- Notação algébrica por idioma (Beta 351) ----------
     Exibição/explicação segue o idioma da interface; PGN de
     arquivo e dados internos continuam em inglês (K Q R B N).
     Letras padrão conhecidas; ar/hi/zh sem padrão latino
     confiável no jogo ficam em inglês. Coordenadas de casa
     (e4, g1) nunca mudam. */
  var NOTATION_LETTERS = {
    pt: { K: 'R', Q: 'D', R: 'T', B: 'B', N: 'C' },
    en: { K: 'K', Q: 'Q', R: 'R', B: 'B', N: 'N' },
    es: { K: 'R', Q: 'D', R: 'T', B: 'A', N: 'C' },
    fr: { K: 'R', Q: 'D', R: 'T', B: 'F', N: 'C' },
    de: { K: 'K', Q: 'D', R: 'T', B: 'L', N: 'S' },
    ru: { K: 'Кр', Q: 'Ф', R: 'Л', B: 'С', N: 'К' },
    uk: { K: 'Кр', Q: 'Ф', R: 'Т', B: 'С', N: 'К' },
    tr: { K: 'Ş', Q: 'V', R: 'K', B: 'F', N: 'A' },
    ar: { K: 'K', Q: 'Q', R: 'R', B: 'B', N: 'N' },
    hi: { K: 'K', Q: 'Q', R: 'R', B: 'B', N: 'N' },
    zh: { K: 'K', Q: 'Q', R: 'R', B: 'B', N: 'N' }
  };
  function notationLang(lang) {
    var value = String(lang || store('capybara-language') || 'pt')
      .slice(0, 2).toLowerCase();
    return NOTATION_LETTERS[value] ? value : 'en';
  }
  var SAN_TOKEN = /^(O-O(?:-O)?|[KQRBN](?:[a-h][1-8]|[a-h]|[1-8])?x?[a-h][1-8]|[a-h](?:x[a-h])?[18]=[QRBN]|[a-h]x[a-h][1-8]|[a-h][1-8])([+#])?([!?]{1,2})?$/;
  function localizeSan(san, lang) {
    var text = String(san == null ? '' : san).trim();
    if (!SAN_TOKEN.test(text)) return san;
    var map = NOTATION_LETTERS[notationLang(lang)];
    return text
      .replace(/^([KQRBN])/, function (m, piece) { return map[piece]; })
      .replace(/=([QRBN])/, function (m, piece) {
        return '=' + map[piece];
      });
  }
  /* Texto livre: só token com forma de lance (peça + destino,
     captura/desambiguação/promoção) muda; palavra comum,
     coordenada solta e FEN ficam intactos. */
  function localizeSanText(value, lang) {
    if (!value) return value || '';
    var map = NOTATION_LETTERS[notationLang(lang)];
    return String(value).replace(
      /(^|[^\p{L}\p{N}_])([KQRBN](?:[a-h][1-8]|[a-h]|[1-8])?x?[a-h][1-8][+#]?|[a-h](?:x[a-h])?[18]=[QRBN][+#]?)(?![\p{L}\p{N}_])/gu,
      function (m, before, token) {
        return before + token
          .replace(/^([KQRBN])/, function (mm, piece) {
            return map[piece];
          })
          .replace(/=([QRBN])/, function (mm, piece) {
            return '=' + map[piece];
          });
      });
  }
  window.CapybaraNotation = {
    letters: NOTATION_LETTERS,
    lang: notationLang,
    san: localizeSan,
    text: localizeSanText
  };

  window.CapybaraBeta = {
    vibrate: vibrate,
    materialSummary: materialSummary,
    renderCapturedStrip: renderCapturedStrip,
    refreshImmersion: refreshImmersion,
    refreshNavLabels: refreshNavLabels,  // Beta 113 (300#273)
    updateAmbience: updateAmbience,
    openingName: openingName,
    shareSummary: shareSummary,
    localizeSan: localizeSan,
    localizeSanText: localizeSanText,
    toggleCoords: function () {
      coordsOn = !coordsOn;
      store('capybara-beta-coords', String(coordsOn));
      applyCoords(); syncToggleButtons();
    },
    toggleFocus: function () { focusOn = !focusOn; applyFocus(); syncToggleButtons(); },
    toggleHaptics: function () {
      hapticsOn = !hapticsOn;
      store('capybara-beta-haptics', String(hapticsOn));
      syncToggleButtons();
      if (hapticsOn) vibrate(25);
    },
    exitFocus: function () { focusOn = false; applyFocus(); syncToggleButtons(); }
  };

  /* ---------- Barra inferior + folha "Mais" ---------- */
  function callGlobal(name) {
    var args = Array.prototype.slice.call(arguments, 1);
    if (typeof window[name] === 'function') window[name].apply(null, args);
  }
  function ensureLobby() {
    var lobby = $('lobby-screen');
    if (lobby && lobby.classList.contains('hidden')) callGlobal('backToLobby');
  }
  /* Ícones SVG da navegação: desenho simples, sem emoji, igual em todo aparelho. */
  function svgIcon(path) {
    return '<svg class="beta-svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + path + '</svg>';
  }
  var NAV_ICONS = {
    play: svgIcon('<path d="M7 4l13 8-13 8z" fill="currentColor" stroke="none"/>'),
    bots: svgIcon('<path d="M12 3v3"/><circle cx="12" cy="3" r="1.2" fill="currentColor" stroke="none"/><rect x="5" y="7" width="14" height="12" rx="3"/><circle cx="9.5" cy="13" r="1.1" fill="currentColor" stroke="none"/><circle cx="14.5" cy="13" r="1.1" fill="currentColor" stroke="none"/><path d="M9.5 16.5h5"/>'),
    studies: svgIcon('<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19a2 2 0 0 1 2-2h13"/>'),
    shop: svgIcon('<path d="M4 7h16l-1.5 12h-13z"/><path d="M8 10V6a4 4 0 0 1 8 0v4"/>'),
    friends: svgIcon('<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5 6.5-5s5.7 1.5 6.5 5"/><circle cx="17.5" cy="9" r="2.5"/><path d="M17 15c2.4.2 4 1.6 4.5 4"/>'),
    more: svgIcon('<path d="M4 7h16M4 12h16M4 17h16"/>'),
    ranks: svgIcon('<path d="M5 20V10M12 20V4M19 20v-7"/>'),
    clubs: svgIcon('<path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z"/>'),
    missions: svgIcon('<path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-3-5.4 3 1.1-6L3.2 9.4l6.1-.8z"/>'),
    achievements: svgIcon('<path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M7 5H4a3 3 0 0 0 3 4M17 5h3a3 3 0 0 1-3 4M12 14v3M8 21h8M10 17h4l.5 4h-5z"/>'),
    guide: svgIcon('<circle cx="12" cy="12" r="9"/><path d="M12 5L14.5 12L12 19L9.5 12Z"/><path d="M12 5L14.5 12H9.5Z" fill="currentColor" stroke="none"/>'),
    access: svgIcon('<circle cx="12" cy="12" r="9"/><circle cx="12" cy="7" r="1.8" fill="currentColor" stroke="none"/><path d="M5.5 10.5Q12 12.5 18.5 10.5M12 10.8V15M12 15L9.3 19M12 15L14.7 19"/>'),
    support: svgIcon('<path d="M4 12a8 8 0 0 1 16 0"/><rect x="2.5" y="12" width="4" height="6" rx="2"/><rect x="17.5" y="12" width="4" height="6" rx="2"/><path d="M19.5 18a3 3 0 0 1-3 3H12"/>'),
    logout: svgIcon('<path d="M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M15 8l4 4-4 4M19 12H9"/>'),
    mychess: svgIcon('<rect x="3.5" y="3.5" width="17" height="17" rx="2.5"/><path d="M12 3.5v17M3.5 12h17"/><circle cx="12" cy="9" r="2.4" fill="currentColor" stroke="none"/><path d="M9.8 17.5l1-4.2h2.4l1 4.2z" fill="currentColor" stroke="none"/>'),
    config: svgIcon('<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.5 4.5l2 2M17.5 17.5l2 2M19.5 4.5l-2 2M6.5 17.5l-2 2"/>')
  };
  function navButton(kind, target, label, wide, badgeId) {
    // Beta 349: badge vermelho absoluto (classe .menu-badge do
    // template) no item da folha Mais; relative inline p/ nao
    // empurrar layout nem mexer no CSS contado pelos testes.
    return '<button type="button"' + (wide ? ' class="beta-more-wide"' : '') +
      (badgeId ? ' style="position:relative"' : '') +
      ' data-beta-' + kind + '="' + target + '"><span class="beta-nav-icon" aria-hidden="true">' +
      NAV_ICONS[target] + '</span>' + label +
      (badgeId ? '<span id="' + badgeId + '" class="menu-badge hidden" aria-hidden="true">0</span>' : '') +
      '</button>';
  }

  /* Rótulos da navegação em cada língua: o botão diz a função sem esforço. */
  var NAV_LABELS = {
    pt: { play:'Jogar', bots:'Bots', studies:'Estudos', shop:'Loja', friends:'Amigos', more:'Mais', ranks:'Ranks', clubs:'Clubes', missions:'Missões', achievements:'Conquistas', guide:'Guia', access:'Acessibilidade', support:'Suporte', logout:'Sair', config:'Configurações', mychess:'Meu xadrez' },
    en: { play:'Play', bots:'Bots', studies:'Studies', shop:'Shop', friends:'Friends', more:'More', ranks:'Ranks', clubs:'Clubs', missions:'Missions', achievements:'Achievements', guide:'Guide', access:'Accessibility', support:'Support', logout:'Sign out', config:'Settings', mychess:'My chess' },
    es: { play:'Jugar', bots:'Bots', studies:'Estudios', shop:'Tienda', friends:'Amigos', more:'Más', ranks:'Rankings', clubs:'Clubes', missions:'Misiones', achievements:'Logros', guide:'Guía', access:'Accesibilidad', support:'Soporte', logout:'Salir', config:'Ajustes', mychess:'Mi ajedrez' },
    fr: { play:'Jouer', bots:'Bots', studies:'Études', shop:'Boutique', friends:'Amis', more:'Plus', ranks:'Classements', clubs:'Clubs', missions:'Missions', achievements:'Succès', guide:'Guide', access:'Accessibilité', support:'Support', logout:'Quitter', config:'Paramètres', mychess:'Mes échecs' },
    ru: { play:'Играть', bots:'Боты', studies:'Учёба', shop:'Магазин', friends:'Друзья', more:'Ещё', ranks:'Рейтинги', clubs:'Клубы', missions:'Миссии', achievements:'Достижения', guide:'Гид', access:'Доступность', support:'Поддержка', logout:'Выйти', config:'Настройки', mychess:'Мои шахматы' },
    de: { play:'Spielen', bots:'Bots', studies:'Studien', shop:'Shop', friends:'Freunde', more:'Mehr', ranks:'Ranglisten', clubs:'Clubs', missions:'Missionen', achievements:'Erfolge', guide:'Guide', access:'Barrierefreiheit', support:'Support', logout:'Abmelden', config:'Einstellungen', mychess:'Mein Schach' },
    hi: { play:'खेलें', bots:'बॉट', studies:'अध्ययन', shop:'दुकान', friends:'दोस्त', more:'और', ranks:'रैंक', clubs:'क्लब', missions:'मिशन', achievements:'उपलब्धियाँ', guide:'गाइड', access:'पहुँच', support:'सहायता', logout:'लॉग आउट', config:'सेटिंग्स', mychess:'मेरा शतरंज' },
    // Beta 295: zh/uk/tr/ar caiam no portugues na barra inferior
    // (print em turco: Estudos/Loja/Amigos/Mais sem traduzir).
    zh: { play:'对弈', bots:'机器人', studies:'学习', shop:'商店', friends:'好友', more:'更多', ranks:'排名', clubs:'俱乐部', missions:'任务', achievements:'成就', guide:'指南', access:'无障碍', support:'支持', logout:'退出', config:'设置', mychess:'我的国际象棋' },
    uk: { play:'Грати', bots:'Боти', studies:'Задачі', shop:'Магазин', friends:'Друзі', more:'Ще', ranks:'Рейтинги', clubs:'Клуби', missions:'Місії', achievements:'Досягнення', guide:'Гід', access:'Доступність', support:'Підтримка', logout:'Вийти', config:'Налаштування', mychess:'Мої шахи' },
    tr: { play:'Oyna', bots:'Botlar', studies:'Çalışmalar', shop:'Mağaza', friends:'Arkadaşlar', more:'Daha fazla', ranks:'Sıralamalar', clubs:'Kulüpler', missions:'Görevler', achievements:'Başarılar', guide:'Rehber', access:'Erişilebilirlik', support:'Destek', logout:'Çıkış', config:'Ayarlar', mychess:'Satrancım' },
    ar: { play:'العب', bots:'البوتات', studies:'الدراسات', shop:'المتجر', friends:'الأصدقاء', more:'المزيد', ranks:'التصنيفات', clubs:'الأندية', missions:'المهام', achievements:'الإنجازات', guide:'الدليل', access:'إمكانية الوصول', support:'الدعم', logout:'تسجيل الخروج', config:'الإعدادات', mychess:'شطرنجي' }
  };
  function navLabels() {
    var lang = 'pt';
    try { lang = String(localStorage.getItem('capybara-language') || 'pt').slice(0, 2).toLowerCase(); } catch (e) {}  // Beta 129 (500#496)
    return NAV_LABELS[lang] || NAV_LABELS.pt;
  }

  function buildNav() {
    if ($('beta-bottom-nav')) return;
    var nav = document.createElement('nav');
    nav.id = 'beta-bottom-nav';
    nav.setAttribute('aria-label', L('Navegação principal'));  // Beta 80
    nav.innerHTML =
      '<div class="beta-nav-row">' +
      navButton('nav', 'play', navLabels().play) +
      navButton('nav', 'bots', navLabels().bots) +
      navButton('nav', 'studies', navLabels().studies) +
      navButton('nav', 'shop', navLabels().shop) +
      navButton('nav', 'friends', navLabels().friends) +
      '<button type="button" data-beta-nav="more" style="position:relative" aria-haspopup="dialog" aria-expanded="false" aria-controls="beta-more-card"><span class="beta-nav-icon" aria-hidden="true">' + NAV_ICONS.more + '</span>' + navLabels().more + '<span id="beta-more-badge" class="menu-badge hidden" aria-hidden="true">0</span></button>' +
      '</div>';
    document.body.appendChild(nav);

    var sheet = document.createElement('div');
    sheet.id = 'beta-more-sheet';
    sheet.innerHTML =
      '<div id="beta-more-card" role="dialog" aria-modal="true" aria-label="' + L('Mais opções') + '">' +
      '<h3>Capybara Chess Beta</h3><div class="beta-more-grid">' +
      navButton('more', 'ranks', navLabels().ranks) +
      navButton('more', 'clubs', navLabels().clubs) +
      navButton('more', 'missions', navLabels().missions, false, 'beta-more-missions-badge') +
      navButton('more', 'achievements', navLabels().achievements, false, 'beta-more-achievements-badge') +
      navButton('more', 'mychess', navLabels().mychess) +
      navButton('more', 'guide', navLabels().guide) +
      navButton('more', 'access', navLabels().access) +
      navButton('more', 'support', navLabels().support) +
      navButton('more', 'logout', navLabels().logout) +
      navButton('more', 'config', navLabels().config, true) +
      '</div></div>';
    document.body.appendChild(sheet);

    // Beta 122 (300#274): aria-expanded do botao Mais acompanha a folha
    // em TODOS os fechamentos (item, fora, Esc), nao so na abertura.
    function syncMoreExpanded() {
      var moreBtn = nav.querySelector('[data-beta-nav="more"]');
      if (moreBtn) moreBtn.setAttribute('aria-expanded', sheet.classList.contains('open') ? 'true' : 'false');
    }
    function closeSheet() { sheet.classList.remove('open'); syncMoreExpanded(); }
    sheet.addEventListener('click', function (event) { if (event.target === sheet) closeSheet(); });
    document.addEventListener('keydown', function (event) { if (event.key === 'Escape') closeSheet(); });

    nav.addEventListener('click', function (event) {
      var button = event.target.closest('[data-beta-nav]');
      if (!button) return;
      var target = button.getAttribute('data-beta-nav');
      vibrate(12);
      if (target === 'more') { sheet.classList.add('open'); syncMoreExpanded(); return; }
      if (target === 'play') { ensureLobby(); callGlobal('showLobbyArea', 'play', true); }
      if (target === 'bots') { ensureLobby(); callGlobal('showLobbyArea', 'bots', true); }
      if (target === 'studies') { ensureLobby(); callGlobal('showLobbyArea', 'studies', true); }
      if (target === 'shop') callGlobal('openShop');
      if (target === 'friends') callGlobal('openFriends');
      syncNav();
    });
    sheet.addEventListener('click', function (event) {
      var button = event.target.closest('[data-beta-more]');
      if (!button) return;
      var target = button.getAttribute('data-beta-more');
      closeSheet();
      vibrate(12);
      if (target === 'config') { callGlobal('openConfig'); return; }
      if (target === 'access') { callGlobal('openAccessibility'); return; }
      if (target === 'support') { callGlobal('openSupport'); return; }
      if (target === 'logout') { callGlobal('logout'); return; }
      if (target === 'guide') { ensureLobby(); callGlobal('showTutorial', false); return; }
      if (target === 'missions') { ensureLobby(); callGlobal('openMissions'); return; }
      if (target === 'mychess') { if (window.CapybaraImersao) window.CapybaraImersao.open(); else { ensureLobby(); callGlobal('uiToast', L('Algo deu errado. Tente de novo.'), 'error'); } return; }
      ensureLobby();
      callGlobal('showLobbyArea', target, true);
      syncNav();
    });
  }
  // Beta 113 (300#273): rótulos nasciam no DOMContentLoaded e congelavam no
  // idioma do boot; trocar idioma agora relê NAV_LABELS e reescreve os
  // botões da barra inferior e da folha Mais (só o nó de texto, ícone fica).
  function refreshNavLabels() {
    var labels = navLabels();
    document.querySelectorAll('#beta-bottom-nav [data-beta-nav], #beta-more-sheet [data-beta-more]').forEach(function (button) {
      var target = button.getAttribute('data-beta-nav') || button.getAttribute('data-beta-more');
      if (!labels[target]) return;
      for (var i = button.childNodes.length - 1; i >= 0; i--) {
        if (button.childNodes[i].nodeType === 3) {
          button.childNodes[i].nodeValue = labels[target];
          delete button.childNodes[i].__capybaraText;  // Beta 116: rótulo novo não vira "original" do walker
          break;
        }
      }
    });
    var nav = $('beta-bottom-nav');
    if (nav) nav.setAttribute('aria-label', L('Navegação principal'));
    // Beta 119: aria-label da folha Mais tambem acompanha o idioma
    // (nascia no idioma do boot e congelava).
    var moreCard = $('beta-more-card');
    if (moreCard) moreCard.setAttribute('aria-label', L('Mais opções'));
  }
  function visible(id) {
    var el = $(id);
    return !!el && !el.classList.contains('hidden');
  }
  function syncNav() {
    var inGame = visible('game-screen');
    if (inGame || visible('lobby-screen')) preloadPiecesOnce();  // Beta 138 (300#276): pos-login
    var inAuth = visible('auth-screen');
    document.body.classList.toggle('beta-in-game', inGame);
    document.body.classList.toggle('beta-no-nav', inAuth);  // Ciclo 5: tela morta fora (sem trocar por guide-tour)
    var active = '';
    if (visible('config-screen')) {
      var shop = $('shop-panel');
      active = shop && !shop.classList.contains('hidden') ? 'shop' : 'more';
    } else if (visible('friends-screen')) active = 'friends';
    else if (visible('lobby-screen')) {
      if (visible('play-area')) active = 'play';
      else if (visible('bots-area')) active = 'bots';
      else if (visible('studies-area')) active = 'studies';
      else active = 'more';
    }
    document.querySelectorAll('#beta-bottom-nav [data-beta-nav]').forEach(function (button) {
      var isActive = button.getAttribute('data-beta-nav') === active;
      button.classList.toggle('beta-active', isActive);
      if (isActive) button.setAttribute('aria-current', 'page');
      else button.removeAttribute('aria-current');
    });
  }
  function watchScreens() {
    var ids = ['lobby-screen', 'config-screen', 'friends-screen', 'game-screen', 'auth-screen',
      'bots-area', 'play-area', 'studies-area', 'shop-panel'];
    var observer = new MutationObserver(syncNav);
    ids.forEach(function (id) {
      var el = $(id);
      if (el) observer.observe(el, { attributes: true, attributeFilter: ['class'] });
    });
    syncNav();
  }

  document.addEventListener('DOMContentLoaded', function () {
    applyCoords();
    buildNav();
    watchScreens();
    syncToggleButtons();
    refreshImmersion();
  });
  // Beta 138 (300#276): as 12 pecas da skin so pre-carregam depois do
  // login (lobby ou partida visivel), uma unica vez — antes baixava na
  // tela de login, com a skin padrao, mesmo para quem nem entrava.
  var piecesPreloaded = false;
  function preloadPiecesOnce() {
    if (piecesPreloaded || typeof window.pieceSrc !== 'function') return;
    piecesPreloaded = true;
    ['wP', 'wN', 'wB', 'wR', 'wQ', 'wK', 'bP', 'bN', 'bB', 'bR', 'bQ', 'bK'].forEach(function (piece) {
      var img = new Image();
      img.src = window.pieceSrc(piece);
    });
  }
})();

/* Beta 138 (300#277): o pacote de 100 imersoes era catalogo morto
   (play() no-op) e o interruptor "Animacoes" nao desligava nada.
   Agora o interruptor e de verdade: body.capybara-no-animations
   desliga animacao/transicao decorativas (CSS no template),
   persistido no aparelho e respeitando a escolha ao recarregar. */
(function () {
  'use strict';
  function enabled() {
    try {
      var saved = localStorage.getItem('capybara-animations');
      if (saved === null) saved = localStorage.getItem('capybara-immersion100');  // migra a preferencia antiga
      return saved !== 'false';
    } catch (e) { return true; }
  }
  function apply() {
    var on = enabled();
    if (document.body) document.body.classList.toggle('capybara-no-animations', !on);
    var button = document.getElementById('cfg-toggle-animations');
    if (button) button.checked = on;
    return on;
  }
  window.CapybaraAnimations = {
    enabled: enabled,
    toggle: function (on) {
      var next = typeof on === 'boolean' ? on : !enabled();
      try { localStorage.setItem('capybara-animations', String(next)); } catch (e) { /* sem storage */ }
      apply();
    }
  };
  if (document.body) apply();
  document.addEventListener('DOMContentLoaded', apply);
})();

/* Camargo guia imersivo (Beta 291: era a capivara): aparece de vez em quando e nos momentos marcantes
   (primeiro mate dado/levado, primeira vitória, missão concluída...),
   comemorando ou apoiando, traduzida nos 11 idiomas
   (Ciclo 3: zh/uk/tr/ar entraram; antes caiam no portugues). */
(function () {
  var MESSAGES = {
    pt: { first_mate_given:'XEQUE-MATE! Seu primeiro mate, que orgulho! ', first_win:'Sua primeira vitória! Eu sabia que você conseguia!', first_mate_taken:'Levou mate dessa vez... acontece com todo mundo. Respira e vamos pra próxima, você consegue!', mission:'Missão concluída! Você tá voando!', win:'Vitória! Jogou demais!', draw:'Empate lutado até o fim. Respeito!', loss:'Não foi dessa vez, mas cada partida ensina. Bora de novo?', hello:'Oi! Eu sou o Super GM Camargo, seu guia. No fim da partida, Revisar mostra minerais, barrinha e seta do melhor lance. Dúvidas? Configurações > O que fazer?' },
    en: { first_mate_given:'CHECKMATE! Your first mate, so proud! ', first_win:'Your first win! I knew you could do it!', first_mate_taken:'You got mated this time... it happens to everyone. Breathe and let us go again, you got this!', mission:'Mission complete! You are flying!', win:'Victory! Great game!', draw:'A hard-fought draw. Respect!', loss:'Not this time, but every game teaches. One more?', hello:'Hi! I am Super GM Camargo, your guide. After the game, Review shows minerals, the bar and the best-move arrow. Questions? Settings > What to do?' },
    es: { first_mate_given:'¡JAQUE MATE! Tu primer mate, ¡qué orgullo! ', first_win:'¡Tu primera victoria! ¡Sabía que podías!', first_mate_taken:'Te dieron mate esta vez... le pasa a todo el mundo. Respira y vamos de nuevo, ¡tú puedes!', mission:'¡Misión completada! ¡Estás volando!', win:'¡Victoria! ¡Gran partida!', draw:'Tablas luchadas hasta el final. ¡Respeto!', loss:'No fue esta vez, pero cada partida enseña. ¿Otra?', hello:'¡Hola! Soy Súper GM Camargo, tu guía. Al final, Revisar muestra minerales, la barra y la flecha de la mejor jugada. ¿Dudas? Ajustes > ¿Qué hacer?' },
    fr: { first_mate_given:'ÉCHEC ET MAT ! Ton premier mat, quelle relampago_do_tabuleiroté ! ', first_win:'Ta première victoire ! Je savais que tu pouvais !', first_mate_taken:'Mat cette fois... ça arrive à tout le monde. Respire et on repart, tu vas y arriver !', mission:'Mission accomplie ! Tu voles !', win:'Victoire ! Super partie !', draw:'Nulle combattue jusqu au bout. Respect !', loss:'Pas cette fois, mais chaque partie apprend. Encore une ?', hello:'Salut ! Je suis Super GM Camargo, ton guide. Après la partie, Revoir montre les minéraux, la barre et la flèche du meilleur coup. Des questions ? Réglages > Que faire ?' },
    ru: { first_mate_given:'МАТ! Твой первый мат, горжусь! ', first_win:'Твоя первая победа! Я знала, что получится!', first_mate_taken:'В этот раз мат тебе... бывает со всеми. Выдохни и давай ещё, ты сможешь!', mission:'Миссия выполнена! Ты летишь!', win:'Победа! Отличная партия!', draw:'Боевая ничья. Уважение!', loss:'Не в этот раз, но каждая партия учит. Ещё одну?', hello:'Привет! Я Супер GM Camargo, твой гид. После партии разбор покажет минералы, шкалу и стрелку лучшего хода. Вопросы? Настройки > Что делать?' },
    de: { first_mate_given:'SCHACHMATT! Dein erstes Matt, so stolz! ', first_win:'Dein erster Sieg! Ich wusste, du schaffst es!', first_mate_taken:'Diesmal matt... passiert jedem. Atme durch und weiter, du schaffst das!', mission:'Mission erfüllt! Du fliegst!', win:'Sieg! Starke Partie!', draw:'Hart umkämpftes Remis. Respekt!', loss:'Diesmal nicht, aber jede Partie lehrt. Noch eine?', hello:'Hallo! Ich bin Super GM Camargo, dein Guide. Nach der Partie zeigt die Prüfung Minerale, Balken und Bestzug-Pfeil. Fragen? Einstellungen > Was tun?' },
    hi: { first_mate_given:'शह-मात! तुम्हारी पहली मात, गर्व है! ', first_win:'तुम्हारी पहली जीत! मुझे पता था तुम कर सकते हो!', first_mate_taken:'इस बार मात मिली... सबके साथ होता है। साँस लो और फिर कोशिश करो, तुम कर सकते हो!', mission:'मिशन पूरा! तुम उड़ रहे हो!', win:'जीत! शानदार खेल!', draw:'अंत तक लड़ी बराबरी। सम्मान!', loss:'इस बार नहीं, लेकिन हर खेल सिखाता है। एक और?', hello:'नमस्ते! मैं सुपर GM Camargo हूँ, तुम्हारा गाइड। खेल के बाद समीक्षा में खनिज, बार और सर्वश्रेष्ठ चाल का तीर दिखेगा। सवाल? सेटिंग्स > क्या करें?' },
    zh: { first_mate_given:'将杀！你的第一次将杀，太自豪了！ ', first_win:'你的首场胜利！我就知道你能做到！', first_mate_taken:'这次被将杀了……谁都会遇到。深呼吸，再来一局，你可以的！', mission:'任务完成！你飞起来了！', win:'胜利！下得太棒了！', draw:'拼到最后的和棋。致敬！', loss:'这次没赢，但每局都能学到东西。再来一局？', hello:'你好！我是超级 GM Camargo，你的向导。对局结束后，复盘会显示矿物、评估条和最佳着法箭头。有疑问？设置 > 怎么办？' },
    uk: { first_mate_given:'МАТ! Твій перший мат, пишаюся! ', first_win:'Твоя перша перемога! Я знав, що ти зможеш!', first_mate_taken:'Цього разу мат тобі... буває з усіма. Видихни і давай ще, ти зможеш!', mission:'Місію виконано! Ти летиш!', win:'Перемога! Чудова партія!', draw:'Бойова нічия до кінця. Повага!', loss:'Не цього разу, але кожна партія навчає. Ще одну?', hello:'Привіт! Я Супер GM Camargo, твій гід. Після партії огляд покаже мінерали, шкалу і стрілку найкращого ходу. Питання? Налаштування > Що робити?' },
    tr: { first_mate_given:'ŞAH-MAT! İlk matın, gurur duyuyorum! ', first_win:'İlk galibiyetin! Başaracağını biliyordum!', first_mate_taken:'Bu sefer mat oldun... herkesin başına gelir. Nefes al ve bir daha deneyelim, başarabilirsin!', mission:'Görev tamamlandı! Uçuyorsun!', win:'Galibiyet! Harika oyun!', draw:'Sonuna kadar savaşılan beraberlik. Saygı!', loss:'Bu sefer olmadı ama her oyun öğretir. Bir tane daha?', hello:'Merhaba! Ben Süper GM Camargo, rehberin. Oyundan sonra İncele; mineralleri, çubuğu ve en iyi hamle okunu gösterir. Sorun mu var? Ayarlar > Ne yapmalı?' },
    ar: { first_mate_given:'كش مات! أول مات لك، فخور بك! ', first_win:'أول فوز لك! كنت أعلم أنك تستطيع!', first_mate_taken:'تلقيت المات هذه المرة... يحدث هذا للجميع. تنفس ولنحاول مجددًا، أنت تستطيع!', mission:'اكتملت المهمة! أنت تطير!', win:'فوز! لعبت رائعًا!', draw:'تعادل قاتلت فيه حتى النهاية. احترام!', loss:'ليس هذه المرة، لكن كل مباراة تعلّم. واحدة أخرى؟', hello:'مرحبًا! أنا سوبر GM Camargo، مرشدك. بعد المباراة، تُظهر المراجعة المعادن والشريط وسهم أفضل نقلة. أسئلة؟ الإعدادات > ماذا أفعل؟' }
  };
  var timer = null;
  function lang() {
    try { var l = String(localStorage.getItem('capybara-language') || 'pt').slice(0, 2).toLowerCase(); return MESSAGES[l] ? l : 'pt'; } catch (e) { return 'pt'; }  // Beta 129 (500#496)
  }
  function ensureEl() {
    var el = document.getElementById('capybara-guide');
    if (el) return el;
    el = document.createElement('div');
    el.id = 'capybara-guide';
    el.setAttribute('role', 'status');
    el.setAttribute('data-guide-bot', '10');  // Beta 346: guia = Camargo, bot 10
    el.innerHTML = '<img src="/static/camargo-bust.svg?v=beta357" alt="" class="capybara-guide-img"><div class="capybara-guide-bubble"><strong class="capybara-guide-name">Super GM Camargo</strong><span class="capybara-guide-text"></span></div>';
    el.addEventListener('click', hide);
    document.body.appendChild(el);
    return el;
  }
  function hide() {
    var el = document.getElementById('capybara-guide');
    if (el) el.classList.remove('capybara-guide-show');
    clearTimeout(timer);
  }
  function show(event, mood) {
    var texts = MESSAGES[lang()] || MESSAGES.pt;
    var text = texts[event] || texts.hello;
    var el = ensureEl();
    el.querySelector('.capybara-guide-text').textContent = text;
    el.className = 'capybara-guide-show capybara-guide-' + (mood || 'happy');
    el.id = 'capybara-guide';
    clearTimeout(timer);
    timer = setTimeout(hide, 6000);
    // Beta 125 (300#278): a guia vibrava direto, ignorando o interruptor
    // de vibracao; passa pelo mesmo caminho das demais vibracoes.
    if (window.CapybaraBeta && window.CapybaraBeta.vibrate) {
      window.CapybaraBeta.vibrate(mood === 'support' ? [30, 60, 30] : [40, 60, 90]);
    }
  }
  function firstTime(key) {
    // Beta 125 (300#278): "primeira vitoria" era por aparelho — conta
    // nova no mesmo celular nunca via, e a mesma conta em outro
    // aparelho via de novo. Chave por conta quando logado.
    var who = '';
    try {
      var provided = typeof window.__capybaraStudyState === 'function'
        ? window.__capybaraStudyState() : null;
      who = provided && provided.username
        ? '-' + String(provided.username).toLowerCase() : '';
    } catch (e) { who = ''; }
    try {
      if (localStorage.getItem('capybara-guide-' + key + who)) return false;
      localStorage.setItem('capybara-guide-' + key + who, '1');
      return true;
    } catch (e) { return true; }
  }
  window.CapybaraGuide = {
    show: show,
    gameOver: function (opts) {
      opts = opts || {};
      if (opts.missions) { show('mission', 'happy'); return; }
      if (opts.playerWon && opts.checkmate && firstTime('first-mate-given')) { show('first_mate_given', 'party'); return; }
      if (opts.playerWon && firstTime('first-win')) { show('first_win', 'party'); return; }
      if (!opts.playerWon && !opts.draw && opts.checkmate && firstTime('first-mate-taken')) { show('first_mate_taken', 'support'); return; }
      if (opts.playerWon) show('win', 'happy');
      else if (opts.draw) show('draw', 'happy');
      else if (!opts.aborted) show('loss', 'support');
    },
    helloSometimes: function () {
      if (Math.random() < 0.25) show('hello', 'happy');
    }
  };
})();
