"""Beta 289 (500#497 parcial, fatia 1 das mensagens do servidor):
40 mensagens do servidor traduzidas de verdade nos 10 idiomas nao-PT.

Auditoria da rodada (item 500#497): 386 mensagens distintas do
servidor (error/message em blueprints/core/xadrez.py); 276 sem
traducao em en/es/fr/ru/de/hi e 336 nos +4 (zh/uk/tr/ar) caindo no
fallback PT visivel (localizeStaticPhrase). Esta fatia traduz as 40
primeiras sem placeholder (ordem alfabetica da extracao), em
featurePhrases (en/es/fr/ru/de/hi) e additionalPagePhrases
(zh/uk/tr/ar) — os erros do servidor passam por
localizeStaticPhrase(data.error) no cliente, entao a traducao vale
em runtime, nao so no dicionario.

Trava: faltas exatas 236 (en/es/fr/ru/de/hi) e 296 (+4) — a base do
test_beta286 foi baixada junto (276->236, 336->296); este teste
exige igualdade, nao so teto, para o ganho nao regredir em silencio.
Restam 236 mensagens (fatias futuras; as com placeholder/f-string
exigem chave ja formatada ou substituicao no cliente).

Beta 289 final (lote A): o restante foi traduzido e as faltas
fecharam em zero nos 10 idiomas (ver tests/test_beta289_final_a.py);
a trava abaixo exige zero, nao mais 236/296.

DATABASE_PATH=<descartavel> python3 tests/test_beta289_i18n.py
"""


import glob 
import json 
import os 
import re 
import subprocess 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]

SLICE =[
'A análise desta partida já está em andamento. Tente de novo em instantes.',
'A dica só vale na sua própria partida.',
'A mensagem deve ter no máximo 200 caracteres.',
'A nova senha deve ser diferente da atual.',
'A opção Bermuda deve ser booleana.',
'A opção de rating deve ser booleana.',
'A partida ainda está em andamento.',
'A partida já encerrou ou mudou; recarregue a página.',
'A partida não está mais ativa.',
'A partida original ainda não foi encerrada.',
'A posição ainda não repetiu três vezes e a regra dos 50 lances não foi atingida.',
'A posição mudou; peça a dica de novo.',
'A posição mudou; proponha o empate de novo.',
'A revanche Bermuda vale para partida encerrada.',
'A senha deve ter de 7 a 128 caracteres, incluir letra ou número e um símbolo, e ser diferente do nick.',
'Acesso não autorizado.',
'Adversário clássico inválido para este ritmo.',
'Aguardando resposta do adversário.',
'Aguarde 1 hora para declarar outra guerra contra este clube.',
'Aguarde o lance do bot para voltar lances.',
'Amigo inválido.',
'Análise cancelada.',
'Análise de posição indisponível durante partida ativa online, ranqueada ou clássica.',
'Apelido inválido.',
'Autenticação necessária para alterar uma partida de conta registrada.',
'Autenticação necessária para desistir com uma conta registrada.',
'Autenticação necessária para mover com uma conta registrada.',
'Autenticação necessária para reivindicar empate.',
'Ação inválida.',
'Ação proibida para esta sessão.',
'Bot inválido para restaurar.',
'Brasão inválido.',
'Cancelamento de presente inválido.',
'Check-in de hoje já feito.',
'Clube adversário não encontrado.',
'Clube com senha precisa de uma senha com pelo menos 4 caracteres.',
'Clube fundado com sucesso!',
'Cofre insuficiente.',
'Conclua uma das suas partidas ativas antes de criar outra.',
'Confirmação de reinício inválida.',
]
LANGS =['en','es','fr','ru','de','hi','zh','uk','tr','ar']


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


def load_dicts ():
    script =r'''
const fs = require('fs'); const vm = require('vm');
const html = fs.readFileSync('templates/index.html/index.html', 'utf8');
const pagePhrases = {}; const additionalPagePhrases = {}; const featurePhrases = {};
for (const lang of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
  const sandbox = { window: {} };
  vm.runInNewContext(fs.readFileSync('static/i18n/' + lang + '.js', 'utf8'), sandbox);
  const dict = sandbox.window.__capybaraI18n[lang];
  const idx = { en: 0, es: 1, fr: 2 }[lang];
  if (idx !== undefined) for (const [src, tr] of Object.entries(dict.page || {})) {
    if (!pagePhrases[src]) pagePhrases[src] = [];
    pagePhrases[src][idx] = tr;
  }
  if (dict.additional && Object.keys(dict.additional).length) additionalPagePhrases[lang] = dict.additional;
  if (dict.feature && Object.keys(dict.feature).length) featurePhrases[lang] = dict.feature;
}
const msgs = JSON.parse(fs.readFileSync(0, 'utf8'));
function has(source, lang) {
  if ((additionalPagePhrases[lang] || {})[source]) return true;
  if ((featurePhrases[lang] || {})[source]) return true;
  const idx = { en: 0, es: 1, fr: 2, ru: 0, de: 0, hi: 0 }[lang];
  const entry = pagePhrases[source];
  return !!(entry && entry[idx]);
}
function tr(source, lang) {
  return (additionalPagePhrases[lang] || {})[source]
    || (featurePhrases[lang] || {})[source] || null;
}
const out = { missing: {}, values: {} };
for (const l of ['en','es','fr','ru','de','hi','zh','uk','tr','ar'])
  out.missing[l] = msgs.filter(m => !has(m, l)).length;
for (const m of msgs) { out.values[m] = {}; }
console.log(JSON.stringify(out));
'''
    proc =subprocess .run (['node','-e',script ],cwd =ROOT ,
    input =json .dumps (SLICE ),capture_output =True ,
    text =True ,timeout =120 )
    if proc .returncode !=0 :
        raise RuntimeError ('node falhou: '+proc .stderr [:500 ])
    return json .loads (proc .stdout .strip ())


    # Beta 289 final (500#497 lote A): a extracao crua pega o literal do
    # f-string/concatenacao, mas o texto que chega ao cliente ja vem
    # formatado. Cada literal abaixo e normalizado para o modelo com
    # placeholder que o cliente traduz via serverMessagePatterns (ou para
    # a mensagem completa da concatenacao). 'TEXT DEFAULT ' e o tipo SQL
    # da coluna welcome_message (core/db.py), nunca uma mensagem.
NORMALIZADAS ={
'A mensagem deve ter no máximo {CHAT_MAX_LENGTH} caracteres.':
'A mensagem deve ter no máximo {n} caracteres.',
'Limite global de {max_global} utilizadores atingido para este código.':
'Limite global de {n} utilizadores atingido para este código.',
'Rating mínimo de {min_rating} necessário.':
'Rating mínimo de {n} necessário.',
'Rating mínimo de {min_r} necessário (seu rating: {user_rating}).':
'Rating mínimo de {n} necessário (seu rating: {rating}).',
'Você já tem {DIRECT_CHALLENGE_MAX_PENDING_PER_SENDER} convites '
'pendentes. Aguarde a resposta.':
'Você já tem {n} convites pendentes. Aguarde a resposta.',
"Você entrou no clube {_as_text(c_row[":
'Você entrou no clube {name}!',
# {_label} so assume 'Apelido'/'Título' (blueprints/social.py);
# 'Apelido inválido.' ja e extraido a parte.
'{_label} inválido.':'Título inválido.',
'Por segurança, entre novamente com sua senha e ':
'Por segurança, entre novamente com sua senha e vincule o '
'Google em até 10 minutos.',
'Progresso de Estudos grande demais para uma ':
'Progresso de Estudos grande demais para uma sincronização '
'(máximo de {n} problemas novos por vez).',
'Escolha ate {_limit} itens.':'Escolha ate {n} itens.',
# Ciclo 4: constantes nomeadas, mensagem formatada identica.
'Escolha ate {SHOWCASE_LIMIT_DEFAULT} itens.':'Escolha ate {n} itens.',
'Título do relatório deve ter entre {BUG_REPORT_TITLE_MIN_CHARS} e {BUG_REPORT_TITLE_MAX_CHARS} caracteres.':
'Título do relatório deve ter entre 3 e 120 caracteres.',
'Descrição deve ter entre {BUG_REPORT_DESCRIPTION_MIN_CHARS} e {BUG_REPORT_DESCRIPTION_MAX_CHARS} caracteres.':
'Descrição deve ter entre 5 e 2000 caracteres.',
# Ciclo 5: mensagem concatenada em game.py (409 fila/PvP ativo).
'Você tem uma partida ativa. Entrar na ':
'Você tem uma partida ativa. Entrar na fila desiste dela.',
}
IGNORADAS ={'TEXT DEFAULT '}
# Ciclo 4 (QA): escopo da trava = mensagens do JOGADOR, base zero.
# As 63 abaixo sao so do painel/admin (rotas /admin-api/* com credencial
# interna + cargo de operador e /admin/api/* de administrador; equipe em
# pt, projeto separado) e saem da extracao por lista explicita: mensagem
# nova do painel volta a falhar aqui e exige classificacao, em vez de
# sumir por exclusao de arquivo. As 14 do jogador que moram nesses
# arquivos/rotas SEGUEM dentro e sao conferidas nominalmente no main:
# recuperacao (auth.py), vitrine (user.py, normalizada p/ {n}), Reportar
# Bug (admin.py: titulo/descricao) e resgate de presente da Administracao
# (admin_api.py /player-gifts: 4 mensagens).
MENSAGENS_PAINEL ={
'ADMIN_API_SECRET não configurado no servidor do jogo.',
'Acesso restrito a administradores.',
'Acima de {_ADMIN_MAX_PENTACOINS} Pentacoins exige aprovação do Dono.',
'Apenas presentes expirados podem ser reenviados.',
'Banimento permanente exige cargo Dono.',
'Cargo ',
'Cargo Suporte não tem permissão para reenviar este presente.',
'Cargo administrativo inválido.',
'Confirmação inválida: digite o nick exato do jogador.',
'Conta administrativa não pode ser banida.',
'Conta sem 2FA. Peça ao Dono para salvá-la de novo.',
'Credencial da API administrativa inválida.',
'Credencial interna inválida.',
'Código 2FA (TOTP) inválido.',
'Informe usuário (>=3), cargo válido e senha (>=8 caracteres).',
'Informe usuário e senha.',
'Item não encontrado no catálogo.',
'Item raro (Pentacoin) exige aprovação do Dono.',
'Limite diário de {limit} Camarcoins atingido.',
'Motivo do banimento é obrigatório.',
'Operador desativado.',
'Operador não encontrado ou desativado.',
'Operador ou senha inválidos.',
'Presente acima de {_ADMIN_MAX_CAMARCOINS} Camarcoins exige aprovação do Dono.',
'Presente não está mais pendente.',
'Quantidade inválida (1 a 1.000.000).',
'Quantidade inválida (1 a 100.000).',
'Reenvio deste presente exige aprovação do Dono.',
'Relatório não encontrado.',
'Status inválido.',
'Suporte não pode enviar Pentacoins.',
'Suporte não pode enviar itens de catálogo.',
'Suporte só pode enviar até {_SUPPORT_MAX_CAMARCOINS} Camarcoins.',
'Tipo de presente inválido.',
# Mescla 344: mensagens novas so do painel (admin_api/legado).
'A mensagem parece conter senha/token. ',
'Banimento permanente só o Dono altera.',
'Banimento permanente é só do Dono.',
'Cancelar este presente exige aprovação do Dono.',
'Cargo administrativo inválido. Entre de novo.',
'Chave de idempotência já usada com ',
'Chave de idempotência obrigatória.',
'Conta de funcionário da equipe só o Dono pode banir.',
'Conta do Dono não pode ser banida.',
'Duração de banimento inválida.',
'Esse nome é o do Dono.',
'Esse nome é o do Dono. Escolha outro.',
'Esse nome é reservado. Escolha outro.',
'Gestão de equipe é só do Dono.',
'Informe usuário válido, cargo válido, senha ',
'Já existe funcionário com esse nome ',
'Já existe jogador com esse nick. ',
'Limite diário de {cap} {unit} atingido.',
'Notas devem ser texto de até 1000 caracteres.',
'O motivo parece conter senha/token. ',
'Operador desativado ou cargo alterado. ',
'Operador desativado. Entre de novo.',
'Operador sem permissão.',
'Operador, senha ou código 2FA inválidos.',
'Por segurança, entre novamente na sua conta para ',
'Presente inválido.',
'Quantidade inválida para item (1).',
'Seu acesso mudou. Entre de novo.',
'Validade do presente deve ser de 30 dias.',
}
MENSAGENS_JOGADOR =[
'A nova senha deve ser diferente do código de recuperação.',
'Escolha ate {n} itens.',
'Título do relatório deve ter entre 3 e 120 caracteres.',
'Descrição deve ter entre 5 e 2000 caracteres.',
'Presente não encontrado.',
'Este presente já foi resgatado ou encerrado.',
'Este presente expirou.',
'Presente já resgatado.',
# Mescla 344: mensagens novas do jogador, traduzidas nos 10 idiomas.
'Campos do relatório devem ser texto.',
'Código de recuperação indisponível para esta conta.',
'Presente inválido. Fale com a administração.',
'Você já tem este item.',
'Saldo no limite máximo permitido. O presente continua pendente; fale com a administração.',
'Inventário inválido. Fale com a administração.',
]



def server_messages ():
    pat =re .compile (r'''(?:error|message)["']?\s*[:=]\s*(?:f)?["']([^"']{4,})["']''')
    msgs =set ()
    files =(glob .glob (os .path .join (ROOT ,'blueprints','*.py'))
    +glob .glob (os .path .join (ROOT ,'core','*.py'))
    +[os .path .join (ROOT ,'xadrez.py')])
    for path in files :
        with open (path ,encoding ='utf-8')as fh :
            for m in pat .finditer (fh .read ()):
                s =m .group (1 )
                if s in IGNORADAS or s in MENSAGENS_PAINEL :
                    continue 
                s =NORMALIZADAS .get (s ,s )
                if s [:1 ].isupper ()or any (ord (c )>127 for c in s ):
                    msgs .add (s )
    return sorted (msgs )


def missing_by_lang (messages ):
    script =r'''
const fs = require('fs'); const vm = require('vm');
const html = fs.readFileSync('templates/index.html/index.html', 'utf8');
const pagePhrases = {}; const additionalPagePhrases = {}; const featurePhrases = {};
for (const lang of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
  const sandbox = { window: {} };
  vm.runInNewContext(fs.readFileSync('static/i18n/' + lang + '.js', 'utf8'), sandbox);
  const dict = sandbox.window.__capybaraI18n[lang];
  const idx = { en: 0, es: 1, fr: 2 }[lang];
  if (idx !== undefined) for (const [src, tr] of Object.entries(dict.page || {})) {
    if (!pagePhrases[src]) pagePhrases[src] = [];
    pagePhrases[src][idx] = tr;
  }
  if (dict.additional && Object.keys(dict.additional).length) additionalPagePhrases[lang] = dict.additional;
  if (dict.feature && Object.keys(dict.feature).length) featurePhrases[lang] = dict.feature;
}
function has(source, lang) {
  if ((additionalPagePhrases[lang] || {})[source]) return true;
  if ((featurePhrases[lang] || {})[source]) return true;
  const idx = { en: 0, es: 1, fr: 2, ru: 0, de: 0, hi: 0 }[lang];
  const entry = pagePhrases[source];
  return !!(entry && entry[idx]);
}
const msgs = JSON.parse(fs.readFileSync(0, 'utf8'));
const langs = ['en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'];
const out = {};
for (const l of langs) out[l] = msgs.filter(m => !has(m, l)).length;
console.log(JSON.stringify(out));
'''
    proc =subprocess .run (['node','-e',script ],cwd =ROOT ,
    input =json .dumps (messages ),capture_output =True ,
    text =True ,timeout =120 )
    if proc .returncode !=0 :
        raise RuntimeError ('node de auditoria falhou: '+proc .stderr [:500 ])
    return json .loads (proc .stdout .strip ())


def main ():
    tpl =read ('templates','index.html','index.html')
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),
    'SW shell-v296')
    check (f'?v={ASSET_V}'in tpl ,f'assets ?v={ASSET_V} no template')
    # Beta 293 (item 6): blocos viraram static/i18n/<idioma>.js;
    # as frases da fatia sao provadas via Node nos 10 idiomas.
    check ('/static/i18n/en.js?v='in tpl and 'loadI18nLanguage'in tpl ,
    'loader i18n presente (fatia 1 nos arquivos por idioma)')

    # A fatia nao tem placeholder: nenhum '{' nas fontes.
    check (all ('{'not in m and '%'not in m for m in SLICE ),
    'fatia 1 sem placeholder nem % (40 mensagens)')

    # Valores reais nos 10 idiomas (amostra completa via Node).
    script =r'''
const fs = require('fs'); const vm = require('vm');
const html = fs.readFileSync('templates/index.html/index.html', 'utf8');
const pagePhrases = {}; const additionalPagePhrases = {}; const featurePhrases = {};
for (const lang of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
  const sandbox = { window: {} };
  vm.runInNewContext(fs.readFileSync('static/i18n/' + lang + '.js', 'utf8'), sandbox);
  const dict = sandbox.window.__capybaraI18n[lang];
  if (dict.additional && Object.keys(dict.additional).length) additionalPagePhrases[lang] = dict.additional;
  if (dict.feature && Object.keys(dict.feature).length) featurePhrases[lang] = dict.feature;
}
function tr(source, lang) {
  return (additionalPagePhrases[lang] || {})[source]
    || (featurePhrases[lang] || {})[source] || null;
}
const msgs = JSON.parse(fs.readFileSync(0, 'utf8'));
const langs = ['en','es','fr','ru','de','hi','zh','uk','tr','ar'];
const out = {};
for (const m of msgs) { out[m] = {}; for (const l of langs) out[m][l] = tr(m, l); }
console.log(JSON.stringify(out));
'''
    proc =subprocess .run (['node','-e',script ],cwd =ROOT ,
    input =json .dumps (SLICE ),capture_output =True ,
    text =True ,timeout =120 )
    check (proc .returncode ==0 ,'Node leu os dicionarios')
    values =json .loads (proc .stdout .strip ())if proc .returncode ==0 else {}
    bad =[]
    for src in SLICE :
        for lang in LANGS :
            v =(values .get (src )or {}).get (lang )
            # 'Cofre insuficiente.' em espanhol escreve igual ao PT
            # (cognato correto) — unica igualdade legitima da fatia.
            legitimo =(lang =='es'and src =='Cofre insuficiente.')
            if not v or (v ==src and not legitimo ):
                bad .append ('%s/%s=%r'%(src [:30 ],lang ,v ))
    check (not bad ,'40 x 10 traducoes reais e nao-vazias'
    +(''if not bad else ' — falhas: '+'; '.join (bad [:5 ])))

    # Numeros preservados nas traducoes com quantidade.
    def tem (src_prefix ,lang ,frag ):
        for src ,vs in values .items ():
            if src .startswith (src_prefix ):
                return frag in (vs .get (lang )or '')
        return False 
    check (tem ('A mensagem deve ter','en','200')
    and tem ('A mensagem deve ter','zh','200')
    and tem ('A mensagem deve ter','ar','200'),
    'numero 200 preservado (en/zh/ar)')
    check (tem ('A posição ainda não repetiu','en','50')
    and tem ('A posição ainda não repetiu','ru','50'),
    'numero 50 preservado (en/ru)')
    check (tem ('A senha deve ter de 7','de','128')
    and tem ('Clube com senha precisa','uk','4'),
    'numeros 128/4 preservados (de/uk)')

    # Faltas exatas apos a fatia (ganho travado, sem regressao silenciosa).
    _msgs =server_messages ()
    check (all (m in _msgs for m in MENSAGENS_JOGADOR ),
    '14 mensagens do jogador seguem na trava (nao escondidas)')
    missing =missing_by_lang (_msgs )
    # Beta 289 final (lote A): o restante foi traduzido e as faltas
    # fecharam em zero nos 10 idiomas (extracao normalizada acima).
    check (all (missing [l ]==0 for l in LANGS ),
    'faltas exatas zero nos 10 idiomas: %s'%missing )

    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')

    if errors :
        print ('\nBeta 289 (500#497 fatia 1): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 289 (500#497 fatia 1): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
