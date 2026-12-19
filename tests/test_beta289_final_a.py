"""Beta 289 final, Lote A: itens 497, 91/411 fechados; 350 bloqueado.

- 500#497: restante das mensagens do servidor traduzido nos 10
  idiomas nao-PT (236 faltas em en/es/fr/ru/de/hi e 296 em
  zh/uk/tr/ar -> zero nos 10, extracao normalizada dos gates
  test_beta286/test_beta294). Mensagens com valor dinamico
  (f-string) sao traduzidas no cliente por serverMessagePatterns
  sobre modelos com placeholder; este teste executa o
  localizeStaticPhrase real do template via Node com textos ja
  formatados, como chegam do servidor. Extras fora da extracao
  (erros HTTP e motivos de encerramento) tambem traduzidos.
- 500#91/#411: requirements.lock.txt com sha256 de todos os
  arquivos de cada versao no PyPI (scripts/
  generate_lockfile_hashes.py); CI e Dockerfile instalam com
  --require-hashes; scripts/check_lockfile.py exige hash valido
  em todo pin, sem rede.
- 500#350: segue aberto — sem binario Stockfish nesta VM
  (which//usr/bin//usr/games vazios), calibracao empirica nao
  roda aqui; bloqueio registrado no item, sem fingir calibracao.

DATABASE_PATH=<descartavel> python3 tests/test_beta289_final_a.py
"""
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
LANGS =['en','es','fr','ru','de','hi','zh','uk','tr','ar']


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


def main ():
    tpl =read ('templates','index.html','index.html')
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296 (sem bump no pacote final)')
    # Beta 293 (item 6): blocos viraram static/i18n/<idioma>.js;
    # as frases do lote sao provadas via Node nos 10 idiomas abaixo.
    check ('/static/i18n/en.js?v='in tpl and 'loadI18nLanguage'in tpl ,
    'loader i18n presente (lote A nos arquivos por idioma)')
    check ('const serverMessagePatterns'in tpl 
    and 'function localizeServerMessagePattern'in tpl 
    and 'localizeServerMessagePattern(source)'in tpl ,
    'mecanismo de padroes ligado no localizeStaticPhrase')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    check ('�'not in tpl ,'sem U+FFFD no template')

    # Runtime real: localizeStaticPhrase do template via Node, com
    # mensagens ja formatadas (f-string) e literais, nos 10 idiomas.
    casos =[
    'Você já tem 5 convites pendentes. Aguarde a resposta.',
    'Rating mínimo de 1200 necessário (seu rating: 900).',
    'Rating mínimo de 1200 necessário.',
    'A mensagem deve ter no máximo 200 caracteres.',
    'Limite global de 100 utilizadores atingido para este código.',
    'Progresso de Estudos grande demais para uma sincronização '
    '(máximo de 300 problemas novos por vez).',
    'Você entrou no clube Capivaras FC!',
    'Conta inválida.',
    'Somente líder ou vice-líder gasta o cofre.',
    'Método não permitido para este recurso.',
    'Vitória por Xeque-mate!',
    'Tempo esgotado! Derrota por tempo das Pretas.',
    'Você entrou no clube A$&B $1!',
    # Ciclo 4 (passada final): teto da vitrine fora dos literais
    # 3/4 ja traduzidos — so o padrao serverMessagePatterns casa.
    'Escolha ate 7 itens.',
    ]
    script =r'''
const fs = require('fs'); const vm = require('vm');
const html = fs.readFileSync('templates/index.html/index.html', 'utf8');
const dicts = `
const pagePhrases = {}; const additionalPagePhrases = {}; const featurePhrases = {};
for (const lang of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
  const dict = window.__capybaraI18n[lang];
  const idx = { en: 0, es: 1, fr: 2 }[lang];
  if (idx !== undefined) for (const [src, tr] of Object.entries(dict.page || {})) {
    if (!pagePhrases[src]) pagePhrases[src] = [];
    pagePhrases[src][idx] = tr;
  }
  if (dict.additional && Object.keys(dict.additional).length) additionalPagePhrases[lang] = dict.additional;
  if (dict.feature && Object.keys(dict.feature).length) featurePhrases[lang] = dict.feature;
}`;
const s2 = html.indexOf('const missingPhrases = new Set();');
const e2 = html.indexOf('function translateFeaturePhrase');
const funcs = html.slice(s2, e2);
const casos = JSON.parse(fs.readFileSync(0, 'utf8'));
const langs = ['en','es','fr','ru','de','hi','zh','uk','tr','ar'];
const out = {};
for (const lang of langs) {
  const code = 'let currentLanguage = ' + JSON.stringify(lang) + ';\n'
    + dicts + '\n' + funcs
    + '\n;casos.map(c => localizeStaticPhrase(c));';
  const win = {};
  for (const l of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
    vm.runInNewContext(fs.readFileSync('static/i18n/' + l + '.js', 'utf8'), { window: win });
  }
  out[lang] = vm.runInNewContext(code, { casos, console, window: win });
}
console.log(JSON.stringify(out));
'''
    proc =subprocess .run (['node','-e',script ],cwd =ROOT ,
    input =json .dumps (casos ),capture_output =True ,
    text =True ,timeout =180 )
    check (proc .returncode ==0 ,
    'Node executou localizeStaticPhrase real'
    +(''if proc .returncode ==0 else ': '+proc .stderr [:300 ]))
    out =json .loads (proc .stdout .strip ())if proc .returncode ==0 else {}
    ruins =[]
    for lang in LANGS :
        for src ,dst in zip (casos ,out .get (lang ,[])):
            if not dst or dst ==src or '{n}'in dst or '{name}'in dst or '{rating}'in dst :
                ruins .append ('%s: %r -> %r'%(lang ,src [:30 ],dst ))
    check (not ruins ,'14 casos x 10 idiomas traduzidos em runtime'
    +(''if not ruins else ' — '+'; '.join (ruins [:5 ])))
    # Valores dinamicos preservados na traducao.
    def tem (lang ,idx ,frag ):
        vals =out .get (lang )or []
        return idx <len (vals )and frag in vals [idx ]
    check (tem ('en',0 ,'5')and tem ('zh',0 ,'5')and tem ('ar',0 ,'5'),
    'valor 5 preservado (en/zh/ar)')
    check (tem ('en',1 ,'1200')and tem ('en',1 ,'900')
    and tem ('ru',1 ,'1200')and tem ('uk',1 ,'900'),
    'ratings 1200/900 preservados (en/ru/uk)')
    check (all (tem (lang ,6 ,'Capivaras FC')for lang in LANGS ),
    'nome do clube preservado nos 10 idiomas')
    check (tem ('en',5 ,'300')and tem ('tr',5 ,'300'),
    'teto 300 de Estudos preservado (en/tr)')
    check (all (tem (lang ,12 ,'A$&B $1')for lang in LANGS ),
    'nome com $&/$1 entra literal nos 10 idiomas')
    check (all (tem (lang ,13 ,'7')for lang in LANGS ),
    'teto 7 da vitrine preservado nos 10 idiomas (padrao {n})')

    # 91/411: lock com hashes + gate + instalacao verificada.
    lock =read ('requirements.lock.txt')
    pins =re .findall (r'^([A-Za-z0-9_.-]+)==([^\s\\]+) \\$',lock ,re .M )
    hashes =re .findall (r'--hash=sha256:([0-9a-f]{64})',lock )
    check (len (pins )==22 ,'lock com 22 pins: %d'%len (pins ))
    check (len (hashes )>=600 ,
    'lock com hashes de todos os arquivos: %d'%len (hashes ))
    check (os .path .isfile (os .path .join (
    ROOT ,'scripts','generate_lockfile_hashes.py')),
    'gerador de hashes existe (reproduzivel via PyPI)')
    proc =subprocess .run (
    [sys .executable ,os .path .join (ROOT ,'scripts','check_lockfile.py')],
    cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check (proc .returncode ==0 and 'hashes ok'in proc .stdout ,
    'check_lockfile verde com hashes: '+proc .stdout .strip ())
    ci =read ('.github','workflows','deploy.yml')
    check ('pip install --require-hashes -r requirements.lock.txt'in ci ,
    'CI instala pelo lock com --require-hashes')
    docker =read ('Dockerfile')
    check ('pip install --no-cache-dir --require-hashes '
    '-r requirements.lock.txt'in docker 
    and 'COPY requirements.lock.txt'in docker ,
    'Dockerfile instala pelo lock com --require-hashes')

    # 350: bloqueio concreto registrado, item aberto (honesto).
    melhorias =read ('MELHORIAS_500.md')
    linha350 =[l for l in melhorias .splitlines ()
    if l .startswith ('- [ ] 350.')or l .startswith ('- [x] 350.')]
    check (len (linha350 )==1 and linha350 [0 ].startswith ('- [ ] 350.')
    and 'sem binario Stockfish'in linha350 [0 ],
    'item 350 aberto com bloqueio concreto registrado')

    if errors :
        print ('\nBeta 289 final lote A: %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 289 final lote A: tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
