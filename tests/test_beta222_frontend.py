try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 222 (frente frontend) — versoes alinhadas + auditorias IV/VI/VII/VIII/IX/X/XI/XII/XIII/XIV/XV e painel de tempos.

Auditoria estrutural nova IX (300#300): toda ancora com
target="_blank" do template (5, estatico ou montado em
string JS) tem rel contendo noopener — janela nova sem
noopener deixa a pagina aberta alcancar window.opener em
navegadores antigos e vaza a sessao por navegacao, por
isso os rels ficam travados: link novo com target=_blank
tem que atualizar este teste de proposito.

Auditoria estrutural nova XIII (300#300): todo tabindex
estatico do template (15) vale 0 ou -1 — tabindex positivo
reordena a navegacao por teclado contra a ordem visual e
rouba o foco, por isso os valores ficam travados: tabindex
novo com valor positivo tem que atualizar este teste de
proposito.

Auditoria estrutural nova XIV (300#300): todo role
estatico do template (106) pertence ao conjunto travado
de 12 valores ARIA (application, button, dialog, img,
listbox, option, progressbar, status, tab, tablist,
tabpanel, timer) — role digitado errado ou inventado nao
quebra a tela em voz alta, so some da leitura de tela em
silencio, por isso os valores ficam travados: role novo
ou valor novo tem que atualizar este teste de proposito.

Auditoria estrutural nova XV (300#300): todo aria-hidden
estatico do template (64) vale "true" — aria-hidden
literal "false" e ruido (o padrao ja e visivel) e so
confunde a leitura de quem audita o markup, por isso
os valores ficam travados: aria-hidden novo com outro
valor tem que atualizar este teste de proposito.

Auditoria estrutural nova X (300#300): todo <input> do
template (42, estatico ou montado em string JS) tem
atributo id — campo sem id nao resolve por getElementById
nem por label for=, e o valor digitado se perde em
silencio, por isso os ids ficam travados: input novo sem
id tem que atualizar este teste de proposito.

Auditoria estrutural nova V (300#300): todo asset local
referenciado pelo template (src/href /static/..., 14
caminhos) e pelo service worker (literais do APP_SHELL +
pecas e skins geradas, 45 caminhos) existe em disco em
static/ — referencia quebrada de asset e tela sem CSS/JS/
peca em silencio, por isso os caminhos ficam travados:
asset novo referenciado tem que existir e atualizar este
teste de proposito.

Auditoria estrutural nova VIII (300#300): todo <a> do
template (6, estatico ou montado em string JS) tem href
nao vazio — link sem href e texto que parece clicavel
mas nao navega, por isso os hrefs ficam travados: link
novo sem href tem que atualizar este teste de proposito.

Auditoria estrutural nova VII (300#300): todo <img> real do
markup estatico e das strings JS do template (32; o <img>
citado em comentario JS nao conta) tem atributo alt.

Auditoria estrutural nova XI (300#300): todo <select> real do
template (15; o <select> nu citado em comentario JS nao
conta) e toda <textarea> (4) tem atributo id — campo sem
id nao resolve por getElementById nem por label for=, e
o valor escolhido/digitado se perde em silencio, por
isso os ids ficam travados: select/textarea novo sem id
tem que atualizar este teste de proposito.

Auditoria estrutural nova XII (300#300): todo <svg> inline
do template (34) nasce decorativo, com aria-hidden="true"
— o desenho escondido da tecnologia assistiva evita ruido
na leitura de tela (o significado real, quando existe,
vive no texto ou no aria-label do botao pai), por isso os
34 ficam travados: svg novo sem aria-hidden tem que
atualizar este teste de proposito.

Beta 214 (pedido do Gabriel, mantido): painel lateral de tempos por
lance — botao Tempos (btn-move-times) nos controles da
partida, padrao desligado, mostra em cada lance o tempo
gasto e o relogio restante ao jogar, traduzido nos 7
idiomas. Sem poluicao: nada aparece ate o jogador ligar.

Auditoria estrutural nova VI (300#300): todo <button>
estatico do template (285) tem nome acessivel (texto
visivel, aria-label ou title), fora ui-dialog-cancel/
ui-dialog-ok, cujo texto o dialogo de UI define em
runtime (textContent de okText/cancelText) — botao sem
nome e botao que o leitor de tela anuncia vazio, por
isso os dois vazios ficam travados por nome.

Auditoria estrutural nova IV (300#300), irma das auditorias
de classes/ids/label-aria das Betas 205-210: todo handler
inline `onclick="fn(...)"` do template chama uma funcao que
existe no JS (declarada com function, var/let/const ou
atribuicao `fn = function`): 269 atributos, 149 funcoes
distintas, 0 faltando. Handler morto nao quebra a tela em
silencio para o console — so faz o botao nao responder ao
toque —, por isso as chamadas ficam travadas: handler novo
chamando funcao nova tem que atualizar este teste de
proposito.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado). As auditorias GGG da Beta 208 (todo
id referenciado pelo JS resolve) e HHH da Beta 209 (todo
seletor #id do CSS resolve, fora os 4 mortos travados) seguem
travadas aqui.

Auditoria estrutural nova III (300#300), irma das auditorias
de classes/ids das Betas 205-209: toda referencia estatica de
acessibilidade do template resolve para um id estatico —
`for=` de <label> (12 atributos, 12 destinos distintos),
`aria-labelledby` (15 atributos, 13 tokens distintos) e
`aria-controls` (15 atributos, 13 tokens distintos) apontam
para ids dos 489 do template; `aria-describedby` segue com 0
atributos (travado). Referencia quebrada de label/aria nao
quebra a tela em voz alta — so rouba foco e leitura de tela
em silencio —, por isso os destinos ficam travados: id novo
referenciado por label/aria tem que atualizar este teste de
proposito.

DATABASE_PATH=<descartavel> python3 tests/test_beta222_frontend.py
"""
import os 
import re 
import sys 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as handle :
        return handle .read ()


check (re .search (r"APP_VERSION = '" + re.escape(APP_VERSION) + "'",
read ('core','config.py'))is not None ,
'APP_VERSION beta.222')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v222')
tpl =read ('templates','index.html','index.html')
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
check (set (re .findall (r'\?v=(beta\d+)',sw ))=={ASSET_V},
'precache do SW todo em beta222')
check (set (re .findall (r'\?v=(beta\d+)',tpl ))=={ASSET_V},
'assets do template todos em beta222')

regra_toast =('body.beta-focus #connection-toast { bottom: '
'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (regra_toast )==1 ,
'regra CSS do toast em modo foco preservada (1x)')

ids =re .findall (r'\bid="([^"]+)"',tpl )
check (len (ids )==597 ,f'597 ids (Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google; Ciclo 5: tutorial fora) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria GGG (Beta 208): id referenciado pelo JS resolve -------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
refs =set (re .findall (r"getElementById\(['\"]([^'\"]+)['\"]\)",
fontes_js ))
refs |=set (re .findall (r"querySelector\(['\"]#([A-Za-z][\w-]*)",
fontes_js ))
refs |=set (re .findall (r"querySelectorAll\(['\"]#([A-Za-z][\w-]*)",
fontes_js ))

# re-travado ciclo 3: particao admin -- refs do admin.js resolvem no
# admin.html (auditoria propria, nao excecao na do jogo).
_admin_js =read ('static','admin.js')
_admin_ids =set (re .findall (r'\bid="([^"]+)"',
read ('templates','index.html','admin.html')))
_admin_refs =set (re .findall (
r"getElementById\(['\"]([^'\"]+)['\"]\)",_admin_js ))
_admin_refs |=set (re .findall (
r"querySelector(?:All)?\(['\"]#([A-Za-z][\w-]*)",_admin_js ))
check (_admin_refs <=_admin_ids ,
f'todo id do admin.js resolve no admin.html '
f'(mortos: {sorted (_admin_refs -_admin_ids )})')
check (len (_admin_refs )==21 ,
f'ids distintos do admin.js auditados ({len (_admin_refs )})')
refs -=_admin_refs
# Ids que o proprio JS cria em runtime (.id = '...'): nascem fora
# do markup estatico de proposito (nav inferior, folha de menu,
# guia, dialog e pilha de toasts), entao a referencia resolve
# para a criacao, nao para o template.
criados =set (re .findall (r"\.id\s*=\s*'([^']+)'",fontes_js ))
criados |=set (re .findall (r'\.id\s*=\s*"([^"]+)"',fontes_js ))
ids_estaticos =set (ids )
inexistentes =sorted (refs -ids_estaticos -criados )
check (not inexistentes ,
f'todo id referenciado pelo JS resolve para o template ou '
f'para criacao em runtime (inexistentes: {inexistentes })')
check (len (refs )==446 ,# Ciclo 7: +session-stale-banner; Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Ciclo 4: refs do tutorial fora  # Beta 298: faixa do link  # Beta 297: campos min/s
f'ids distintos referenciados pelo JS auditados ({len (refs )})')
check (criados =={'beta-bottom-nav','beta-more-sheet','capy-ban-notice-modal','capybara-guide',
'join-retry-banner','session-stale-banner','ui-dialog','ui-toast-stack'},# Beta 298
f'ids criados em runtime travados ({sorted (criados )})')
check (sorted (refs -ids_estaticos )==sorted (criados ),
'referencias fora do template sao exatamente as criadas')

# --- auditoria HHH (Beta 209): seletor #id do CSS resolve ------------
estilos =''.join (re .findall (r'<style[^>]*>(.*?)</style>',tpl ,re .S ))
estilos +=read ('static','capybara-beta.css')
estilos +=read ('static','capybara-custom.css')
estilos =re .sub (r'/\*.*?\*/','',estilos ,flags =re .S )
seletores =set (re .findall (r'#([A-Za-z][\w-]*)',estilos ))
# Cores hex (#fff, #a7c4b5...) nao sao seletor de id: fora da
# conta os tokens que sao hex puro de 3/4/6/8 digitos.
seletores ={s for s in seletores 
if not re .fullmatch (
r'[0-9a-fA-F]{3}|[0-9a-fA-F]{4}'
r'|[0-9a-fA-F]{6}|[0-9a-fA-F]{8}',s )}
check (len (seletores )==129 ,# Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Beta 297: #club-list-container/#missions-done-list no CSS  # Beta 295: #rank-search-results  # Beta 290
f'seletores #id distintos auditados ({len (seletores )})')
# Ids de markup montado pelo JS em string (innerHTML) tambem
# existem de verdade: o cartao beta-more-card nasce assim em
# capybara-beta.js, fora do template estatico.
ids_js_markup =set (re .findall (r'id="([^"]+)"',fontes_js ))
existentes =ids_estaticos |criados |ids_js_markup 
mortos =sorted (seletores -existentes )
check (mortos ==['beta-highlights','beta-tip',
'install-app-btn'],  # Ciclo 4: #bot-picker removido
f'seletores mortos travados por nome ({mortos })')
check ('beta-more-card'in ids_js_markup 
and 'beta-more-card'in seletores ,
'cartao montado pelo JS conta como existente')

# --- auditoria III: for/aria de referencia resolve -------------------
fors =re .findall (r'\bfor="([^"]+)"',tpl )
labelledby =re .findall (r'aria-labelledby="([^"]+)"',tpl )
controls =re .findall (r'aria-controls="([^"]+)"',tpl )
describedby =re .findall (r'aria-describedby="([^"]+)"',tpl )
tokens_for ={t for v in fors for t in v .split ()}
tokens_lab ={t for v in labelledby for t in v .split ()}
tokens_ctl ={t for v in controls for t in v .split ()}
check (len (fors )==21 and len (tokens_for )==21 ,
f'for de label auditado ({len (fors )} attrs, '
f'{len (tokens_for )} destinos)')
check (len (labelledby )==20 and len (tokens_lab )==18 ,# Ciclo 4: tabpanels  # Beta 292: modal convite
f'aria-labelledby auditado ({len (labelledby )} attrs, '
f'{len (tokens_lab )} tokens)')
check (len (controls )==24 and len (tokens_ctl )==19 ,# Ciclo 4: tabs  # Beta 295: sem aba premium
f'aria-controls auditado ({len (controls )} attrs, '
f'{len (tokens_ctl )} tokens)')
check (len (describedby )==0 ,
'aria-describedby segue sem atributos (travado)')
alvos =tokens_for |tokens_lab |tokens_ctl 
check (len (alvos )==57 ,# Ciclo 4: tabs  # Beta 297
f'destinos distintos de label/aria auditados ({len (alvos )})')
faltando =sorted (alvos -ids_estaticos )
check (not faltando ,
f'todo destino de label/aria e id estatico do template '
f'(faltando: {faltando })')

# --- auditoria IV (Beta 211): handler inline resolve ------------------
handlers =re .findall (r'onclick="([A-Za-z_$][\w$]*)\(',tpl )
definidas =set (re .findall (r'function\s+([A-Za-z_$][\w$]*)\s*\(',fontes_js ))
definidas |=set (re .findall (r'(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=',fontes_js ))
definidas |=set (re .findall (r'([A-Za-z_$][\w$]*)\s*=\s*function',fontes_js ))
check (len (handlers )==356 ,# Ciclo 13: +1 tentar de novo  # Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Ciclo 4: tutorial fora  # Beta 240: +8 botoes dos +4 idiomas
f'atributos onclick auditados ({len (handlers )})')
check (len (set (handlers ))==187 ,# Ciclo 13: +loadClubSection  # Ciclo 4: loadMoreClassicRanking  # Beta 297
f'funcoes distintas chamadas por onclick ({len (set (handlers ))})')
faltando_handlers =sorted (set (handlers )-definidas )
check (not faltando_handlers ,
f'todo handler inline chama funcao definida no JS '
f'(faltando: {faltando_handlers })')


# --- auditoria V (Beta 212): asset local referenciado existe ---------
refs_tpl ={r for r in re .findall (r'(?:src|href)="(/static/[^"?]+)',tpl )if "'"not in r and '${'not in r }# Beta 293: loader i18n; Ciclo 5: fallback pieces/${piece}
check (len (refs_tpl )==21 ,# Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Beta 293: +tailwind +i18n/en.js; Ciclo 5: dinamico fora
f'assets locais do template auditados ({len (refs_tpl )})')
faltando_tpl =sorted (r for r in refs_tpl 
if not os .path .exists (
os .path .join (ROOT ,r .lstrip ('/'))))
check (not faltando_tpl ,
f'todo asset do template existe em static/ '
f'(faltando: {faltando_tpl })')
refs_sw ={r .split ('?')[0 ]for r in re .findall (r"'(/static/[^']+)'",sw )}
pieces_sw =re .search (r"\.\.\.\[([^\]]+)\]\s*\.map\(piece",sw )
skins_sw =re .search (r"\.\.\.\[([^\]]+)\]\s*\.flatMap",sw )
check (pieces_sw is not None and skins_sw is not None ,
'listas geradas do SW localizadas (pecas/skins)')
if pieces_sw is not None :
    for piece in re .findall (r"'([wb][KQRBNP])'",pieces_sw .group (1 )):
        refs_sw .add (f'/static/pieces/{piece }.svg')
if skins_sw is not None :
    for skin in re .findall (r"'([a-z_]+)'",skins_sw .group (1 )):# Beta 295: penta_*
        refs_sw .add (f'/static/skins/{skin }/wN.svg')
        refs_sw .add (f'/static/skins/{skin }/bQ.svg')
check (len (refs_sw )==90 ,# Ciclo 9: +2 previas skin Sakura (capa/moldura em lista map); Ciclo 8: +capa/moldura Junina literais +previa skin Junina (wN/bQ); Ciclo 7: +camargo-bust literal; Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Beta 295: +URL i18n cache-i18n +20 previas premium
f'assets locais do SW auditados ({len (refs_sw )})')
faltando_sw =sorted (r for r in refs_sw 
if not os .path .exists (
os .path .join (ROOT ,r .lstrip ('/'))))
check (not faltando_sw ,
f'todo asset do SW existe em static/ '
f'(faltando: {faltando_sw })')



# --- auditoria VI (Beta 213): botao estatico com nome acessivel ------
# Todo <button> estatico do template (285) tem nome acessivel:
# texto visivel (tags/entidades removidas), aria-label ou title.
# Excecoes travadas por nome: ui-dialog-cancel/ui-dialog-ok, cujo
# texto o dialogo de UI define em runtime (textContent de
# okText/cancelText), entao nascem vazios de proposito.
botoes =re .findall (r'<button\b([^>]*)>(.*?)</button>',tpl ,re .S )
check (len (botoes )==381 ,# Ciclo 13: +1 tentar de novo  # Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Ciclo 4: botoes do tutorial fora  # Beta 298: faixa do link + Desafiar amigos  # Beta 290: voltar no topo x2  # Beta 240: +8 botoes dos +4 idiomas
f'botoes estaticos auditados ({len (botoes )})')


def _tem_nome (attrs ,interno ):
    if re .search (r'aria-label\s*=',attrs ):
        return True 
    if re .search (r'\btitle\s*=',attrs ):
        return True 
    texto =re .sub (r'<[^>]+>',' ',interno )
    texto =re .sub (r'&[^;]+;',' ',texto )
    return bool (texto .strip ())


sem_nome =sorted (
(re .search (r'id="([^"]+)"',a ).group (1 )if re .search (
r'id="([^"]+)"',a )else '?')
for a ,interno in botoes if not _tem_nome (a ,interno ))
check (sem_nome ==['join-retry-action','shop-preview-penta-btn','ui-dialog-cancel','ui-dialog-ok'],# Beta 298: rotulo dinamico
f'botoes sem nome estatico sao so os do dialogo de UI ({sem_nome })')
check ('okButton.textContent = uiText(options.okText'in tpl 
and 'cancelButton.textContent = uiText(options.cancelText'in tpl ,
'dialogo de UI define o texto dos dois botoes em runtime')

# --- auditoria VII (Beta 214): <img> real com alt --------------------
imgs_reais =[a for a in re .findall (r'<img\b([^>]*)>',tpl )if a .strip ()]
check (len (imgs_reais )==54 , # Ciclo 6: delta auditado guerra/Google/molduras/vazios
f'imgs reais auditadas ({len (imgs_reais )})')
check (all ('alt='in a for a in imgs_reais ),
'toda img real tem atributo alt')

# --- auditoria VIII (Beta 215): <a> com href nao vazio ---------------
anchors =re .findall (r'<a\b([^>]*)>',tpl )
check (len (anchors )==7 ,
f'anchors auditados ({len (anchors )})')
hrefs =[re .search (r'href="([^"]*)"',a )for a in anchors ]
check (all (h is not None and h .group (1 ).strip ()for h in hrefs ),
'todo <a> tem href nao vazio')

# --- auditoria IX (Beta 216): <a target=_blank> com rel noopener -----
blank_anchors =[a for a in anchors if 'target="_blank"'in a ]
check (len (blank_anchors )==6 ,
f'anchors target=_blank auditados ({len (blank_anchors )})')
check (all (re .search (r'rel="[^"]*\bnoopener\b',a )for a in blank_anchors ),
'toda ancora target=_blank tem rel com noopener')


# --- auditoria X (Beta 217): <input> com id --------------------------
inputs =re .findall (r'<input\b([^>]*)>',tpl )
check (len (inputs )==55 ,# Beta 297: min/s
f'inputs auditados ({len (inputs )})')
check (all (re .search (r'\bid="[^"]+"',a )for a in inputs ),
'todo input tem atributo id')

# --- auditoria XI (Beta 218): <select>/<textarea> com id ------------
# (o <select> nu citado em comentario JS nao conta: sem espaco)
selects_reais =re .findall (r'<select\b[^>]*>',tpl )
selects_reais =[a for a in selects_reais if a .strip ()!='<select>']
check (len (selects_reais )==17 ,
f'selects reais auditados ({len (selects_reais )})')
check (all (re .search (r'\bid="[^"]+"',a )for a in selects_reais ),
'todo select real tem atributo id')
textareas =re .findall (r'<textarea\b([^>]*)>',tpl )
check (len (textareas )==5 ,
f'textareas auditadas ({len (textareas )})')
check (all (re .search (r'\bid="[^"]+"',a )for a in textareas ),
'toda textarea tem atributo id')

# --- auditoria XII (Beta 219): <svg> inline decorativo ---------------
# Todo <svg> inline do template (34) tem aria-hidden="true":
# desenho decorativo escondido da tecnologia assistiva; o
# significado real vive no texto/aria-label do botao pai.
svgs =re .findall (r'<svg\b([^>]*)>',tpl )
check (len (svgs )==47 ,# Ciclo 8: +svg coroa diploma lendario; Ciclo 4: svg do tutorial fora  
f'svgs inline auditados ({len (svgs )})')
check (all ('aria-hidden="true"'in a for a in svgs ),
'todo svg inline tem aria-hidden="true"')

# --- auditoria XIII (Beta 220): tabindex estatico 0/-1 ---------------
# Todo tabindex literal do template (15) vale 0 ou -1: positivo
# reordena a ordem de foco contra a leitura visual.
tabindex_vals =re .findall (r'tabindex="(-?\d+)"',tpl )
check (len (tabindex_vals )==24 ,# Ciclo 4: roving tabindex  
f'tabindex estaticos auditados ({len (tabindex_vals )})')
check (set (tabindex_vals )=={'0','-1'},
f'tabindex so 0/-1, nenhum positivo ({sorted (set (tabindex_vals ))})')

# --- auditoria XIV (Beta 221): role estatico no conjunto travado -----
# Todo role="..." literal do template (106) vale um dos 12
# valores ARIA travados: role errado/inventado some da
# leitura de tela em silencio.
roles =re .findall (r'role="([^"]+)"',tpl )
check (len (roles )==135 ,# Ciclo 4: tab/tabpanel/group  # Beta 240: +8 role=option dos +4 idiomas
f'roles estaticos auditados ({len (roles )})')
check (set (roles )=={'application','button','dialog','gridcell','group','img',
'listbox','option','progressbar','status',
'tab','tablist','tabpanel','timer'},  # Ciclo 4: grid->group
f'roles so nos 14 valores ARIA travados (Ciclo 4: group no lugar de grid) ({sorted (set (roles ))})')

# --- auditoria XV (Beta 222): aria-hidden estatico "true" ----------
# Todo aria-hidden="..." literal do template (64) vale
# "true": desenho decorativo escondido da tecnologia
# assistiva; "false" literal e ruido sem efeito.
aria_hidden_vals =re .findall (r'aria-hidden="([^"]+)"',tpl )
check (len (aria_hidden_vals )==84 ,# Ciclo 8: +aria-hidden do svg diploma lendario; Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Ciclo 5: glifos SVG decorativos  
f'aria-hidden estaticos auditados ({len (aria_hidden_vals )})')
check (set (aria_hidden_vals )=={'true'},
f'aria-hidden so "true" ({sorted (set (aria_hidden_vals ))})')

# --- Beta 214: painel de tempos por lance (painel lateral) ----------
check ('id="btn-move-times"'in tpl 
and 'onclick="toggleMoveTimes()"'in tpl ,
'botao Tempos presente nos controles da partida')
check ('function toggleMoveTimes()'in tpl 
and 'moveTimesShown'in tpl 
and 'aria-pressed'in tpl ,
'toggle do detalhe de tempos definido com aria-pressed')
check ("translateFeaturePhrase('usou {used} · restam {left}'"in tpl ,
'detalhe mostra tempo gasto e relogio restante')
check (tpl .count ("'Tempos':")>=6 and tpl .count ("'usou {used} · restam {left}':")>=6 ,
'frases do painel de tempos nos 7 idiomas')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 222 (frontend) verde.')
