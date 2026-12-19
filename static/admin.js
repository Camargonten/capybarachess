/* Painel Administrativo & Telemetria em Tempo Real — Capybara Chess (Beta 334) */
(function () {
    'use strict';

    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    let csrfToken = csrfMeta ? csrfMeta.getAttribute('content') || '' : '';
    let refreshTimer = null;
    let refreshIntervalMs = 15000;
    let activeTab = 'overview';
    let usersDebounce = null;
    let bugsDebounce = null;

    function esc(value) {
        return String(value == null ? '' : value)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function fmtNum(value) {
        return Number(value || 0).toLocaleString('pt-BR');
    }

    function fmtUptime(sec) {
        const s = Math.max(0, Number(sec || 0));
        const d = Math.floor(s / 86400);
        const h = Math.floor((s % 86400) / 3600);
        const m = Math.floor((s % 3600) / 60);
        if (d > 0) return `${d}d ${h}h ${m}m`;
        if (h > 0) return `${h}h ${m}m`;
        return `${m}m ${s % 60}s`;
    }

    async function apiFetch(url, options) {
        const opts = Object.assign({ credentials: 'same-origin', headers: {} }, options || {});
        if (opts.method && opts.method.toUpperCase() !== 'GET') {
            opts.headers['X-CSRF-Token'] = csrfToken;
            opts.headers['Content-Type'] = 'application/json';
        }
        const res = await fetch(url, opts);
        const nextToken = res.headers.get('X-CSRF-Token');
        if (nextToken) csrfToken = nextToken;
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
            throw new Error(data.error || `HTTP ${res.status}`);
        }
        return data;
    }

    function renderBarChartSvg(containerId, items, opts) {
        const box = document.getElementById(containerId);
        if (!box) return;
        if (!items || !items.length) {
            box.innerHTML = '<div class="empty-cell">Sem dados suficientes</div>';
            return;
        }
        const w = 640;
        const h = 190;
        const padL = 34;
        const padR = 12;
        const padT = 16;
        const padB = 30;
        const innerW = w - padL - padR;
        const innerH = h - padT - padB;
        const maxVal = Math.max(1, ...items.map((it) => Number(it.value || 0)));
        const step = innerW / items.length;
        const barW = Math.max(8, Math.min(34, step * 0.62));

        let bars = '';
        items.forEach((it, idx) => {
            const v = Number(it.value || 0);
            const v2 = Number(it.secondary || 0);
            const barH = Math.round((v / maxVal) * innerH);
            const barH2 = v2 > 0 ? Math.round((v2 / maxVal) * innerH) : 0;
            const x = padL + idx * step + (step - barW) / 2;
            const y = padT + innerH - barH;
            const y2 = padT + innerH - barH2;
            bars += `<g>
                <title>${esc(it.label)}: ${fmtNum(v)}${opts.secondaryLabel ? ` (${opts.secondaryLabel}: ${fmtNum(v2)})` : ''}</title>
                <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, barH)}" rx="4" fill="${opts.color || '#38bdf8'}" opacity="0.88" />
                ${barH2 > 0 ? `<rect x="${x.toFixed(1)}" y="${y2.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, barH2)}" rx="4" fill="${opts.secondaryColor || '#10b981'}" />` : ''}
                <text x="${(x + barW / 2).toFixed(1)}" y="${h - 10}" text-anchor="middle" fill="#94a3b8" font-size="10">${esc(it.shortLabel || it.label)}</text>
                ${v > 0 ? `<text x="${(x + barW / 2).toFixed(1)}" y="${Math.max(11, y - 4).toFixed(1)}" text-anchor="middle" fill="#cbd5e1" font-size="10">${fmtNum(v)}</text>` : ''}
            </g>`;
        });

        box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(opts.aria || 'Gráfico')}">
            <line x1="${padL}" y1="${padT + innerH}" x2="${w - padR}" y2="${padT + innerH}" stroke="rgba(148,163,184,0.22)" />
            <line x1="${padL}" y1="${padT}" x2="${w - padR}" y2="${padT}" stroke="rgba(148,163,184,0.08)" stroke-dasharray="3 3" />
            <text x="${padL - 6}" y="${padT + 4}" text-anchor="end" fill="#64748b" font-size="10">${fmtNum(maxVal)}</text>
            <text x="${padL - 6}" y="${padT + innerH}" text-anchor="end" fill="#64748b" font-size="10">0</text>
            ${bars}
        </svg>`;
    }

    function setText(id, text) {
        const el = document.getElementById(id);
        if (el) el.textContent = text;
    }

    function inactivityPillClass(user) {
        if (user.online) return 'pill-online';
        if (user.inactive_seconds == null) return 'pill-muted';
        if (user.inactive_seconds <= 86400) return 'pill-recent';
        if (user.inactive_seconds <= 7 * 86400) return 'pill-warn';
        return 'pill-cold';
    }

    function renderOverview(data) {
        const u = data.users || {};
        const g = data.games || {};
        const e = data.economy || {};
        const r = data.reports || {};
        const s = data.system || {};

        setText('adm-db-badge', `Banco: ${s.db_engine || '--'} (${s.db_latency_ms ?? '--'} ms)`);
        setText('kpi-online', fmtNum(u.online_now));
        setText('kpi-online-sub', `15m: ${fmtNum(u.active_15m)} | 24h: ${fmtNum(u.active_24h)}`);
        setText('kpi-users-total', fmtNum(u.total));
        setText('kpi-users-sub', `Inativos +7d: ${fmtNum((u.inactive_7_30d || 0) + (u.inactive_30d_plus || 0))} | Nunca: ${fmtNum(u.never_seen)}`);
        setText('kpi-live-games', fmtNum(g.live_count));
        setText('kpi-live-sub', `Fila ranqueada: ${fmtNum(g.ranked_queue)} | Desafios: ${fmtNum(g.pending_challenges)}`);
        setText('kpi-games-24h', fmtNum(g.last_24h));
        setText('kpi-games-sub', `Total: ${fmtNum(g.total)} | Aborts 24h: ${fmtNum(g.aborts_24h)}`);
        setText('kpi-economy', `${fmtNum(e.total_coins)} CC`);
        setText('kpi-economy-sub', `Pentacoins: ${fmtNum(e.total_pentacoins)} | Itens: ${fmtNum(e.total_unlocked_items)}`);
        setText('kpi-bugs', fmtNum((r.bugs_open || 0) + (r.bugs_investigating || 0)));
        setText('kpi-bugs-sub', `Críticos: ${fmtNum(r.bugs_critical_open)} | Denúncias: ${fmtNum(r.message_reports_pending)}`);

        // Gráficos SVG
        const series = (g.daily_series_14d || []).map((d) => ({
            label: d.day,
            shortLabel: d.label,
            value: d.games,
            secondary: d.pvp,
        }));
        setText('chart-14d-meta', `7d: ${fmtNum(g.last_7d)} partidas`);
        renderBarChartSvg('chart-14d', series, {
            color: '#38bdf8',
            secondaryColor: '#10b981',
            secondaryLabel: 'PvP',
            aria: 'Partidas nos últimos 14 dias',
        });

        const buckets = u.rating_buckets || {};
        const ratingItems = Object.keys(buckets).map((k) => ({
            label: k,
            shortLabel: k,
            value: buckets[k],
        }));
        setText('chart-rating-meta', `${fmtNum(u.total)} contas`);
        renderBarChartSvg('chart-rating', ratingItems, {
            color: '#a78bfa',
            aria: 'Distribuição de rating',
        });

        // Partidas ao vivo
        const liveTbody = document.getElementById('live-games-tbody');
        setText('live-games-meta', `${fmtNum(g.live_count)} em andamento`);
        if (liveTbody) {
            const list = g.live_games || [];
            if (!list.length) {
                liveTbody.innerHTML = '<tr><td colspan="6" class="empty-cell">Nenhuma partida em andamento neste segundo.</td></tr>';
            } else {
                liveTbody.innerHTML = list.map((gm) => `<tr>
                    <td><code>${esc(gm.id.slice(0, 8))}</code></td>
                    <td>${esc(gm.classic_mode || gm.game_type)}</td>
                    <td>${esc(gm.white_user)}</td>
                    <td>${esc(gm.black_user)}</td>
                    <td>${esc(gm.time_control)}</td>
                    <td><span class="pill ${gm.status === 'active' ? 'pill-online' : 'pill-warn'}">${esc(gm.status)}</span></td>
                </tr>`).join('');
            }
        }

        // Retenção & Modos
        const retBox = document.getElementById('retention-breakdown');
        if (retBox) {
            const rows = [
                ['Ativos 24h', u.active_24h],
                ['Ativos 7d', u.active_7d],
                ['Ativos 30d', u.active_30d],
                ['Inativos 1–7d', u.inactive_1_7d],
                ['Inativos 7–30d', u.inactive_7_30d],
                ['Inativos 30d+', u.inactive_30d_plus],
                ['Clubes / Estudos / Diplomas', `${fmtNum(g.clubs_total)} / ${fmtNum(g.studies_solved_total)} / ${fmtNum(g.diplomas_claimed_total)}`],
            ];
            retBox.innerHTML = rows.map(([k, v]) => `<div class="mini-stat-row"><span>${esc(k)}</span><strong>${typeof v === 'number' ? fmtNum(v) : esc(v)}</strong></div>`).join('');
        }

        const modeBox = document.getElementById('mode-breakdown');
        if (modeBox) {
            const modes = g.mode_breakdown || [];
            modeBox.innerHTML = modes.length
                ? modes.map((m) => `<div class="mini-stat-row"><span>Modo: ${esc(m.mode)}</span><strong>${fmtNum(m.count)}</strong></div>`).join('')
                : '<div class="empty-cell">Sem histórico</div>';
        }

        // Aba Financeiro
        const finKpis = document.getElementById('finance-kpis');
        if (finKpis) {
            const cards = [
                ['Camarcoins em Circulação', fmtNum(e.total_coins), `Média: ${e.avg_coins} | Máx: ${fmtNum(e.max_coins)}`, 'kpi-amber'],
                ['Pentacoins em Circulação', fmtNum(e.total_pentacoins), `Contas c/ saldo: ${fmtNum(e.users_with_pentacoins)} | Concedidas: ${fmtNum(e.pentacoins_granted)}`, 'kpi-violet'],
                ['Emissão (Partidas + Missões)', fmtNum((e.coins_from_games || 0) + (e.coins_from_missions || 0)), `Partidas: ${fmtNum(e.coins_from_games)} | Missões: ${fmtNum(e.coins_from_missions)}`, 'kpi-emerald'],
                ['Catálogo Desbloqueado', `${fmtNum(e.catalog_value_coins)} CC`, `${fmtNum(e.catalog_value_pentacoins)} PC | Presentes aceitos: ${fmtNum(e.gifts_accepted)} (${fmtNum(e.gifts_volume_coins)} CC)`, 'kpi-sky'],
            ];
            finKpis.innerHTML = cards.map(([lbl, val, sub, cls]) => `
                <article class="kpi-card ${cls}">
                    <div class="kpi-label">${esc(lbl)}</div>
                    <div class="kpi-value">${esc(val)}</div>
                    <div class="kpi-sub">${esc(sub)}</div>
                </article>`).join('');
        }

        const walletsTbody = document.getElementById('top-wallets-tbody');
        if (walletsTbody) {
            const ws = e.top_wallets || [];
            walletsTbody.innerHTML = ws.length
                ? ws.map((w) => `<tr><td><strong>${esc(w.display_name)}</strong> <span style="color:#64748b">@${esc(w.username)}</span></td><td>${fmtNum(w.coins)}</td><td>${fmtNum(w.pentacoins)}</td><td>${fmtNum(w.rating)}</td></tr>`).join('')
                : '<tr><td colspan="4" class="empty-cell">Sem contas</td></tr>';
        }

        const itemsTbody = document.getElementById('top-items-tbody');
        if (itemsTbody) {
            const its = e.top_items || [];
            itemsTbody.innerHTML = its.length
                ? its.map((it) => `<tr><td><code>${esc(it.item_id)}</code></td><td>${esc(it.currency)}</td><td>${fmtNum(it.price)}</td><td><strong>${fmtNum(it.owners)}</strong></td></tr>`).join('')
                : '<tr><td colspan="4" class="empty-cell">Nenhum item adquirido ainda</td></tr>';
        }

        // Aba Sistema & Segurança
        setText('sys-uptime-meta', `Uptime: ${fmtUptime(s.uptime_seconds)}`);
        const sysList = document.getElementById('system-health-list');
        if (sysList) {
            const b = s.burst || {};
            const rows = [
                ['Versão da Aplicação', s.app_version || '--'],
                ['Banco de Dados', `${s.db_engine || '--'} (${s.db_latency_ms ?? '--'} ms)`],
                ['Sessões Ativas (auth_sessions)', fmtNum(s.active_sessions)],
                ['Rajadas HTTP 429 (janela / total)', `${b.http_429 ? b.http_429.in_window : 0} / ${b.http_429 ? b.http_429.total : 0}`],
                ['Erros HTTP 5xx (janela / total)', `${b.http_5xx ? b.http_5xx.in_window : 0} / ${b.http_5xx ? b.http_5xx.total : 0}`],
                ['Falhas OAuth Google (janela / total)', `${b.oauth_failure ? b.oauth_failure.in_window : 0} / ${b.oauth_failure ? b.oauth_failure.total : 0}`],
            ];
            sysList.innerHTML = rows.map(([k, v]) => `<div class="mini-stat-row"><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`).join('');
        }

        const secList = document.getElementById('security-events-list');
        if (secList) {
            const evs = s.security_events_24h || [];
            secList.innerHTML = evs.length
                ? evs.map((ev) => `<div class="mini-stat-row"><span><code>${esc(ev.event)}</code></span><strong>${fmtNum(ev.count)}</strong></div>`).join('')
                : '<div class="empty-cell">Nenhum evento de segurança nas últimas 24h.</div>';
        }

        setText('adm-last-sync', `Última sincronização: ${data.generated_at_utc || '--'}`);
        setText('adm-gen-time', `Geração API: ${data.generation_ms ?? '--'} ms`);
    }

    async function loadUsers() {
        const q = (document.getElementById('users-search')?.value || '').trim();
        const filter = document.getElementById('users-filter')?.value || 'all';
        const sort = document.getElementById('users-sort')?.value || 'last_seen';
        const params = new URLSearchParams({ filter, sort, q, limit: '200' });
        const data = await apiFetch(`/admin/api/users?${params.toString()}`);
        setText('users-count-label', `${fmtNum(data.total_matched)} conta(s) encontrada(s)`);
        const tbody = document.getElementById('users-tbody');
        if (!tbody) return;
        const list = data.users || [];
        if (!list.length) {
            tbody.innerHTML = '<tr><td colspan="9" class="empty-cell">Nenhum usuário corresponde ao filtro.</td></tr>';
            return;
        }
        tbody.innerHTML = list.map((u) => `<tr>
            <td><strong>${esc(u.display_name)}</strong><div style="font-size:11px;color:#64748b">@${esc(u.username)} ${u.country_code ? `• ${esc(u.country_code)}` : ''}</div></td>
            <td><span class="pill ${u.online ? 'pill-online' : 'pill-muted'}">${u.online ? 'Ativo' : 'Offline'}</span>${u.invisible ? ' <span class="pill pill-muted">Invisível</span>' : ''}</td>
            <td><span class="pill ${inactivityPillClass(u)}">${esc(u.inactive_label)}</span></td>
            <td>${esc(u.last_seen_at || 'Nunca')}</td>
            <td>${fmtNum(u.rating)}</td>
            <td>${fmtNum(u.coins)}</td>
            <td>${fmtNum(u.pentacoins)}</td>
            <td>${fmtNum(u.games_played)}</td>
            <td>${u.is_admin ? '<span class="pill pill-recent">ADM</span> ' : ''}${u.google_linked ? 'Google' : 'Local'}</td>
        </tr>`).join('');
    }

    function severityPillClass(sev) {
        if (sev === 'critical') return 'pill-cold';
        if (sev === 'high') return 'pill-warn';
        if (sev === 'medium') return 'pill-recent';
        return 'pill-muted';
    }

    async function loadBugsAndReports() {
        const q = (document.getElementById('bugs-search')?.value || '').trim();
        const status = document.getElementById('bugs-status-filter')?.value || 'all';
        const severity = document.getElementById('bugs-severity-filter')?.value || 'all';
        const params = new URLSearchParams({ status, severity, q });

        const [bugsData, msgData] = await Promise.all([
            apiFetch(`/admin/api/bugs?${params.toString()}`),
            apiFetch('/admin/message-reports?limit=50').catch(() => ({ reports: [] })),
        ]);

        const listEl = document.getElementById('bugs-list');
        if (listEl) {
            const bugs = bugsData.bugs || [];
            if (!bugs.length) {
                listEl.innerHTML = '<div class="empty-cell">Nenhum relatório de bug encontrado para este filtro.</div>';
            } else {
                listEl.innerHTML = bugs.map((b) => `
                    <div class="bug-card" data-bug-id="${b.id}">
                        <div class="bug-top">
                            <div class="bug-title">#${b.id} — ${esc(b.title)}</div>
                            <div style="display:flex;gap:6px;flex-wrap:wrap;">
                                <span class="pill ${severityPillClass(b.severity)}">${esc(b.severity.toUpperCase())}</span>
                                <span class="pill pill-muted">${esc(b.category)}</span>
                                <span class="pill ${b.status === 'resolved' ? 'pill-online' : b.status === 'open' ? 'pill-cold' : 'pill-warn'}">${esc(b.status)}</span>
                            </div>
                        </div>
                        <div class="bug-meta">Por <strong>@${esc(b.username)}</strong> • Versão: ${esc(b.app_version || '--')} • Contexto: ${esc(b.page_context || '--')} • Em: ${esc(b.created_at)}</div>
                        <div class="bug-desc">${esc(b.description)}</div>
                        <div class="bug-actions">
                            <input type="text" class="input-ctrl bug-notes-input" value="${esc(b.admin_notes)}" placeholder="Notas do admin..." data-notes-for="${b.id}">
                            <select class="input-ctrl" data-status-for="${b.id}">
                                <option value="open" ${b.status === 'open' ? 'selected' : ''}>Aberto</option>
                                <option value="investigating" ${b.status === 'investigating' ? 'selected' : ''}>Em análise</option>
                                <option value="resolved" ${b.status === 'resolved' ? 'selected' : ''}>Resolvido</option>
                                <option value="wontfix" ${b.status === 'wontfix' ? 'selected' : ''}>Arquivado</option>
                            </select>
                            <button type="button" class="btn-secondary" data-save-bug="${b.id}">Salvar</button>
                        </div>
                    </div>`).join('');
            }
        }

        const msgTbody = document.getElementById('msg-reports-tbody');
        const msgList = msgData.reports || [];
        setText('msg-reports-meta', `${msgList.length} registro(s)`);
        if (msgTbody) {
            msgTbody.innerHTML = msgList.length
                ? msgList.map((m) => `<tr>
                    <td>#${esc(m.id)}</td>
                    <td>@${esc(m.reporter || '-')}</td>
                    <td>@${esc(m.reported_user || '-')}</td>
                    <td>${esc(m.reason || '-')}</td>
                    <td>${esc((m.content_snapshot || '').slice(0, 80))}</td>
                    <td><span class="pill ${m.status === 'pending' ? 'pill-warn' : 'pill-muted'}">${esc(m.status)}</span></td>
                    <td>${esc(m.created_at || '')}</td>
                </tr>`).join('')
                : '<tr><td colspan="7" class="empty-cell">Nenhuma denúncia de chat registrada.</td></tr>';
        }
    }

    async function refreshActiveData() {
        try {
            const overview = await apiFetch('/admin/api/overview');
            renderOverview(overview);
            if (activeTab === 'users') await loadUsers();
            if (activeTab === 'bugs') await loadBugsAndReports();
        } catch (err) {
            setText('adm-last-sync', `Erro ao atualizar: ${err.message}`);
        }
    }

    function resetRefreshTimer() {
        if (refreshTimer) {
            clearInterval(refreshTimer);
            refreshTimer = null;
        }
        const pill = document.getElementById('adm-live-pill');
        const pillText = document.getElementById('adm-live-text');
        if (refreshIntervalMs > 0 && !document.hidden) {
            refreshTimer = setInterval(refreshActiveData, refreshIntervalMs);
            if (pill) pill.classList.remove('paused');
            if (pillText) pillText.textContent = `Ao vivo (${Math.round(refreshIntervalMs / 1000)}s)`;
        } else {
            if (pill) pill.classList.add('paused');
            if (pillText) pillText.textContent = document.hidden ? 'Aba oculta' : 'Pausado';
        }
    }

    function bindEvents() {
        // Ciclo 4: tablist de verdade (aria-selected, roving tabindex
        // e setas/Home/End movendo o foco, ativacao manual).
        const tabBtns = Array.from(document.querySelectorAll('.tab-btn'));
        const syncTabs = () => {
            tabBtns.forEach((b) => {
                const on = b.getAttribute('data-tab') === activeTab;
                b.classList.toggle('active', on);
                b.setAttribute('aria-selected', String(on));
                b.tabIndex = on ? 0 : -1;
            });
            document.querySelectorAll('.tab-panel').forEach((p) => p.classList.toggle('active', p.id === `tab-${activeTab}`));
        };
        tabBtns.forEach((btn) => {
            btn.addEventListener('click', () => {
                activeTab = btn.getAttribute('data-tab') || 'overview';
                syncTabs();
                if (activeTab === 'users') loadUsers().catch(() => {});
                if (activeTab === 'bugs') loadBugsAndReports().catch(() => {});
            });
            btn.addEventListener('keydown', (event) => {
                const index = tabBtns.indexOf(btn);
                let next = null;
                if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
                    next = tabBtns[(index + 1) % tabBtns.length];
                } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
                    next = tabBtns[(index - 1 + tabBtns.length) % tabBtns.length];
                } else if (event.key === 'Home') next = tabBtns[0];
                else if (event.key === 'End') next = tabBtns[tabBtns.length - 1];
                else return;
                event.preventDefault();
                tabBtns.forEach((b) => { b.tabIndex = b === next ? 0 : -1; });
                next.focus();
            });
        });

        document.getElementById('adm-refresh-now')?.addEventListener('click', () => {
            refreshActiveData();
        });

        document.getElementById('adm-refresh-interval')?.addEventListener('change', (e) => {
            refreshIntervalMs = Number(e.target.value || 0);
            resetRefreshTimer();
        });

        document.addEventListener('visibilitychange', () => {
            resetRefreshTimer();
            if (!document.hidden) refreshActiveData();
        });

        document.getElementById('users-search')?.addEventListener('input', () => {
            clearTimeout(usersDebounce);
            usersDebounce = setTimeout(() => loadUsers().catch(() => {}), 220);
        });
        document.getElementById('users-filter')?.addEventListener('change', () => loadUsers().catch(() => {}));
        document.getElementById('users-sort')?.addEventListener('change', () => loadUsers().catch(() => {}));

        document.getElementById('bugs-search')?.addEventListener('input', () => {
            clearTimeout(bugsDebounce);
            bugsDebounce = setTimeout(() => loadBugsAndReports().catch(() => {}), 220);
        });
        document.getElementById('bugs-status-filter')?.addEventListener('change', () => loadBugsAndReports().catch(() => {}));
        document.getElementById('bugs-severity-filter')?.addEventListener('change', () => loadBugsAndReports().catch(() => {}));

        document.getElementById('bugs-list')?.addEventListener('click', async (ev) => {
            const btn = ev.target.closest('[data-save-bug]');
            if (!btn) return;
            const id = btn.getAttribute('data-save-bug');
            const statusEl = document.querySelector(`[data-status-for="${id}"]`);
            const notesEl = document.querySelector(`[data-notes-for="${id}"]`);
            btn.disabled = true;
            btn.textContent = 'Salvando...';
            try {
                await apiFetch(`/admin/api/bugs/${id}/status`, {
                    method: 'POST',
                    body: JSON.stringify({
                        status: statusEl ? statusEl.value : 'open',
                        admin_notes: notesEl ? notesEl.value : '',
                    }),
                });
                await Promise.all([loadBugsAndReports(), refreshActiveData()]);
            } catch (err) {
                btn.textContent = err.message;
                setTimeout(() => { btn.textContent = 'Salvar'; btn.disabled = false; }, 1600);
                return;
            }
            btn.disabled = false;
        });
    }

    bindEvents();
    resetRefreshTimer();
    refreshActiveData();
})();
