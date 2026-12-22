/* Capybara Chess — Torneio contra bots (Beta 350).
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
    return L(FORMATS[t.format].name) + ' · ' + t.size + ' ' +
      L('jogadores') + ' · ' + rhythmLabel(t.time_control);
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
    render();
    refreshActive().then(function () {
      if (overlay.classList.contains('bt-open') &&
          state.view === 'central') render();
    });
  }
  function close() {
    if (!overlay) return;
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
    else renderCentral();
  }

  // ------------------------------------------------------------------
  // Criar torneio (3 passos)
  // ------------------------------------------------------------------
  function newDraft() {
    state.draft = { format: 'knockout', size: 8,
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
      html += '<p class="bt-hint" style="margin-top:14px">' +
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
      '<li>' + esc(L('Empate no mata-mata: desempate com cores trocadas; empatou de novo, Armagedom (empate classifica as pretas).')) + '</li>' +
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
      return '<div class="bt-side' + (align ? ' bt-right' : '') + '">' +
        '<div class="bt-side-name' + (winner ? ' bt-winner' : '') + '">' +
        esc(player.name || '?') +
        (player.is_player
          ? ' <span class="bt-tag bt-tag-green">' + esc(L('você')) +
            '</span>' : '') + '</div>' +
        '<div class="bt-side-meta">' + esc(player.country || '') + ' · ' +
        (player.rating || '') + '</div></div>';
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
    return '<div class="bt-fixture' + (fixture.is_player ? ' bt-me' : '') +
      '">' + side(white, fixture.white_slot, false) +
      '<div class="bt-score' +
      (fixture.status === 'jogando' ? ' bt-live' : '') + '">' +
      scoreText(fixture) + '</div>' +
      side(black, fixture.black_slot, true) + '</div>' +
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
          esc(player.name || '?') +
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

  function bracketHtml(t) {
    var order = ['oitavas', 'quartas', 'semi', 'terceiro', 'final'];
    var html = '';
    order.forEach(function (stage) {
      var fixtures = t.fixtures.filter(function (f) {
        return f.stage === stage;
      });
      if (!fixtures.length) return;
      html += '<div class="bt-round-title">' +
        esc(L(STAGE_NAMES[stage])) + '</div>';
      fixtures.forEach(function (fixture) {
        html += fixtureHtml(t, fixture);
      });
    });
    return html || '<div class="bt-empty">' +
      esc(L('A chave aparece aqui.')) + '</div>';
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
    else html += standingsHtml(t);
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
    applyGameGuards: applyGameGuards
  };
})();
