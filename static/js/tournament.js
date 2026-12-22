/* Capybara Chess — Torneios: bots e online (Beta 352).
   Central própria automontada: cartão no topo da área Bots, banner
   na área Jogar quando há torneio ativo, criar em 3 passos e central
   com próxima partida fixa no topo. Mobile anti-rolagem, sem emoji
   (ícones SVG), frases em português pelo mecanismo de tradução do
   jogo (translateFeaturePhrase); sem tradução, fica o português.
   Ganchos para o integrador: window.CapybaraTorneio (ver fim). */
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
  function icon(path, size) {
    size = size || 22;
    return '<svg viewBox="0 0 24 24" width="' + size + '" height="' + size +
      '" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="' + path + '"/></svg>';
  }
  var ICONS = {
    trophy: 'M8 21h8M12 17v4M7 4h10v6a5 5 0 0 1-10 0zM7 6H4a2 2 0 0 0 2 4h1M17 6h3a2 2 0 0 1-2 4h-1',
    bracket: 'M4 5h4v4H4zM4 15h4v4H4zM16 9h4v6h-4zM8 7h4v10H8M12 12h4',
    groups: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
    league: 'M4 6h16M4 12h16M4 18h10',
    dice: 'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM8.5 8.5h.01M15.5 15.5h.01M15.5 8.5h.01M8.5 15.5h.01',
    coin: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v10M15 9.5c-.6-1-1.7-1.5-3-1.5-1.7 0-3 .9-3 2.2 0 3 6 1.6 6 3.6 0 1.3-1.3 2.2-3 2.2-1.3 0-2.4-.5-3-1.5',
    play: 'M6 4l14 8-14 8z',
    back: 'M15 5l-7 7 7 7',
    close: 'M6 6l12 12M18 6L6 18',
    share: 'M12 3v12M7 8l5-5 5 5M5 13v8h14v-8',
    users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8',
    link: 'M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7',
    swap: 'M8 3L4 7l4 4M4 7h16M16 21l4-4-4-4M20 17H4',
    clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2'
  };

  var FORMATS = {
    knockout: { sizes: [4, 8, 16], icon: 'bracket',
      name: 'Mata-mata',
      desc: 'Perdeu, caiu. Empate tem desempate e Armagedom. Sempre há disputa de 3º lugar.' },
    groups: { sizes: [8, 16], icon: 'groups',
      name: 'Grupos + mata-mata',
      desc: 'Grupos de 4, os 2 primeiros de cada grupo avançam para o mata-mata.' },
    league: { sizes: [6, 8, 10], icon: 'league',
      name: 'Liga (pontos corridos)',
      desc: 'Todo mundo enfrenta todo mundo. Quem somar mais pontos leva.' }
  };
  var RHYTHMS = [
    { group: 'Bullet', items: ['60,0', '60,1', '120,0', '120,1'] },
    { group: 'Blitz', items: ['180,0', '180,2', '300,0'] },
    { group: 'Rápidas', items: ['600,0', '600,3', '600,5', '900,10'] }
  ];
  var UNIVERSES = [
    ['perto', 'Perto do meu rating'],
    ['qualquer', 'Qualquer um'],
    ['oficiais', 'Só oficiais'],
    ['lendas', 'Só lendas'],
    ['especiais', 'Só especiais']
  ];
  var PRIZE_BASE = {
    knockout: { 4: 8, 8: 14, 16: 22 },
    groups: { 8: 16, 16: 24 },
    league: { 6: 14, 8: 18, 10: 22 }
  };
  var STAGE_NAMES = {
    grupo: 'Fase de grupos', liga: 'Liga', oitavas: 'Oitavas de final',
    quartas: 'Quartas de final', semi: 'Semifinal', final: 'Final',
    terceiro: 'Disputa de 3º lugar', desempate_grupo: 'Desempate de vaga',
    desempate_liga: 'Desempate pelo título'
  };

  var state = {
    view: 'central', step: 1, tab: 'tabela',
    tournament: null, activeLoaded: false, offline: false,
    draft: null, chosen: {}, playerRating: null,
    online: { list: [], titles: 0, current: null, draft: null,
              step: 1, inviteUrl: '', inviteToken: '',
              inviteTournament: null, pollTimer: null,
              loading: false },
    picker: { tab: 'oficiais', q: '', min: '', max: '',
              offset: 0, total: 0, bots: [], loading: false },
    busy: false
  };

  function toast(message, kind) {
    if (typeof window.uiToast === 'function') window.uiToast(message, kind);
  }
  function confirmDialog(message, okText) {
    if (typeof window.uiConfirm === 'function') {
      return window.uiConfirm(message, { okText: okText });
    }
    return Promise.resolve(window.confirm(message));
  }
  function api(path, options) {
    options = options || {};
    var init = { method: options.method || 'GET', headers: {} };
    if (options.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    return fetch(path, init).then(function (res) {
      return res.json().catch(function () { return {}; })
        .then(function (data) {
          if (!res.ok) {
            var err = new Error(data.error || L('Algo deu errado. Tente de novo.'));
            err.status = res.status;
            err.data = data;
            throw err;
          }
          return data;
        });
    });
  }
  function rhythmLabel(tc) {
    var parts = String(tc || '').split(',');
    var minutes = Math.round((parseInt(parts[0], 10) || 0) / 60 * 10) / 10;
    return minutes + '+' + (parts[1] || '0');
  }
  function formatLabel(t) {
    var format = FORMATS[t.format] || FORMATS.knockout;
    return L(format.name) + ' · ' + t.size + ' ' +
      L('jogadores') + ' · ' + rhythmLabel(t.time_control) +
      (t.legs === 2 ? ' · ' + L('ida e volta') : '');
  }
  function stageLabel(fixture) {
    var name = L(STAGE_NAMES[fixture.stage] || fixture.stage);
    if (fixture.stage === 'grupo' || fixture.stage === 'liga') {
      name += ' · ' + TF('Rodada {n}', { n: fixture.round });
      if (fixture.group) {
        name += ' · ' + TF('Grupo {g}',
          { g: String.fromCharCode(64 + fixture.group) });
      }
    }
    if (fixture.armagedom) name += ' · Armagedom';
    else if (fixture.attempt > 1) name += ' · ' + L('desempate');
    return name;
  }

  // ------------------------------------------------------------------
  // Cartão (área Bots) + banner (área Jogar)
  // ------------------------------------------------------------------
  var cardEl = null, bannerEl = null;

  function renderCard() {
    if (!cardEl) return;
    var t = state.tournament;
    var active = t && (t.status === 'ativo' ||
                       t.status === 'partida_em_andamento');
    var title = active ? t.name : L('Torneio contra bots');
    var sub;
    if (active && t.next_match) {
      sub = TF('Próxima partida: você x {nome} ({rating})',
        { nome: t.next_match.opponent_name,
          rating: t.next_match.opponent_rating });
    } else if (active) {
      sub = formatLabel(t);
    } else {
      sub = L('Monte seu campeonato: mata-mata, grupos ou liga contra os bots.');
    }
    cardEl.innerHTML =
      '<span class="bt-card-icon">' + icon(ICONS.trophy, 26) + '</span>' +
      '<span><span class="bt-card-title">' + esc(title) + '</span>' +
      '<span class="bt-card-sub" style="display:block">' + esc(sub) +
      '</span></span>' +
      '<span class="bt-card-go">' +
      esc(active ? L('Continuar') : L('Criar')) + '</span>';
    if (bannerEl) {
      bannerEl.style.display = active ? '' : 'none';
      if (active) {
        bannerEl.innerHTML = icon(ICONS.trophy, 24) +
          '<span><strong>' + esc(TF('Torneio em andamento: {nome}',
            { nome: t.name })) + '</strong>' +
          esc(sub) + '</span><span class="bt-card-go">' +
          esc(L('Continuar')) + '</span>';
      }
    }
  }

  function cacheTournament(t) {
    try {
      if (t) localStorage.setItem('bt_last_tournament', JSON.stringify(t));
      else localStorage.removeItem('bt_last_tournament');
    } catch (e) { /* sem cache, sem drama */ }
  }
  function cachedTournament() {
    try {
      var raw = localStorage.getItem('bt_last_tournament');
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  }

  function refreshActive() {
    return api('/tournaments/bots/active').then(function (data) {
      state.offline = false;
      state.activeLoaded = true;
      if (data.tournament) {
        state.tournament = data.tournament;
        cacheTournament(data.tournament);
      } else if (!state.tournament ||
                 state.tournament.status === 'ativo' ||
                 state.tournament.status === 'partida_em_andamento') {
        state.tournament = null;
        cacheTournament(null);
      }
      renderCard();
      return data;
    }).catch(function (err) {
      if (err.status === 401) {  // convidado: cartão convida a entrar
        state.tournament = null;
        renderCard();
        return null;
      }
      state.offline = true;
      if (!state.tournament) state.tournament = cachedTournament();
      renderCard();
      return null;
    });
  }

  // ------------------------------------------------------------------
  // Folha (overlay) e navegação
  // ------------------------------------------------------------------
  var overlay = null, headTitle = null, headSteps = null,
      bodyEl = null, footEl = null, pickerEl = null;

  function buildOverlay() {
    if (overlay) return;
    overlay = document.createElement('div');
    overlay.className = 'bt-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.innerHTML =
      '<div class="bt-sheet">' +
        '<div class="bt-head">' +
          '<button type="button" class="bt-icon-btn" id="bt-back" ' +
            'aria-label="' + esc(L('Voltar')) + '">' +
            icon(ICONS.back) + '</button>' +
          '<h2 id="bt-title"></h2>' +
          '<span class="bt-steps" id="bt-steps"></span>' +
          '<button type="button" class="bt-icon-btn" id="bt-close" ' +
            'aria-label="' + esc(L('Fechar')) + '">' +
            icon(ICONS.close) + '</button>' +
        '</div>' +
        '<div class="bt-body" id="bt-body"></div>' +
        '<div class="bt-foot" id="bt-foot"></div>' +
        '<div class="bt-picker" id="bt-picker"></div>' +
      '</div>';
    document.body.appendChild(overlay);
    headTitle = overlay.querySelector('#bt-title');
    headSteps = overlay.querySelector('#bt-steps');
    bodyEl = overlay.querySelector('#bt-body');
    footEl = overlay.querySelector('#bt-foot');
    pickerEl = overlay.querySelector('#bt-picker');
    overlay.querySelector('#bt-close').addEventListener('click', close);
    overlay.querySelector('#bt-back').addEventListener('click', goBack);
  }

  function open(view) {
    buildOverlay();
    overlay.classList.add('bt-open');
    document.body.style.overflow = 'hidden';
    state.view = view || (state.tournament ? 'central' : 'create');
    if (state.view === 'create' && !state.draft) newDraft();
    if (state.view === 'online') state.view = 'online-list';
    render();
    if (state.view.indexOf('online') === 0) {
      refreshOnline().then(function () {
        if (overlay.classList.contains('bt-open')) render();
      });
      startOnlinePoll();
    } else {
      refreshActive().then(function () {
        if (overlay.classList.contains('bt-open') &&
            state.view === 'central') render();
      });
    }
  }
  function close() {
    if (!overlay) return;
    stopOnlinePoll();
    overlay.classList.remove('bt-open');
    pickerEl.classList.remove('bt-open');
    document.body.style.overflow = '';
    renderCard();
  }
  function goBack() {
    if (pickerEl.classList.contains('bt-open')) {
      pickerEl.classList.remove('bt-open');
      return;
    }
    if (state.view === 'create' && state.step > 1) {
      state.step -= 1;
      render();
    } else if (state.view === 'history') {
      state.view = state.tournament ? 'central' : 'create';
      render();
    } else if (state.view === 'online-create' &&
               state.online.step > 1) {
      state.online.step -= 1;
      render();
    } else if (state.view === 'online-create' ||
               state.view === 'online-central' ||
               state.view === 'online-invite') {
      state.view = 'online-list';
      render();
      refreshOnline().then(render);
    } else {
      close();
    }
  }
  function setHead(title, steps) {
    headTitle.textContent = title;
    headSteps.textContent = steps || '';
  }
  function offlineBanner() {
    return state.offline
      ? '<div class="bt-offline">' +
        esc(L('Sem conexão: mostrando o último estado conhecido. Nada fica enfileirado.')) +
        '</div>'
      : '';
  }

  function render() {
    if (state.view === 'create') renderCreate();
    else if (state.view === 'history') renderHistory();
    else if (state.view === 'online-list') renderOnlineList();
    else if (state.view === 'online-create') renderOnlineCreate();
    else if (state.view === 'online-central') renderOnlineCentral();
    else if (state.view === 'online-invite') renderOnlineInvite();
    else renderCentral();
  }

  // ------------------------------------------------------------------
  // Criar torneio (3 passos)
  // ------------------------------------------------------------------
  function newDraft() {
    state.draft = { format: 'knockout', size: 8, legs: 1,
                    time_control: '180,2', bots: [],
                    fill_universe: 'perto', name: '' };
    state.step = 1;
  }

  function renderCreate() {
    var d = state.draft;
    setHead(L('Novo torneio'), TF('Passo {n} de 3', { n: state.step }));
    if (state.step === 1) {
      var html = offlineBanner();
      html += '<div class="bt-section-title">' +
        esc(L('Como vai ser o campeonato?')) + '</div>' +
        '<div class="bt-choice-grid">';
      Object.keys(FORMATS).forEach(function (key) {
        var f = FORMATS[key];
        html += '<button type="button" class="bt-choice" data-format="' +
          key + '" aria-pressed="' + (d.format === key) + '">' +
          '<span class="bt-choice-icon">' + icon(ICONS[f.icon]) + '</span>' +
          '<span><strong>' + esc(L(f.name)) + '</strong><span>' +
          esc(L(f.desc)) + '</span></span></button>';
      });
      html += '</div><div class="bt-section-title">' +
        esc(L('Quantos jogadores (você + bots)?')) + '</div>' +
        '<div class="bt-chips">';
      FORMATS[d.format].sizes.forEach(function (size) {
        html += '<button type="button" class="bt-chip" data-size="' + size +
          '" aria-pressed="' + (d.size === size) + '">' + size + '</button>';
      });
      html += '</div><div class="bt-section-title">' +
        esc(L('Ritmo de todas as partidas')) + '</div>';
      RHYTHMS.forEach(function (group) {
        html += '<div class="bt-hint" style="margin:8px 0 6px">' +
          esc(L(group.group)) + '</div><div class="bt-chips">';
        group.items.forEach(function (tc) {
          html += '<button type="button" class="bt-chip" data-tc="' + tc +
            '" aria-pressed="' + (d.time_control === tc) + '">' +
            rhythmLabel(tc) + '</button>';
        });
        html += '</div>';
      });
      html += '<div class="bt-section-title">' +
        esc(L('Confronto em jogo único ou ida e volta?')) + '</div>' +
        '<div class="bt-choice-grid">' +
        '<button type="button" class="bt-choice" data-legs="1" ' +
        'aria-pressed="' + (d.legs === 1) + '">' +
        '<span class="bt-choice-icon">' + icon(ICONS.play) + '</span>' +
        '<span><strong>' + esc(L('Jogo único')) + '</strong><span>' +
        esc(L('Uma partida por confronto. Empate no mata-mata tem desempate e Armagedom.')) +
        '</span></span></button>' +
        '<button type="button" class="bt-choice" data-legs="2" ' +
        'aria-pressed="' + (d.legs === 2) + '">' +
        '<span class="bt-choice-icon">' + icon(ICONS.swap) + '</span>' +
        '<span><strong>' + esc(L('Ida e volta')) + '</strong><span>' +
        esc(L('Duas partidas por confronto, cores invertidas. Vale o agregado; empatou, Armagedom decide.')) +
        '</span></span></button></div>' +
        '<p class="bt-hint" style="margin-top:14px">' +
        esc(L('Um ritmo só para o torneio inteiro. As cores são sorteadas de forma justa e você nunca joga 3 seguidas da mesma cor.')) +
        '</p>';
      bodyEl.innerHTML = html;
      bodyEl.querySelectorAll('[data-format]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          d.format = btn.getAttribute('data-format');
          if (FORMATS[d.format].sizes.indexOf(d.size) < 0) {
            d.size = FORMATS[d.format].sizes[0];
          }
          trimDraftBots();
          renderCreate();
        });
      });
      bodyEl.querySelectorAll('[data-size]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          d.size = parseInt(btn.getAttribute('data-size'), 10);
          trimDraftBots();
          renderCreate();
        });
      });
      bodyEl.querySelectorAll('[data-legs]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          d.legs = parseInt(btn.getAttribute('data-legs'), 10);
          renderCreate();
        });
      });
      bodyEl.querySelectorAll('[data-tc]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          d.time_control = btn.getAttribute('data-tc');
          renderCreate();
        });
      });
      footEl.innerHTML = '<button type="button" class="bt-btn" id="bt-next">' +
        esc(L('Continuar')) + '</button>';
      footEl.querySelector('#bt-next').addEventListener('click', function () {
        state.step = 2;
        renderCreate();
        loadCatalog(true);
      });
    } else if (state.step === 2) {
      renderStep2();
    } else {
      renderStep3();
    }
    bodyEl.scrollTop = 0;
  }

  function trimDraftBots() {
    var max = state.draft.size - 1;
    if (state.draft.bots.length > max) {
      state.draft.bots = state.draft.bots.slice(0, max);
    }
  }

  function renderStep2() {
    var d = state.draft;
    var vagas = d.size - 1;
    var html = offlineBanner();
    html += '<div class="bt-section-title">' +
      esc(TF('Quem entra? ({n} vagas de bot)', { n: vagas })) + '</div>' +
      '<p class="bt-hint">' +
      esc(L('Toque numa vaga para escolher o bot. Vaga vazia é sorteada ao confirmar.')) +
      '</p><div class="bt-slots" style="margin-top:10px">';
    for (var i = 0; i < vagas; i += 1) {
      var identity = d.bots[i];
      var bot = identity ? state.chosen[identity] : null;
      if (bot) {
        html += '<button type="button" class="bt-slot bt-filled" ' +
          'data-slot="' + i + '">' +
          (bot.seal ? '<span class="bt-seal">' + esc(bot.seal) + '</span>' : '') +
          '<span><span class="bt-slot-name">' + esc(bot.name) + '</span>' +
          (bot.amistoso
            ? ' <span class="bt-tag">' + esc(L('amistoso')) + '</span>' : '') +
          '<span class="bt-slot-meta" style="display:block">' +
          esc(bot.country || '') + ' · ' + bot.rating + '</span></span>' +
          '<span class="bt-slot-x" data-remove="' + i + '" ' +
          'aria-label="' + esc(L('Tirar bot')) + '">' +
          icon(ICONS.close, 18) + '</span></button>';
      } else {
        html += '<button type="button" class="bt-slot" data-slot="' + i +
          '"><span class="bt-slot-name">' + esc(L('Vaga sorteada')) +
          '</span><span class="bt-slot-meta">' +
          esc(L('toque para escolher')) + '</span></button>';
      }
    }
    html += '</div>';
    var restantes = vagas - d.bots.length;
    if (restantes > 0) {
      html += '<div class="bt-section-title">' +
        esc(TF('Sortear as {n} vagas restantes de:', { n: restantes })) +
        '</div><select class="bt-select" id="bt-universe">';
      UNIVERSES.forEach(function (pair) {
        html += '<option value="' + pair[0] + '"' +
          (d.fill_universe === pair[0] ? ' selected' : '') + '>' +
          esc(L(pair[1])) + '</option>';
      });
      html += '</select>';
    }
    bodyEl.innerHTML = html;
    bodyEl.querySelectorAll('[data-slot]').forEach(function (btn) {
      btn.addEventListener('click', function (event) {
        var remove = event.target.closest('[data-remove]');
        if (remove) {
          d.bots.splice(parseInt(remove.getAttribute('data-remove'), 10), 1);
          renderStep2();
          return;
        }
        openPicker();
      });
    });
    var universe = bodyEl.querySelector('#bt-universe');
    if (universe) {
      universe.addEventListener('change', function () {
        d.fill_universe = universe.value;
      });
    }
    footEl.innerHTML =
      '<button type="button" class="bt-btn bt-btn-ghost" id="bt-dice">' +
      icon(ICONS.dice, 20) + ' ' + esc(L('Sortear tudo')) + '</button>' +
      '<button type="button" class="bt-btn" id="bt-next">' +
      esc(L('Continuar')) + '</button>';
    footEl.querySelector('#bt-dice').addEventListener('click', function () {
      d.bots = [];
      renderStep2();
    });
    footEl.querySelector('#bt-next').addEventListener('click', function () {
      state.step = 3;
      renderCreate();
    });
  }

  function estimatedPrizes() {
    var d = state.draft;
    var chosenRatings = d.bots.map(function (identity) {
      return state.chosen[identity] ? state.chosen[identity].rating : null;
    }).filter(function (r) { return r != null; });
    if (chosenRatings.length !== d.size - 1 || state.playerRating == null) {
      return null;
    }
    var average = chosenRatings.reduce(function (a, b) { return a + b; }, 0) /
      chosenRatings.length;
    var factor = Math.max(0.5, Math.min(1.5,
      1 + (average - state.playerRating) / 800));
    var base = PRIZE_BASE[d.format][d.size] * factor;
    var shares = d.format === 'league'
      ? { 1: 1, 2: 0.4, 3: 0.2 } : { 1: 1, 2: 0.4, 3: 0.2, 4: 0.1 };
    var prizes = {};
    Object.keys(shares).forEach(function (place) {
      prizes[place] = Math.max(1, Math.floor(base * shares[place]));
    });
    return { average: Math.round(average), prizes: prizes };
  }

  function renderStep3() {
    var d = state.draft;
    var estimate = estimatedPrizes();
    var html = offlineBanner();
    html += '<div class="bt-section-title">' +
      esc(L('Nome do torneio')) + '</div>' +
      '<input class="bt-input" id="bt-name" maxlength="40" ' +
      'placeholder="' + esc(L('Ex.: Copa Capivara')) + '" value="' +
      esc(d.name) + '">' +
      '<p class="bt-hint">' +
      esc(L('Vazio ganha um nome sugerido. Só você vê o seu torneio.')) +
      '</p>';
    html += '<div class="bt-section-title">' + esc(L('Resumo')) + '</div>' +
      '<div class="bt-summary">' +
      '<div class="bt-sum-row"><span>' + esc(L('Formato')) +
      '</span><strong>' + esc(L(FORMATS[d.format].name)) + ' · ' +
      d.size + ' ' + esc(L('jogadores')) + '</strong></div>' +
      '<div class="bt-sum-row"><span>' + esc(L('Ritmo')) +
      '</span><strong>' + rhythmLabel(d.time_control) + '</strong></div>' +
      '<div class="bt-sum-row"><span>' + esc(L('Confrontos')) +
      '</span><strong>' + esc(L(d.legs === 2
        ? 'Ida e volta (agregado)' : 'Jogo único')) + '</strong></div>' +
      '<div class="bt-sum-row"><span>' + esc(L('Bots escolhidos')) +
      '</span><strong>' + d.bots.length + ' ' + esc(L('de')) + ' ' +
      (d.size - 1) + '</strong></div>';
    if (estimate) {
      html += '<div class="bt-sum-row"><span>' +
        esc(L('Força média dos bots')) + '</span><strong>' +
        estimate.average + '</strong></div>';
      Object.keys(estimate.prizes).forEach(function (place) {
        html += '<div class="bt-sum-row"><span>' +
          esc(TF('{n}º lugar', { n: place })) + '</span><strong>' +
          estimate.prizes[place] + ' camarcoins</strong></div>';
      });
    }
    html += '</div>';
    if (!estimate) {
      html += '<p class="bt-hint" style="margin-top:10px">' +
        esc(L('O prêmio é calculado ao confirmar, conforme os bots sorteados, e aparece na central antes da primeira partida. Dá para cancelar antes de jogar.')) +
        '</p>';
    } else if (state.playerRating != null &&
               estimate.average - state.playerRating >= 600) {
      html += '<div class="bt-warn">' +
        esc(L('Campo bem mais forte que você: o prêmio é maior, mas o título vai ser difícil.')) +
        '</div>';
    } else if (state.playerRating != null &&
               state.playerRating - estimate.average >= 600) {
      html += '<div class="bt-warn">' +
        esc(L('Campo bem mais fraco que você: o prêmio fica reduzido.')) +
        '</div>';
    }
    html += '<div class="bt-section-title">' + esc(L('Regras rápidas')) +
      '</div><ul class="bt-rules">' +
      '<li>' + esc(L('Você joga suas partidas de verdade; bot contra bot é simulado e revelado a cada rodada.')) + '</li>' +
      '<li>' + esc(L('Sem dica e sem voltar lance dentro do torneio.')) + '</li>' +
      '<li>' + esc(L(d.legs === 2
        ? 'Ida e volta: duas partidas de cores invertidas; quem somar mais no agregado avança. Agregado empatado vai para o Armagedom (empate classifica as pretas).'
        : 'Empate no mata-mata: desempate com cores trocadas; empatou de novo, Armagedom (empate classifica as pretas).')) + '</li>' +
      '<li>' + esc(L('Prêmio em camarcoins por colocação, com teto de 25 por dia em torneios. Sem taxa de entrada.')) + '</li>' +
      '<li>' + esc(L('Um torneio ativo por vez. Ele fica salvo: saia e volte quando quiser (expira em 30 dias sem jogar).')) + '</li>' +
      '</ul>';
    bodyEl.innerHTML = html;
    var nameInput = bodyEl.querySelector('#bt-name');
    nameInput.addEventListener('input', function () {
      d.name = nameInput.value;
    });
    footEl.innerHTML =
      '<button type="button" class="bt-btn bt-btn-amber" id="bt-create">' +
      icon(ICONS.trophy, 20) + ' ' + esc(L('Começar torneio')) + '</button>';
    footEl.querySelector('#bt-create').addEventListener('click', createTournament);
  }

  function createTournament() {
    if (state.busy) return;
    state.busy = true;
    var btn = footEl.querySelector('#bt-create');
    if (btn) btn.disabled = true;
    var d = state.draft;
    api('/tournaments/bots', {
      method: 'POST',
      body: { name: d.name, format: d.format, size: d.size,
              legs: d.legs || 1,
              time_control: d.time_control, bots: d.bots,
              fill_universe: d.fill_universe }
    }).then(function (data) {
      state.tournament = data.tournament;
      cacheTournament(data.tournament);
      state.draft = null;
      state.view = 'central';
      state.tab = 'tabela';
      render();
      renderCard();
      toast(L('Torneio criado. Boa sorte!'));
    }).catch(function (err) {
      if (err.data && err.data.tournament_id) {
        refreshActive().then(function () {
          state.view = 'central';
          render();
        });
      }
      toast(err.message, 'error');
    }).then(function () {
      state.busy = false;
      if (btn) btn.disabled = false;
    });
  }

  // ------------------------------------------------------------------
  // Seletor de bots (folha por cima do passo 2)
  // ------------------------------------------------------------------
  function openPicker() {
    pickerEl.classList.add('bt-open');
    renderPicker();
    loadCatalog(true);
  }

  function renderPicker() {
    var p = state.picker;
    var tabs = [['oficiais', 'Oficiais'], ['lendas', 'Lendas'],
                ['especiais', 'Especiais'], ['bermuda', 'Bermuda']];
    var html = '<div class="bt-head">' +
      '<button type="button" class="bt-icon-btn" id="bt-picker-back" ' +
      'aria-label="' + esc(L('Voltar')) + '">' + icon(ICONS.back) +
      '</button><h2>' + esc(L('Escolher bot')) + '</h2></div>' +
      '<div class="bt-tabs" role="tablist">';
    tabs.forEach(function (pair) {
      html += '<button type="button" class="bt-tab" role="tab" ' +
        'data-tab="' + pair[0] + '" aria-selected="' +
        (p.tab === pair[0]) + '">' + esc(L(pair[1])) + '</button>';
    });
    html += '</div><div class="bt-picker-tools">';
    if (p.tab === 'bermuda') {
      html += '<input class="bt-input" id="bt-search" type="search" ' +
        'placeholder="' + esc(L('Buscar pelo nome')) + '" value="' +
        esc(p.q) + '">' +
        '<div class="bt-row">' +
        '<select class="bt-select" id="bt-min" aria-label="' +
        esc(L('Rating mínimo')) + '"><option value="">' +
        esc(L('Rating mínimo')) + '</option>' +
        [400, 800, 1200, 1600, 2000, 2400].map(function (v) {
          return '<option value="' + v + '"' +
            (String(p.min) === String(v) ? ' selected' : '') + '>' +
            v + '+</option>';
        }).join('') + '</select>' +
        '<select class="bt-select" id="bt-max" aria-label="' +
        esc(L('Rating máximo')) + '"><option value="">' +
        esc(L('Rating máximo')) + '</option>' +
        [800, 1200, 1600, 2000, 2400, 3000].map(function (v) {
          return '<option value="' + v + '"' +
            (String(p.max) === String(v) ? ' selected' : '') + '">' +
            L('até') + ' ' + v + '</option>';
        }).join('') + '</select></div>';
    }
    html += '</div><div class="bt-bot-list" id="bt-bot-list"></div>';
    pickerEl.innerHTML = html;
    pickerEl.querySelector('#bt-picker-back').addEventListener(
      'click', function () { pickerEl.classList.remove('bt-open'); });
    pickerEl.querySelectorAll('[data-tab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        p.tab = btn.getAttribute('data-tab');
        renderPicker();
        loadCatalog(true);
      });
    });
    var search = pickerEl.querySelector('#bt-search');
    if (search) {
      var timer = null;
      search.addEventListener('input', function () {
        clearTimeout(timer);
        timer = setTimeout(function () {
          p.q = search.value.trim();
          loadCatalog(true);
        }, 350);
      });
    }
    ['min', 'max'].forEach(function (key) {
      var select = pickerEl.querySelector('#bt-' + key);
      if (select) {
        select.addEventListener('change', function () {
          p[key] = select.value;
          loadCatalog(true);
        });
      }
    });
    renderBotList();
  }

  function loadCatalog(reset) {
    var p = state.picker;
    if (reset) { p.offset = 0; p.bots = []; }
    if (p.loading) return Promise.resolve();
    p.loading = true;
    var params = new URLSearchParams({
      tab: p.tab, time_control: state.draft.time_control,
      limit: '40', offset: String(p.offset),
      exclude: state.draft.bots.join(',')
    });
    if (p.tab === 'bermuda') {
      if (p.q) params.set('q', p.q);
      if (p.min) params.set('min_rating', p.min);
      if (p.max) params.set('max_rating', p.max);
    }
    return api('/tournaments/bots/catalog?' + params.toString())
      .then(function (data) {
        state.playerRating = data.player_rating;
        p.total = data.total;
        p.bots = p.bots.concat(data.bots);
        p.offset = p.bots.length;
        renderBotList();
      }).catch(function (err) {
        toast(err.message, 'error');
      }).then(function () { p.loading = false; });
  }

  function renderBotList() {
    var list = pickerEl.querySelector('#bt-bot-list');
    if (!list) return;
    var p = state.picker;
    if (!p.bots.length) {
      list.innerHTML = '<div class="bt-empty">' +
        esc(L('Nenhum bot encontrado com esses filtros.')) + '</div>';
      return;
    }
    var html = '';
    p.bots.forEach(function (bot, index) {
      html += '<button type="button" class="bt-bot" data-bot="' + index +
        '">' + (bot.seal
          ? '<span class="bt-seal">' + esc(bot.seal) + '</span>' : '') +
        '<span><span class="bt-slot-name">' + esc(bot.name) + '</span>' +
        (bot.amistoso
          ? ' <span class="bt-tag">' + esc(L('amistoso')) + '</span>' : '') +
        '<span class="bt-slot-meta" style="display:block">' +
        esc(bot.country || '') + '</span></span>' +
        '<span class="bt-bot-rating">' + bot.rating + '</span></button>';
    });
    if (p.bots.length < p.total) {
      html += '<button type="button" class="bt-btn bt-btn-ghost" ' +
        'id="bt-more">' + esc(L('Mostrar mais')) + '</button>';
    }
    list.innerHTML = html;
    list.querySelectorAll('[data-bot]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var bot = p.bots[parseInt(btn.getAttribute('data-bot'), 10)];
        if (state.draft.bots.length < state.draft.size - 1 &&
            state.draft.bots.indexOf(bot.identity) < 0) {
          state.draft.bots.push(bot.identity);
          state.chosen[bot.identity] = bot;
        }
        pickerEl.classList.remove('bt-open');
        renderStep2();
      });
    });
    var more = list.querySelector('#bt-more');
    if (more) {
      more.addEventListener('click', function () { loadCatalog(false); });
    }
  }

  // ------------------------------------------------------------------
  // Central do torneio
  // ------------------------------------------------------------------
  var NAME_EFFECT_CLS = { name_effect_penta: 'penta-name-effect',
    name_color_mata: 'name-color-mata',
    name_color_atlantico: 'name-color-atlantico',
    name_color_ipe: 'name-color-ipe' };
  function nameEffectCls(player) {
    return (player && NAME_EFFECT_CLS[player.name_effect]) || '';
  }
  function playerBySlot(t, slot) {
    return t.players.find(function (p) { return p.slot === slot; }) || {};
  }
  function scoreText(fixture) {
    if (fixture.status !== 'encerrado') {
      return fixture.status === 'jogando' ? '•' : 'x';
    }
    if (fixture.result === 'white') return '1-0';
    if (fixture.result === 'black') return '0-1';
    return '½-½';
  }
  function fixtureHtml(t, fixture) {
    var white = playerBySlot(t, fixture.white_slot);
    var black = playerBySlot(t, fixture.black_slot);
    function side(player, slot, align) {
      var winner = fixture.status === 'encerrado' &&
        fixture.winner_slot === slot;
      return '<span class="bt-side' + (align ? ' bt-right' : '') + '">' +
        '<span class="bt-side-name' + (winner ? ' bt-winner' : '') +
        ' ' + nameEffectCls(player) + '">' +
        esc(player.name || '?') +
        (player.is_player
          ? ' <span class="bt-tag bt-tag-green">' + esc(L('você')) +
            '</span>' : '') + '</span>' +
        '<span class="bt-side-meta">' + esc(player.country || '') + ' · ' +
        (player.rating || '') + '</span></span>';
    }
    var tags = '';
    if (fixture.simulated && fixture.status === 'encerrado') {
      tags += ' <span class="bt-tag bt-tag-gray">' +
        esc(L('simulado')) + '</span>';
    }
    if (fixture.walkover) {
      tags += ' <span class="bt-tag">' + esc(L('WO')) + '</span>';
    }
    if (fixture.armagedom) {
      tags += ' <span class="bt-tag">Armagedom</span>';
    }
    return '<button type="button" class="bt-fixture' +
      (fixture.is_player ? ' bt-me' : '') + '" data-tie="' +
      fixture.id + '">' + side(white, fixture.white_slot, false) +
      '<span class="bt-score' +
      (fixture.status === 'jogando' ? ' bt-live' : '') + '">' +
      scoreText(fixture) + '</span>' +
      side(black, fixture.black_slot, true) + '</button>' +
      (tags ? '<div style="margin:-4px 4px 8px">' + tags + '</div>' : '');
  }

  function standingsHtml(t) {
    var html = '';
    t.standings.forEach(function (table) {
      if (table.group) {
        html += '<div class="bt-round-title">' +
          esc(TF('Grupo {g}',
            { g: String.fromCharCode(64 + table.group) })) + '</div>';
      }
      html += '<div class="bt-table-wrap"><table class="bt-table">' +
        '<thead><tr><th>#</th><th>' + esc(L('Jogador')) + '</th>' +
        '<th class="bt-num">' + esc(L('Pts')) + '</th>' +
        '<th class="bt-num">V</th><th class="bt-num">E</th>' +
        '<th class="bt-num">D</th><th class="bt-num">SB</th></tr></thead>' +
        '<tbody>';
      table.order.forEach(function (slot, index) {
        var player = playerBySlot(t, slot);
        var stats = table.stats[String(slot)] || {};
        var zone = (t.format === 'groups' && index < 2) ||
                   (t.format === 'league' && index < 3);
        html += '<tr class="' + (player.is_player ? 'bt-me ' : '') +
          (zone ? 'bt-zone' : '') + '"><td>' + (index + 1) + '</td><td>' +
          '<span class="' + nameEffectCls(player) + '">' +
          esc(player.name || '?') + '</span>' +
          (player.is_player
            ? ' <span class="bt-tag bt-tag-green">' + esc(L('você')) +
              '</span>' : '') + '</td>' +
          '<td class="bt-num"><strong>' +
          String(stats.points != null ? stats.points : 0)
            .replace('.', ',') + '</strong></td>' +
          '<td class="bt-num">' + (stats.wins || 0) + '</td>' +
          '<td class="bt-num">' + (stats.draws || 0) + '</td>' +
          '<td class="bt-num">' + (stats.losses || 0) + '</td>' +
          '<td class="bt-num">' +
          String(stats.sonneborn != null ? stats.sonneborn : 0)
            .replace('.', ',') + '</td></tr>';
      });
      html += '</tbody></table></div>';
    });
    html += '<p class="bt-hint" style="margin-top:10px">' +
      esc(L('Desempates: confronto direto, Sonneborn-Berger (SB), vitórias, vitórias de pretas e seed.')) +
      '</p>';
    return html;
  }

  // ------------------------------------------------------------------
  // Chaveamento com zoom (Beta 352): bots e online no mesmo desenho
  // ------------------------------------------------------------------
  function isOnline(t) { return !!(t && t.online); }
  function fixtureWhiteId(t, f) {
    return isOnline(t) ? f.white_user : f.white_slot;
  }
  function fixtureBlackId(t, f) {
    return isOnline(t) ? f.black_user : f.black_slot;
  }
  function fixtureWinnerId(t, f) {
    return isOnline(t) ? f.winner_user : f.winner_slot;
  }
  function playerInfo(t, id) {
    if (id == null || id === '') return null;
    var found = (t.players || []).find(function (p) {
      return isOnline(t) ? p.username === id : p.slot === id;
    });
    return found || { name: String(id), rating: '', seed: '' };
  }
  function tieKey(f) {
    return [f.stage, f.round, f.group || 0, f.bracket_index].join(':');
  }
  function tieFixtures(t, fixture) {
    return t.fixtures.filter(function (f) {
      return tieKey(f) === tieKey(fixture);
    }).sort(function (a, b) {
      return (a.leg || 1) - (b.leg || 1) || a.attempt - b.attempt;
    });
  }
  function tieAggregate(t, fixture) {
    var legs = tieFixtures(t, fixture).filter(function (f) {
      return (f.leg || 1) in { 1: 1, 2: 1 } &&
        f.status === 'encerrado';
    });
    if (!legs.length) return null;
    var a = fixtureWhiteId(t, fixture), b = fixtureBlackId(t, fixture);
    var points = {};
    points[a] = 0; points[b] = 0;
    legs.forEach(function (f) {
      var wp = f.white_points != null ? f.white_points
        : (f.result === 'white' ? 1 : f.result === 'draw' ? 0.5 : 0);
      points[fixtureWhiteId(t, f)] += wp;
      points[fixtureBlackId(t, f)] += 1 - wp;
    });
    return { a: a, b: b, pointsA: points[a], pointsB: points[b] };
  }
  function tieWinnerId(t, fixture) {
    var all = tieFixtures(t, fixture);
    var decider = all.find(function (f) {
      return (f.leg || 1) === 3 && f.status === 'encerrado';
    });
    if (decider) return fixtureWinnerId(t, decider);
    if (t.legs === 2) {
      var agg = tieAggregate(t, fixture);
      var closed = all.filter(function (f) {
        return (f.leg || 1) <= 2;
      }).every(function (f) { return f.status === 'encerrado'; });
      if (agg && closed && agg.pointsA !== agg.pointsB) {
        return agg.pointsA > agg.pointsB ? agg.a : agg.b;
      }
      return null;
    }
    var chain = all.slice().sort(function (x, y) {
      return x.attempt - y.attempt;
    });
    for (var i = chain.length - 1; i >= 0; i -= 1) {
      if (chain[i].status === 'encerrado' &&
          fixtureWinnerId(t, chain[i]) != null) {
        return fixtureWinnerId(t, chain[i]);
      }
    }
    return null;
  }
  function tieStatus(t, fixture) {
    var all = tieFixtures(t, fixture);
    if (all.some(function (f) { return f.status === 'jogando'; })) {
      return 'jogando';
    }
    if (tieWinnerId(t, fixture) != null ||
        all.every(function (f) { return f.status === 'encerrado'; })) {
      return 'encerrado';
    }
    if (all.some(function (f) { return f.status === 'pendente'; })) {
      return 'pendente';
    }
    return 'aguardando';
  }
  function statusLabel(status) {
    return L({ jogando: 'Jogando agora', encerrado: 'Encerrado',
               pendente: 'A jogar',
               aguardando: 'Aguardando adversário' }[status] || status);
  }
  function pointsText(points) {
    return String(points).replace('.5', ',5').replace('.', ',');
  }
  function tieScoreText(t, fixture) {
    if (t.legs === 2) {
      var agg = tieAggregate(t, fixture);
      if (agg) {
        return pointsText(agg.pointsA) + ' x ' + pointsText(agg.pointsB);
      }
      return 'x';
    }
    var all = tieFixtures(t, fixture);
    var last = all[all.length - 1];
    return last ? scoreText(last) : 'x';
  }
  function isMyTie(t, fixture) {
    return !!fixture.is_player;
  }
  function tieCardHtml(t, fixture) {
    var white = playerInfo(t, fixtureWhiteId(t, fixture));
    var black = playerInfo(t, fixtureBlackId(t, fixture));
    var winner = tieWinnerId(t, fixture);
    var status = tieStatus(t, fixture);
    var championId = isOnline(t) ? t.champion_username
      : (t.players.find(function (p) {
          return p.placement === 1;
        }) || {}).slot;
    function row(player, id) {
      var isWinner = winner != null && winner === id;
      var isChampion = championId != null && championId === id &&
        fixture.stage === 'final';
      return '<span class="bt-tie-row' + (isWinner ? ' bt-tie-winner' : '') +
        (isChampion ? ' bt-tie-champion' : '') + '">' +
        '<span class="bt-tie-name">' +
        (isChampion ? icon(ICONS.trophy, 16) + ' ' : '') +
        esc(player ? player.name : L('A definir')) +
        (player && player.is_player
          ? ' <span class="bt-tag bt-tag-green">' + esc(L('você')) +
            '</span>' : '') +
        '</span><span class="bt-tie-meta">' +
        (player && player.seed ? '#' + player.seed + ' · ' : '') +
        (player && player.rating ? player.rating : '') +
        '</span></span>';
    }
    return '<button type="button" class="bt-tie' +
      (isMyTie(t, fixture) ? ' bt-tie-me' : '') +
      ' bt-tie-' + status + '" data-tie="' + fixture.id + '">' +
      row(white, fixtureWhiteId(t, fixture)) +
      '<span class="bt-tie-score">' + esc(tieScoreText(t, fixture)) +
      (t.legs === 2
        ? ' <small>' + esc(L('agregado')) + '</small>' : '') + '</span>' +
      row(black, fixtureBlackId(t, fixture)) +
      '<span class="bt-tie-status">' + esc(statusLabel(status)) +
      '</span></button>';
  }
  function bracketHtml(t) {
    var order = ['oitavas', 'quartas', 'semi', 'final', 'terceiro'];
    var columns = [];
    order.forEach(function (stage) {
      var fixtures = t.fixtures.filter(function (f) {
        return f.stage === stage && (f.leg || 1) === 1 &&
          f.attempt === 1;
      }).sort(function (a, b) {
        return a.bracket_index - b.bracket_index;
      });
      if (fixtures.length) columns.push([stage, fixtures]);
    });
    if (!columns.length) {
      return '<div class="bt-empty">' +
        esc(L('A chave aparece aqui quando o mata-mata começar.')) +
        '</div>';
    }
    var html = '<div class="bt-bracket-tools">' +
      '<span class="bt-hint">' +
      esc(L('Toque num confronto para ver o resultado. Arraste e use a pinça ou os botões para dar zoom.')) +
      '</span><span class="bt-zoom-btns">' +
      '<button type="button" class="bt-zoom-btn" data-zoom="out" ' +
      'aria-label="' + esc(L('Diminuir zoom')) + '">−</button>' +
      '<button type="button" class="bt-zoom-btn" data-zoom="me" ' +
      'aria-label="' + esc(L('Ir para o meu confronto')) + '">' +
      icon(ICONS.trophy, 18) + '</button>' +
      '<button type="button" class="bt-zoom-btn" data-zoom="reset" ' +
      'aria-label="' + esc(L('Zoom inicial')) + '">1:1</button>' +
      '<button type="button" class="bt-zoom-btn" data-zoom="in" ' +
      'aria-label="' + esc(L('Aumentar zoom')) + '">+</button>' +
      '</span></div>' +
      '<div class="bt-bracket-viewport" id="bt-bracket-viewport">' +
      '<div class="bt-bracket-stage" id="bt-bracket-stage">';
    columns.forEach(function (pair) {
      html += '<section class="bt-bracket-col" data-stage="' + pair[0] +
        '"><h3>' + esc(L(STAGE_NAMES[pair[0]] || pair[0])) + '</h3>' +
        '<div class="bt-bracket-col-body">';
      pair[1].forEach(function (fixture) {
        html += tieCardHtml(t, fixture);
      });
      html += '</div></section>';
    });
    var championName = isOnline(t) ? t.champion_name : t.champion_name;
    if (championName) {
      html += '<section class="bt-bracket-col bt-bracket-champion">' +
        '<h3>' + esc(L('Campeão')) + '</h3><div class="bt-champion-card">' +
        icon(ICONS.trophy, 34) + '<strong>' + esc(championName) +
        '</strong></div></section>';
    }
    html += '</div></div>';
    return html;
  }
  function bindTieCards(t) {
    bodyEl.querySelectorAll('[data-tie]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (btn.getAttribute('data-dragged') === '1') {
          btn.removeAttribute('data-dragged');
          return;
        }
        var fixture = t.fixtures.find(function (f) {
          return String(f.id) === btn.getAttribute('data-tie');
        });
        if (fixture) openTieDetail(t, fixture);
      });
    });
  }
  function bindBracket(t) {
    var viewport = bodyEl.querySelector('#bt-bracket-viewport');
    var stage = bodyEl.querySelector('#bt-bracket-stage');
    if (!viewport || !stage) return;
    var view = { scale: 1, x: 0, y: 0 };
    function apply() {
      view.scale = Math.max(0.45, Math.min(2.2, view.scale));
      var maxX = 24, maxY = 24;
      var minX = Math.min(0, viewport.clientWidth -
        stage.scrollWidth * view.scale - 24);
      var minY = Math.min(0, viewport.clientHeight -
        stage.scrollHeight * view.scale - 24);
      view.x = Math.max(minX, Math.min(maxX, view.x));
      view.y = Math.max(minY, Math.min(maxY, view.y));
      stage.style.transform = 'translate(' + view.x + 'px,' + view.y +
        'px) scale(' + view.scale + ')';
    }
    function centerOn(el) {
      if (!el) { view.x = 0; view.y = 0; apply(); return; }
      var stageRect = stage.getBoundingClientRect();
      var rect = el.getBoundingClientRect();
      var cx = (rect.left - stageRect.left) / view.scale +
        rect.width / view.scale / 2;
      var cy = (rect.top - stageRect.top) / view.scale +
        rect.height / view.scale / 2;
      view.x = viewport.clientWidth / 2 - cx * view.scale;
      view.y = Math.min(0, viewport.clientHeight / 2 - cy * view.scale);
      apply();
    }
    function myCard() {
      return stage.querySelector('.bt-tie-me:not(.bt-tie-encerrado)') ||
        stage.querySelector('.bt-tie-me');
    }
    function reset() {
      view.scale = viewport.clientWidth < 560 ? 0.92 : 1;
      view.x = 0; view.y = 0;
      apply();
      var mine = myCard();
      if (mine && stage.scrollWidth * view.scale >
          viewport.clientWidth) centerOn(mine);
    }
    bodyEl.querySelectorAll('[data-zoom]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var action = btn.getAttribute('data-zoom');
        if (action === 'in') view.scale *= 1.2;
        else if (action === 'out') view.scale /= 1.2;
        else if (action === 'me') { centerOn(myCard()); return; }
        else { reset(); return; }
        apply();
      });
    });
    var pointers = {};
    var lastDistance = 0, moved = 0, lastX = 0, lastY = 0;
    viewport.addEventListener('pointerdown', function (event) {
      pointers[event.pointerId] = { x: event.clientX, y: event.clientY };
      lastX = event.clientX; lastY = event.clientY; moved = 0;
      viewport.setPointerCapture(event.pointerId);
    });
    viewport.addEventListener('pointermove', function (event) {
      if (!pointers[event.pointerId]) return;
      pointers[event.pointerId] = { x: event.clientX, y: event.clientY };
      var ids = Object.keys(pointers);
      if (ids.length === 2) {
        var a = pointers[ids[0]], b = pointers[ids[1]];
        var distance = Math.hypot(a.x - b.x, a.y - b.y);
        if (lastDistance) {
          view.scale *= distance / lastDistance;
          apply();
        }
        lastDistance = distance;
        moved += 10;
        return;
      }
      var dx = event.clientX - lastX, dy = event.clientY - lastY;
      lastX = event.clientX; lastY = event.clientY;
      moved += Math.abs(dx) + Math.abs(dy);
      if (moved > 6) {
        view.x += dx; view.y += dy;
        apply();
      }
    });
    function endPointer(event) {
      delete pointers[event.pointerId];
      lastDistance = 0;
      if (moved > 8) {
        var card = event.target.closest('[data-tie]');
        if (card) card.setAttribute('data-dragged', '1');
      }
    }
    viewport.addEventListener('pointerup', endPointer);
    viewport.addEventListener('pointercancel', endPointer);
    viewport.addEventListener('wheel', function (event) {
      if (!event.ctrlKey) return;
      event.preventDefault();
      view.scale *= event.deltaY < 0 ? 1.1 : 0.9;
      apply();
    }, { passive: false });
    requestAnimationFrame(reset);
  }
  function legLabel(f) {
    if ((f.leg || 1) === 3) return 'Armagedom';
    if (f.armagedom) return 'Armagedom';
    if (f.attempt > 1) return L('Desempate');
    if ((f.leg || 1) === 2) return L('Volta');
    return L('Ida');
  }
  function openTieDetail(t, fixture) {
    var all = tieFixtures(t, fixture);
    var white = playerInfo(t, fixtureWhiteId(t, fixture));
    var black = playerInfo(t, fixtureBlackId(t, fixture));
    var winner = tieWinnerId(t, fixture);
    var winnerInfo = winner != null ? playerInfo(t, winner) : null;
    var html = '<div class="bt-head">' +
      '<button type="button" class="bt-icon-btn" id="bt-detail-back" ' +
      'aria-label="' + esc(L('Voltar')) + '">' + icon(ICONS.back) +
      '</button><h2>' + esc(stageLabel(fixture)) + '</h2></div>' +
      '<div class="bt-detail-body">' +
      '<div class="bt-detail-vs"><strong>' +
      esc(white ? white.name : L('A definir')) + '</strong>' +
      '<span class="bt-detail-score">' +
      esc(tieScoreText(t, fixture)) + '</span><strong>' +
      esc(black ? black.name : L('A definir')) + '</strong></div>' +
      '<p class="bt-hint" style="text-align:center">' +
      esc(statusLabel(tieStatus(t, fixture))) +
      (t.legs === 2 ? ' · ' + esc(L('ida e volta, vale o agregado'))
                    : '') + '</p>';
    all.forEach(function (f) {
      var fw = playerInfo(t, fixtureWhiteId(t, f));
      var fb = playerInfo(t, fixtureBlackId(t, f));
      html += '<div class="bt-detail-leg">' +
        '<div class="bt-detail-leg-head"><strong>' +
        esc(t.legs === 2 || f.attempt > 1 || f.armagedom
          ? legLabel(f) : L('Partida')) + '</strong>' +
        '<span>' + esc(statusLabel(
          f.status === 'encerrado' ? 'encerrado'
            : f.status === 'jogando' ? 'jogando'
            : f.status === 'pendente' ? 'pendente' : 'aguardando')) +
        '</span></div>' +
        '<div class="bt-detail-leg-row"><span>' +
        esc(fw ? fw.name : '?') + ' (' + esc(L('brancas')) + ')</span>' +
        '<strong>' + esc(scoreText(f)) + '</strong><span>' +
        esc(fb ? fb.name : '?') + ' (' + esc(L('pretas')) +
        ')</span></div>';
      if (f.walkover) {
        html += '<p class="bt-hint">' +
          esc(L('Decidido por WO (ausência ou abandono).')) + '</p>';
      }
      if (f.armagedom && f.result === 'draw') {
        html += '<p class="bt-hint">' +
          esc(L('Armagedom empatado: as pretas avançam.')) + '</p>';
      }
      if (f.game_id && f.status === 'encerrado') {
        html += '<button type="button" class="bt-btn bt-btn-ghost" ' +
          'data-open-game="' + esc(f.game_id) + '">' +
          esc(L('Abrir partida e análise')) + '</button>';
      } else if (f.game_id && f.status === 'jogando') {
        html += '<button type="button" class="bt-btn bt-btn-ghost" ' +
          'data-open-game="' + esc(f.game_id) + '">' +
          esc(L(f.is_player ? 'Entrar na partida'
                            : 'Assistir partida')) + '</button>';
      }
      html += '</div>';
    });
    if (winnerInfo) {
      html += '<div class="bt-detail-winner">' +
        icon(ICONS.trophy, 22) + ' ' +
        esc(TF('{nome} avançou.', { nome: winnerInfo.name })) +
        '</div>';
    } else if (tieStatus(t, fixture) === 'encerrado') {
      html += '<p class="bt-hint">' +
        esc(L('Ninguém avançou deste confronto.')) + '</p>';
    }
    html += '</div>';
    pickerEl.innerHTML = html;
    pickerEl.classList.add('bt-open');
    pickerEl.querySelector('#bt-detail-back').addEventListener(
      'click', function () { pickerEl.classList.remove('bt-open'); });
    pickerEl.querySelectorAll('[data-open-game]').forEach(
      function (btn) {
        btn.addEventListener('click', function () {
          pickerEl.classList.remove('bt-open');
          openGame(btn.getAttribute('data-open-game'));
        });
      });
  }

  function roundsHtml(t) {
    var groups = {};
    var keys = [];
    t.fixtures.forEach(function (fixture) {
      var key = fixture.stage + ':' + fixture.round + ':' + fixture.group;
      if (!groups[key]) { groups[key] = []; keys.push(key); }
      groups[key].push(fixture);
    });
    keys.sort(function (a, b) {
      var fa = groups[a][0], fb = groups[b][0];
      return fa.round - fb.round || fa.group - fb.group;
    });
    var html = '';
    keys.forEach(function (key) {
      var fixtures = groups[key];
      var first = fixtures[0];
      var openRound = fixtures.some(function (f) {
        return f.status !== 'encerrado';
      });
      html += '<details class="bt-round"' + (openRound ? ' open' : '') +
        '><summary>' + esc(stageLabel(first)) + '</summary>';
      fixtures.forEach(function (fixture) {
        html += fixtureHtml(t, fixture);
      });
      html += '</details>';
    });
    return html;
  }

  function participantsHtml(t) {
    var players = t.players.slice().sort(function (a, b) {
      return a.seed - b.seed;
    });
    var html = '<div class="bt-table-wrap"><table class="bt-table">' +
      '<thead><tr><th>Seed</th><th>' + esc(L('Jogador')) + '</th>' +
      '<th class="bt-num">Rating</th><th></th></tr></thead><tbody>';
    players.forEach(function (player) {
      var note = '';
      if (player.placement) note = player.placement + 'º';
      else if (player.eliminated_stage) {
        note = L(STAGE_NAMES[player.eliminated_stage] ||
                 player.eliminated_stage);
      } else if (player.group) {
        note = TF('Grupo {g}',
          { g: String.fromCharCode(64 + player.group) });
      }
      html += '<tr class="' + (player.is_player ? 'bt-me' : '') +
        '"><td>' + player.seed + '</td><td>' +
        (player.seal
          ? '<span class="bt-seal">' + esc(player.seal) + '</span> ' : '') +
        esc(player.name) +
        (player.amistoso
          ? ' <span class="bt-tag">' + esc(L('amistoso')) + '</span>' : '') +
        '</td><td class="bt-num">' + player.rating + '</td><td>' +
        esc(note) + '</td></tr>';
    });
    return html + '</tbody></table></div>';
  }

  function renderCentral() {
    var t = state.tournament;
    setHead(t ? t.name : L('Torneio contra bots'), '');
    if (!t) {
      bodyEl.innerHTML = offlineBanner() +
        '<div class="bt-empty">' +
        esc(L('Você não tem torneio ativo. Monte um campeonato contra os bots e jogue no seu ritmo.')) +
        '</div>';
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-ghost" id="bt-history">' +
        esc(L('Histórico')) + '</button>' +
        '<button type="button" class="bt-btn" id="bt-new">' +
        esc(L('Novo torneio')) + '</button>';
      footEl.querySelector('#bt-new').addEventListener('click', function () {
        newDraft();
        state.view = 'create';
        render();
      });
      footEl.querySelector('#bt-history').addEventListener(
        'click', function () { state.view = 'history'; render(); });
      return;
    }
    var active = t.status === 'ativo' || t.status === 'partida_em_andamento';
    var html = offlineBanner();
    if (!active) {
      html += '<div class="bt-champion">' + icon(ICONS.trophy, 40) +
        '<div class="bt-champion-name">' +
        esc(t.champion_name
          ? TF('Campeão: {nome}', { nome: t.champion_name })
          : L('Torneio encerrado')) + '</div>' +
        '<div class="bt-champion-sub">' + esc(endSummary(t)) + '</div>';
      if (t.prize_paid > 0) {
        html += '<div class="bt-prize">' + icon(ICONS.coin, 24) + ' +' +
          t.prize_paid + ' camarcoins</div>';
      }
      html += '</div>';
    } else if (t.next_match) {
      var nm = t.next_match;
      html += '<div class="bt-next">' +
        '<div class="bt-next-stage">' + esc(stageLabel(nm)) + '</div>' +
        '<div class="bt-next-opp">' +
        esc(TF('Você x {nome}', { nome: nm.opponent_name })) +
        (nm.opponent_seal
          ? ' <span class="bt-seal">' + esc(nm.opponent_seal) + '</span>'
          : '') + '</div>' +
        '<div class="bt-next-meta">' + esc(nm.opponent_country || '') +
        ' · ' + nm.opponent_rating + ' · ' +
        esc(nm.player_color === 'white'
          ? L('você joga de brancas') : L('você joga de pretas')) +
        (nm.armagedom
          ? ' · ' + esc(L('empate classifica as pretas')) : '') +
        '</div>' +
        '<button type="button" class="bt-btn" id="bt-play">' +
        icon(ICONS.play, 20) + ' ' +
        esc(nm.game_id ? L('Continuar partida') : L('Jogar agora')) +
        '</button></div>';
    }
    html += '<div class="bt-meta-line">' + esc(formatLabel(t)) +
      ' · ' + esc(TF('prêmios: campeão {n} camarcoins',
        { n: t.prizes['1'] || 0 })) +
      ' · ' + esc(TF('hoje: {usado} de {teto} camarcoins de torneio',
        { usado: t.prize_today_used, teto: t.prize_daily_cap })) + '</div>';
    if (active && t.expires_at) {
      var daysLeft = Math.floor((t.expires_at * 1000 - Date.now()) /
                                86400000);
      if (daysLeft < 7) {
        html += '<div class="bt-warn">' + icon(ICONS.clock, 18) + ' ' +
          esc(TF('Este torneio expira em {n} dias sem jogar. Jogue uma partida para renovar.',
            { n: Math.max(0, daysLeft) })) + '</div>';
      }
    }
    html += '<div class="bt-tabs" role="tablist" style="padding:0 0 12px">';
    [['tabela', t.format === 'knockout' ? 'Chave' : 'Tabela'],
     ['rodadas', 'Rodadas'], ['participantes', 'Participantes']
    ].forEach(function (pair) {
      html += '<button type="button" class="bt-tab" role="tab" ' +
        'data-ctab="' + pair[0] + '" aria-selected="' +
        (state.tab === pair[0]) + '">' + esc(L(pair[1])) + '</button>';
    });
    html += '</div>';
    if (state.tab === 'rodadas') html += roundsHtml(t);
    else if (state.tab === 'participantes') html += participantsHtml(t);
    else if (t.format === 'knockout') html += bracketHtml(t);
    else if (t.format === 'groups') {
      html += standingsHtml(t) + bracketHtml(t);
    } else html += standingsHtml(t);
    bodyEl.innerHTML = html;
    bodyEl.scrollTop = 0;
    bodyEl.querySelectorAll('[data-ctab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.tab = btn.getAttribute('data-ctab');
        renderCentral();
      });
    });
    var play = bodyEl.querySelector('#bt-play');
    if (play) play.addEventListener('click', startMatch);
    bindBracket(t);
    bindTieCards(t);
    if (active) {
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-danger" id="bt-abandon">' +
        esc(L('Abandonar torneio')) + '</button>' +
        '<button type="button" class="bt-btn bt-btn-ghost" id="bt-history">' +
        esc(L('Histórico')) + '</button>';
      footEl.querySelector('#bt-abandon').addEventListener(
        'click', abandonTournament);
    } else {
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-ghost" id="bt-share">' +
        icon(ICONS.share, 18) + ' ' + esc(L('Compartilhar')) + '</button>' +
        '<button type="button" class="bt-btn" id="bt-new">' +
        esc(L('Novo torneio')) + '</button>';
      footEl.querySelector('#bt-share').addEventListener(
        'click', shareResult);
      footEl.querySelector('#bt-new').addEventListener('click', function () {
        state.tournament = null;
        cacheTournament(null);
        newDraft();
        state.view = 'create';
        render();
        renderCard();
      });
    }
    var history = footEl.querySelector('#bt-history');
    if (history) {
      history.addEventListener('click', function () {
        state.view = 'history';
        render();
      });
    }
  }

  function endSummary(t) {
    if (t.status === 'abandonado') {
      return L('Você abandonou este torneio. Sem prêmio.');
    }
    if (t.status === 'expirado') {
      return L('O torneio expirou após 30 dias sem jogar. Sem prêmio.');
    }
    var text = '';
    if (t.placement) {
      text = TF('Você terminou em {n}º lugar.', { n: t.placement });
    } else if (t.placement_label) {
      text = TF('Você caiu em: {fase}.',
        { fase: L(STAGE_NAMES[t.placement_label] || t.placement_label) });
    }
    if (t.prize_note === 'teto_dia') {
      text += ' ' + TF('O prêmio de {n} camarcoins foi cortado pelo teto diário de torneios.',
        { n: t.prize_due });
    } else if (t.prize_due > 0 && t.prize_paid === 0) {
      text += ' ' + L('Sem prêmio desta vez.');
    }
    return text;
  }

  function startMatch() {
    var t = state.tournament;
    if (!t || state.busy) return;
    state.busy = true;
    var btn = bodyEl.querySelector('#bt-play');
    if (btn) btn.disabled = true;
    api('/tournaments/bots/' + t.id + '/match/start', {
      method: 'POST', body: {}
    }).then(function (data) {
      if (data.tournament) {
        state.tournament = data.tournament;
        cacheTournament(data.tournament);
      }
      applyGameGuards(true);
      return openGame(data.game_id);
    }).catch(function (err) {
      toast(err.message, 'error');
      refreshActive().then(renderCentral);
    }).then(function () {
      state.busy = false;
      if (btn) btn.disabled = false;
    });
  }

  function openGame(gameId) {
    close();
    if (typeof window.__capybaraOpenGame === 'function') {
      window.__capybaraOpenGame(gameId, {});
      return Promise.resolve();
    }
    return api('/game/' + encodeURIComponent(gameId) + '/state')
      .then(function (gameState) {
        if (typeof window.setupActiveGame === 'function') {
          window.setupActiveGame(gameState);
        } else {
          window.location.reload();
        }
      }).catch(function () { window.location.reload(); });
  }

  // Esconde dica/voltar/revanche na partida de torneio (o servidor
  // também recusa). O integrador pode chamar com o payload.tournament
  // das respostas de partida para ligar/desligar fora da central.
  function applyGameGuards(inTournament) {
    ['btn-hint', 'btn-takeback', 'btn-rematch', 'btn-next-match']
      .forEach(function (id) {
        var el = document.getElementById(id);
        if (el) el.style.display = inTournament ? 'none' : '';
      });
  }

  function abandonTournament() {
    var t = state.tournament;
    if (!t || state.busy) return;
    confirmDialog(
      L('Abandonar o torneio? Se houver partida em andamento, você desiste dela. Sem prêmio e sem volta.'),
      L('Abandonar')
    ).then(function (confirmed) {
      if (!confirmed) return;
      state.busy = true;
      api('/tournaments/bots/' + t.id + '/abandon', {
        method: 'POST', body: { confirm: true }
      }).then(function (data) {
        state.tournament = data.tournament;
        cacheTournament(null);
        renderCentral();
        renderCard();
      }).catch(function (err) {
        toast(err.message, 'error');
      }).then(function () { state.busy = false; });
    });
  }

  function shareResult() {
    var t = state.tournament;
    if (!t) return;
    var text = TF('{nome}: campeão {campeao}. {resumo}',
      { nome: t.name, campeao: t.champion_name || '?',
        resumo: endSummary(t) });
    if (navigator.share) {
      navigator.share({ title: t.name, text: text }).catch(function () {});
    } else if (navigator.clipboard) {
      navigator.clipboard.writeText(text).then(function () {
        toast(L('Resultado copiado.'));
      });
    }
  }

  // ------------------------------------------------------------------
  // Histórico
  // ------------------------------------------------------------------
  function renderHistory() {
    setHead(L('Meus torneios'), '');
    bodyEl.innerHTML = '<div class="bt-loading">' +
      esc(L('Carregando...')) + '</div>';
    footEl.innerHTML = '';
    api('/tournaments/bots/history').then(function (data) {
      var html = offlineBanner();
      html += '<div class="bt-meta-line">' +
        esc(TF('Títulos de campeão: {n}', { n: data.titles })) + '</div>';
      if (!data.tournaments.length) {
        html += '<div class="bt-empty">' +
          esc(L('Nenhum torneio encerrado ainda.')) + '</div>';
      }
      data.tournaments.forEach(function (item) {
        html += '<button type="button" class="bt-history-item" ' +
          'data-history="' + item.id + '">' +
          icon(ICONS.trophy, 22) +
          '<span style="flex:1"><strong>' + esc(item.name) +
          '</strong><span class="bt-slot-meta" style="display:block">' +
          esc(L(FORMATS[item.format].name)) + ' · ' + item.size + ' · ' +
          rhythmLabel(item.time_control) +
          (item.champion_name
            ? ' · ' + esc(TF('campeão: {nome}',
                { nome: item.champion_name })) : '') +
          '</span></span>' +
          (item.placement
            ? '<span class="bt-tag bt-tag-green">' + item.placement +
              'º</span>' : '') +
          (item.prize_paid
            ? '<span class="bt-tag">+' + item.prize_paid + '</span>' : '') +
          '</button>';
      });
      bodyEl.innerHTML = html;
      bodyEl.querySelectorAll('[data-history]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          api('/tournaments/bots/' + btn.getAttribute('data-history'))
            .then(function (data2) {
              state.tournament = data2.tournament;
              state.view = 'central';
              state.tab = 'tabela';
              renderCentral();
            }).catch(function (err) { toast(err.message, 'error'); });
        });
      });
    }).catch(function (err) {
      bodyEl.innerHTML = '<div class="bt-empty">' + esc(err.message) +
        '</div>';
    });
  }

  // ------------------------------------------------------------------
  // Torneio online entre pessoas (Beta 352)
  // ------------------------------------------------------------------
  var ONLINE_FORMATS = {
    knockout: { sizes: [4, 8, 16] },
    groups: { sizes: [8, 16] },
    league: { sizes: [4, 6, 8] }
  };
  function onlineStatusLabel(t) {
    return L({ aguardando: 'Sala de espera', ativo: 'Em andamento',
               encerrado: 'Encerrado', cancelado: 'Cancelado',
               expirado: 'Expirado' }[t.status] || t.status);
  }
  function drawModeLabel(mode) {
    return L({ rating: 'Seeds por rating',
               aleatorio: 'Sorteio aleatório',
               decisao: 'Ordem decidida pelo criador' }[mode] || mode);
  }
  function refreshOnline() {
    if (state.online.loading) return Promise.resolve();
    state.online.loading = true;
    var jobs = [api('/tournaments/online/mine').then(function (data) {
      state.online.list = data.tournaments || [];
      state.online.titles = data.titles || 0;
    }).catch(function () { /* lista fica como está */ })];
    if (state.online.current) {
      jobs.push(api('/tournaments/online/' + state.online.current.id)
        .then(function (data) {
          state.online.current = data.tournament;
        }).catch(function () {}));
    }
    return Promise.all(jobs).then(function () {
      state.online.loading = false;
    });
  }
  function startOnlinePoll() {
    stopOnlinePoll();
    state.online.pollTimer = setInterval(function () {
      if (!overlay || !overlay.classList.contains('bt-open') ||
          document.hidden ||
          state.view.indexOf('online') !== 0 ||
          state.view === 'online-create') return;
      refreshOnline().then(function () {
        if (overlay.classList.contains('bt-open') &&
            state.view.indexOf('online') === 0 &&
            state.view !== 'online-create' &&
            !pickerEl.classList.contains('bt-open')) render();
      });
    }, 12000);
  }
  function stopOnlinePoll() {
    if (state.online.pollTimer) {
      clearInterval(state.online.pollTimer);
      state.online.pollTimer = null;
    }
  }
  function onlineMetaLine(t) {
    return formatLabel(t) + ' · ' +
      L(t.rated ? 'vale rating' : 'amistoso (sem rating)') + ' · ' +
      drawModeLabel(t.draw_mode);
  }
  function renderOnlineList() {
    setHead(L('Torneio online'), '');
    var list = state.online.list;
    var html = '<div class="bt-online-hero">' + icon(ICONS.users, 30) +
      '<div><strong>' +
      esc(L('Campeonato com gente de verdade')) + '</strong>' +
      '<span>' + esc(L('Crie, mande o link para os amigos e joguem no ritmo de cada um: cada confronto tem 48 horas para acontecer.')) +
      '</span></div></div>';
    if (state.online.titles) {
      html += '<div class="bt-meta-line">' +
        esc(TF('Títulos de campeão online: {n}',
               { n: state.online.titles })) + '</div>';
    }
    if (!list.length) {
      html += '<div class="bt-empty">' +
        esc(L('Você ainda não está em nenhum torneio online. Crie um e convide pelo link.')) +
        '</div>';
    }
    list.forEach(function (t) {
      var urgent = t.next_match && t.status === 'ativo';
      html += '<button type="button" class="bt-history-item' +
        (urgent ? ' bt-urgent' : '') + '" data-online="' + t.id + '">' +
        icon(ICONS.trophy, 22) +
        '<span style="flex:1"><strong>' + esc(t.name) + '</strong>' +
        '<span class="bt-slot-meta" style="display:block">' +
        esc(onlineStatusLabel(t)) + ' · ' + esc(onlineMetaLine(t)) +
        ' · ' + t.player_count + '/' + t.size +
        (t.champion_name
          ? ' · ' + esc(TF('campeão: {nome}',
              { nome: t.champion_name })) : '') +
        '</span></span>' +
        (urgent ? '<span class="bt-tag bt-tag-green">' +
          esc(L('sua vez')) + '</span>' : '') + '</button>';
    });
    bodyEl.innerHTML = html;
    bodyEl.querySelectorAll('[data-online]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        openOnlineCentral(parseInt(btn.getAttribute('data-online'), 10));
      });
    });
    footEl.innerHTML =
      '<button type="button" class="bt-btn" id="bt-online-new">' +
      icon(ICONS.users, 20) + ' ' + esc(L('Criar torneio online')) +
      '</button>';
    footEl.querySelector('#bt-online-new').addEventListener(
      'click', function () {
        state.online.draft = { format: 'knockout', size: 8, legs: 1,
          time_control: '180,2', rated: true, draw_mode: 'rating',
          name: '' };
        state.online.step = 1;
        state.view = 'online-create';
        render();
      });
  }
  function openOnlineCentral(id) {
    api('/tournaments/online/' + id).then(function (data) {
      state.online.current = data.tournament;
      state.view = 'online-central';
      state.tab = 'tabela';
      render();
    }).catch(function (err) { toast(err.message, 'error'); });
  }
  function renderOnlineCreate() {
    var d = state.online.draft;
    setHead(L('Novo torneio online'),
            TF('Passo {n} de 3', { n: state.online.step }));
    var html = '';
    if (state.online.step === 1) {
      html += '<div class="bt-section-title">' +
        esc(L('Como vai ser o campeonato?')) + '</div>' +
        '<div class="bt-choice-grid">';
      Object.keys(ONLINE_FORMATS).forEach(function (key) {
        var f = FORMATS[key];
        html += '<button type="button" class="bt-choice" ' +
          'data-oformat="' + key + '" aria-pressed="' +
          (d.format === key) + '">' +
          '<span class="bt-choice-icon">' + icon(ICONS[f.icon]) +
          '</span><span><strong>' + esc(L(f.name)) + '</strong><span>' +
          esc(L(f.desc)) + '</span></span></button>';
      });
      html += '</div><div class="bt-section-title">' +
        esc(L('Quantas vagas?')) + '</div><div class="bt-chips">';
      ONLINE_FORMATS[d.format].sizes.forEach(function (size) {
        html += '<button type="button" class="bt-chip" data-osize="' +
          size + '" aria-pressed="' + (d.size === size) + '">' + size +
          '</button>';
      });
      html += '</div><div class="bt-section-title">' +
        esc(L('Ritmo de todas as partidas')) + '</div>';
      RHYTHMS.forEach(function (group) {
        html += '<div class="bt-hint" style="margin:8px 0 6px">' +
          esc(L(group.group)) + '</div><div class="bt-chips">';
        group.items.forEach(function (tc) {
          html += '<button type="button" class="bt-chip" data-otc="' +
            tc + '" aria-pressed="' + (d.time_control === tc) + '">' +
            rhythmLabel(tc) + '</button>';
        });
        html += '</div>';
      });
      html += '<div class="bt-section-title">' +
        esc(L('Confronto em jogo único ou ida e volta?')) + '</div>' +
        '<div class="bt-choice-grid">' +
        '<button type="button" class="bt-choice" data-olegs="1" ' +
        'aria-pressed="' + (d.legs === 1) + '">' +
        '<span class="bt-choice-icon">' + icon(ICONS.play) + '</span>' +
        '<span><strong>' + esc(L('Jogo único')) + '</strong><span>' +
        esc(L('Uma partida por confronto.')) + '</span></span></button>' +
        '<button type="button" class="bt-choice" data-olegs="2" ' +
        'aria-pressed="' + (d.legs === 2) + '">' +
        '<span class="bt-choice-icon">' + icon(ICONS.swap) + '</span>' +
        '<span><strong>' + esc(L('Ida e volta')) + '</strong><span>' +
        esc(L('Duas partidas, cores invertidas, vale o agregado.')) +
        '</span></span></button></div>';
      bodyEl.innerHTML = html;
      bindChoice(bodyEl, '[data-oformat]', 'data-oformat',
        function (v) {
          d.format = v;
          if (ONLINE_FORMATS[d.format].sizes.indexOf(d.size) < 0) {
            d.size = ONLINE_FORMATS[d.format].sizes[0];
          }
          renderOnlineCreate();
        });
      bindChoice(bodyEl, '[data-osize]', 'data-osize', function (v) {
        d.size = parseInt(v, 10); renderOnlineCreate();
      });
      bindChoice(bodyEl, '[data-otc]', 'data-otc', function (v) {
        d.time_control = v; renderOnlineCreate();
      });
      bindChoice(bodyEl, '[data-olegs]', 'data-olegs', function (v) {
        d.legs = parseInt(v, 10); renderOnlineCreate();
      });
      footEl.innerHTML = nextButton('bt-onext');
      footEl.querySelector('#bt-onext').addEventListener('click',
        function () { state.online.step = 2; renderOnlineCreate(); });
    } else if (state.online.step === 2) {
      html += '<div class="bt-section-title">' +
        esc(L('Vale rating?')) + '</div><div class="bt-choice-grid">' +
        '<button type="button" class="bt-choice" data-orated="1" ' +
        'aria-pressed="' + (d.rated === true) + '">' +
        '<span class="bt-choice-icon">' + icon(ICONS.trophy) + '</span>' +
        '<span><strong>' + esc(L('Vale rating')) + '</strong><span>' +
        esc(L('Cada partida mexe no rating online do ritmo, com a regra de sempre e proteção contra farm.')) +
        '</span></span></button>' +
        '<button type="button" class="bt-choice" data-orated="0" ' +
        'aria-pressed="' + (d.rated === false) + '">' +
        '<span class="bt-choice-icon">' + icon(ICONS.users) + '</span>' +
        '<span><strong>' + esc(L('Amistoso')) + '</strong><span>' +
        esc(L('Só pelo título: nenhuma partida mexe no rating.')) +
        '</span></span></button></div>' +
        '<div class="bt-section-title">' +
        esc(L('Como monta a chave?')) + '</div>' +
        '<div class="bt-choice-grid">';
      [['rating', 'Seeds por rating',
        'Quem tem mais rating pega quem tem menos, como em torneio de verdade.'],
       ['aleatorio', 'Sorteio aleatório',
        'A chave é embaralhada na hora de começar.'],
       ['decisao', 'Eu decido a ordem',
        'Na sala de espera você ordena os jogadores do seu jeito.']
      ].forEach(function (item) {
        html += '<button type="button" class="bt-choice" ' +
          'data-odraw="' + item[0] + '" aria-pressed="' +
          (d.draw_mode === item[0]) + '">' +
          '<span class="bt-choice-icon">' + icon(ICONS.dice) + '</span>' +
          '<span><strong>' + esc(L(item[1])) + '</strong><span>' +
          esc(L(item[2])) + '</span></span></button>';
      });
      html += '</div>';
      bodyEl.innerHTML = html;
      bindChoice(bodyEl, '[data-orated]', 'data-orated', function (v) {
        d.rated = v === '1'; renderOnlineCreate();
      });
      bindChoice(bodyEl, '[data-odraw]', 'data-odraw', function (v) {
        d.draw_mode = v; renderOnlineCreate();
      });
      footEl.innerHTML = nextButton('bt-onext');
      footEl.querySelector('#bt-onext').addEventListener('click',
        function () { state.online.step = 3; renderOnlineCreate(); });
    } else {
      html += '<div class="bt-section-title">' +
        esc(L('Nome do torneio')) + '</div>' +
        '<input class="bt-input" id="bt-oname" maxlength="40" ' +
        'placeholder="' + esc(L('Ex.: Copa dos Amigos')) + '" value="' +
        esc(d.name) + '">' +
        '<div class="bt-section-title">' + esc(L('Resumo')) + '</div>' +
        '<div class="bt-summary">' +
        summaryRow('Formato', L(FORMATS[d.format].name) + ' · ' +
          d.size + ' ' + L('jogadores')) +
        summaryRow('Ritmo', rhythmLabel(d.time_control)) +
        summaryRow('Confrontos', L(d.legs === 2
          ? 'Ida e volta (agregado)' : 'Jogo único')) +
        summaryRow('Rating', L(d.rated
          ? 'Vale rating' : 'Amistoso (sem rating)')) +
        summaryRow('Chave', drawModeLabel(d.draw_mode)) +
        '</div><ul class="bt-rules">' +
        '<li>' + esc(L('Você recebe um link de convite para mandar para quem quiser. Quem abrir vê as regras antes de entrar.')) + '</li>' +
        '<li>' + esc(L('Cada confronto tem 48 horas: os dois apertam Estou pronto e a partida começa na hora. Quem não aparece perde por WO.')) + '</li>' +
        '<li>' + esc(L('Sem prêmio em camarcoins: o prêmio é o título e o chaveamento no histórico.')) + '</li>' +
        '</ul>';
      bodyEl.innerHTML = html;
      var nameInput = bodyEl.querySelector('#bt-oname');
      nameInput.addEventListener('input', function () {
        d.name = nameInput.value;
      });
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-amber" ' +
        'id="bt-ocreate">' + icon(ICONS.link, 20) + ' ' +
        esc(L('Criar e gerar link')) + '</button>';
      footEl.querySelector('#bt-ocreate').addEventListener(
        'click', createOnlineTournament);
    }
    bodyEl.scrollTop = 0;
  }
  function bindChoice(root, selector, attr, fn) {
    root.querySelectorAll(selector).forEach(function (btn) {
      btn.addEventListener('click', function () {
        fn(btn.getAttribute(attr));
      });
    });
  }
  function nextButton(id) {
    return '<button type="button" class="bt-btn" id="' + id + '">' +
      esc(L('Continuar')) + '</button>';
  }
  function summaryRow(label, value) {
    return '<div class="bt-sum-row"><span>' + esc(L(label)) +
      '</span><strong>' + esc(value) + '</strong></div>';
  }
  function createOnlineTournament() {
    if (state.busy) return;
    state.busy = true;
    var d = state.online.draft;
    api('/tournaments/online', { method: 'POST', body: d })
      .then(function (data) {
        state.online.current = data.tournament;
        state.online.inviteUrl = data.invite_url || '';
        state.view = 'online-central';
        state.tab = 'tabela';
        render();
        refreshOnline();
        toast(L('Sala criada. Copie o link e convide!'));
      }).catch(function (err) {
        toast(err.message, 'error');
      }).then(function () { state.busy = false; });
  }
  function copyInvite() {
    var url = state.online.inviteUrl;
    if (!url) return;
    if (navigator.share) {
      navigator.share({ title: L('Torneio online'), url: url })
        .catch(function () {});
    } else if (navigator.clipboard) {
      navigator.clipboard.writeText(url).then(function () {
        toast(L('Link de convite copiado.'));
      });
    }
  }
  function deadlineText(epoch) {
    if (!epoch) return '';
    var ms = epoch * 1000 - Date.now();
    if (ms <= 0) return L('prazo vencido');
    var hours = Math.floor(ms / 3600000);
    if (hours >= 24) {
      return TF('faltam {n} dias', { n: Math.floor(hours / 24) });
    }
    if (hours >= 1) return TF('faltam {n} h', { n: hours });
    return TF('faltam {n} min',
              { n: Math.max(1, Math.floor(ms / 60000)) });
  }
  function onlinePlayersHtml(t) {
    var players = t.players.slice().sort(function (a, b) {
      return (a.seed || 99) - (b.seed || 99) || b.rating - a.rating;
    });
    var html = '<div class="bt-table-wrap"><table class="bt-table">' +
      '<thead><tr><th>Seed</th><th>' + esc(L('Jogador')) + '</th>' +
      '<th class="bt-num">Rating</th><th></th></tr></thead><tbody>';
    players.forEach(function (player) {
      var note = '';
      if (player.placement) note = player.placement + 'º';
      else if (player.status === 'abandonou') note = L('abandonou');
      else if (player.eliminated_stage) {
        note = L(STAGE_NAMES[player.eliminated_stage] ||
                 player.eliminated_stage);
      } else if (player.group) {
        note = TF('Grupo {g}',
          { g: String.fromCharCode(64 + player.group) });
      }
      html += '<tr class="' + (player.is_player ? 'bt-me' : '') +
        '"><td>' + (player.seed || '—') + '</td><td>' +
        esc(player.name) +
        (player.is_owner
          ? ' <span class="bt-tag">' + esc(L('criador')) + '</span>' : '') +
        (player.is_player
          ? ' <span class="bt-tag bt-tag-green">' + esc(L('você')) +
            '</span>' : '') +
        '</td><td class="bt-num">' + player.rating + '</td><td>' +
        esc(note) + '</td></tr>';
    });
    return html + '</tbody></table></div>';
  }
  function onlineStandingsHtml(t) {
    var html = '';
    (t.standings || []).forEach(function (table) {
      if (table.group) {
        html += '<div class="bt-round-title">' +
          esc(TF('Grupo {g}',
            { g: String.fromCharCode(64 + table.group) })) + '</div>';
      }
      html += '<div class="bt-table-wrap"><table class="bt-table">' +
        '<thead><tr><th>#</th><th>' + esc(L('Jogador')) + '</th>' +
        '<th class="bt-num">' + esc(L('Pts')) + '</th>' +
        '<th class="bt-num">V</th><th class="bt-num">E</th>' +
        '<th class="bt-num">D</th><th class="bt-num">SB</th></tr></thead>' +
        '<tbody>';
      table.order.forEach(function (username, index) {
        var player = playerInfo(t, username) || {};
        var stats = table.stats[username] || {};
        var zone = (t.format === 'groups' && index < 2) ||
                   (t.format === 'league' && index < 3);
        html += '<tr class="' + (player.is_player ? 'bt-me ' : '') +
          (zone ? 'bt-zone' : '') + '"><td>' + (index + 1) +
          '</td><td>' + esc(player.name || username) +
          (player.is_player
            ? ' <span class="bt-tag bt-tag-green">' + esc(L('você')) +
              '</span>' : '') + '</td>' +
          '<td class="bt-num"><strong>' +
          pointsText(stats.points || 0) + '</strong></td>' +
          '<td class="bt-num">' + (stats.wins || 0) + '</td>' +
          '<td class="bt-num">' + (stats.draws || 0) + '</td>' +
          '<td class="bt-num">' + (stats.losses || 0) + '</td>' +
          '<td class="bt-num">' + pointsText(stats.sonneborn || 0) +
          '</td></tr>';
      });
      html += '</tbody></table></div>';
    });
    return html;
  }
  function onlineRoundsHtml(t) {
    var groups = {}, keys = [];
    t.fixtures.forEach(function (fixture) {
      var key = fixture.stage + ':' + fixture.round + ':' +
        (fixture.group || 0);
      if (!groups[key]) { groups[key] = []; keys.push(key); }
      groups[key].push(fixture);
    });
    keys.sort(function (a, b) {
      var fa = groups[a][0], fb = groups[b][0];
      return fa.round - fb.round || (fa.group || 0) - (fb.group || 0);
    });
    var html = '';
    keys.forEach(function (key) {
      var fixtures = groups[key].filter(function (f) {
        return (f.leg || 1) === 1 && f.attempt === 1;
      });
      if (!fixtures.length) return;
      var openRound = fixtures.some(function (f) {
        return tieStatus(t, f) !== 'encerrado';
      });
      html += '<details class="bt-round"' + (openRound ? ' open' : '') +
        '><summary>' + esc(stageLabel(fixtures[0])) + '</summary>';
      fixtures.forEach(function (fixture) {
        html += tieCardHtml(t, fixture);
      });
      html += '</details>';
    });
    return html || '<div class="bt-empty">' +
      esc(L('Os confrontos aparecem aqui.')) + '</div>';
  }
  function waitingRoomHtml(t) {
    var html = '<div class="bt-next">' +
      '<div class="bt-next-stage">' + esc(L('Sala de espera')) +
      ' · ' + t.player_count + '/' + t.size + ' ' +
      esc(L('jogadores')) + '</div>' +
      '<div class="bt-next-meta">' + esc(onlineMetaLine(t)) + '</div>';
    if (t.is_owner && state.online.inviteUrl) {
      html += '<div class="bt-invite-link">' +
        esc(state.online.inviteUrl) + '</div>' +
        '<button type="button" class="bt-btn" id="bt-copy-invite">' +
        icon(ICONS.link, 20) + ' ' +
        esc(L('Copiar link de convite')) + '</button>' +
        '<p class="bt-hint">' +
        esc(L('Copie agora: por segurança o link não fica guardado. Se perder, gere um novo (o antigo para de valer).')) +
        '</p>';
    } else if (t.is_owner) {
      html += '<button type="button" class="bt-btn" id="bt-new-invite">' +
        icon(ICONS.link, 20) + ' ' + esc(L('Gerar novo link')) +
        '</button><p class="bt-hint">' +
        esc(L('Gerar um novo invalida o link antigo.')) + '</p>';
    }
    html += '</div>';
    html += '<div class="bt-section-title">' +
      esc(L('Quem já entrou')) + '</div>';
    var players = t.players.slice();
    if (t.draw_mode === 'decisao') {
      players.sort(function (a, b) {
        return (a.seed || 99) - (b.seed || 99);
      });
    } else {
      players.sort(function (a, b) { return b.rating - a.rating; });
    }
    players.forEach(function (player, index) {
      html += '<div class="bt-waiting-row">' +
        '<span class="bt-waiting-pos">' + (index + 1) + '</span>' +
        '<span style="flex:1"><strong>' + esc(player.name) +
        '</strong>' +
        (player.is_owner
          ? ' <span class="bt-tag">' + esc(L('criador')) + '</span>' : '') +
        (player.is_player
          ? ' <span class="bt-tag bt-tag-green">' + esc(L('você')) +
            '</span>' : '') +
        '<span class="bt-slot-meta" style="display:block">Rating ' +
        player.rating + '</span></span>';
      if (t.is_owner && t.draw_mode === 'decisao') {
        html += '<button type="button" class="bt-mini-btn" ' +
          'data-move-up="' + esc(player.username) + '" ' +
          'aria-label="' + esc(L('Subir na ordem')) + '">↑</button>' +
          '<button type="button" class="bt-mini-btn" ' +
          'data-move-down="' + esc(player.username) + '" ' +
          'aria-label="' + esc(L('Descer na ordem')) + '">↓</button>';
      }
      if (t.is_owner && !player.is_owner) {
        html += '<button type="button" class="bt-mini-btn" ' +
          'data-kick="' + esc(player.username) + '" ' +
          'aria-label="' + esc(L('Remover da sala')) + '">' +
          icon(ICONS.close, 16) + '</button>';
      }
      html += '</div>';
    });
    for (var i = t.player_count; i < t.size; i += 1) {
      html += '<div class="bt-waiting-row bt-waiting-empty">' +
        '<span class="bt-waiting-pos">' + (i + 1) + '</span>' +
        '<span>' + esc(L('Vaga aberta')) + '</span></div>';
    }
    html += '<ul class="bt-rules" style="margin-top:14px">' +
      '<li>' + esc(L(t.rated
        ? 'Vale rating: cada partida mexe no rating online do ritmo.'
        : 'Amistoso: nenhuma partida mexe no rating.')) + '</li>' +
      '<li>' + esc(L('Cada confronto tem 48 horas. Os dois apertam Estou pronto e a partida começa. Quem não aparece perde por WO.')) + '</li>' +
      '<li>' + esc(L('A sala expira em 7 dias se o torneio não começar.')) + '</li>' +
      '</ul>';
    return html;
  }
  function renderOnlineCentral() {
    var t = state.online.current;
    if (!t) { state.view = 'online-list'; renderOnlineList(); return; }
    setHead(t.name, '');
    var html = '';
    if (t.status === 'aguardando') {
      html += waitingRoomHtml(t);
    } else if (t.status === 'ativo') {
      if (t.next_match) {
        var nm = t.next_match;
        html += '<div class="bt-next">' +
          '<div class="bt-next-stage">' + esc(stageLabel(nm)) +
          (nm.deadline_at
            ? ' · ' + esc(deadlineText(nm.deadline_at)) : '') + '</div>' +
          '<div class="bt-next-opp">' +
          esc(TF('Você x {nome}', { nome: nm.opponent_name })) +
          '</div><div class="bt-next-meta">' + nm.opponent_rating +
          ' · ' + esc(nm.player_color === 'white'
            ? L('você joga de brancas') : L('você joga de pretas')) +
          (nm.armagedom
            ? ' · ' + esc(L('empate classifica as pretas')) : '') +
          (t.legs === 2
            ? ' · ' + esc(L(nm.leg === 2 ? 'volta' : 'ida')) : '') +
          '</div>';
        if (t.rated && t.rating_preview) {
          var preview = t.rating_preview;
          html += '<div class="bt-next-meta">' +
            esc(TF('Rating: vitória {v}, empate {e}, derrota {d}',
              { v: signedDelta(preview.win),
                e: signedDelta(preview.draw),
                d: signedDelta(preview.loss) })) + '</div>';
        } else if (!t.rated) {
          html += '<div class="bt-next-meta">' +
            esc(L('Amistoso: não mexe no rating.')) + '</div>';
        }
        if (nm.game_id) {
          html += '<button type="button" class="bt-btn" ' +
            'id="bt-online-play">' + icon(ICONS.play, 20) + ' ' +
            esc(L('Entrar na partida')) + '</button>';
        } else if (nm.i_ready && !nm.opponent_ready) {
          html += '<div class="bt-ready-note">' +
            esc(L('Você está pronto. Avisamos pelo prazo: se o adversário não ficar pronto em 15 minutos, aperte de novo quando voltar.')) +
            '</div><button type="button" class="bt-btn bt-btn-ghost" ' +
            'id="bt-online-ready">' +
            esc(L('Continuo pronto')) + '</button>';
        } else {
          html += '<button type="button" class="bt-btn" ' +
            'id="bt-online-ready">' + icon(ICONS.play, 20) + ' ' +
            esc(L('Estou pronto')) + '</button>' +
            '<p class="bt-hint">' +
            esc(L('Quando os dois estiverem prontos, a partida começa na hora.')) +
            '</p>';
        }
        html += '</div>';
      } else {
        html += '<div class="bt-next"><div class="bt-next-stage">' +
          esc(L('Em andamento')) + '</div><p class="bt-hint">' +
          esc(L('Você não tem confronto aberto agora. Acompanhe a chave: seu próximo adversário aparece aqui.')) +
          '</p></div>';
      }
    } else {
      html += '<div class="bt-champion">' + icon(ICONS.trophy, 40) +
        '<div class="bt-champion-name">' +
        esc(t.champion_name
          ? TF('Campeão: {nome}', { nome: t.champion_name })
          : onlineStatusLabel(t)) + '</div>' +
        '<div class="bt-champion-sub">' + esc(onlineMetaLine(t)) +
        '</div></div>';
    }
    html += '<div class="bt-meta-line">' + esc(onlineMetaLine(t)) +
      ' · ' + esc(onlineStatusLabel(t)) + '</div>';
    if (t.status !== 'aguardando') {
      html += '<div class="bt-tabs" role="tablist" ' +
        'style="padding:0 0 12px">';
      [['tabela', t.format === 'knockout' ? 'Chave' : 'Tabela'],
       ['rodadas', 'Rodadas'], ['participantes', 'Participantes']
      ].forEach(function (pair) {
        html += '<button type="button" class="bt-tab" role="tab" ' +
          'data-otab="' + pair[0] + '" aria-selected="' +
          (state.tab === pair[0]) + '">' + esc(L(pair[1])) + '</button>';
      });
      html += '</div>';
      if (state.tab === 'rodadas') html += onlineRoundsHtml(t);
      else if (state.tab === 'participantes') {
        html += onlinePlayersHtml(t);
      } else if (t.format === 'knockout') html += bracketHtml(t);
      else if (t.format === 'groups') {
        html += onlineStandingsHtml(t) + bracketHtml(t);
      } else html += onlineStandingsHtml(t);
    }
    bodyEl.innerHTML = html;
    bindBracket(t);
    bindTieCards(t);
    bodyEl.querySelectorAll('[data-otab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.tab = btn.getAttribute('data-otab');
        renderOnlineCentral();
      });
    });
    bindWaitingRoom(t);
    var play = bodyEl.querySelector('#bt-online-play');
    if (play) {
      play.addEventListener('click', function () {
        applyGameGuards(true);
        openGame(t.next_match.game_id);
      });
    }
    var ready = bodyEl.querySelector('#bt-online-ready');
    if (ready) ready.addEventListener('click', onlineReady);
    // Rodapé por estado
    if (t.status === 'aguardando' && t.is_owner) {
      var full = t.player_count >= t.size;
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-danger" ' +
        'id="bt-online-cancel">' + esc(L('Cancelar sala')) + '</button>' +
        '<button type="button" class="bt-btn bt-btn-amber" ' +
        'id="bt-online-start">' + icon(ICONS.trophy, 20) + ' ' +
        esc(L(full ? 'Começar torneio' : 'Começar')) + '</button>';
      footEl.querySelector('#bt-online-cancel').addEventListener(
        'click', onlineCancel);
      footEl.querySelector('#bt-online-start').addEventListener(
        'click', function () { onlineStart(false); });
    } else if (t.status === 'aguardando') {
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-danger" ' +
        'id="bt-online-leave">' + esc(L('Sair da sala')) + '</button>';
      footEl.querySelector('#bt-online-leave').addEventListener(
        'click', onlineLeave);
    } else if (t.status === 'ativo' && t.is_participant) {
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-danger" ' +
        'id="bt-online-leave">' + esc(L('Abandonar torneio')) +
        '</button>';
      footEl.querySelector('#bt-online-leave').addEventListener(
        'click', onlineLeave);
    } else {
      footEl.innerHTML =
        '<button type="button" class="bt-btn bt-btn-ghost" ' +
        'id="bt-online-back">' + esc(L('Meus torneios online')) +
        '</button>';
      footEl.querySelector('#bt-online-back').addEventListener(
        'click', function () {
          state.view = 'online-list';
          refreshOnline().then(render);
        });
    }
  }
  function signedDelta(value) {
    var n = Math.round(value || 0);
    return (n > 0 ? '+' : '') + n;
  }
  function bindWaitingRoom(t) {
    var copy = bodyEl.querySelector('#bt-copy-invite');
    if (copy) copy.addEventListener('click', copyInvite);
    var fresh = bodyEl.querySelector('#bt-new-invite');
    if (fresh) {
      fresh.addEventListener('click', function () {
        confirmDialog(
          L('Gerar um link novo? O link antigo para de valer na hora.'),
          L('Gerar novo link')).then(function (ok) {
          if (!ok) return;
          api('/tournaments/online/' + t.id + '/rotate-invite',
              { method: 'POST', body: {} })
            .then(function (data) {
              state.online.inviteUrl = data.invite_url || '';
              renderOnlineCentral();
              copyInvite();
            }).catch(function (err) { toast(err.message, 'error'); });
        });
      });
    }
    bodyEl.querySelectorAll('[data-kick]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var target = btn.getAttribute('data-kick');
        confirmDialog(
          TF('Remover {nome} da sala?', { nome: target }),
          L('Remover')).then(function (ok) {
          if (!ok) return;
          api('/tournaments/online/' + t.id + '/kick',
              { method: 'POST', body: { username: target } })
            .then(function (data) {
              state.online.current = data.tournament;
              renderOnlineCentral();
            }).catch(function (err) { toast(err.message, 'error'); });
        });
      });
    });
    function move(username, delta) {
      var order = t.players.slice().sort(function (a, b) {
        return (a.seed || 99) - (b.seed || 99);
      }).map(function (p) { return p.username; });
      var index = order.indexOf(username);
      var next = index + delta;
      if (index < 0 || next < 0 || next >= order.length) return;
      order.splice(index, 1);
      order.splice(next, 0, username);
      api('/tournaments/online/' + t.id + '/reorder',
          { method: 'POST', body: { order: order } })
        .then(function (data) {
          state.online.current = data.tournament;
          renderOnlineCentral();
        }).catch(function (err) { toast(err.message, 'error'); });
    }
    bodyEl.querySelectorAll('[data-move-up]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        move(btn.getAttribute('data-move-up'), -1);
      });
    });
    bodyEl.querySelectorAll('[data-move-down]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        move(btn.getAttribute('data-move-down'), 1);
      });
    });
  }
  function onlineStart(shrinkConfirmed) {
    var t = state.online.current;
    if (!t || state.busy) return;
    state.busy = true;
    api('/tournaments/online/' + t.id + '/start',
        { method: 'POST', body: { shrink: !!shrinkConfirmed } })
      .then(function (data) {
        state.online.current = data.tournament;
        state.online.inviteUrl = '';
        state.tab = 'tabela';
        renderOnlineCentral();
        toast(L('Torneio começou. Boa sorte!'));
      }).catch(function (err) {
        if (err.data && err.data.error_code === 'shrink_available') {
          confirmDialog(err.message + ' ' +
            L('Começar assim mesmo? Ninguém fica de fora.'),
            L('Começar')).then(function (ok) {
            if (ok) onlineStart(true);
          });
        } else {
          toast(err.message, 'error');
          refreshOnline().then(render);
        }
      }).then(function () { state.busy = false; });
  }
  function onlineCancel() {
    var t = state.online.current;
    confirmDialog(
      L('Cancelar esta sala? O link para de valer e ninguém entra.'),
      L('Cancelar sala')).then(function (ok) {
      if (!ok) return;
      api('/tournaments/online/' + t.id + '/cancel',
          { method: 'POST', body: { confirm: true } })
        .then(function () {
          state.online.current = null;
          state.online.inviteUrl = '';
          state.view = 'online-list';
          refreshOnline().then(render);
        }).catch(function (err) { toast(err.message, 'error'); });
    });
  }
  function onlineLeave() {
    var t = state.online.current;
    var active = t.status === 'ativo';
    confirmDialog(active
      ? L('Abandonar o torneio? Se houver partida em andamento, você desiste dela. Os confrontos restantes viram WO e não há volta.')
      : L('Sair desta sala?'),
      L(active ? 'Abandonar' : 'Sair')).then(function (ok) {
      if (!ok) return;
      api('/tournaments/online/' + t.id + '/leave',
          { method: 'POST', body: { confirm: true } })
        .then(function () {
          state.online.current = null;
          state.view = 'online-list';
          refreshOnline().then(render);
        }).catch(function (err) { toast(err.message, 'error'); });
    });
  }
  function onlineReady() {
    var t = state.online.current;
    if (!t || !t.next_match || state.busy) return;
    state.busy = true;
    api('/tournaments/online/' + t.id + '/fixtures/' +
        t.next_match.fixture_id + '/ready',
        { method: 'POST', body: {} })
      .then(function (data) {
        if (data.tournament) state.online.current = data.tournament;
        if (data.game_id) {
          applyGameGuards(true);
          openGame(data.game_id);
        } else {
          renderOnlineCentral();
          toast(L('Pronto registrado. Quando o adversário ficar pronto, a partida começa.'));
        }
      }).catch(function (err) {
        toast(err.message, 'error');
        refreshOnline().then(render);
      }).then(function () { state.busy = false; });
  }
  function renderOnlineInvite() {
    setHead(L('Convite de torneio'), '');
    var t = state.online.inviteTournament;
    if (!t) {
      bodyEl.innerHTML = '<div class="bt-loading">' +
        esc(L('Carregando convite...')) + '</div>';
      footEl.innerHTML = '';
      return;
    }
    var html = '<div class="bt-online-hero">' + icon(ICONS.users, 30) +
      '<div><strong>' + esc(t.name) + '</strong><span>' +
      esc(TF('Criado por {nome}', { nome: t.owner_name || t.owner })) +
      '</span></div></div>' +
      '<div class="bt-summary">' +
      summaryRow('Formato', L(FORMATS[t.format].name) + ' · ' + t.size +
        ' ' + L('jogadores')) +
      summaryRow('Ritmo', rhythmLabel(t.time_control)) +
      summaryRow('Confrontos', L(t.legs === 2
        ? 'Ida e volta (agregado)' : 'Jogo único')) +
      summaryRow('Rating', L(t.rated
        ? 'Vale rating' : 'Amistoso (sem rating)')) +
      summaryRow('Chave', drawModeLabel(t.draw_mode)) +
      summaryRow('Vagas', t.player_count + '/' + t.size) +
      '</div>' +
      '<div class="bt-section-title">' + esc(L('Quem já entrou')) +
      '</div>';
    t.players.forEach(function (player) {
      html += '<div class="bt-waiting-row"><span style="flex:1">' +
        '<strong>' + esc(player.name) + '</strong>' +
        '<span class="bt-slot-meta" style="display:block">Rating ' +
        player.rating + '</span></span></div>';
    });
    html += '<ul class="bt-rules" style="margin-top:14px">' +
      '<li>' + esc(L('Cada confronto tem 48 horas. Os dois apertam Estou pronto e a partida começa. Quem não aparece perde por WO.')) + '</li>' +
      '<li>' + esc(L('Para jogar online é preciso conta com Google conectado.')) + '</li>' +
      '</ul>';
    bodyEl.innerHTML = html;
    if (t.is_participant) {
      footEl.innerHTML = '<button type="button" class="bt-btn" ' +
        'id="bt-invite-open">' + esc(L('Abrir sala do torneio')) +
        '</button>';
      footEl.querySelector('#bt-invite-open').addEventListener(
        'click', function () { openOnlineCentral(t.id); });
    } else if (t.player_count >= t.size) {
      footEl.innerHTML = '<div class="bt-empty">' +
        esc(L('Este torneio já está cheio.')) + '</div>';
    } else {
      footEl.innerHTML = '<button type="button" class="bt-btn ' +
        'bt-btn-amber" id="bt-invite-join">' +
        esc(L('Entrar no torneio')) + '</button>';
      footEl.querySelector('#bt-invite-join').addEventListener(
        'click', function () {
          api('/tournaments/online/invite/' +
              encodeURIComponent(state.online.inviteToken) + '/join',
              { method: 'POST', body: {} })
            .then(function (data) {
              state.online.current = data.tournament;
              state.view = 'online-central';
              render();
              toast(L('Você entrou no torneio. Boa sorte!'));
            }).catch(function (err) {
              toast(err.message, 'error');
            });
        });
    }
  }
  function openInvite(token) {
    buildOverlay();
    overlay.classList.add('bt-open');
    document.body.style.overflow = 'hidden';
    state.view = 'online-invite';
    state.online.inviteToken = token;
    state.online.inviteTournament = null;
    render();
    api('/tournaments/online/invite/' + encodeURIComponent(token))
      .then(function (data) {
        state.online.inviteTournament = data.tournament;
        render();
        startOnlinePoll();
      }).catch(function (err) {
        bodyEl.innerHTML = '<div class="bt-empty">' +
          esc(err.status === 401
            ? L('Entre na sua conta e abra o link de novo para entrar no torneio.')
            : err.message) + '</div>';
        footEl.innerHTML = '';
      });
  }

  // ------------------------------------------------------------------
  // Montagem
  // ------------------------------------------------------------------
  function mount() {
    var botsArea = document.getElementById('bots-area');
    if (botsArea && !cardEl) {
      cardEl = document.createElement('button');
      cardEl.type = 'button';
      cardEl.className = 'bt-card';
      cardEl.id = 'bt-card';
      cardEl.addEventListener('click', function () { open(); });
      botsArea.insertBefore(cardEl, botsArea.firstChild);
    }
    var playArea = document.getElementById('play-area');
    if (playArea && !bannerEl) {
      bannerEl = document.createElement('button');
      bannerEl.type = 'button';
      bannerEl.className = 'bt-banner';
      bannerEl.id = 'bt-banner';
      bannerEl.style.display = 'none';
      bannerEl.addEventListener('click', function () { open('central'); });
      playArea.insertBefore(bannerEl, playArea.firstChild);
    }
    renderCard();
    refreshActive();
    refreshOnline();
    try {
      var inviteToken = new URLSearchParams(
        window.location.search).get('torneio');
      if (inviteToken) {
        history.replaceState(null, '', window.location.pathname);
        openInvite(inviteToken);
      }
    } catch (e) { /* link quebrado nao trava o jogo */ }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) refreshActive();
  });

  /* Ganchos para o integrador (template):
     - Incluir static/css/tournament.css no head e este arquivo depois
       do script principal (com a versão de asset da beta).
     - CapybaraTorneio.open() abre a central (ou o criar);
       .open('create'|'central'|'history').
     - Pós-partida: ao receber payload.tournament nas respostas de
       partida, chamar CapybaraTorneio.applyGameGuards(true) e trocar
       o botão de revanche por "Voltar ao torneio" chamando
       CapybaraTorneio.open('central'); sem tournament, guards(false).
     - Abrir a partida sem recarregar usa window.__capybaraOpenGame
       se existir; senão busca /game/<id>/state + setupActiveGame. */
  window.CapybaraTorneio = {
    open: open,
    close: close,
    refresh: refreshActive,
    refreshOnline: refreshOnline,
    openOnline: function () { open('online-list'); },
    openInvite: openInvite,
    applyGameGuards: applyGameGuards
  };
})();
