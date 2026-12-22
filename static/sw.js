/* Service worker: shell offline versionado por beta.
   HTML guardado vai sem token CSRF; API nunca entra no cache.
   Subiu a beta? CACHE_NAME e ?v= dos assets sobem juntos.
   Beta 350: torneio contra bots, central de imersao, 48 itens,
   playlist removida com reembolso; ?v=beta350 e CACHE_NAME
   ...-v350, juntos. */
const CACHE_NAME = 'capybara-beta-shell-v350';
/* Beta 140 (500#500): install exige manifest + os 3 assets
   versionados; o resto (icones, pecas, skins) e opcional e nao
   derruba a instalacao se um arquivo faltar. */
const REQUIRED_SHELL = [
  '/static/manifest.webmanifest',
  '/static/capybara-custom.css?v=beta350',
  '/static/capybara-beta.css?v=beta350',
  '/static/capybara-beta.js?v=beta350',
  '/static/capybara-tailwind.css?v=beta350'  // Beta 293 (item 5)
];
const APP_SHELL = [
  ...REQUIRED_SHELL,
  '/static/capybara-icon.svg?v=beta350',
  '/static/capybara-icon-small.svg?v=beta350',
  '/static/pentacoin.svg',  // Ciclo 2: adesivo penta
  '/static/camargo-guide.svg?v=beta350',  // Beta 290: guia Camargo no shell
  // Ciclo 7 (arte): busto do Camargo, avatares tocados e capas
  // rook/king/grandmaster no precache opcional.
  '/static/camargo-bust.svg?v=beta350',
  // Beta 346: avatares de selo e dos bots sem selo (rafachess/
  // mendes seguem jogaveis) no precache p/ abrir offline.
  ...['capivara_king','emperor','governor','pirate','sailor',
      'rafachess','camargo','bot_generic','gm_legend','erick','pedro',
      'dill','anonimus','fish','mendes']
    .map(id => `/static/avatars/${id}.svg?v=beta350`),
  ...['banner_rook','banner_king','banner_grandmaster']
    .map(id => `/static/banners/${id}.svg?v=beta350`),
  // Beta 289 (fila Kids/ABC + 500#500): assets de ensino no precache
  // opcional -- Kids/ABC abrem offline na primeira visita, sem pesar
  // no install obrigatorio (falha de um nao derruba o shell).
  '/static/capybara-learning.css?v=beta350',
  '/static/capybara-kids.js?v=beta350',
  '/static/capybara-abc.js?v=beta350',
  // Beta 295 (item 4): precache de i18n so do ingles (reserva).
  // Os 11 arquivos somavam ~1 MB na instalacao e anulavam o
  // carregamento por idioma da Beta 293. O idioma ativo entra via
  // mensagem da pagina (cache-i18n, abaixo) e os demais no cache
  // de runtime quando usados; ja baixado, troca offline funciona.
  '/static/i18n/en.js?v=beta350',
  // Beta 350: torneio + central de imersao abrem offline (shell).
  '/static/css/tournament.css?v=beta350',
  '/static/js/tournament.js?v=beta350',
  '/static/css/immersao.css?v=beta350',
  '/static/js/immersao.js?v=beta350',
  // Beta 134 (500#472): puzzles/gambitos/estudos fora do shell — o
  // login nao baixa ~805 KB; entram no cache de runtime (/static/)
  // na primeira abertura de Estudos.
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  ...['wK','wQ','wR','wB','wN','wP','bK','bQ','bR','bB','bN','bP']
    .map(piece => `/static/pieces/${piece}.svg`),
  // Beta 295: previa premium offline
  ...['emerald','ice','sunset','wood','candy','neon','pixel','gold','capy','meme','galaxy','magma','prism','penta_aurora','penta_nebula','penta_solar','penta_ocean','penta_ember','penta_frost','penta_prism','penta_void','penta_bloom','penta_storm','rio','pantanal','cafe','carnaval','junina','sakura','jardim','biblioteca','farol','varzea','cerrado','serra','sertao','capoeira','maria_fumaca','lencois','frevo','boi_bumba','egito','estrelada','amazonia']
    .flatMap(skin => [`/static/skins/${skin}/wN.svg?v=beta350`, `/static/skins/${skin}/bQ.svg?v=beta350`]),
  // Ciclo 5 (arte): adesivos proprios + capas novas no precache
  // opcional, versionados (cache novo; falha nao derruba o shell).
  ...['capivara','camargo','cavalo','dama','peao','torre','penta']
    .map(id => `/static/stickers/${id}.svg?v=beta350`),
  // Ciclo 9 (arte): adesivo rei refeito.
  ...['rei'].map(id => `/static/stickers/${id}.svg?v=beta350`),
  ...['banner_caramelo','banner_oceano','banner_estacoes',
      // Ciclo 6 (arte): capas refeitas/reenquadradas
      'banner_mate','banner_pawn','banner_lava','banner_penta_aurora',
      'banner_penta_ember','banner_penta_bloom','banner_penta_nebula',
      'banner_penta_frost','banner_penta_ocean','banner_penta_prism',
      'banner_penta_solar','banner_penta_storm','banner_penta_void',
      // Ciclo 8 (arte): capa junina nova (as 13 antigas fora do
      // precache seguem decisao pendente, nao entram aqui).
      // Ciclo 9 (arte): capa sakura nova entra igual.
      'banner_junina', 'banner_sakura',
      // Rodada 350: capas dos 15 conjuntos novos.
      'banner_jardim','banner_biblioteca','banner_farol','banner_varzea','banner_cerrado','banner_serra','banner_sertao','banner_capoeira','banner_maria_fumaca','banner_lencois','banner_frevo','banner_boi_bumba','banner_egito','banner_estrelada','banner_amazonia']
    .map(id => `/static/banners/${id}.svg?v=beta350`),
  '/static/frames/frame_junina.svg?v=beta350',  // Ciclo 8 (arte)
  // Ciclo 9 (arte): molduras refeitas + sakura nova.
  ...['frame_bronze','frame_steel','frame_rio',
      'frame_cafe','frame_sakura']
    .map(id => `/static/frames/${id}.svg?v=beta350`),
  // Ciclo 10 (arte): molduras penta refeitas.
  ...['frame_penta_aurora','frame_penta_ember','frame_penta_prism',
      'frame_penta_void','frame_penta_bloom','frame_penta_storm']
    .map(id => `/static/frames/${id}.svg?v=beta350`),
  // Ciclo 11 (arte): molduras penta restantes refeitas.
  ...['frame_penta_nebula','frame_penta_ocean','frame_penta_frost',
      'frame_penta_solar']
    .map(id => `/static/frames/${id}.svg?v=beta350`),
  // Ciclo 12 (arte): molduras classicas refeitas (motivo fora
  // do rosto; marble legivel no claro). Minerais/vazios abaixo
  // seguem c9/c6.
  ...['frame_oak','frame_royal','frame_ruby','frame_emerald',
      'frame_sapphire','frame_obsidian','frame_crown',
      'frame_pantanal','frame_carnaval','frame_marble']
    .map(id => `/static/frames/${id}.svg?v=beta350`),
  // Rodada 350: molduras dos 15 conjuntos novos.
  ...['frame_jardim','frame_biblioteca','frame_farol','frame_varzea','frame_cerrado','frame_serra','frame_sertao','frame_capoeira','frame_maria_fumaca','frame_lencois','frame_frevo','frame_boi_bumba','frame_egito','frame_estrelada','frame_amazonia']
    .map(id => `/static/frames/${id}.svg?v=beta350`),
  ...['super_brilhante','brilhante','excelente','melhor','bom','ok',
      'imprecisao','erro','gafe','capivara','livro']
    .map(id => `/static/minerals/mineral_${id}.svg?v=beta350`),
  ...['procurando','dormindo','tabuleiro','caixa','amigos']
    .map(id => `/static/empty/empty_${id}.svg?v=beta350`)
];
/* Beta 140 (500#500): teto do cache de runtime. Sem teto, cada
   skin/peca/avatar baixado ficava para sempre no aparelho. A poda
   apaga os mais antigos preservando a raiz e o shell. */
/* Beta 350: teto 220 -> 270. O shell preservado cresceu com os
   48 itens (+60) e torneio/imersao (+4): 220 versionados + 16 sem
   versao + raiz = 237 preservados, que a poda nunca apaga. Com
   220, qualquer arquivo de runtime (idioma ativo, skin baixada)
   seria podado na hora. 270 deixa ~33 de folga de runtime sem
   abrir a porteira (antes da rodada a folga era ~49). */
const RUNTIME_CACHE_LIMIT = 270;
const PRESERVED_PATHS = new Set(['/', ...APP_SHELL]);

async function pruneRuntimeCache(cache) {
  const keys = await cache.keys();
  let excess = keys.length - RUNTIME_CACHE_LIMIT;
  if (excess <= 0) return;
  for (const request of keys) {
    if (excess <= 0) break;
    const url = new URL(request.url);
    if (PRESERVED_PATHS.has(url.pathname + url.search)) continue;
    // Beta 295 (item 4): idioma ja baixado nao sai na poda, senao a
    // troca offline quebra depois de baixar muita skin/peca.
    if (/^\/static\/i18n\/[a-z]{2}\.js$/.test(url.pathname)) continue;
    // Ciclo 6: Estudos ja baixados nao saem na poda (offline nao
    // quebra em silencio depois de baixar muita skin/avatar).
    if (['/static/capybara-studies.js', '/static/capybara-puzzles.js',
         '/static/capybara-gambits.js'].includes(url.pathname)) continue;
    if (await cache.delete(request)) excess -= 1;
  }
}

/* Beta 127 (500#59): zera o token CSRF do shell guardado sem depender
   da ordem nem das aspas dos atributos da meta (content antes de name,
   aspas simples etc. tambem sao limpos). */
function stripCsrfToken(html) {
  return html.replace(/<meta\b[^>]*\bname\s*=\s*(["'])csrf-token\1[^>]*>/gi, tag =>
    tag.replace(/\bcontent\s*=\s*(["'])[^"']*\1/i, 'content=""'));
}

self.addEventListener('install', event => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE_NAME).then(async cache => {
      // Obrigatorios primeiro: se um falhar, a instalacao falha e o
      // SW antigo continua valendo, em vez de shell quebrado offline.
      await Promise.all(REQUIRED_SHELL.map(u => cache.add(u)));
      const optional = APP_SHELL.filter(u => !REQUIRED_SHELL.includes(u));
      await Promise.allSettled(optional.map(u => cache.add(u)));
    })
  );
});

self.addEventListener('activate', event => {
  // Beta 141 (500#500): claim dentro do waitUntil — fora, o navegador
  // podia encerrar o SW antes de assumir as abas abertas.
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(
        keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

/* Beta 295 (item 4): a pagina avisa o idioma ativo apos registrar o
   SW; so esse arquivo entra no cache (alem do en do precache), em
   vez dos 11 na instalacao. Lista fechada: mensagem forjada nao
   faz o SW baixar URL arbitraria. */
const I18N_LANGS = ['pt', 'en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'];
self.addEventListener('message', event => {
  const data = event.data || {};
  if (data.type !== 'cache-i18n' || !I18N_LANGS.includes(data.lang)) return;
  const beta = (CACHE_NAME.match(/-v(\d+)$/) || [])[1];
  const url = `/static/i18n/${data.lang}.js?v=beta${beta}`;  // Cache uniforme na beta corrente, igual a pagina/precache
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.add(url))
      .catch(() => {})  // offline na primeira visita: tenta na proxima
  );
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === 'navigate') {
    const fetched = fetch(request);
    // Beta 146 (500#500): a gravacao do shell vai no waitUntil — solta,
    // o navegador podia encerrar o SW logo apos responder e o shell
    // offline ficava velho/ausente. O clone acontece de forma sincrona
    // neste callback (registrado antes do respondWith), antes de a
    // pagina consumir o corpo da resposta original.
    const caching = fetched.then(async response => {
      // Beta 95: só a raiz vira shell offline — link de desafio não sobrescreve a home.
      if (!response.ok || url.pathname !== '/') return;
      // O HTML traz o token CSRF da sessão: a cópia guardada no aparelho recebe o token vazio.
      const html = await response.clone().text();
      const safe = stripCsrfToken(html);
      const headers = new Headers(response.headers);
      headers.delete('content-length');
      headers.delete('content-encoding');
      const copy = new Response(safe, { status: response.status, statusText: response.statusText, headers });
      const cache = await caches.open(CACHE_NAME);
      await cache.put('/', copy);
    }).catch(() => {});
    event.waitUntil(caching);
    // Ciclo 2: navegacao da raiz com timeout de 3 s p/ o shell em cache
    // (servidor acordando/rede pendurada nao deixa tela branca). O fetch
    // nao e abortado: acorda o servidor e atualiza o shell p/ a proxima.
    const fallback = async () => url.pathname === '/'
      ? ((await caches.match('/')) || Response.error())
      : Response.error();
    if (url.pathname === '/') {
      const timed = new Promise(resolve => {
        let done = false;
        const timer = setTimeout(async () => {
          if (done) return;
          const shell = await caches.match('/');
          if (shell && !done) { done = true; resolve(shell); }
        }, 3000);
        fetched.then(response => {
          if (!done) { done = true; clearTimeout(timer); resolve(response); }
        }).catch(async () => {
          if (!done) { done = true; clearTimeout(timer); resolve(await fallback()); }
        });
      });
      event.respondWith(timed);
    } else {
      event.respondWith(fetched.catch(fallback));
    }
    return;
  }

  if (url.pathname.startsWith('/static/')) {
    // Beta 146 (500#500): a revalidacao em segundo plano (rede +
    // put + poda) vai no waitUntil, sem atrasar a resposta do cache;
    // solta, o SW podia ser encerrado no meio e a atualizacao se
    // perdia. finishBackground resolve em todos os caminhos.
    let finishBackground;
    const background = new Promise(resolve => { finishBackground = resolve; });
    event.waitUntil(background);
    event.respondWith(
      caches.match(request, { ignoreSearch: false }).then(cached => {
        // Beta 141 (500#500): asset versionado da versao atual e
        // imutavel — hit no cache responde sem tocar a rede (antes
        // baixava de novo em segundo plano a cada abertura). Versao
        // velha/sem versao segue stale-while-revalidate abaixo.
        const currentBeta = (CACHE_NAME.match(/-v(\d+)$/) || [])[1];
        // Ciclo 4: asset alterado sem subir a beta usava sufixo de ciclo no ?v=;
        // o sufixo de ciclo e a mesma versao p/ o hit sem rede (o
        // precache novo ja trouxe o arquivo fresco na instalacao).
        const assetVersion = url.searchParams.get('v') || '';
        const isCurrentAsset = currentBeta
          && new RegExp(`^beta${currentBeta}(c\\d+)?$`).test(assetVersion);
        if (cached && isCurrentAsset) {
          finishBackground();
          return cached;
        }
        const network = fetch(request).then(response => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME)
              .then(async cache => { await cache.put(request, copy); await pruneRuntimeCache(cache); })
              .catch(() => {})
              .then(finishBackground, finishBackground);
          } else {
            finishBackground();
          }
          return response;
        }).catch(() => {
          finishBackground();
          // Sem cache e sem rede: erro de rede explicito, nunca
          // undefined (respondWith rejeitaria com TypeError).
          return cached || Response.error();
        });
        return cached || network;
      }).catch(() => {
        // Cache indisponivel nao derruba o asset: vai direto a rede.
        finishBackground();
        return fetch(request);
      })
    );
  }
});
