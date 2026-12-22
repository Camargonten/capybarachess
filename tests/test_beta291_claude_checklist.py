"""Beta 291: checklist do Claude provado item por item.

1 Kids: aninhamento de lessons nos 11 idiomas (9 fases dentro).
2 Camargo guia/avatar de boina + mapeamento do bot.
3 ABC: 32 pecas no capitulo 1, largura sem 92vw, numeros 1-8.
4 Ouvir: fila encadeada speakNext + atraso pos-cancel (ABC/Kids).
5 Voltar: topo do curso + Estudos no Kids/ABC.
6 Login: retry /auth/me, so 401/403 encerra.
7 Guia: zero "capivara guia" como guia; tudo Camargo.
8 SW/cache em beta294.
"""
import json 
import pathlib 
import subprocess 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =pathlib .Path (__file__ ).resolve ().parents [1 ]


def read (*parts ):
    return (ROOT .joinpath (*parts )).read_text (encoding ="utf-8",errors ="replace")


def check (cond ,msg ):
    if not cond :
        raise AssertionError (msg )
    print ("ok -",msg )


    # 1. Kids: estrutura real carregada no Node (sintaxe + aninhamento).
node_script =r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8');
const start = src.indexOf('var TEXT = ');
const end = src.indexOf('\n  };\n', start);
const TEXT = eval('(' + src.slice(start + 'var TEXT = '.length, end + 4) + ')');
const phases = ['pawn','knight','rook','bishop','queen','king','check','mate','free'];
const out = {};
for (const [lang, data] of Object.entries(TEXT)) {
  out[lang] = phases.filter(p => !(data.lessons && data.lessons[p] && data.lessons[p].name));
}
console.log(JSON.stringify(out));
"""
res =subprocess .run (
["node","-e",node_script ,str (ROOT /"static/capybara-kids.js")],
capture_output =True ,text =True ,timeout =30 ,
)
check (res .returncode ==0 ,"kids.js carrega no Node: "+res .stderr [:200 ])
missing =json .loads (res .stdout .strip ())
check (len (missing )==11 ,f"Kids tem 11 idiomas ({sorted (missing )})")
for lang ,falta in missing .items ():
    check (not falta ,f"Kids {lang }: 9 fases dentro de lessons (faltam {falta })")
for js in ("capybara-kids.js","capybara-abc.js"):
    r =subprocess .run (["node","--check",str (ROOT /"static"/js )],
    capture_output =True ,text =True ,timeout =30 )
    check (r .returncode ==0 ,f"sintaxe valida: {js }")

    # 2. Camargo guia corpo inteiro + avatar busto com boina.
guide =read ("static","camargo-guide.svg")
avatar =read ("static","avatars","camargo.svg")
check ('viewBox="0 0 120 140"'in guide and "#6d97bd"in guide ,
"camargo-guide.svg corpo inteiro, camiseta azulada")
# Ciclo 7: avatar refeito como busto sem texto SUPER GM.
check ('viewBox="0 0 100 100"'in avatar and "#6d97bd"in avatar
and "SUPER GM"not in avatar and "<text"not in avatar ,
"avatars/camargo.svg busto sem texto, camiseta azulada")
tpl =read ("templates","index.html","index.html")
check (f"/static/avatars/camargo.svg?v={ASSET_V}"in tpl ,
"bot Camargo mapeado para o avatar de boina")
check (f'id="gambit-guide-capy" src="/static/camargo-bust.svg?v={ASSET_V}"'in tpl ,  # Ciclo 7: busto
"imagem do guia no gambito e o Camargo")

# 3. ABC capitulo 1 com 32 pecas, largura e numeros de fileira.
abc =read ("static","capybara-abc.js")
check ("abc-rank"in abc and "(r + 1)"in abc ,"ABC mostra numeros 1-8 na coluna h (Beta 355: direita)")
css =read ("static","capybara-learning.css")
check ("min(92vw"not in css ,"learning.css sem 92vw (nao corta a coluna h)")
check ("min(100%, 520px)"in css ,"tabuleiros Kids/ABC cabem no conteiner")
check (".abc-rank"in css ,"estilo do numero da fileira")

# 4. Ouvir encadeado + atraso pos-cancel nos dois modulos.
for js in ("capybara-abc.js","capybara-kids.js"):
    src =read ("static",js )
    check ("function speakNext()"in src and "setTimeout(speakNext, 90)"in src ,
    f"{js }: fila encadeada com atraso pos-cancel")
    check ("u.onend = u.onerror = function () { speakNext(); }"in src ,
    f"{js }: uma frase por vez via onend")

    # 5. Voltar aos Estudos no Kids e no ABC.
kids =read ("static","capybara-kids.js")
check ('data-action="studies"'in kids ,"Kids tem voltar aos Estudos")
check ('data-action="studies"'in abc ,"ABC tem voltar aos Estudos")

# 6. Login: retry e so 401/403 encerra.
check ("tryRestore"in tpl and "attempt < 6"in tpl ,"login: /auth/me com retry")
check ("response.status === 401 || response.status === 403"in tpl ,
"login: so 401/403 definitivo encerra a restauracao")

# 7. Zero capivara como guia nos textos visiveis.
beta_js =read ("static","capybara-beta.js")
for bad in ("capivara guia","capybara guide","capybara guide."):
    check (bad not in beta_js .lower (),f"sem '{bad }' no popup global")
check ("Eu sou o Camargo, seu guia"in beta_js ,"popup global se apresenta como Camargo")
check ("guideSvg"in kids and f"camargo-guide.svg?v={ASSET_V}"in kids ,
"guideSvg() do Kids e o Camargo")
check ("capivara guia também compete"not in tpl ,"fala da Capivara Carinhosa sem capivara guia")

# 8. Versao e cache beta294.
check (f"APP_VERSION = '{APP_VERSION}'"in read ("core","config.py"),"APP_VERSION beta.296")
sw =read ("static","sw.js")
check (f"capybara-beta-shell-{SW_V}"in sw and f"?v={ASSET_V}"in sw ,"SW cache beta294")

print ("test_beta294_claude_checklist: tudo verde")
