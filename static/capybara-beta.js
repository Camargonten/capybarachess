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
      var fresh = response.headers.get('X-CSRF-Token');
      if (fresh) csrfToken = fresh;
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
  function reducedMotion() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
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
      myColor: provided.playerColorChoice === 'black' ? 'b' : 'w',
      myTurn: typeof window.isMyTurnNow === 'function' ? window.isMyTurnNow() : false,
      inCheck: typeof g.in_check === 'function' ? g.in_check() : false,
      over: typeof g.game_over === 'function' ? g.game_over() : false,
      playerTime: Number(provided.playerTime),
      matchActive: !!provided.matchActive
    };
  }

  /* Imersão 2: material capturado + vantagem. */
  var PIECE_VALUES = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
  var PIECE_GLYPHS = { p: '♟', n: '♞', b: '♝', r: '♜', q: '♛', k: '♚' };
  var INITIAL_COUNTS = { p: 8, n: 2, b: 2, r: 2, q: 1, k: 1 };
  function materialSummary(fen) {
    var boardPart = String(fen || '').split(' ')[0];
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
      ['q', 'r', 'b', 'n', 'p'].forEach(function (type) {
        var missing = Math.max(0, INITIAL_COUNTS[type] - (counts[foe][type] || 0));
        for (var i = 0; i < missing; i++) pieces.push(type);
      });
      return pieces;
    }
    function score(color) {
      return Object.keys(PIECE_VALUES).reduce(function (sum, type) {
        return sum + PIECE_VALUES[type] * (counts[color][type] || 0);
      }, 0);
    }
    return { capturedByWhite: capturedBy('w'), capturedByBlack: capturedBy('b'), diff: score('w') - score('b') };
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
  function openingName(history) {
    var sans = (history || []).map(function (entry) {
      return String((entry && entry.san) || '').replace(/[+#]$/, '');
    });
    if (!sans.length) return 'Posição inicial';
    var best = null;
    OPENINGS.forEach(function (pair) {
      var prefix = pair[0];
      if (prefix.length > sans.length) return;
      for (var i = 0; i < prefix.length; i++) if (sans[i] !== prefix[i]) return;
      if (!best || prefix.length > best[0].length) best = pair;
    });
    return best ? best[1] : 'Abertura livre';
  }

  /* Imersão 8: dica contextual da capivara. */
  function capyTip(state, material) {
    if (!state || !state.matchActive) return 'Toque numa peça e depois na casa de destino. Arrastar também funciona.';
    if (state.over) return 'Partida encerrada. Que tal uma revanche?';
    if (state.inCheck && state.myTurn) return 'Xeque! Proteja o rei antes de qualquer plano.';
    if (state.inCheck && !state.myTurn) return 'Xeque no adversário. Continue pressionando.';
    if (isFinite(state.playerTime) && state.playerTime <= 20 && state.playerTime > 0) {
      return 'Tempo baixo: jogue lances simples e seguros.';
    }
    var myDiff = state.myColor === 'w' ? material.diff : -material.diff;
    if (myDiff <= -3) return 'Material atrás: procure trocas e contra-jogo, sem pânico.';
    if (myDiff >= 3) return 'Vantagem de material: simplifique e converta com calma.';
    var pieces = state.fen.split(' ')[0].replace(/[^a-zA-Z]/g, '').length;
    if (pieces <= 10) return 'Final de jogo: ative o rei e empurre peões passados.';
    if (state.history.length < 10) return 'Abertura: desenvolva peças, controle o centro e faça o roque.';
    return state.myTurn ? 'Sua vez: procure xeques, capturas e ameaças.' : 'Adversário pensando: prepare um pré-lance tocando na peça e no destino.';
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
    var parts = [state.history.length + ' lances', captures + ' capturas', checks + ' xeques'];
    if (promotions) parts.push(promotions + ' promoção(ões)');
    return 'Destaques: ' + parts.join(' · ') + ' · ' + openingName(state.history);
  }

  function refreshImmersion() {
    var state = gameState();
    if (!state) return;
    var material = materialSummary(state.fen);
    var openingEl = $('beta-opening');
    if (openingEl) openingEl.textContent = '♟ ' + openingName(state.history);
    var materialEl = $('beta-material');
    if (materialEl) {
      var mine = state.myColor === 'w' ? material.capturedByWhite : material.capturedByBlack;
      var theirs = state.myColor === 'w' ? material.capturedByBlack : material.capturedByWhite;
      var myDiff = state.myColor === 'w' ? material.diff : -material.diff;
      var glyphs = function (list) { return list.map(function (t) { return PIECE_GLYPHS[t]; }).join(' '); };
      materialEl.innerHTML = '';
      var text = document.createTextNode(
        'Capturadas por você: ' + (glyphs(mine) || '—') + ' · pelo adversário: ' + (glyphs(theirs) || '—') + ' ');
      materialEl.appendChild(text);
      if (myDiff !== 0) {
        var adv = document.createElement('span');
        adv.className = 'beta-adv';
        adv.textContent = (myDiff > 0 ? '+' : '') + myDiff;
        materialEl.appendChild(adv);
      }
    }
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
    var result = banner && banner.textContent.trim() ? banner.textContent.trim() : 'Partida no Capybara Chess Beta';
    var text = 'Capybara Chess Beta\n' + result + '\n' +
      (state ? highlightsText(state) + '\n' : '') + window.location.origin;
    if (navigator.share) {
      navigator.share({ title: 'Capybara Chess Beta', text: text }).catch(function () { /* cancelado */ });
      return;
    }
    var done = function () { if (window.uiToast) window.uiToast('Resumo copiado para compartilhar.', 'ok'); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { window.prompt('Copie o resumo:', text); });
    } else {
      window.prompt('Copie o resumo:', text);
    }
  }

  window.CapybaraBeta = {
    vibrate: vibrate,
    refreshImmersion: refreshImmersion,
    updateAmbience: updateAmbience,
    openingName: openingName,
    shareSummary: shareSummary,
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
    bots: svgIcon('<circle cx="12" cy="7" r="3"/><path d="M8 21h8M9 21c0-4 1-6 3-8 2 2 3 4 3 8"/>'),
    studies: svgIcon('<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19a2 2 0 0 1 2-2h13"/>'),
    shop: svgIcon('<path d="M4 7h16l-1.5 12h-13z"/><path d="M8 10V6a4 4 0 0 1 8 0v4"/>'),
    friends: svgIcon('<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5 6.5-5s5.7 1.5 6.5 5"/><circle cx="17.5" cy="9" r="2.5"/><path d="M17 15c2.4.2 4 1.6 4.5 4"/>'),
    more: svgIcon('<path d="M4 7h16M4 12h16M4 17h16"/>'),
    ranks: svgIcon('<path d="M5 20V10M12 20V4M19 20v-7"/>'),
    clubs: svgIcon('<path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z"/>'),
    missions: svgIcon('<path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-3-5.4 3 1.1-6L3.2 9.4l6.1-.8z"/>'),
    achievements: svgIcon('<path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M7 5H4a3 3 0 0 0 3 4M17 5h3a3 3 0 0 1-3 4M12 14v3M8 21h8M10 17h4l.5 4h-5z"/>'),
    guide: svgIcon('<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5A2.5 2.5 0 1 1 12 12v2"/><circle cx="12" cy="17.5" r=".5" fill="currentColor"/>'),
    access: svgIcon('<circle cx="12" cy="5" r="2"/><path d="M4 10h16M12 10v5l3 6M12 15l-3 6"/>'),
    support: svgIcon('<path d="M4 12a8 8 0 0 1 16 0"/><rect x="2.5" y="12" width="4" height="6" rx="2"/><rect x="17.5" y="12" width="4" height="6" rx="2"/><path d="M19.5 18a3 3 0 0 1-3 3H12"/>'),
    logout: svgIcon('<path d="M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M15 8l4 4-4 4M19 12H9"/>'),
    config: svgIcon('<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.5 4.5l2 2M17.5 17.5l2 2M19.5 4.5l-2 2M6.5 17.5l-2 2"/>')
  };
  function navButton(kind, target, label, wide) {
    return '<button type="button"' + (wide ? ' class="beta-more-wide"' : '') +
      ' data-beta-' + kind + '="' + target + '"><span class="beta-nav-icon" aria-hidden="true">' +
      NAV_ICONS[target] + '</span>' + label + '</button>';
  }

  /* Rótulos da navegação em cada língua: o botão diz a função sem esforço. */
  var NAV_LABELS = {
    pt: { play:'Jogar', bots:'Bots', studies:'Estudos', shop:'Loja', friends:'Amigos', more:'Mais', ranks:'Ranks', clubs:'Clubes', missions:'Missões', achievements:'Conquistas', guide:'Guia', access:'Acessibilidade', support:'Suporte', logout:'Sair', config:'Configurações' },
    en: { play:'Play', bots:'Bots', studies:'Studies', shop:'Shop', friends:'Friends', more:'More', ranks:'Ranks', clubs:'Clubs', missions:'Missions', achievements:'Achievements', guide:'Guide', access:'Accessibility', support:'Support', logout:'Sign out', config:'Settings' },
    es: { play:'Jugar', bots:'Bots', studies:'Estudios', shop:'Tienda', friends:'Amigos', more:'Más', ranks:'Rankings', clubs:'Clubes', missions:'Misiones', achievements:'Logros', guide:'Guía', access:'Accesibilidad', support:'Soporte', logout:'Salir', config:'Ajustes' },
    fr: { play:'Jouer', bots:'Bots', studies:'Études', shop:'Boutique', friends:'Amis', more:'Plus', ranks:'Classements', clubs:'Clubs', missions:'Missions', achievements:'Succès', guide:'Guide', access:'Accessibilité', support:'Support', logout:'Quitter', config:'Paramètres' },
    ru: { play:'Играть', bots:'Боты', studies:'Учёба', shop:'Магазин', friends:'Друзья', more:'Ещё', ranks:'Рейтинги', clubs:'Клубы', missions:'Миссии', achievements:'Достижения', guide:'Гид', access:'Доступность', support:'Поддержка', logout:'Выйти', config:'Настройки' },
    de: { play:'Spielen', bots:'Bots', studies:'Studien', shop:'Shop', friends:'Freunde', more:'Mehr', ranks:'Ranglisten', clubs:'Clubs', missions:'Missionen', achievements:'Erfolge', guide:'Guide', access:'Barrierefreiheit', support:'Support', logout:'Abmelden', config:'Einstellungen' },
    hi: { play:'खेलें', bots:'बॉट', studies:'अध्ययन', shop:'दुकान', friends:'दोस्त', more:'और', ranks:'रैंक', clubs:'क्लब', missions:'मिशन', achievements:'उपलब्धियाँ', guide:'गाइड', access:'पहुँच', support:'सहायता', logout:'लॉग आउट', config:'सेटिंग्स' }
  };
  function navLabels() {
    var lang = 'pt';
    try { lang = localStorage.getItem('capybara-language') || 'pt'; } catch (e) {}
    return NAV_LABELS[lang] || NAV_LABELS.pt;
  }

  function buildNav() {
    if ($('beta-bottom-nav')) return;
    var nav = document.createElement('nav');
    nav.id = 'beta-bottom-nav';
    nav.setAttribute('aria-label', 'Navegação principal');
    nav.innerHTML =
      '<div class="beta-nav-row">' +
      navButton('nav', 'play', navLabels().play) +
      navButton('nav', 'bots', navLabels().bots) +
      navButton('nav', 'studies', navLabels().studies) +
      navButton('nav', 'shop', navLabels().shop) +
      navButton('nav', 'friends', navLabels().friends) +
      '<button type="button" data-beta-nav="more" aria-haspopup="dialog"><span class="beta-nav-icon" aria-hidden="true">' + NAV_ICONS.more + '</span>' + navLabels().more + '</button>' +
      '</div>';
    document.body.appendChild(nav);

    var sheet = document.createElement('div');
    sheet.id = 'beta-more-sheet';
    sheet.innerHTML =
      '<div id="beta-more-card" role="dialog" aria-modal="true" aria-label="Mais opções">' +
      '<h3>Capybara Chess Beta</h3><div class="beta-more-grid">' +
      navButton('more', 'ranks', navLabels().ranks) +
      navButton('more', 'clubs', navLabels().clubs) +
      navButton('more', 'missions', navLabels().missions) +
      navButton('more', 'achievements', navLabels().achievements) +
      navButton('more', 'guide', navLabels().guide) +
      navButton('more', 'access', navLabels().access) +
      navButton('more', 'support', navLabels().support) +
      navButton('more', 'logout', navLabels().logout) +
      navButton('more', 'config', navLabels().config, true) +
      '</div></div>';
    document.body.appendChild(sheet);

    function closeSheet() { sheet.classList.remove('open'); }
    sheet.addEventListener('click', function (event) { if (event.target === sheet) closeSheet(); });
    document.addEventListener('keydown', function (event) { if (event.key === 'Escape') closeSheet(); });

    nav.addEventListener('click', function (event) {
      var button = event.target.closest('[data-beta-nav]');
      if (!button) return;
      var target = button.getAttribute('data-beta-nav');
      vibrate(12);
      if (target === 'more') { sheet.classList.add('open'); return; }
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
      ensureLobby();
      callGlobal('showLobbyArea', target, true);
      syncNav();
    });
  }
  function visible(id) {
    var el = $(id);
    return !!el && !el.classList.contains('hidden');
  }
  function syncNav() {
    var inGame = visible('game-screen');
    var inAuth = visible('auth-screen');
    var inTutorial = visible('tutorial-screen');
    document.body.classList.toggle('beta-in-game', inGame);
    document.body.classList.toggle('beta-no-nav', inAuth || inTutorial);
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
    var ids = ['lobby-screen', 'config-screen', 'friends-screen', 'game-screen', 'auth-screen', 'tutorial-screen',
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
    /* Pré-carrega as 12 peças da skin ativa para o tabuleiro não piscar. */
    if (typeof window.pieceSrc === 'function') {
      ['wP', 'wN', 'wB', 'wR', 'wQ', 'wK', 'bP', 'bN', 'bB', 'bR', 'bQ', 'bK'].forEach(function (piece) {
        var img = new Image();
        img.src = window.pieceSrc(piece);
      });
    }
  });
})();

/* Beta 4: pacote com 100 imersões animadas (10 contextos x 10 efeitos),
   nomes traduzidos nos 7 idiomas do jogo, desligável e respeitando
   prefers-reduced-motion. */
(function () {
  'use strict';
  var CONTEXTS = ['move', 'capture', 'check', 'castle', 'promotion', 'premove', 'lowtime', 'win', 'draw', 'opening'];
  var EFFECTS = ['glow', 'ripple', 'trail', 'pulse', 'sparkle', 'sway', 'zoom', 'ring', 'wave', 'flash'];
  var COLORS = { move: '#38bdf8', capture: '#f97316', check: '#ef4444', castle: '#a78bfa', promotion: '#facc15',
                 premove: '#34d399', lowtime: '#fb7185', win: '#4ade80', draw: '#94a3b8', opening: '#f59e0b' };
  var WORDS = {
    pt: { label: 'Imersão', move: 'lance', capture: 'captura', check: 'xeque', castle: 'roque', promotion: 'promoção', premove: 'pré-lance', lowtime: 'tempo baixo', win: 'vitória', draw: 'empate', opening: 'abertura', glow: 'brilho', ripple: 'onda', trail: 'rastro', pulse: 'pulso', sparkle: 'faíscas', sway: 'balanço', zoom: 'zoom', ring: 'anel', wave: 'maré', flash: 'flash' },
    en: { label: 'Immersion', move: 'move', capture: 'capture', check: 'check', castle: 'castling', promotion: 'promotion', premove: 'premove', lowtime: 'low time', win: 'win', draw: 'draw', opening: 'opening', glow: 'glow', ripple: 'ripple', trail: 'trail', pulse: 'pulse', sparkle: 'sparkles', sway: 'sway', zoom: 'zoom', ring: 'ring', wave: 'wave', flash: 'flash' },
    es: { label: 'Inmersión', move: 'jugada', capture: 'captura', check: 'jaque', castle: 'enroque', promotion: 'coronación', premove: 'prejugada', lowtime: 'poco tiempo', win: 'victoria', draw: 'empate', opening: 'apertura', glow: 'brillo', ripple: 'onda', trail: 'rastro', pulse: 'pulso', sparkle: 'destellos', sway: 'balanceo', zoom: 'zoom', ring: 'anillo', wave: 'marea', flash: 'destello' },
    fr: { label: 'Immersion', move: 'coup', capture: 'capture', check: 'échec', castle: 'roque', promotion: 'promotion', premove: 'pré-coup', lowtime: 'temps faible', win: 'victoire', draw: 'nulle', opening: 'ouverture', glow: 'éclat', ripple: 'onde', trail: 'trace', pulse: 'pouls', sparkle: 'étincelles', sway: 'balancement', zoom: 'zoom', ring: 'anneau', wave: 'vague', flash: 'flash' },
    ru: { label: 'Погружение', move: 'ход', capture: 'взятие', check: 'шах', castle: 'рокировка', promotion: 'превращение', premove: 'предход', lowtime: 'мало времени', win: 'победа', draw: 'ничья', opening: 'дебют', glow: 'свечение', ripple: 'волна', trail: 'след', pulse: 'пульс', sparkle: 'искры', sway: 'качание', zoom: 'зум', ring: 'кольцо', wave: 'прилив', flash: 'вспышка' },
    de: { label: 'Immersion', move: 'Zug', capture: 'Schlagen', check: 'Schach', castle: 'Rochade', promotion: 'Umwandlung', premove: 'Vorzug', lowtime: 'wenig Zeit', win: 'Sieg', draw: 'Remis', opening: 'Eröffnung', glow: 'Glühen', ripple: 'Welle', trail: 'Spur', pulse: 'Puls', sparkle: 'Funken', sway: 'Schwanken', zoom: 'Zoom', ring: 'Ring', wave: 'Flut', flash: 'Blitz' },
    hi: { label: 'इमर्शन', move: 'चाल', capture: 'कैप्चर', check: 'शह', castle: 'कैसलिंग', promotion: 'प्रमोशन', premove: 'प्री-मूव', lowtime: 'कम समय', win: 'जीत', draw: 'ड्रॉ', opening: 'ओपनिंग', glow: 'चमक', ripple: 'लहर', trail: 'निशान', pulse: 'धड़कन', sparkle: 'चिंगारी', sway: 'झूलना', zoom: 'ज़ूम', ring: 'घेरा', wave: 'ज्वार', flash: 'फ़्लैश' }
  };
  function lang() {
    try { return WORDS[localStorage.getItem('capybara-language')] ? localStorage.getItem('capybara-language') : 'pt'; }
    catch (e) { return 'pt'; }
  }
  function enabled() {
    try { return localStorage.getItem('capybara-immersion100') !== 'false'; } catch (e) { return true; }
  }
  function reduced() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }
  var catalog = [];
  CONTEXTS.forEach(function (context) {
    EFFECTS.forEach(function (effect) { catalog.push({ context: context, effect: effect }); });
  });
  function nameOf(entry) {
    var words = WORDS[lang()];
    return words.label + ': ' + words[entry.effect] + ' · ' + words[entry.context];
  }
  var lastSignature = '';
  function play(context, seed) {
    // Sem flash/zoom/balanço no tabuleiro: piscava a cada lance. A imersão
    // fica só no nome do momento, sem mexer nas peças.
    var board = document.getElementById('board');
    if (board) EFFECTS.forEach(function (name) { board.classList.remove('immersion-fx-' + name); });
    var label = document.getElementById('beta-immersion-name');
    if (label) label.textContent = '';
  }
  function contextOf(state, san) {
    if (state.over) return /#/.test(san) ? 'win' : 'draw';
    if (/=/.test(san)) return 'promotion';
    if (/^O-O/.test(san)) return 'castle';
    if (/[+#]/.test(san)) return 'check';
    if (/x/.test(san)) return 'capture';
    if (state.history.length <= 6) return 'opening';
    return 'move';
  }
  function tick() {
    if (document.hidden) return;
    var provided = typeof window.__capybaraBetaState === 'function' ? window.__capybaraBetaState() : null;
    if (!provided || !provided.matchActive) return;
    var history = provided.history || [];
    var last = history[history.length - 1];
    var signature = history.length + ':' + (last ? last.uci : '') + ':' + (provided.playerTime <= 20 ? 'low' : '');
    if (signature === lastSignature) return;
    var first = !lastSignature;
    lastSignature = signature;
    if (first || !last) return;
    var state = { over: provided.game && provided.game.game_over && provided.game.game_over(), history: history };
    var context = contextOf(state, String(last.san || ''));
    if (context === 'move' && provided.playerTime <= 20 && provided.playerTime > 0) context = 'lowtime';
    play(context, history.length * 7 + context.length);
  }
  window.CapybaraImmersion100 = {
    catalog: catalog,
    nameOf: nameOf,
    play: play,
    toggle: function () {
      var next = !enabled();
      try { localStorage.setItem('capybara-immersion100', String(next)); } catch (e) { /* sem storage */ }
      var button = document.getElementById('cfg-toggle-animations');
      if (button) button.checked = next;
      if (next) play('opening', 3);
    }
  };
  document.addEventListener('DOMContentLoaded', function () {
    var button = document.getElementById('cfg-toggle-animations');
    if (button) button.checked = enabled();
    setInterval(tick, 600);
  });
})();

/* Capivara guia imersiva: aparece de vez em quando e nos momentos marcantes
   (primeiro mate dado/levado, primeira vitória, missão concluída...),
   comemorando ou apoiando, traduzida nos 7 idiomas. */
(function () {
  var MESSAGES = {
    pt: { first_mate_given:'XEQUE-MATE! Seu primeiro mate, que orgulho! ', first_win:'Sua primeira vitória! Eu sabia que você conseguia!', first_mate_taken:'Levou mate dessa vez... acontece com todo mundo. Respira e vamos pra próxima, você consegue!', mission:'Missão concluída! Você tá voando! ⭐', win:'Vitória! Jogou demais!', draw:'Empate lutado até o fim. Respeito!', loss:'Não foi dessa vez, mas cada partida ensina. Bora de novo?', hello:'Oi! Eu sou a capivara guia. No fim da partida, Revisar mostra minerais, barrinha e seta do melhor lance. Dúvidas? Configurações > O que fazer?' },
    en: { first_mate_given:'CHECKMATE! Your first mate, so proud! ', first_win:'Your first win! I knew you could do it!', first_mate_taken:'You got mated this time... it happens to everyone. Breathe and let us go again, you got this!', mission:'Mission complete! You are flying! ⭐', win:'Victory! Great game!', draw:'A hard-fought draw. Respect!', loss:'Not this time, but every game teaches. One more?', hello:'Hi! I am the capybara guide. After the game, Review shows minerals, the bar and the best-move arrow. Questions? Settings > What to do?' },
    es: { first_mate_given:'¡JAQUE MATE! Tu primer mate, ¡qué orgullo! ', first_win:'¡Tu primera victoria! ¡Sabía que podías!', first_mate_taken:'Te dieron mate esta vez... le pasa a todo el mundo. Respira y vamos de nuevo, ¡tú puedes!', mission:'¡Misión completada! ¡Estás volando! ⭐', win:'¡Victoria! ¡Gran partida!', draw:'Tablas luchadas hasta el final. ¡Respeto!', loss:'No fue esta vez, pero cada partida enseña. ¿Otra?', hello:'¡Hola! Soy la capibara guía. Al final, Revisar muestra minerales, la barra y la flecha de la mejor jugada. ¿Dudas? Ajustes > ¿Qué hacer?' },
    fr: { first_mate_given:'ÉCHEC ET MAT ! Ton premier mat, quelle fierté ! ', first_win:'Ta première victoire ! Je savais que tu pouvais !', first_mate_taken:'Mat cette fois... ça arrive à tout le monde. Respire et on repart, tu vas y arriver !', mission:'Mission accomplie ! Tu voles ! ⭐', win:'Victoire ! Super partie !', draw:'Nulle combattue jusqu au bout. Respect !', loss:'Pas cette fois, mais chaque partie apprend. Encore une ?', hello:'Salut ! Je suis le capybara guide. Après la partie, Revoir montre les minéraux, la barre et la flèche du meilleur coup. Des questions ? Réglages > Que faire ?' },
    ru: { first_mate_given:'МАТ! Твой первый мат, горжусь! ', first_win:'Твоя первая победа! Я знала, что получится!', first_mate_taken:'В этот раз мат тебе... бывает со всеми. Выдохни и давай ещё, ты сможешь!', mission:'Миссия выполнена! Ты летишь! ⭐', win:'Победа! Отличная партия!', draw:'Боевая ничья. Уважение!', loss:'Не в этот раз, но каждая партия учит. Ещё одну?', hello:'Привет! Я капибара-гид. После партии разбор покажет минералы, шкалу и стрелку лучшего хода. Вопросы? Настройки > Что делать?' },
    de: { first_mate_given:'SCHACHMATT! Dein erstes Matt, so stolz! ', first_win:'Dein erster Sieg! Ich wusste, du schaffst es!', first_mate_taken:'Diesmal matt... passiert jedem. Atme durch und weiter, du schaffst das!', mission:'Mission erfüllt! Du fliegst! ⭐', win:'Sieg! Starke Partie!', draw:'Hart umkämpftes Remis. Respekt!', loss:'Diesmal nicht, aber jede Partie lehrt. Noch eine?', hello:'Hallo! Ich bin das Capybara-Maskottchen. Nach der Partie zeigt die Prüfung Minerale, Balken und Bestzug-Pfeil. Fragen? Einstellungen > Was tun?' },
    hi: { first_mate_given:'शह-मात! तुम्हारी पहली मात, गर्व है! ', first_win:'तुम्हारी पहली जीत! मुझे पता था तुम कर सकते हो!', first_mate_taken:'इस बार मात मिली... सबके साथ होता है। साँस लो और फिर कोशिश करो, तुम कर सकते हो!', mission:'मिशन पूरा! तुम उड़ रहे हो! ⭐', win:'जीत! शानदार खेल!', draw:'अंत तक लड़ी बराबरी। सम्मान!', loss:'इस बार नहीं, लेकिन हर खेल सिखाता है। एक और?', hello:'नमस्ते! मैं कैपिबारा गाइड हूँ। खेल के बाद समीक्षा में खनिज, बार और सर्वश्रेष्ठ चाल का तीर दिखेगा। सवाल? सेटिंग्स > क्या करें?' }
  };
  var timer = null;
  function lang() {
    try { return localStorage.getItem('capybara-language') || 'pt'; } catch (e) { return 'pt'; }
  }
  function ensureEl() {
    var el = document.getElementById('capybara-guide');
    if (el) return el;
    el = document.createElement('div');
    el.id = 'capybara-guide';
    el.setAttribute('role', 'status');
    el.innerHTML = '<img src="/static/capybara-icon.svg" alt="" class="capybara-guide-img"><div class="capybara-guide-bubble"></div>';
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
    el.querySelector('.capybara-guide-bubble').textContent = text;
    el.className = 'capybara-guide-show capybara-guide-' + (mood || 'happy');
    el.id = 'capybara-guide';
    clearTimeout(timer);
    timer = setTimeout(hide, 6000);
    if (navigator.vibrate) navigator.vibrate(mood === 'support' ? [30, 60, 30] : [40, 60, 90]);
  }
  function firstTime(key) {
    try {
      if (localStorage.getItem('capybara-guide-' + key)) return false;
      localStorage.setItem('capybara-guide-' + key, '1');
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
