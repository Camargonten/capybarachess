/* Capybara Chess — Meu xadrez (Beta 351).
   As 20 funções em 4 seções por intenção (Hoje, Desafios,
   Treinar, Meu progresso), mobile primeiro:
   ação principal colada no conteúdo, sem rolar até o pé da tela.
   Sem emoji: ícones são SVG. Frases em português passam pelo mesmo
   mecanismo de tradução do resto do jogo (localizeStaticPhrase /
   translateFeaturePhrase); sem tradução, fica o português.
   Ganchos para o integrador: window.CapybaraImersao (ver fim do arquivo). */
(function () {
  'use strict';

  function L(text) {
    return typeof window.localizeStaticPhrase === 'function'
      ? window.localizeStaticPhrase(text) : text;
  }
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
  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function sanLoc(value) {
    return window.CapybaraNotation
      ? window.CapybaraNotation.san(value) : value;
  }
  function icon(path) {
    return '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" ' +
      'stroke="currentColor" stroke-width="2" stroke-linecap="round" ' +
      'stroke-linejoin="round" aria-hidden="true"><path d="' + path + '"/></svg>';
  }
  var ICONS = {
    diario: 'M3 5h18M3 5v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V5M8 3v4M16 3v4',
    meta: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10zM12 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2z',
    calendario: 'M4 6h16M4 6v13h16V6M4 10h16M8 3v4M16 3v4',
    relatorio: 'M5 3h11l4 4v14H5zM9 12h7M9 16h7M9 8h4',
    rival: 'M4 20 16.5 7.5M14 4l6 6-3 1-4-4zM4 14l6 6',
    grafico: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
    stats: 'M4 6h16M4 12h16M4 18h10',
    abertura: 'M4 19.5A2.5 2.5 0 0 1 6.5 17H20V4H6.5A2.5 2.5 0 0 0 4 6.5zM4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5',
    corrida: 'M13 2 4 14h6l-1 8 9-12h-6z',
    quiz: 'M9.1 9a3 3 0 0 1 5.8 1c0 2-3 2.6-3 4M12 17h.01M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z',
    posicao: 'M12 21s-7-5.5-7-11a7 7 0 0 1 14 0c0 5.5-7 11-7 11zM12 13a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',
    final: 'M5 21V4h11l-2 4 2 4H5',
    vantagem: 'M12 3v18M5 7l7-4 7 4M3 13l2-6 2 6a3.5 3.5 0 0 1-4 0zM17 13l2-6 2 6a3.5 3.5 0 0 1-4 0z',
    repertorio: 'M4 4h13a3 3 0 0 1 3 3v13H7a3 3 0 0 1-3-3zM4 17a3 3 0 0 1 3-3h13',
    serie: 'M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM7 6H4a2 2 0 0 0 2 4h1M17 6h3a2 2 0 0 1-2 4h-1',
    carta: 'M21 11.5a8.5 8.5 0 0 1-12.4 7.6L3 21l1.9-5.6A8.5 8.5 0 1 1 21 11.5z',
    dois: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8',
    relogio: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2',
    importar: 'M12 3v12M7 10l5 5 5-5M4 21h16',
    hoje: 'M4 18h16M7 18a5 5 0 0 1 10 0M12 6V4M5.5 9 4.1 7.6M18.5 9l1.4-1.4',
    desafios: 'M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM7 6H4a2 2 0 0 0 2 4h1M17 6h3a2 2 0 0 1-2 4h-1',
    treinar: 'M12 4a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM9.5 21l1-7h3l1 7zM7 21h10',
    progresso: 'M4 19L9 13l3.5 3L20 7M15 7h5v5'
  };

  function api(path, options) {
    options = options || {};
    var init = { method: options.method || 'GET', headers: {} };
    if (options.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    return fetch(path, init).then(function (response) {
      return response.json().catch(function () { return {}; })
        .then(function (data) {
          if (!response.ok) {
            throw new Error(data.error ||
              L('Algo deu errado. Tente de novo.'));
          }
          return data;
        });
    });
  }
  function cacheGet(key) {
    try {
      var raw = localStorage.getItem('capybara-imersao-' + key);
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  }
  function cacheSet(key, value) {
    try {
      localStorage.setItem('capybara-imersao-' + key,
        JSON.stringify({ quando: Date.now(), dados: value }));
    } catch (e) { /* sem storage */ }
  }
  /* Leitura com reserva offline: sem conexão, mostra o último estado
     conhecido e avisa — nunca inventa dado. */
  function apiCached(path, key) {
    return api(path).then(function (data) {
      cacheSet(key, data);
      return { dados: data, offline: false };
    }).catch(function (error) {
      var cached = cacheGet(key);
      if (cached && cached.dados) {
        return { dados: cached.dados, offline: true };
      }
      throw error;
    });
  }
  function loadPuzzles() {
    if (window.CAPYBARA_PUZZLES && window.CAPYBARA_PUZZLES.length) {
      return Promise.resolve(window.CAPYBARA_PUZZLES);
    }
    return new Promise(function (resolve, reject) {
      var script = document.createElement('script');
      script.src = '/static/capybara-puzzles.js';
      script.onload = function () {
        if (window.CAPYBARA_PUZZLES) resolve(window.CAPYBARA_PUZZLES);
        else reject(new Error(L('Problemas indisponíveis agora.')));
      };
      script.onerror = function () {
        reject(new Error(L('Sem conexão para baixar os problemas.')));
      };
      document.head.appendChild(script);
    });
  }
  function pieceSrc(code) {
    if (typeof window.pieceSrc === 'function') {
      try {
        var src = window.pieceSrc(code);
        if (src) return src;
      } catch (e) { /* cai no padrão */ }
    }
    return '/static/pieces/' + code + '.svg';
  }

  /* ---------------- tabuleiro tocável reutilizável ---------------- */
  function parseFen(fen) {
    var parts = String(fen || '').split(' ');
    var rows = (parts[0] || '').split('/');
    var squares = {};
    for (var r = 0; r < 8 && r < rows.length; r++) {
      var file = 0;
      for (var i = 0; i < rows[r].length; i++) {
        var ch = rows[r][i];
        if (ch >= '1' && ch <= '8') { file += Number(ch); continue; }
        var square = 'abcdefgh'[file] + (8 - r);
        squares[square] = (ch === ch.toUpperCase() ? 'w' : 'b') +
          ch.toUpperCase();
        file += 1;
      }
    }
    return { squares: squares, turn: parts[1] === 'b' ? 'b' : 'w' };
  }

  function createBoard(container, options) {
    options = options || {};
    var orientation = options.orientation || 'white';
    var fen = options.fen;
    var selected = null;
    var lastMove = options.lastMove || null;
    var interactive = options.interactive !== false;
    var chess = null;
    function rebuildChess() {
      chess = null;
      if (typeof window.Chess === 'function') {
        try { chess = new window.Chess(fen); } catch (e) { chess = null; }
      }
    }
    rebuildChess();
    container.innerHTML = '';
    var wrap = document.createElement('div');
    wrap.className = 'imr-board-wrap';
    var boardEl = document.createElement('div');
    boardEl.className = 'imr-board';
    boardEl.setAttribute('role', 'grid');
    boardEl.setAttribute('aria-label', L('Tabuleiro'));
    var promoEl = document.createElement('div');
    promoEl.className = 'imr-promo';
    promoEl.hidden = true;
    wrap.appendChild(boardEl);
    wrap.appendChild(promoEl);
    container.appendChild(wrap);

    function legalTargets(from) {
      if (!chess) return [];
      try {
        return chess.moves({ square: from, verbose: true });
      } catch (e) { return []; }
    }
    function render() {
      var parsed = parseFen(fen);
      var targets = selected ? legalTargets(selected) : [];
      var targetMap = {};
      targets.forEach(function (m) { targetMap[m.to] = m; });
      boardEl.innerHTML = '';
      var ranks = orientation === 'white'
        ? [8, 7, 6, 5, 4, 3, 2, 1] : [1, 2, 3, 4, 5, 6, 7, 8];
      var files = orientation === 'white'
        ? 'abcdefgh' : 'hgfedcba';
      ranks.forEach(function (rank) {
        for (var f = 0; f < 8; f++) {
          (function (file, rank) {
            var square = file + rank;
            var btn = document.createElement('button');
            btn.type = 'button';
            var light = ('abcdefgh'.indexOf(file) + rank) % 2 === 0;  // Beta 352: a1 escura, h1 clara
            btn.className = 'imr-sq ' + (light ? 'clara' : 'escura');
            if (square === selected) btn.classList.add('selecionada');
            if (lastMove && (square === lastMove.from ||
                square === lastMove.to)) btn.classList.add('ultimo');
            if (targetMap[square]) {
              btn.classList.add(targetMap[square].captured
                ? 'captura' : 'destino');
            }
            btn.dataset.square = square;
            btn.setAttribute('aria-label', square);
            var piece = parsed.squares[square];
            if (piece) {
              var img = document.createElement('img');
              img.src = pieceSrc(piece);
              img.alt = '';
              btn.appendChild(img);
            }
            if (f === 7) { /* Beta 355: numeros a direita */
              var rc = document.createElement('span');
              rc.className = 'imr-coord rank';
              rc.textContent = rank;
              btn.appendChild(rc);
            }
            if (rank === ranks[7]) {
              var fc = document.createElement('span');
              fc.className = 'imr-coord file';
              fc.textContent = file;
              btn.appendChild(fc);
            }
            btn.addEventListener('click', function () {
              onSquare(square, parsed);
            });
            boardEl.appendChild(btn);
          })(files[f], rank);
        }
      });
    }
    function tryMove(from, to) {
      var moves = legalTargets(from).filter(function (m) {
        return m.to === to;
      });
      if (chess && !moves.length) { selected = null; render(); return; }
      var needsPromo = moves.some(function (m) { return m.promotion; }) ||
        (!chess && /[18]$/.test(to));
      function finish(promotion) {
        promoEl.hidden = true;
        selected = null;
        if (options.onMove) {
          options.onMove(from + to + (promotion || ''));
        }
      }
      if (needsPromo) {
        var color = parseFen(fen).turn;
        promoEl.innerHTML = '';
        ['q', 'r', 'b', 'n'].forEach(function (p) {
          var btn = document.createElement('button');
          btn.type = 'button';
          btn.setAttribute('aria-label', L('Promover'));
          var img = document.createElement('img');
          img.src = pieceSrc(color + p.toUpperCase());
          img.alt = '';
          btn.appendChild(img);
          btn.addEventListener('click', function () { finish(p); });
          promoEl.appendChild(btn);
        });
        promoEl.hidden = false;
        return;
      }
      finish('');
    }
    function onSquare(square, parsed) {
      if (!interactive) return;
      if (options.canMove && !options.canMove()) return;
      var piece = parsed.squares[square];
      if (selected && square !== selected) {
        var targets = legalTargets(selected);
        var isTarget = !chess || targets.some(function (m) {
          return m.to === square;
        });
        if (isTarget && !(piece && piece[0] === parsed.turn && chess &&
            !targets.some(function (m) { return m.to === square; }))) {
          tryMove(selected, square);
          return;
        }
      }
      if (piece && piece[0] === parsed.turn) {
        selected = selected === square ? null : square;
      } else {
        selected = null;
      }
      render();
    }
    render();
    return {
      setFen: function (newFen, move) {
        fen = newFen;
        lastMove = move || null;
        selected = null;
        promoEl.hidden = true;
        rebuildChess();
        render();
      },
      setOrientation: function (value) {
        orientation = value;
        render();
      },
      getFen: function () { return fen; }
    };
  }

  /* ---------------- resolvedor de problema ---------------- */
  function startPuzzle(container, puzzle, callbacks) {
    callbacks = callbacks || {};
    var chess = typeof window.Chess === 'function'
      ? new window.Chess(puzzle.fen) : null;
    var step = 0;           // índice em puzzle.moves (lances do jogador: pares)
    var playerMoves = [];
    var attempts = 1;
    var orientation = puzzle.fen.split(' ')[1] === 'b' ? 'black' : 'white';
    var board = createBoard(container, {
      fen: puzzle.fen, orientation: orientation,
      onMove: function (uci) {
        var expected = puzzle.moves[step];
        var accepts = step === 0 && puzzle.accepts
          ? puzzle.accepts : [expected];
        if (accepts.indexOf(uci) === -1) {
          attempts += 1;
          if (callbacks.onWrong) callbacks.onWrong(attempts);
          board.setFen(chess ? chess.fen() : puzzle.fen);
          return;
        }
        playerMoves.push(uci);
        if (chess) {
          chess.move({ from: uci.slice(0, 2), to: uci.slice(2, 4),
                       promotion: uci[4] || undefined });
        }
        step += 1;
        if (step >= puzzle.moves.length) {
          board.setFen(chess ? chess.fen() : puzzle.fen,
            { from: uci.slice(0, 2), to: uci.slice(2, 4) });
          if (callbacks.onSolved) {
            callbacks.onSolved(playerMoves.slice(), attempts);
          }
          return;
        }
        var reply = puzzle.moves[step];
        step += 1;
        setTimeout(function () {
          if (chess) {
            chess.move({ from: reply.slice(0, 2), to: reply.slice(2, 4),
                         promotion: reply[4] || undefined });
          }
          board.setFen(chess ? chess.fen() : puzzle.fen,
            { from: reply.slice(0, 2), to: reply.slice(2, 4) });
        }, 350);
        board.setFen(chess ? chess.fen() : puzzle.fen,
          { from: uci.slice(0, 2), to: uci.slice(2, 4) });
      }
    });
    return board;
  }

  /* ---------------- central ---------------- */
  var overlay = null;
  var bodyEl = null;
  var currentTab = 'hoje';
  var tabData = {};
  var timers = [];

  function later(fn, ms) {
    var id = setInterval(fn, ms);
    timers.push(id);
    return id;
  }
  function clearTimers() {
    timers.forEach(clearInterval);
    timers = [];
  }
  function card(title, iconName, description, extraClass, id) {
    return '<section class="imr-card' +
      (extraClass ? ' ' + extraClass : '') + '"' +
      (id ? ' id="' + id + '"' : '') + '><h3>' +
      icon(ICONS[iconName] || '') +
      esc(L(title)) + '</h3>' +
      (description ? '<p>' + esc(L(description)) + '</p>' : '');
  }
  function statusHtml(id) {
    return '<div class="imr-status" id="' + id + '" role="status"></div>';
  }
  function setStatus(id, message, isError) {
    var el = document.getElementById(id);
    if (!el) return;
    el.textContent = message || '';
    el.classList.toggle('erro', !!isError);
  }
  function openGame(gameId, options) {
    options = options || {};
    if (typeof window.__capybaraOpenGame === 'function') {
      close();
      window.__capybaraOpenGame(gameId, options);
      return;
    }
    try {
      window.dispatchEvent(new CustomEvent('capybara:open-game', {
        detail: { gameId: gameId, join: !!options.join }
      }));
    } catch (e) { /* segue para a reserva */ }
    if (options.join) {
      window.location.href = '/?join=' + encodeURIComponent(gameId);
    } else {
      /* Reserva: recarregar retoma a partida ativa mais recente,
         que é a que acabou de ser criada. */
      window.location.reload();
    }
  }

  function buildOverlay() {
    if (overlay) return;
    overlay = document.createElement('div');
    overlay.className = 'imr-overlay';
    overlay.hidden = true;
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', L('Meu xadrez'));
    overlay.innerHTML =
      '<div class="imr-head"><h2>' + esc(L('Meu xadrez')) +
      '<small>' + esc(L('O desafio de hoje, seus desafios e o seu progresso — no seu ritmo.')) +
      '</small></h2>' +
      '<button type="button" class="imr-close" id="imr-close" aria-label="' +
      esc(L('Fechar')) + '">' + icon('M6 6l12 12M18 6 6 18') +
      '</button></div>' +
      '<div class="imr-tabs" role="tablist">' +
      ['hoje', 'jogar', 'treinar', 'meu-jogo'].map(function (tab) {
        var label = { 'hoje': 'Hoje', 'jogar': 'Desafios',
                      'treinar': 'Treinar',
                      'meu-jogo': 'Meu progresso' }[tab];
        var tabIcon = { 'hoje': 'hoje', 'jogar': 'desafios',
                        'treinar': 'treinar',
                        'meu-jogo': 'progresso' }[tab];
        return '<button type="button" role="tab" class="imr-tab" ' +
          'data-tab="' + tab + '" aria-selected="false">' +
          icon(ICONS[tabIcon]) + '<span>' + esc(L(label)) +
          '</span></button>';
      }).join('') + '</div>' +
      '<div class="imr-body" id="imr-body"></div>';
    document.body.appendChild(overlay);
    bodyEl = overlay.querySelector('#imr-body');
    overlay.querySelector('#imr-close').addEventListener('click', close);
    overlay.querySelectorAll('.imr-tab').forEach(function (btn) {
      btn.addEventListener('click', function () {
        showTab(btn.dataset.tab);
      });
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && overlay && !overlay.hidden) close();
    });
  }
  function open(tab) {
    buildOverlay();
    overlay.hidden = false;
    document.body.style.overflow = 'hidden';
    return showTab(tab || currentTab || 'hoje', true);
  }
  /* Volta 1 (juiz UX): atalho pos-partida aguarda a pintura real da
     aba (fetch + paint), sem setTimeout fixo que desistia em rede
     lenta, e rola ate o alvo gerado. */
  function scrollToEl(el) {
    if (!el || !el.scrollIntoView) return;
    var reduced = window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    el.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth',
                        block: 'start' });
  }
  function afterPaint(fn) {
    if (window.requestAnimationFrame) {
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(fn);
      });
    } else { fn(); }
  }
  function close() {
    if (!overlay) return;
    overlay.hidden = true;
    document.body.style.overflow = '';
    clearTimers();
  }
  function showTab(tab, force) {
    currentTab = tab;
    clearTimers();
    overlay.querySelectorAll('.imr-tab').forEach(function (btn) {
      btn.setAttribute('aria-selected',
        btn.dataset.tab === tab ? 'true' : 'false');
    });
    bodyEl.scrollTop = 0;
    if (tab === 'hoje') return renderHoje(force);
    if (tab === 'meu-jogo') return renderMeuJogo(force);
    if (tab === 'treinar') return renderTreinar(force);
    return renderJogar(force);
  }
  function loading() {
    bodyEl.innerHTML = '<div class="imr-vazio">' +
      esc(L('Carregando...')) + '</div>';
  }
  function loadError(error) {
    bodyEl.innerHTML = '<div class="imr-vazio">' + esc(error.message) +
      '<br><br><button type="button" class="imr-btn secondary" ' +
      'id="imr-retry">' + esc(L('Tentar de novo')) + '</button></div>';
    var btn = document.getElementById('imr-retry');
    if (btn) btn.addEventListener('click', function () {
      showTab(currentTab, true);
    });
  }
  function offlineNote(offline) {
    return offline ? '<div class="imr-vazio" style="margin-bottom:.9rem">' +
      esc(L('Sem conexão: mostrando o último estado conhecido.')) +
      '</div>' : '';
  }

  /* ---------------- Hoje ---------------- */
  function renderHoje(force) {
    if (!force && tabData.hoje) {
      paintHoje(tabData.hoje);
      return Promise.resolve(true);
    }
    loading();
    return apiCached('/imersao/hoje', 'hoje')
      .then(function (result) {
        tabData.hoje = result;
        if (currentTab !== 'hoje') return false;
        paintHoje(result);
        return true;
      }).catch(function (error) {
        if (currentTab === 'hoje') loadError(error);
        return false;
      });
  }
  function paintHoje(result) {
    var d = result.dados;
    var diario = d.diario || {};
    var meta = d.meta || {};
    var rel = d.relatorio || {};
    var html = offlineNote(result.offline);
    /* 3. Problema do dia */
    html += card('Problema do dia', 'diario',
      'O mesmo problema para todo mundo hoje. Acerte para manter a sequência.',
      'imr-hero') +
      '<div class="imr-numeros">' +
      '<div class="imr-num"><strong>' + (diario.sequencia || 0) +
      '</strong><small>' + esc(L('dias seguidos')) + '</small></div>' +
      '<div class="imr-num"><strong>' +
      esc(diario.problema ? diario.problema.tema_nome : '-') +
      '</strong><small>' + esc(L('tema de hoje')) + '</small></div>' +
      '<div class="imr-num"><strong>' +
      (diario.resolvido_hoje ? esc(L('Feito')) : esc(L('Pendente'))) +
      '</strong><small>' + esc(L('problema de hoje')) + '</small></div>' +
      '</div><div id="imr-diario-board"></div>' + statusHtml('imr-diario-status') +
      '<div class="imr-row">' +
      (diario.resolvido_hoje
        ? '<button type="button" class="imr-btn secondary" id="imr-diario-share">' +
          esc(L('Compartilhar sem spoiler')) + '</button>'
        : '<button type="button" class="imr-btn" id="imr-diario-start">' +
          esc(L('Resolver o problema de hoje')) + '</button>') +
      '</div></section>';
    /* 9. Meta semanal */
    html += card('Meta da semana', 'meta',
      'Você escolhe a meta. Trocar no meio da semana zera o progresso da nova.') +
      (meta.atual
        ? '<p><strong style="color:#f6f0df">' + esc(L(meta.atual.nome)) +
          '</strong> — ' + meta.atual.progresso + '/' + meta.atual.alvo +
          (meta.atual.cumprida
            ? ' <span class="imr-badge">' + esc(L('Meta cumprida')) +
              '</span>' : '') + '</p>' +
          '<div class="imr-barra"><i style="width:' +
          Math.min(100, Math.round(100 * meta.atual.progresso /
            Math.max(1, meta.atual.alvo))) + '%"></i></div>'
        : '<p>' + esc(L('Nenhuma meta escolhida nesta semana.')) + '</p>') +
      '<label class="imr-label" for="imr-meta-select">' +
      esc(L('Escolher meta')) + '</label>' +
      '<select class="imr-select" id="imr-meta-select">' +
      (meta.opcoes || []).map(function (o) {
        return '<option value="' + esc(o.id) + '"' +
          (meta.atual && meta.atual.id === o.id ? ' selected' : '') +
          '>' + esc(L(o.nome)) + '</option>';
      }).join('') + '</select>' +
      '<button type="button" class="imr-btn secondary" id="imr-meta-save">' +
      esc(L('Valer esta meta')) + '</button>' +
      statusHtml('imr-meta-status') + '</section>';
    /* 8. Calendário */
    var cal = d.calendario || {};
    html += card('Sua constância', 'calendario',
      'Partidas e problemas novos por dia (horário de Brasília).') +
      '<div class="imr-numeros">' +
      '<div class="imr-num"><strong>' + (cal.sequencia_atividade || 0) +
      '</strong><small>' + esc(L('dias seguidos ativo')) + '</small></div>' +
      '<div class="imr-num"><strong>' + (cal.dias_ativos || 0) +
      '</strong><small>' + esc(L('dias ativos no período')) + '</small></div>' +
      '<div class="imr-num"><strong>' + (d.corrida_recorde || 0) +
      '</strong><small>' + esc(L('recorde na corrida')) + '</small></div>' +
      '</div><div class="imr-cal" aria-hidden="true">' +
      (cal.grade || []).map(function (col) {
        return '<div class="imr-cal-col">' + col.map(function (day) {
          var level = day.n === 0 ? 0 : day.n === 1 ? 1 : day.n <= 3 ? 2
            : day.n <= 6 ? 3 : 4;
          return '<div class="imr-cal-dia n' + level +
            (day.futuro ? ' futuro' : '') + '" title="' + day.dia +
            ': ' + day.n + '"></div>';
        }).join('') + '</div>';
      }).join('') + '</div></section>';
    /* Resumo do Camargo */
    html += card('Resumo do Super GM Camargo', 'relatorio',
      'Resumo dos últimos 7 dias, só com o que os seus dados mostram.') +
      relatorioHtml(rel) +
      ((d.historico_relatorios || []).length
        ? '<p><strong style="color:#f6f0df">' +
          esc(L('Semanas anteriores')) + '</strong></p><ul class="imr-lista">' +
          d.historico_relatorios.map(function (h) {
            return '<li class="imr-item"><div class="imr-grow"><strong>' +
              esc(h.semana) + '</strong><small>' +
              TF('{n} partidas, {v} vitórias', { n: h.partidas,
                v: h.vitorias }) + '</small></div></li>';
          }).join('') + '</ul>'
        : '') + '</section>';
    bodyEl.innerHTML = html;
    wireHoje(d);
  }
  function relatorioHtml(rel) {
    if (!rel || !rel.partidas) {
      return '<p>' + esc(L('Sem partidas nos últimos 7 dias. Volte a jogar que eu preparo seu resumo.')) +
        '</p>' + temaFracoHtml(rel);
    }
    var elogio = rel.vitorias > 0
      ? TF('Você venceu {n} partida(s) no período. Continue assim.',
           { n: rel.vitorias })
      : L('Sem vitória no período, mas jogar é o primeiro passo.');
    return '<div class="imr-numeros">' +
      '<div class="imr-num"><strong>' + rel.partidas +
      '</strong><small>' + esc(L('partidas')) + '</small></div>' +
      '<div class="imr-num"><strong>' + rel.vitorias + 'V ' +
      rel.empates + 'E ' + rel.derrotas + 'D</strong><small>' +
      esc(L('resultado')) + '</small></div>' +
      '<div class="imr-num"><strong>' +
      (rel.rating_delta > 0 ? '+' : '') + rel.rating_delta +
      '</strong><small>' + esc(L('variação de rating')) + '</small></div>' +
      '</div><p>' + esc(elogio) +
      (rel.precisao_media != null
        ? ' ' + TF('Precisão média das análises: {n}%.',
                   { n: rel.precisao_media }) : '') + '</p>' +
      temaFracoHtml(rel);
  }
  function temaFracoHtml(rel) {
    if (!rel || !rel.tema_mais_fraco) return '';
    return '<p>' + TF('Tema de Estudos com menos problemas resolvidos: {tema} ({n}).',
      { tema: L(rel.tema_mais_fraco.nome),
        n: rel.tema_mais_fraco.resolvidos }) + '</p>' +
      '<button type="button" class="imr-btn secondary" id="imr-rel-treinar">' +
      esc(L('Treinar esse tema')) + '</button>';
  }
  function wireHoje(d) {
    var start = document.getElementById('imr-diario-start');
    if (start) {
      start.addEventListener('click', function () {
        start.disabled = true;
        Promise.all([loadPuzzles()]).then(function (all) {
          var puzzle = all[0].filter(function (p) {
            return p.id === d.diario.problema.id;
          })[0];
          if (!puzzle) throw new Error(L('Problema indisponível agora.'));
          setStatus('imr-diario-status',
            TF('Tema: {tema}. Sua vez.', { tema: L(d.diario.problema.tema_nome) }));
          startPuzzle(document.getElementById('imr-diario-board'), puzzle, {
            onWrong: function () {
              setStatus('imr-diario-status',
                L('Não é esse. Tente de novo.'), true);
            },
            onSolved: function (moves, attempts) {
              api('/imersao/diario/resolver', { method: 'POST',
                body: { moves: moves, attempts: attempts } })
                .then(function () {
                  tabData.hoje = null;
                  renderHoje(true);
                }).catch(function (error) {
                  setStatus('imr-diario-status', error.message, true);
                });
            }
          });
        }).catch(function (error) {
          start.disabled = false;
          setStatus('imr-diario-status', error.message, true);
        });
      });
    }
    var share = document.getElementById('imr-diario-share');
    if (share) {
      share.addEventListener('click', function () {
        var attempts = d.diario.tentativas_hoje || 1;
        var grid = '';
        for (var i = 1; i < attempts; i++) grid += '□';
        grid += '■';
        var text = TF('Problema do dia do Capybara Chess: resolvi em {n} tentativa(s). Sequência: {s} dia(s).',
          { n: attempts, s: d.diario.sequencia }) + '\n' + grid + '\n' +
          window.location.origin;
        shareText(text, 'imr-diario-status');
      });
    }
    var metaSave = document.getElementById('imr-meta-save');
    if (metaSave) {
      metaSave.addEventListener('click', function () {
        var select = document.getElementById('imr-meta-select');
        api('/imersao/meta', { method: 'POST',
          body: { goal_key: select.value } }).then(function () {
          tabData.hoje = null;
          renderHoje(true);
        }).catch(function (error) {
          setStatus('imr-meta-status', error.message, true);
        });
      });
    }
    var treinar = document.getElementById('imr-rel-treinar');
    if (treinar) {
      treinar.addEventListener('click', function () {
        if (window.CapybaraStudies && window.CapybaraStudies.open) {
          close();
          window.CapybaraStudies.open();
        } else {
          showTab('treinar', true);
        }
      });
    }
  }
  function shareText(text, statusId) {
    if (navigator.share) {
      navigator.share({ text: text }).catch(function () {});
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        setStatus(statusId, L('Texto copiado. Cole no WhatsApp.'));
      }).catch(function () {
        setStatus(statusId, text);
      });
    } else {
      setStatus(statusId, text);
    }
  }

  /* ---------------- Meu progresso ---------------- */
  function renderMeuJogo(force) {
    if (!force && tabData.meuJogo) {
      paintMeuJogo(tabData.meuJogo);
      return Promise.resolve(true);
    }
    loading();
    return apiCached('/imersao/meu-jogo', 'meu-jogo')
      .then(function (result) {
        tabData.meuJogo = result;
        if (currentTab !== 'meu-jogo') return false;
        paintMeuJogo(result);
        return true;
      }).catch(function (error) {
        if (currentTab === 'meu-jogo') loadError(error);
        return false;
      });
  }
  function resultadoLabel(result) {
    return { win: L('Vitória'), draw: L('Empate'),
             loss: L('Derrota') }[result] || '-';
  }
  function paintMeuJogo(result) {
    var d = result.dados;
    var html = offlineNote(result.offline);
    /* Gráfico de rating */
    html += card('Evolução do rating', 'grafico',
      'Últimos pontos registrados de cada rating. A curva começa onde há dado.') +
      ((d.rating || []).length
        ? '<label class="imr-label" for="imr-rating-select">' +
          esc(L('Rating')) + '</label>' +
          '<select class="imr-select" id="imr-rating-select">' +
          d.rating.map(function (s, i) {
            return '<option value="' + i + '">' + esc(L(s.rotulo)) +
              ' — ' + s.atual + '</option>';
          }).join('') + '</select><div id="imr-rating-chart"></div>'
        : '<div class="imr-vazio">' +
          esc(L('Ainda sem partida valendo rating registrada.')) +
          '</div>') + '</section>';
    /* Seus números (inclui abertura mais jogada) */
    var st = d.estatisticas || {};
    html += card('Seus números', 'stats',
      'Só suas, só partidas de verdade.') +
      (st.partidas
        ? (st.amostra_pequena
            ? '<p>' + esc(L('Poucas partidas ainda: os números vão ficar mais confiáveis com o tempo.')) + '</p>' : '') +
          '<table class="imr-tabela"><tr><th></th><th>V</th><th>E</th><th>D</th></tr>' +
          '<tr><td>' + esc(L('De brancas')) + '</td><td>' +
          st.por_cor.white.v + '</td><td>' + st.por_cor.white.e +
          '</td><td>' + st.por_cor.white.d + '</td></tr>' +
          '<tr><td>' + esc(L('De pretas')) + '</td><td>' +
          st.por_cor.black.v + '</td><td>' + st.por_cor.black.e +
          '</td><td>' + st.por_cor.black.d + '</td></tr>' +
          Object.keys(st.por_ritmo || {}).map(function (mode) {
            var m = st.por_ritmo[mode];
            return '<tr><td>' + esc(mode) + '</td><td>' + m.v +
              '</td><td>' + m.e + '</td><td>' + m.d + '</td></tr>';
          }).join('') + '</table>' +
          (st.precisao_media != null
            ? '<p>' + TF('Precisão média: {n}% em {q} análise(s).',
                { n: st.precisao_media, q: st.analises_contadas }) + '</p>'
            : '<p>' + esc(L('Analise uma partida para ver sua precisão média.')) + '</p>') +
          ((st.aberturas || []).length
            ? '<p><strong style="color:#f6f0df">' +
              esc(L('Aberturas mais jogadas')) + '</strong></p>' +
              '<ul class="imr-lista">' + st.aberturas.map(function (a) {
                return '<li class="imr-item"><div class="imr-grow">' +
                  '<strong>' + esc(a.nome) + '</strong><small>' +
                  TF('{v}V {e}E {d}D', { v: a.v, e: a.e, d: a.d }) +
                  '</small></div></li>';
              }).join('') + '</ul>'
            : '')
        : '<div class="imr-vazio">' +
          esc(L('Sem partidas encerradas ainda.')) + '</div>') +
      '</section>';
    /* Rivalidades */
    html += card('Suas rivalidades', 'rival',
      'Seu histórico contra cada bot e amigo. Partida de treino não conta.') +
      ((d.rivalidades || []).length
        ? '<ul class="imr-lista">' + d.rivalidades.map(function (r, i) {
            return '<li class="imr-item"><div class="imr-grow"><strong>' +
              esc(r.nome) + '</strong><small>' +
              TF('{v}V {e}E {d}D', { v: r.vitorias, e: r.empates,
                d: r.derrotas }) +
              (r.ultima_vitoria
                ? ' · ' + TF('última vitória em {data}',
                              { data: r.ultima_vitoria }) : '') +
              '</small></div>' +
              '<button type="button" class="imr-btn secondary" ' +
              'data-revanche="' + i + '">' + esc(L('Revanche')) +
              '</button></li>';
          }).join('') + '</ul>'
        : '<div class="imr-vazio">' +
          esc(L('Jogue contra um bot ou amigo para começar uma rivalidade.')) +
          '</div>') + statusHtml('imr-rival-status') + '</section>';
    /* Recentes: quiz, cartão, posição (atalhos das funções 5, 12, 17) */
    html += card('Partidas recentes', 'relatorio',
      'Reveja onde errou, gere o cartão da posição ou jogue dali.') +
      ((d.recentes || []).length
        ? '<ul class="imr-lista">' + d.recentes.map(function (g, i) {
            return '<li class="imr-item"><div class="imr-grow"><strong>' +
              esc(g.adversario) + ' — ' + esc(resultadoLabel(g.resultado)) +
              '</strong><small>' + esc(g.data) + ' · ' + esc(g.ritmo) +
              (g.abertura ? ' · ' + esc(g.abertura) : '') +
              (g.treino ? ' · ' + esc(L('treino')) : '') +
              '</small></div>' +
              '<button type="button" class="imr-btn ghost" data-quiz="' +
              i + '">' + esc(L('Onde errei')) + '</button>' +
              '<button type="button" class="imr-btn ghost" data-cartao="' +
              i + '">' + esc(L('Cartão')) + '</button></li>';
          }).join('') + '</ul>'
        : '<div class="imr-vazio">' +
          esc(L('Nenhuma partida encerrada ainda.')) + '</div>') +
      '<div id="imr-quiz-area"></div><div id="imr-cartao-area"></div>' +
      '</section>';
    bodyEl.innerHTML = html;
    wireMeuJogo(d);
  }
  function drawRatingChart(serie) {
    var holder = document.getElementById('imr-rating-chart');
    if (!holder || !serie || !serie.pontos.length) return;
    var points = serie.pontos;
    var min = Math.min.apply(null, points.map(function (p) {
      return p.rating;
    }));
    var max = Math.max.apply(null, points.map(function (p) {
      return p.rating;
    }));
    if (max - min < 50) { max += 25; min -= 25; }
    var width = 640, height = 220, pad = 34;
    function x(i) {
      return pad + (width - pad * 2) *
        (points.length === 1 ? 0.5 : i / (points.length - 1));
    }
    function y(v) {
      return height - pad - (height - pad * 2) * (v - min) / (max - min);
    }
    var line = points.map(function (p, i) {
      return x(i).toFixed(1) + ',' + y(p.rating).toFixed(1);
    }).join(' ');
    var record = points.reduce(function (best, p, i) {
      return p.rating > points[best].rating ? i : best;
    }, 0);
    holder.innerHTML =
      '<svg class="imr-grafico" viewBox="0 0 ' + width + ' ' + height +
      '" role="img" aria-label="' + esc(L('Gráfico de rating')) + '">' +
      '<polyline fill="none" stroke="#e8ae3e" stroke-width="3" points="' +
      line + '"/>' +
      '<circle cx="' + x(record) + '" cy="' + y(points[record].rating) +
      '" r="6" fill="#7fb069"/>' +
      '<text x="' + x(record) + '" y="' + (y(points[record].rating) - 12) +
      '" fill="#f6f0df" font-size="15" text-anchor="middle">' +
      esc(L('recorde')) + ' ' + points[record].rating + '</text>' +
      '<text x="' + pad + '" y="' + (height - 8) +
      '" fill="#9db3a8" font-size="13">' + esc(points[0].dia) + '</text>' +
      '<text x="' + (width - pad) + '" y="' + (height - 8) +
      '" fill="#9db3a8" font-size="13" text-anchor="end">' +
      esc(points[points.length - 1].dia) + '</text></svg>';
  }
  function wireMeuJogo(d) {
    bodyEl.querySelectorAll('[data-revanche]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var rival = d.rivalidades[Number(btn.dataset.revanche)];
        if (rival.tipo === 'bot' && rival.bot_number) {
          btn.disabled = true;
          api('/game/create', { method: 'POST', body: {
            mode: 'bot', bot_number: rival.bot_number,
            bot_rating: rival.bot_rating || 500, color: 'random',
            time_control: '180,2', rated: true } })
            .then(function (game) { openGame(game.game_id); })
            .catch(function (error) {
              btn.disabled = false;
              setStatus('imr-rival-status', error.message, true);
            });
        } else {
          showTab('jogar', true).then(function () {
            if (currentTab !== 'jogar') return;
            var input = document.getElementById('imr-serie-oponente');
            if (input) {
              input.value = rival.nome;
              afterPaint(function () { scrollToEl(input); });
            }
          });
        }
      });
    });
    var select = document.getElementById('imr-rating-select');
    if (select) {
      drawRatingChart(d.rating[0]);
      select.addEventListener('change', function () {
        drawRatingChart(d.rating[Number(select.value)]);
      });
    }
    var aberturaBtn = document.getElementById('imr-abertura-btn');
    if (aberturaBtn) {
      aberturaBtn.addEventListener('click', function () {
        var moves = document.getElementById('imr-abertura-input').value
          .trim().split(/\s+/).filter(Boolean);
        api('/imersao/abertura', { method: 'POST', body: { moves: moves } })
          .then(function (info) {
            setStatus('imr-abertura-status', aberturaTexto(info));
          }).catch(function (error) {
            setStatus('imr-abertura-status', error.message, true);
          });
      });
    }
    bodyEl.querySelectorAll('[data-quiz]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var game = d.recentes[Number(btn.dataset.quiz)];
        startQuiz(game.game_id,
          document.getElementById('imr-quiz-area'));
      });
    });
    bodyEl.querySelectorAll('[data-cartao]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var game = d.recentes[Number(btn.dataset.cartao)];
        renderCartao(document.getElementById('imr-cartao-area'), {
          fen: game.fen_final,
          titulo: game.adversario + ' — ' + resultadoLabel(game.resultado),
          subtitulo: game.abertura || ''
        });
      });
    });
  }
  function aberturaTexto(info) {
    if (!info || !info.abertura) {
      return L('Abertura não reconhecida no livro. Sem chute: jogue mais lances de teoria.');
    }
    var text = (info.abertura.eco ? info.abertura.eco + ' · ' : '') +
      info.abertura.nome + '.';
    if (info.saiu_do_livro_no_lance) {
      text += ' ' + TF('Saiu do livro no meio-lance {n}.',
        { n: info.saiu_do_livro_no_lance });
    } else {
      text += ' ' + L('Ainda no livro.');
    }
    return text;
  }

  /* ---------------- Treinar ---------------- */
  function renderTreinar(force) {
    if (!force && tabData.treino) {
      paintTreinar(tabData.treino);
      return Promise.resolve(true);
    }
    loading();
    return apiCached('/imersao/treino', 'treino')
      .then(function (result) {
        tabData.treino = result;
        if (currentTab !== 'treinar') return false;
        paintTreinar(result);
        return true;
      }).catch(function (error) {
        if (currentTab === 'treinar') loadError(error);
        return false;
      });
  }
  function botsOptions(bots, selected) {
    return (bots || []).map(function (b) {
      return '<option value="' + b.numero + '"' +
        (b.numero === selected ? ' selected' : '') + '>' + esc(b.nome) +
        ' (' + b.rating + ')</option>';
    }).join('');
  }
  function paintTreinar(result) {
    var d = result.dados;
    var html = offlineNote(result.offline);
    /* 4. Corrida de problemas */
    html += card('Corrida de problemas: 3 minutos', 'corrida',
      'Resolva o máximo que conseguir. Acertou, fica mais difícil; errou, alivia. Sem moeda: vale o recorde.',
      'imr-hero') +
      '<p>' + TF('Seu recorde: {n} problema(s).',
        { n: d.corrida_recorde || 0 }) + '</p>' +
      '<div id="imr-corrida-area"></div>' +
      statusHtml('imr-corrida-status') +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn" id="imr-corrida-start">' +
      esc(L('Começar a corrida')) + '</button></div></section>';
    /* 5. Onde eu errei */
    html += card('Onde eu errei?', 'quiz',
      'O Super GM Camargo mostra até 3 momentos críticos da sua partida e pede o lance certo antes de revelar.',
      '', 'imr-quiz-card') +
      ((d.recentes || []).length
        ? '<label class="imr-label" for="imr-quiz-select">' +
          esc(L('Partida')) + '</label>' +
          '<select class="imr-select" id="imr-quiz-select">' +
          d.recentes.map(function (g) {
            return '<option value="' + esc(g.game_id) + '">' +
              esc(g.adversario) + ' — ' + esc(resultadoLabel(g.resultado)) +
              ' (' + esc(g.data) + ')</option>';
          }).join('') + '</select>' +
          '<button type="button" class="imr-btn secondary" id="imr-quiz-start">' +
          esc(L('Começar o quiz')) + '</button>' +
          '<div id="imr-quiz-area2"></div>'
        : '<div class="imr-vazio">' +
          esc(L('Termine uma partida para o quiz aparecer.')) + '</div>') +
      '</section>';
    /* 12. Jogar esta posição */
    html += card('Jogar esta posição', 'posicao',
      'Cole o código da posição (FEN) e jogue dali contra o bot ou mande o link para um amigo. Treino amistoso: sem rating, moeda, missão ou selo.',
      '', 'imr-pos-card') +
      '<label class="imr-label" for="imr-pos-fen">' +
      esc(L('Código da posição (FEN)')) + '</label>' +
      '<input class="imr-input" id="imr-pos-fen" autocomplete="off" ' +
      'placeholder="rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2">' +
      '<div class="imr-row">' +
      '<select class="imr-select" id="imr-pos-cor" aria-label="' +
      esc(L('Sua cor')) + '"><option value="white">' + esc(L('Brancas')) +
      '</option><option value="black">' + esc(L('Pretas')) + '</option></select>' +
      '<select class="imr-select" id="imr-pos-forca" aria-label="' +
      esc(L('Força do bot')) + '">' +
      [800, 1200, 1500, 1800, 2200].map(function (r) {
        return '<option value="' + r + '"' + (r === 1500 ? ' selected' : '') +
          '>Bot ' + r + '</option>';
      }).join('') + '</select></div>' +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn secondary" id="imr-pos-bot">' +
      esc(L('Jogar contra o bot')) + '</button>' +
      '<button type="button" class="imr-btn ghost" id="imr-pos-amigo">' +
      esc(L('Link para amigo')) + '</button></div>' +
      statusHtml('imr-pos-status') + '</section>';
    /* 13. Finais */
    html += card('Finais essenciais', 'final',
      'Cenários curtos contra o bot, com objetivo escrito. Treino amistoso.') +
      '<ul class="imr-lista">' + (d.finais || []).map(function (f, i) {
        return '<li class="imr-item"><div class="imr-grow"><strong>' +
          esc(L(f.nome)) + '</strong><small>' +
          esc(L(f.objetivo === 'vencer' ? 'Objetivo: vença'
                                        : 'Objetivo: segure o empate')) +
          ' · Bot ' + f.bot_rating + ' · ' + esc(L(f.dica)) +
          '</small></div>' +
          (f.feito ? '<span class="imr-badge">' + esc(L('Feito')) +
            '</span>' : '') +
          '<button type="button" class="imr-btn secondary" data-final="' +
          i + '">' + esc(L('Jogar')) + '</button></li>';
      }).join('') + '</ul>' + statusHtml('imr-final-status') + '</section>';
    /* 14. Vantagem de peça */
    html += card('Comece ganhando', 'vantagem',
      'Vantagem de peça: comece sem dama, torre ou cavalo — ou dê a vantagem. Amistoso sempre, marcado como treino.') +
      '<div class="imr-row">' +
      '<select class="imr-select" id="imr-vant-peca" aria-label="' +
      esc(L('Peça')) + '"><option value="dama">' + esc(L('Sem dama')) +
      '</option><option value="torre">' + esc(L('Sem uma torre')) +
      '</option><option value="cavalo">' + esc(L('Sem um cavalo')) +
      '</option></select>' +
      '<select class="imr-select" id="imr-vant-quem" aria-label="' +
      esc(L('Quem fica sem a peça')) + '"><option value="oponente">' +
      esc(L('O adversário')) + '</option><option value="voce">' +
      esc(L('Você')) + '</option></select></div>' +
      '<div class="imr-row">' +
      '<select class="imr-select" id="imr-vant-cor" aria-label="' +
      esc(L('Sua cor')) + '"><option value="white">' + esc(L('Brancas')) +
      '</option><option value="black">' + esc(L('Pretas')) + '</option></select>' +
      '<select class="imr-select" id="imr-vant-forca" aria-label="' +
      esc(L('Força do bot')) + '">' +
      [800, 1200, 1500, 1800, 2200].map(function (r) {
        return '<option value="' + r + '"' + (r === 1500 ? ' selected' : '') +
          '>Bot ' + r + '</option>';
      }).join('') + '</select></div>' +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn secondary" id="imr-vant-bot">' +
      esc(L('Contra o bot')) + '</button>' +
      '<button type="button" class="imr-btn ghost" id="imr-vant-amigo">' +
      esc(L('Link para amigo')) + '</button></div>' +
      statusHtml('imr-vant-status') + '</section>';
    /* 15. Repertório */
    html += card('Suas aberturas', 'repertorio',
      'Repertório de gambitos: escolha uma linha de gambito. O bot segue o livro enquanto você seguir; desviou, ele joga normal e aponta onde foi.') +
      '<div id="imr-repertorio-ativo"></div>' +
      '<ul class="imr-lista">' + (d.repertorio || []).map(function (r, i) {
        return '<li class="imr-item"><div class="imr-grow"><strong>' +
          esc(L(r.nome)) + '</strong><small>' +
          esc(L(r.cor === 'white' ? 'Você de brancas' : 'Você de pretas')) +
          ' · ' + esc(L(r.plano)) + '</small></div>' +
          '<button type="button" class="imr-btn secondary" data-linha="' +
          i + '">' + esc(L('Jogar a linha')) + '</button></li>';
      }).join('') + '</ul>' + statusHtml('imr-repertorio-status') +
      '</section>';
    /* Que abertura é essa? (veio de Meu progresso na Beta 351:
       é treino/consulta, não número do jogador) */
    html += card('Que abertura é essa?', 'abertura',
      'Reconhecida pela posição no livro de aberturas, com o lance em que saiu do livro.') +
      '<label class="imr-label" for="imr-abertura-input">' +
      esc(L('Lances em UCI, separados por espaço')) + '</label>' +
      '<input class="imr-input" id="imr-abertura-input" ' +
      'placeholder="e2e4 c7c5 g1f3 d7d6" autocomplete="off">' +
      '<button type="button" class="imr-btn secondary" id="imr-abertura-btn">' +
      esc(L('Identificar abertura')) + '</button>' +
      statusHtml('imr-abertura-status') + '</section>';
    /* Rever partida de fora (PGN) */
    html += card('Rever partida de fora', 'importar',
      'Cole o PGN do clube ou de outro app e reveja aqui. Importado é treino: nunca vira rating, moeda, missão ou selo.') +
      '<label class="imr-label" for="imr-pgn">' +
      esc(L('Partida no formato PGN (padrão de arquivo)')) + '</label>' +
      '<textarea class="imr-textarea" id="imr-pgn" ' +
      'placeholder="1. e4 e5 2. Nf3 Nc6 3. Bb5 a6"></textarea>' +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn secondary" id="imr-pgn-importar">' +
      esc(L('Importar e rever')) + '</button>' +
      '<button type="button" class="imr-btn ghost" id="imr-exportar">' +
      esc(L('Exportar minhas partidas do mês')) + '</button></div>' +
      '<div id="imr-importado-area"></div>' +
      statusHtml('imr-pgn-status') + '</section>';
    bodyEl.innerHTML = html;
    wireTreinar(d);
  }

  function wireTreinar(d) {
    var corridaBtn = document.getElementById('imr-corrida-start');
    if (corridaBtn) {
      corridaBtn.addEventListener('click', function () {
        corridaBtn.disabled = true;
        startRace(document.getElementById('imr-corrida-area'),
          d.corrida_recorde || 0, function () {
            corridaBtn.disabled = false;
            tabData.treino = null;
          });
      });
    }
    var quizBtn = document.getElementById('imr-quiz-start');
    if (quizBtn) {
      quizBtn.addEventListener('click', function () {
        var select = document.getElementById('imr-quiz-select');
        startQuiz(select.value, document.getElementById('imr-quiz-area2'));
      });
    }
    function posicao(modo) {
      var fen = document.getElementById('imr-pos-fen').value.trim();
      if (!fen) {
        setStatus('imr-pos-status', L('Cole um FEN primeiro.'), true);
        return;
      }
      api('/imersao/posicao', { method: 'POST', body: {
        fen: fen, modo: modo,
        color: document.getElementById('imr-pos-cor').value,
        bot_rating: Number(document.getElementById('imr-pos-forca').value)
      } }).then(function (game) {
        if (modo === 'amigo') {
          shareText(window.location.origin + game.join_path,
            'imr-pos-status');
          setStatus('imr-pos-status',
            L('Link criado. Envie para o amigo e aguarde ele entrar.'));
        } else {
          openGame(game.game_id);
        }
      }).catch(function (error) {
        setStatus('imr-pos-status', error.message, true);
      });
    }
    var posBot = document.getElementById('imr-pos-bot');
    if (posBot) posBot.addEventListener('click', function () {
      posicao('bot');
    });
    var posAmigo = document.getElementById('imr-pos-amigo');
    if (posAmigo) posAmigo.addEventListener('click', function () {
      posicao('amigo');
    });
    bodyEl.querySelectorAll('[data-final]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var final = d.finais[Number(btn.dataset.final)];
        btn.disabled = true;
        api('/imersao/final/' + encodeURIComponent(final.id) + '/comecar',
          { method: 'POST', body: {} }).then(function (game) {
          try {
            localStorage.setItem('capybara-imersao-final-pendente',
              game.game_id);
          } catch (e) { /* sem storage */ }
          openGame(game.game_id);
        }).catch(function (error) {
          btn.disabled = false;
          setStatus('imr-final-status', error.message, true);
        });
      });
    });
    function vantagem(alvo) {
      api('/imersao/vantagem', { method: 'POST', body: {
        piece: document.getElementById('imr-vant-peca').value,
        sem_peca: document.getElementById('imr-vant-quem').value,
        alvo: alvo,
        color: document.getElementById('imr-vant-cor').value,
        bot_rating: Number(
          document.getElementById('imr-vant-forca').value)
      } }).then(function (game) {
        if (alvo === 'amigo') {
          shareText(window.location.origin + game.join_path,
            'imr-vant-status');
          setStatus('imr-vant-status',
            L('Link criado com a vantagem. Envie para o amigo.'));
        } else {
          openGame(game.game_id);
        }
      }).catch(function (error) {
        setStatus('imr-vant-status', error.message, true);
      });
    }
    var vantBot = document.getElementById('imr-vant-bot');
    if (vantBot) vantBot.addEventListener('click', function () {
      vantagem('bot');
    });
    var vantAmigo = document.getElementById('imr-vant-amigo');
    if (vantAmigo) vantAmigo.addEventListener('click', function () {
      vantagem('amigo');
    });
    bodyEl.querySelectorAll('[data-linha]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var linha = d.repertorio[Number(btn.dataset.linha)];
        btn.disabled = true;
        api('/imersao/repertorio/comecar', { method: 'POST',
          body: { line_id: linha.id, bot_rating: 1500 } })
          .then(function (data) {
            btn.disabled = false;
            renderSessao(document.getElementById('imr-repertorio-ativo'),
              data.sessao, 'imr-repertorio-status');
            document.getElementById('imr-repertorio-ativo')
              .scrollIntoView({ behavior: 'smooth', block: 'start' });
          }).catch(function (error) {
            btn.disabled = false;
            setStatus('imr-repertorio-status', error.message, true);
          });
      });
    });
    if ((d.sessoes_repertorio || []).length) {
      renderSessao(document.getElementById('imr-repertorio-ativo'),
        d.sessoes_repertorio[0], 'imr-repertorio-status');
    }
    var aberturaBtn = document.getElementById('imr-abertura-btn');
    if (aberturaBtn) {
      aberturaBtn.addEventListener('click', function () {
        var moves = document.getElementById('imr-abertura-input').value
          .trim().split(/\s+/).filter(Boolean);
        api('/imersao/abertura', { method: 'POST', body: { moves: moves } })
          .then(function (info) {
            setStatus('imr-abertura-status', aberturaTexto(info));
          }).catch(function (error) {
            setStatus('imr-abertura-status', error.message, true);
          });
      });
    }
    var importar = document.getElementById('imr-pgn-importar');
    if (importar) {
      importar.addEventListener('click', function () {
        var pgn = document.getElementById('imr-pgn').value;
        api('/imersao/importar', { method: 'POST', body: { pgn: pgn } })
          .then(function (data) {
            setStatus('imr-pgn-status',
              L('Partida importada como treino.'));
            renderReplay(document.getElementById('imr-importado-area'),
              data);
          }).catch(function (error) {
            setStatus('imr-pgn-status', error.message, true);
          });
      });
    }
    var exportar = document.getElementById('imr-exportar');
    if (exportar) {
      exportar.addEventListener('click', function () {
        var now = new Date();
        var mes = now.getFullYear() + '-' +
          String(now.getMonth() + 1).padStart(2, '0');
        window.location.href = '/imersao/exportar?mes=' + mes;
      });
    }
    /* Confere cenário de final pendente ao voltar para o Meu xadrez. */
    try {
      var pending = localStorage.getItem(
        'capybara-imersao-final-pendente');
      if (pending) {
        api('/imersao/final/conferir', { method: 'POST',
          body: { game_id: pending } }).then(function (data) {
          if (data.encerrada) {
            localStorage.removeItem('capybara-imersao-final-pendente');
            setStatus('imr-final-status', data.objetivo_cumprido
              ? TF('Cenário cumprido: {nome}.', { nome: L(data.final) })
              : TF('Cenário não cumprido desta vez: {nome}. Tente de novo.',
                   { nome: L(data.final) }), !data.objetivo_cumprido);
            tabData.treino = null;
          }
        }).catch(function () { /* confere na próxima visita */ });
      }
    } catch (e) { /* sem storage */ }
  }

  /* Corrida: dificuldade sobe no acerto e desce no erro. */
  function startRace(area, record, onDone) {
    loadPuzzles().then(function (puzzles) {
      var order = { mate1: 0, pawn: 1, knight: 2, bishop: 3, queen: 4,
                    king: 5, attack: 6, defense: 7, mate2: 8, mate3: 9 };
      var pool = puzzles.slice().sort(function (a, b) {
        return (order[a.theme] - order[b.theme]) ||
          (a.moves.length - b.moves.length);
      });
      var level = 0;              /* 0..9 faixa de dificuldade */
      var solved = 0;
      var deadline = Date.now() + 180000;
      var used = {};
      area.innerHTML =
        '<div class="imr-numeros">' +
        '<div class="imr-num"><strong id="imr-race-time">3:00</strong>' +
        '<small>' + esc(L('tempo')) + '</small></div>' +
        '<div class="imr-num"><strong id="imr-race-solved">0</strong>' +
        '<small>' + esc(L('resolvidos')) + '</small></div>' +
        '<div class="imr-num"><strong>' + record + '</strong><small>' +
        esc(L('recorde')) + '</small></div></div>' +
        '<div id="imr-race-board"></div>';
      var timer = later(function () {
        var left = Math.max(0, deadline - Date.now());
        var el = document.getElementById('imr-race-time');
        if (el) {
          el.textContent = Math.floor(left / 60000) + ':' +
            String(Math.floor(left / 1000) % 60).padStart(2, '0');
        }
        if (left <= 0) finish();
      }, 250);
      var finished = false;
      function finish() {
        if (finished) return;
        finished = true;
        clearInterval(timer);
        area.innerHTML = '<div class="imr-vazio">' +
          TF('Fim da corrida: {n} problema(s) resolvido(s).',
             { n: solved }) + '</div>';
        api('/imersao/corrida/recorde', { method: 'POST',
          body: { solved: solved } }).then(function (data) {
          setStatus('imr-corrida-status', data.novo_recorde
            ? TF('Novo recorde: {n}.', { n: data.recorde })
            : TF('Recorde segue {n}.', { n: data.recorde }));
        }).catch(function () {
          setStatus('imr-corrida-status',
            L('Sem conexão: recorde não sincronizou agora.'), true);
        });
        if (onDone) onDone();
      }
      function next() {
        if (finished) return;
        var candidates = pool.filter(function (p) {
          return order[p.theme] === level && !used[p.id];
        });
        if (!candidates.length) {
          candidates = pool.filter(function (p) { return !used[p.id]; });
        }
        var puzzle = candidates[Math.floor(Math.random() *
          candidates.length)];
        used[puzzle.id] = true;
        startPuzzle(document.getElementById('imr-race-board'), puzzle, {
          onWrong: function () {
            level = Math.max(0, level - 1);
            setStatus('imr-corrida-status',
              L('Errou: próximo problema mais leve.'), true);
            next();
          },
          onSolved: function () {
            solved += 1;
            var el = document.getElementById('imr-race-solved');
            if (el) el.textContent = solved;
            level = Math.min(9, level + 1);
            setStatus('imr-corrida-status', L('Certo. Subindo o nível.'));
            next();
          }
        });
      }
      next();
    }).catch(function (error) {
      setStatus('imr-corrida-status', error.message, true);
      if (onDone) onDone();
    });
  }

  /* Quiz dos momentos críticos. */
  function startQuiz(gameId, area) {
    if (!area) return;
    area.innerHTML = '<div class="imr-vazio">' +
      esc(L('Preparando o quiz...')) + '</div>';
    api('/imersao/quiz/' + encodeURIComponent(gameId))
      .then(function (data) {
        if (data.precisa_analise) {
          area.innerHTML = '<div class="imr-vazio">' +
            esc(L('Esta partida ainda não foi analisada.')) +
            '<br><br><button type="button" class="imr-btn secondary" ' +
            'id="imr-quiz-analisar">' + esc(L('Analisar agora')) +
            '</button></div>';
          document.getElementById('imr-quiz-analisar')
            .addEventListener('click', function () {
              area.innerHTML = '<div class="imr-vazio">' +
                esc(L('Analisando com o Stockfish...')) + '</div>';
              api('/game/' + encodeURIComponent(gameId) + '/analysis',
                { method: 'POST', body: {} })
                .then(function () { startQuiz(gameId, area); })
                .catch(function (error) {
                  area.innerHTML = '<div class="imr-vazio">' +
                    esc(error.message) + '</div>';
                });
            });
          return;
        }
        if (data.partida_limpa || !data.momentos.length) {
          area.innerHTML = '<div class="imr-vazio">' +
            esc(L('Partida limpa: a análise não achou erro grave seu.')) +
            '</div>';
          return;
        }
        var index = 0;
        var acertos = 0;
        function showMoment() {
          var moment = data.momentos[index];
          area.innerHTML =
            '<p><strong style="color:#f6f0df">' +
            TF('Momento {i} de {n}: ache o lance certo.',
               { i: index + 1, n: data.momentos.length }) +
            '</strong><br>' +
            TF('Na partida você jogou {san}.', { san: sanLoc(moment.jogou_san) }) +
            '</p><div id="imr-quiz-board"></div>' +
            '<div class="imr-status" id="imr-quiz-status" role="status"></div>' +
            '<div class="imr-row">' +
            '<button type="button" class="imr-btn secondary" ' +
            'id="imr-quiz-revelar">' + esc(L('Revelar o lance')) +
            '</button></div>';
          var answered = false;
          var board = createBoard(
            document.getElementById('imr-quiz-board'), {
              fen: moment.fen, orientation: moment.cor,
              onMove: function (uci) {
                if (answered) return;
                answered = true;
                var right = moment.melhor_uci &&
                  uci.slice(0, 4) === moment.melhor_uci.slice(0, 4);
                if (right) acertos += 1;
                setStatus('imr-quiz-status', right
                  ? TF('Isso. O Super GM Camargo aprova: {san} era o lance.',
                       { san: sanLoc(moment.melhor_san) })
                  : TF('Não era esse. O lance certo era {san}.',
                       { san: sanLoc(moment.melhor_san) }), !right);
                if (moment.melhor_uci) {
                  board.setFen(moment.fen, {
                    from: moment.melhor_uci.slice(0, 2),
                    to: moment.melhor_uci.slice(2, 4) });
                }
                nextButton();
              }
            });
          function nextButton() {
            var row = area.querySelector('.imr-row');
            row.innerHTML = '<button type="button" class="imr-btn secondary" ' +
              'id="imr-quiz-next">' +
              esc(L(index + 1 < data.momentos.length
                ? 'Próximo momento' : 'Ver resultado')) + '</button>';
            document.getElementById('imr-quiz-next')
              .addEventListener('click', function () {
                index += 1;
                if (index < data.momentos.length) showMoment();
                else {
                  area.innerHTML = '<div class="imr-vazio">' +
                    TF('Quiz feito: {a} de {n} lance(s) certo(s).',
                       { a: acertos, n: data.momentos.length }) +
                    '</div>';
                }
              });
          }
          document.getElementById('imr-quiz-revelar')
            .addEventListener('click', function () {
              if (answered) return;
              answered = true;
              setStatus('imr-quiz-status',
                TF('O lance certo era {san}.', { san: sanLoc(moment.melhor_san) }));
              if (moment.melhor_uci) {
                board.setFen(moment.fen, {
                  from: moment.melhor_uci.slice(0, 2),
                  to: moment.melhor_uci.slice(2, 4) });
              }
              nextButton();
            });
        }
        showMoment();
      }).catch(function (error) {
        area.innerHTML = '<div class="imr-vazio">' +
          esc(error.message) + '</div>';
      });
  }

  /* Sessão jogável no Meu xadrez (repertório e correspondência). */
  function renderSessao(area, sessao, statusId) {
    if (!area || !sessao) return;
    var meta = sessao.meta || {};
    var titulo = sessao.kind === 'correspondencia'
      ? TF('Sem relógio contra {nome} ({rating})',
           { nome: meta.bot_nome, rating: meta.bot_rating })
      : TF('Repertório: {nome}', { nome: L(meta.nome || '') });
    var extra = '';
    if (sessao.kind === 'repertorio' && meta.desviou_no_lance) {
      extra = '<p>' + TF('Você desviou da linha no meio-lance {n}. Plano: {plano}',
        { n: meta.desviou_no_lance, plano: L(meta.plano || '') }) + '</p>';
    }
    if (sessao.status !== 'active') {
      extra += '<p>' + esc(L(sessao.result === 'win' ? 'Você venceu.'
        : sessao.result === 'draw' ? 'Empate.' : 'Você perdeu.')) + '</p>';
    } else if (sessao.sua_vez) {
      extra += '<p>' + esc(L('Sua vez.')) + '</p>';
    }
    area.innerHTML = '<p><strong style="color:#f6f0df">' + esc(titulo) +
      '</strong></p>' + extra + '<div id="imr-sessao-board-' +
      esc(sessao.id) + '"></div>' +
      (sessao.status === 'active'
        ? '<div class="imr-row">' +
          '<button type="button" class="imr-btn secondary" data-empate>' +
          esc(L('Propor empate')) + '</button>' +
          '<button type="button" class="imr-btn ghost" data-desistir>' +
          esc(L('Desistir')) + '</button></div>'
        : '');
    var last = (sessao.history || [])[sessao.history.length - 1];
    createBoard(area.querySelector('[id^="imr-sessao-board-"]'), {
      fen: sessao.fen, orientation: meta.cor || 'white',
      interactive: sessao.status === 'active' && sessao.sua_vez,
      lastMove: last && last.uci
        ? { from: last.uci.slice(0, 2), to: last.uci.slice(2, 4) } : null,
      onMove: function (uci) {
        api('/imersao/sessao/' + encodeURIComponent(sessao.id) + '/lance',
          { method: 'POST', body: { uci: uci } })
          .then(function (data) {
            renderSessao(area, data.sessao, statusId);
          }).catch(function (error) {
            setStatus(statusId, error.message, true);
            renderSessao(area, sessao, statusId);
          });
      }
    });
    var empate = area.querySelector('[data-empate]');
    if (empate) {
      empate.addEventListener('click', function () {
        api('/imersao/sessao/' + encodeURIComponent(sessao.id) + '/empate',
          { method: 'POST', body: {} }).then(function (data) {
          setStatus(statusId, data.aceito
            ? L('Empate aceito.') : L('O bot recusou o empate.'));
          if (data.aceito) {
            sessao.status = 'finished';
            sessao.result = 'draw';
            renderSessao(area, sessao, statusId);
          }
        }).catch(function (error) {
          setStatus(statusId, error.message, true);
        });
      });
    }
    var desistir = area.querySelector('[data-desistir]');
    if (desistir) {
      desistir.addEventListener('click', function () {
        api('/imersao/sessao/' + encodeURIComponent(sessao.id) +
          '/desistir', { method: 'POST', body: {} }).then(function () {
          sessao.status = 'finished';
          sessao.result = 'loss';
          renderSessao(area, sessao, statusId);
        }).catch(function (error) {
          setStatus(statusId, error.message, true);
        });
      });
    }
  }

  /* Replay de PGN importado + análise da posição. */
  function renderReplay(area, data) {
    if (!area) return;
    var index = 0;
    var headers = data.headers || {};
    area.innerHTML =
      '<p><strong style="color:#f6f0df">' +
      esc((headers.White || '?') + ' x ' + (headers.Black || '?')) +
      '</strong> <span class="imr-badge cinza">' +
      esc(L('importado')) + '</span><br><small>' +
      esc(data.sans.map(function (san) { return sanLoc(san); }).join(' ')) + '</small></p>' +
      '<div id="imr-replay-board"></div>' +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn secondary" id="imr-replay-prev">' +
      esc(L('Voltar lance')) + '</button>' +
      '<button type="button" class="imr-btn secondary" id="imr-replay-next">' +
      esc(L('Avançar lance')) + '</button>' +
      '<button type="button" class="imr-btn ghost" id="imr-replay-analisar">' +
      esc(L('Analisar posição')) + '</button></div>' +
      '<div class="imr-status" id="imr-replay-status" role="status"></div>';
    var board = createBoard(document.getElementById('imr-replay-board'), {
      fen: data.fens[0], interactive: false
    });
    function paint() {
      board.setFen(data.fens[index]);
      setStatus('imr-replay-status',
        TF('Posição {i} de {n}.', { i: index, n: data.fens.length - 1 }));
    }
    document.getElementById('imr-replay-prev')
      .addEventListener('click', function () {
        index = Math.max(0, index - 1); paint();
      });
    document.getElementById('imr-replay-next')
      .addEventListener('click', function () {
        index = Math.min(data.fens.length - 1, index + 1); paint();
      });
    document.getElementById('imr-replay-analisar')
      .addEventListener('click', function () {
        setStatus('imr-replay-status', L('Analisando...'));
        api('/analysis/position', { method: 'POST',
          body: { fen: data.fens[index] } }).then(function (result) {
          var pos = result.position || {};
          var best = pos.best_san || pos.best_uci || '-';
          setStatus('imr-replay-status',
            TF('Melhor lance: {san}.', { san: sanLoc(best) }));
        }).catch(function (error) {
          setStatus('imr-replay-status', error.message, true);
        });
      });
    paint();
  }

  /* ---------------- Desafios ---------------- */
  function renderJogar(force) {
    if (!force && tabData.jogar) {
      paintJogar(tabData.jogar);
      return Promise.resolve(true);
    }
    loading();
    return apiCached('/imersao/jogar', 'jogar')
      .then(function (result) {
        tabData.jogar = result;
        if (currentTab !== 'jogar') return false;
        paintJogar(result);
        return true;
      }).catch(function (error) {
        if (currentTab === 'jogar') loadError(error);
        return false;
      });
  }
  function serieStatusLabel(serie) {
    return { pending: L('Convite aguardando aceite'),
             active: L('Em andamento'), finished: L('Encerrada'),
             abandoned: L('Abandonada'), expired: L('Expirada'),
             recusada: L('Convite recusado') }[serie.status] || serie.status;
  }
  function paintJogar(result) {
    var d = result.dados;
    var html = offlineNote(result.offline);
    /* Torneio contra bots: mesmo destino do cartão em Bots e do
       banner em Partidas; aqui é a porta dentro de Desafios. */
    var torneioCache = null;
    try {
      torneioCache = JSON.parse(
        localStorage.getItem('bt_last_tournament') || 'null');
    } catch (e) { torneioCache = null; }
    var torneioAtivo = torneioCache &&
      (torneioCache.status === 'ativo' ||
       torneioCache.status === 'partida_em_andamento');
    html += card('Torneio contra bots', 'desafios',
      'Monte seu campeonato: mata-mata, grupos ou liga contra os bots.',
      'imr-hero') +
      (torneioAtivo
        ? '<p><strong style="color:#f6f0df">' +
          esc(TF('Torneio em andamento: {nome}',
                 { nome: torneioCache.name || '' })) + '</strong>' +
          (torneioCache.next_match
            ? '<br>' + esc(TF('Próxima partida: você x {nome} ({rating})',
                { nome: torneioCache.next_match.opponent_name,
                  rating: torneioCache.next_match.opponent_rating }))
            : '') + '</p>'
        : '') +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn" id="imr-torneio-abrir">' +
      esc(L(torneioAtivo ? 'Continuar' : 'Criar torneio')) +
      '</button></div>' + statusHtml('imr-torneio-status') + '</section>' +
      /* Beta 352: torneio online logo depois do de bots. */
      card('Torneio online', 'desafios',
        'Campeonato com gente de verdade: crie, convide pelo link, escolha se vale rating e como a chave é montada.',
        'imr-hero') +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn" id="imr-torneio-online-abrir">' +
      esc(L('Abrir torneios online')) +
      '</button></div>' + statusHtml('imr-torneio-online-status') +
      '</section>';
    /* Série melhor de 3/5 */
    html += card('Série melhor de 3 ou de 5', 'serie',
      'Revanche com placar: cores alternam, empate não conta ponto e repete com cores invertidas.') +
      '<div class="imr-row">' +
      '<select class="imr-select" id="imr-serie-tipo" aria-label="' +
      esc(L('Contra quem')) + '"><option value="bot">' +
      esc(L('Contra bot')) + '</option><option value="amigo">' +
      esc(L('Contra amigo')) + '</option></select>' +
      '<select class="imr-select" id="imr-serie-alvo" aria-label="' +
      esc(L('Formato')) + '"><option value="2">' +
      esc(L('Melhor de 3')) + '</option><option value="3">' +
      esc(L('Melhor de 5')) + '</option></select></div>' +
      '<label class="imr-label" for="imr-serie-bot">' +
      esc(L('Bot')) + '</label>' +
      '<select class="imr-select" id="imr-serie-bot">' +
      botsOptions(d.bots, 2) + '</select>' +
      '<label class="imr-label" for="imr-serie-oponente">' +
      esc(L('Nick do amigo (se for contra amigo)')) + '</label>' +
      '<input class="imr-input" id="imr-serie-oponente" autocomplete="off">' +
      '<button type="button" class="imr-btn secondary" id="imr-serie-criar">' +
      esc(L('Criar série')) + '</button>' +
      statusHtml('imr-serie-status') +
      ((d.series || []).length
        ? '<ul class="imr-lista">' + d.series.map(function (s, i) {
            var acoes = '';
            if (s.status === 'pending' && !s.sou_criador) {
              acoes = '<button type="button" class="imr-btn secondary" data-serie-aceitar="' +
                i + '">' + esc(L('Aceitar')) + '</button>' +
                '<button type="button" class="imr-btn ghost" data-serie-recusar="' +
                i + '">' + esc(L('Recusar')) + '</button>';
            } else if (s.status === 'active') {
              acoes = '<button type="button" class="imr-btn secondary" data-serie-jogar="' +
                i + '">' + esc(L(s.partida_ativa || s.partida_aguardando
                  ? 'Entrar na partida' : 'Próxima partida')) + '</button>' +
                '<button type="button" class="imr-btn ghost" data-serie-abandonar="' +
                i + '">' + esc(L('Abandonar')) + '</button>';
            }
            return '<li class="imr-item"><div class="imr-grow"><strong>' +
              esc(s.criador) + ' ' + s.placar_criador + ' x ' +
              s.placar_oponente + ' ' + esc(s.oponente) + '</strong>' +
              '<small>' + TF('Melhor de {n}', { n: s.melhor_de }) +
              ' · ' + esc(serieStatusLabel(s)) +
              (s.vencedor ? ' · ' + TF('Campeão: {nome}',
                { nome: s.vencedor }) : '') +
              ' · ' + TF('{n} partida(s) jogada(s)',
                { n: s.partidas_jogadas }) + '</small></div>' +
              acoes + '</li>';
          }).join('') + '</ul>'
        : '<div class="imr-vazio">' +
          esc(L('Nenhuma série ainda. Crie a primeira acima.')) + '</div>') +
      '</section>';
    /* 19. Correspondência */
    html += card('Partida sem relógio', 'relogio',
      'Correspondência contra o bot: pense com calma e volte quando quiser. Uma ativa por vez, expira em 14 dias sem lance. Amistosa: sem rating, moeda ou selo, e sem dica.') +
      '<div id="imr-correspondencia-ativa"></div>' +
      ((d.correspondencia || []).length
        ? ''
        : '<div class="imr-row">' +
          '<select class="imr-select" id="imr-corr-bot" aria-label="' +
          esc(L('Bot')) + '">' + botsOptions(d.bots, 3) + '</select>' +
          '<select class="imr-select" id="imr-corr-cor" aria-label="' +
          esc(L('Sua cor')) + '"><option value="white">' +
          esc(L('Brancas')) + '</option><option value="black">' +
          esc(L('Pretas')) + '</option></select></div>' +
          '<button type="button" class="imr-btn secondary" id="imr-corr-criar">' +
          esc(L('Começar sem relógio')) + '</button>') +
      statusHtml('imr-corr-status') + '</section>';
    /* 18. Dois no mesmo aparelho */
    html += card('Dois jogadores, um aparelho', 'dois',
      'Passe o celular para quem está do lado. Sem conta, sem rede depois de abrir, e não mexe em rating nem moeda.') +
      '<div id="imr-dois-area"></div>' +
      '<div class="imr-row">' +
      '<select class="imr-select" id="imr-dois-relogio" aria-label="' +
      esc(L('Relógio')) + '"><option value="0">' + esc(L('Sem relógio')) +
      '</option><option value="300">' + esc(L('5 minutos')) +
      '</option><option value="600">' + esc(L('10 minutos')) +
      '</option></select>' +
      '<select class="imr-select" id="imr-dois-virar" aria-label="' +
      esc(L('Tabuleiro')) + '"><option value="virar">' +
      esc(L('Virar a cada lance')) + '</option><option value="fixo">' +
      esc(L('Tabuleiro fixo')) + '</option></select></div>' +
      '<button type="button" class="imr-btn secondary" id="imr-dois-comecar">' +
      esc(L('Começar partida local')) + '</button>' +
      statusHtml('imr-dois-status') + '</section>';
    /* 17. Cartão para WhatsApp */
    html += card('Cartão da posição', 'carta',
      'Imagem do tabuleiro pronta para mandar no grupo do WhatsApp, sem dado privado.',
      '', 'imr-cartao-card') +
      '<label class="imr-label" for="imr-cartao-fen">' +
      esc(L('Código da posição (FEN)')) + '</label>' +
      '<input class="imr-input" id="imr-cartao-fen" autocomplete="off" ' +
      'placeholder="rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2">' +
      '<label class="imr-label" for="imr-cartao-titulo">' +
      esc(L('Texto do cartão')) + '</label>' +
      '<input class="imr-input" id="imr-cartao-titulo" autocomplete="off" ' +
      'placeholder="' + esc(L('Sua vez: acha o mate')) + '">' +
      '<button type="button" class="imr-btn secondary" id="imr-cartao-gerar">' +
      esc(L('Gerar cartão')) + '</button>' +
      '<div id="imr-cartao-area2"></div>' +
      statusHtml('imr-cartao-status') + '</section>';
    bodyEl.innerHTML = html;
    wireJogar(d);
  }
  function wireJogar(d) {
    var torneioOnlineBtn = document.getElementById(
      'imr-torneio-online-abrir');
    if (torneioOnlineBtn) {
      torneioOnlineBtn.addEventListener('click', function () {
        if (window.CapybaraTorneio) {
          close();
          window.CapybaraTorneio.openOnline();
        } else {
          setStatus('imr-torneio-online-status',
            L('Algo deu errado. Tente de novo.'), true);
        }
      });
    }
    var torneioBtn = document.getElementById('imr-torneio-abrir');
    if (torneioBtn) {
      torneioBtn.addEventListener('click', function () {
        if (window.CapybaraTorneio) {
          close();
          window.CapybaraTorneio.open();
        } else {
          setStatus('imr-torneio-status',
            L('Algo deu errado. Tente de novo.'), true);
        }
      });
    }
    var criar = document.getElementById('imr-serie-criar');
    if (criar) {
      criar.addEventListener('click', function () {
        var tipo = document.getElementById('imr-serie-tipo').value;
        api('/imersao/serie', { method: 'POST', body: {
          tipo: tipo,
          alvo: Number(document.getElementById('imr-serie-alvo').value),
          bot_number: Number(document.getElementById('imr-serie-bot').value),
          oponente: document.getElementById('imr-serie-oponente').value
        } }).then(function () {
          tabData.jogar = null;
          renderJogar(true);
        }).catch(function (error) {
          setStatus('imr-serie-status', error.message, true);
        });
      });
    }
    function serieAcao(attr, fn) {
      bodyEl.querySelectorAll('[' + attr + ']').forEach(function (btn) {
        btn.addEventListener('click', function () {
          fn(d.series[Number(btn.getAttribute(attr))], btn);
        });
      });
    }
    serieAcao('data-serie-aceitar', function (serie) {
      api('/imersao/serie/' + encodeURIComponent(serie.id) + '/responder',
        { method: 'POST', body: { aceitar: true } }).then(function () {
        tabData.jogar = null; renderJogar(true);
      }).catch(function (error) {
        setStatus('imr-serie-status', error.message, true);
      });
    });
    serieAcao('data-serie-recusar', function (serie) {
      api('/imersao/serie/' + encodeURIComponent(serie.id) + '/responder',
        { method: 'POST', body: { aceitar: false } }).then(function () {
        tabData.jogar = null; renderJogar(true);
      }).catch(function (error) {
        setStatus('imr-serie-status', error.message, true);
      });
    });
    serieAcao('data-serie-abandonar', function (serie) {
      api('/imersao/serie/' + encodeURIComponent(serie.id) + '/abandonar',
        { method: 'POST', body: {} }).then(function () {
        tabData.jogar = null; renderJogar(true);
      }).catch(function (error) {
        setStatus('imr-serie-status', error.message, true);
      });
    });
    serieAcao('data-serie-jogar', function (serie, btn) {
      btn.disabled = true;
      api('/imersao/serie/' + encodeURIComponent(serie.id) + '/proxima',
        { method: 'POST', body: {} }).then(function (data) {
        var gameId = data.game_id || data.serie.partida_ativa ||
          data.serie.partida_aguardando;
        if (!gameId) throw new Error(L('Sem partida para entrar agora.'));
        openGame(gameId, { join: serie.tipo === 'amigo' &&
          !!data.serie.partida_aguardando });
      }).catch(function (error) {
        btn.disabled = false;
        setStatus('imr-serie-status', error.message, true);
      });
    });
    if ((d.correspondencia || []).length) {
      renderSessao(document.getElementById('imr-correspondencia-ativa'),
        d.correspondencia[0], 'imr-corr-status');
    }
    var corrCriar = document.getElementById('imr-corr-criar');
    if (corrCriar) {
      corrCriar.addEventListener('click', function () {
        corrCriar.disabled = true;
        api('/imersao/correspondencia/comecar', { method: 'POST', body: {
          bot_number: Number(document.getElementById('imr-corr-bot').value),
          color: document.getElementById('imr-corr-cor').value
        } }).then(function () {
          tabData.jogar = null; renderJogar(true);
        }).catch(function (error) {
          corrCriar.disabled = false;
          setStatus('imr-corr-status', error.message, true);
        });
      });
    }
    var dois = document.getElementById('imr-dois-comecar');
    if (dois) {
      dois.addEventListener('click', function () {
        startLocalGame(document.getElementById('imr-dois-area'), {
          clockSeconds: Number(
            document.getElementById('imr-dois-relogio').value),
          flip: document.getElementById('imr-dois-virar').value === 'virar'
        });
      });
    }
    var cartao = document.getElementById('imr-cartao-gerar');
    if (cartao) {
      cartao.addEventListener('click', function () {
        var fen = document.getElementById('imr-cartao-fen').value.trim();
        if (!fen) {
          setStatus('imr-cartao-status', L('Cole um FEN primeiro.'), true);
          return;
        }
        renderCartao(document.getElementById('imr-cartao-area2'), {
          fen: fen,
          titulo: document.getElementById('imr-cartao-titulo').value ||
            L('Posição do Capybara Chess'),
          subtitulo: ''
        });
      });
    }
  }

  /* Dois jogadores no mesmo aparelho: tudo local. */
  function startLocalGame(area, options) {
    if (typeof window.Chess !== 'function') {
      setStatus('imr-dois-status',
        L('Tabuleiro local indisponível neste navegador.'), true);
      return;
    }
    var chess = new window.Chess();
    var clocks = { w: options.clockSeconds, b: options.clockSeconds };
    var over = false;
    area.innerHTML =
      (options.clockSeconds
        ? '<div class="imr-relogio"><div id="imr-clock-b">--:--</div>' +
          '<div id="imr-clock-w">--:--</div></div>' : '') +
      '<div id="imr-dois-board"></div>' +
      '<div class="imr-status" id="imr-dois-turno" role="status"></div>' +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn secondary" id="imr-dois-empate">' +
      esc(L('Empate combinado')) + '</button>' +
      '<button type="button" class="imr-btn ghost" id="imr-dois-desistir">' +
      esc(L('Quem está na vez desiste')) + '</button></div>';
    var board = createBoard(document.getElementById('imr-dois-board'), {
      fen: chess.fen(), orientation: 'white',
      canMove: function () { return !over; },
      onMove: function (uci) {
        var move = chess.move({ from: uci.slice(0, 2),
          to: uci.slice(2, 4), promotion: uci[4] || undefined });
        if (!move) { board.setFen(chess.fen()); return; }
        paint();
      }
    });
    function fmt(seconds) {
      seconds = Math.max(0, Math.ceil(seconds));
      return Math.floor(seconds / 60) + ':' +
        String(seconds % 60).padStart(2, '0');
    }
    function paint() {
      var turn = chess.turn();
      board.setFen(chess.fen());
      if (options.flip) {
        board.setOrientation(turn === 'w' ? 'white' : 'black');
      }
      var status = document.getElementById('imr-dois-turno');
      if (chess.in_checkmate()) {
        over = true;
        status.textContent = L(turn === 'w'
          ? 'Xeque-mate: pretas vencem.' : 'Xeque-mate: brancas vencem.');
      } else if (chess.in_draw() || chess.in_stalemate() ||
                 chess.insufficient_material()) {
        over = true;
        status.textContent = L('Empate.');
      } else {
        status.textContent = L(turn === 'w'
          ? 'Vez das brancas.' : 'Vez das pretas.') +
          (chess.in_check() ? ' ' + L('Xeque!') : '');
      }
      paintClocks();
    }
    function paintClocks() {
      if (!options.clockSeconds) return;
      var w = document.getElementById('imr-clock-w');
      var b = document.getElementById('imr-clock-b');
      if (!w || !b) return;
      w.textContent = fmt(clocks.w);
      b.textContent = fmt(clocks.b);
      w.classList.toggle('vez', chess.turn() === 'w' && !over);
      b.classList.toggle('vez', chess.turn() === 'b' && !over);
    }
    if (options.clockSeconds) {
      var last = Date.now();
      later(function () {
        var now = Date.now();
        if (!over) {
          clocks[chess.turn()] -= (now - last) / 1000;
          if (clocks[chess.turn()] <= 0) {
            clocks[chess.turn()] = 0;
            over = true;
            var status = document.getElementById('imr-dois-turno');
            if (status) {
              status.textContent = L(chess.turn() === 'w'
                ? 'Tempo das brancas acabou: pretas vencem.'
                : 'Tempo das pretas acabou: brancas vencem.');
            }
          }
          paintClocks();
        }
        last = now;
      }, 250);
    }
    document.getElementById('imr-dois-empate')
      .addEventListener('click', function () {
        over = true;
        document.getElementById('imr-dois-turno').textContent =
          L('Empate combinado.');
      });
    document.getElementById('imr-dois-desistir')
      .addEventListener('click', function () {
        over = true;
        document.getElementById('imr-dois-turno').textContent =
          L(chess.turn() === 'w'
            ? 'Brancas desistiram: pretas vencem.'
            : 'Pretas desistiram: brancas vencem.');
      });
    paint();
  }

  /* Cartão de posição: canvas no cliente, peças em SVG do jogo. */
  function renderCartao(area, options) {
    if (!area) return;
    area.innerHTML = '<canvas class="imr-canvas" width="720" height="860" ' +
      'aria-label="' + esc(L('Cartão da posição')) + '"></canvas>' +
      '<div class="imr-row">' +
      '<button type="button" class="imr-btn secondary" id="imr-cartao-compartilhar">' +
      esc(L('Compartilhar imagem')) + '</button>' +
      '<button type="button" class="imr-btn ghost" id="imr-cartao-baixar">' +
      esc(L('Baixar imagem')) + '</button></div>';
    var canvas = area.querySelector('canvas');
    var ctx = canvas.getContext('2d');
    var parsed = parseFen(options.fen);
    ctx.fillStyle = '#14231d';
    ctx.fillRect(0, 0, 720, 860);
    ctx.fillStyle = '#e8ae3e';
    ctx.font = 'bold 40px sans-serif';
    ctx.textAlign = 'center';
    wrapText(ctx, options.titulo || 'Capybara Chess', 360, 62, 640, 46);
    if (options.subtitulo) {
      ctx.fillStyle = '#9db3a8';
      ctx.font = '28px sans-serif';
      ctx.fillText(options.subtitulo, 360, 112);
    }
    var size = 80, offsetX = 40, offsetY = 140;
    for (var rank = 8; rank >= 1; rank--) {
      for (var f = 0; f < 8; f++) {
        var light = (f + rank) % 2 === 0;  // Beta 352: a1 escura, h1 clara
        ctx.fillStyle = light ? '#ecdcb9' : '#a97c50';
        ctx.fillRect(offsetX + f * size, offsetY + (8 - rank) * size,
          size, size);
      }
    }
    ctx.fillStyle = '#9db3a8';
    ctx.font = '26px sans-serif';
    ctx.fillText('Capybara Chess · ' + window.location.host, 360, 836);
    var pending = Object.keys(parsed.squares).length;
    function done() {
      if (--pending <= 0) wireCartaoButtons(area, canvas);
    }
    if (!pending) wireCartaoButtons(area, canvas);
    Object.keys(parsed.squares).forEach(function (square) {
      var img = new Image();
      img.onload = function () {
        var f = 'abcdefgh'.indexOf(square[0]);
        var rank = Number(square[1]);
        ctx.drawImage(img, offsetX + f * size + 4,
          offsetY + (8 - rank) * size + 4, size - 8, size - 8);
        done();
      };
      img.onerror = done;
      img.src = pieceSrc(parsed.squares[square]);
    });
  }
  function wrapText(ctx, text, x, y, maxWidth, lineHeight) {
    var words = String(text).split(' ');
    var line = '';
    var lines = 0;
    words.forEach(function (word) {
      var test = line ? line + ' ' + word : word;
      if (ctx.measureText(test).width > maxWidth && line) {
        ctx.fillText(line, x, y + lines * lineHeight);
        lines += 1;
        line = word;
      } else {
        line = test;
      }
    });
    if (line && lines < 2) ctx.fillText(line, x, y + lines * lineHeight);
  }
  function wireCartaoButtons(area, canvas) {
    var baixar = area.querySelector('#imr-cartao-baixar');
    var compartilhar = area.querySelector('#imr-cartao-compartilhar');
    function blob(callback) {
      if (canvas.toBlob) canvas.toBlob(callback, 'image/png');
    }
    if (baixar) {
      baixar.addEventListener('click', function () {
        blob(function (file) {
          var url = URL.createObjectURL(file);
          var a = document.createElement('a');
          a.href = url;
          a.download = 'capybara-posicao.png';
          a.click();
          setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
        });
      });
    }
    if (compartilhar) {
      compartilhar.addEventListener('click', function () {
        blob(function (file) {
          var shareFile = new File([file], 'capybara-posicao.png',
            { type: 'image/png' });
          if (navigator.canShare &&
              navigator.canShare({ files: [shareFile] })) {
            navigator.share({ files: [shareFile],
              text: L('Olha essa posição do Capybara Chess:') + ' ' +
                window.location.origin }).catch(function () {});
          } else if (baixar) {
            baixar.click();
          }
        });
      });
    }
  }

  /* ---------------- ganchos para o integrador ----------------
     - Ligar o Meu xadrez: incluir static/css/immersao.css e
       static/js/immersao.js na página e chamar
       CapybaraImersao.open('hoje'|'meu-jogo'|'treinar'|'jogar').
     - Abrir partida criada aqui sem recarregar: definir
       window.__capybaraOpenGame(gameId, {join}) no script principal
       (join=true: entrar em desafio aguardando; senão montar a
       partida ativa). Sem o gancho, o Meu xadrez recarrega (retoma a
       ativa mais recente) ou usa /?join= para desafio.
     - Cartão do bot / perfil do amigo: CapybaraImersao.rivalidade(
       'oficial:2' ou 'amigo:Nick', elemento) preenche o placar.
     - Faixa de abertura na partida/replay:
       CapybaraImersao.abertura([uci...], elemento).
     - Pós-partida: CapybaraImersao.quiz(gameId) abre o Meu xadrez no
       quiz; CapybaraImersao.cartao({fen, titulo}) abre no cartão. */
  window.CapybaraImersao = {
    open: open,
    close: close,
    openGame: openGame,
    rivalidade: function (chave, elemento) {
      return api('/imersao/rivalidade?chave=' +
        encodeURIComponent(chave)).then(function (data) {
        if (elemento) {
          elemento.textContent = data.rivalidade
            ? TF('Você x {nome}: {v}V {e}E {d}D',
                { nome: data.rivalidade.nome,
                  v: data.rivalidade.vitorias,
                  e: data.rivalidade.empates,
                  d: data.rivalidade.derrotas })
            : L('Vocês ainda não se enfrentaram.');
        }
        return data.rivalidade;
      });
    },
    abertura: function (moves, elemento) {
      return api('/imersao/abertura', { method: 'POST',
        body: { moves: moves } }).then(function (info) {
        if (elemento) elemento.textContent = aberturaTexto(info);
        return info;
      });
    },
    quiz: function (gameId) {
      return open('treinar').then(function () {
        if (currentTab !== 'treinar') return;
        var area = document.getElementById('imr-quiz-area2');
        if (area) {
          startQuiz(gameId, area);
          afterPaint(function () { scrollToEl(area); });
        } else {
          /* Sem recentes: o card mostra o estado vazio; erro de
             rede mostra o Tentar de novo. Nos dois, rola ate la
             em vez de desistir em silencio. */
          afterPaint(function () {
            scrollToEl(document.getElementById('imr-quiz-card') ||
                       document.getElementById('imr-retry'));
          });
        }
      });
    },
    cartao: function (options) {
      return open('jogar').then(function () {
        if (currentTab !== 'jogar') return;
        var area = document.getElementById('imr-cartao-area2');
        if (area) {
          renderCartao(area, options || {});
          afterPaint(function () { scrollToEl(area); });
        } else {
          afterPaint(function () {
            scrollToEl(document.getElementById('imr-cartao-card') ||
                       document.getElementById('imr-retry'));
          });
        }
      });
    },
    posicao: function (fen) {
      return open('treinar').then(function () {
        if (currentTab !== 'treinar') return;
        var input = document.getElementById('imr-pos-fen');
        if (input) {
          input.value = fen || '';
          afterPaint(function () {
            scrollToEl(document.getElementById('imr-pos-card') || input);
          });
        }
      });
    }
  };
})();
