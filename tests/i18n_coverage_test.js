// Beta 145 (500#497/300#300 parciais): trava de regressão i18n.
// Toda frase literal passada a localizeStaticPhrase/translateFeaturePhrase
// precisa ter tradução nos 6 idiomas não-PT e placeholders {…} iguais
// aos da frase em português. Sem isso, frase nova entrava e caía no
// fallback silencioso para PT sem nenhum teste perceber.
// Beta 286 (500#497): o gate cobre os 10 idiomas nao-PT. zh/uk/tr/ar
// exigem traducao REAL (additionalPagePhrases/featurePhrases) — o
// fallback em ingles do pagePhrases no cliente nao conta aqui.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const html = fs.readFileSync(
  path.join(__dirname, '..', 'templates', 'index.html', 'index.html'), 'utf8');

// Avalia a região inteira dos dicionários (pagePhrases até
// localizeMissionTitle), incluindo os Object.assign que mesclam
// dicionários de betas antigas em featurePhrases — é o estado final
// que localizeStaticPhrase enxerga no cliente.
function loadDictionaries() {
  const start = html.indexOf('const pagePhrases = {');
  const end = html.indexOf('function localizeMissionTitle');
  if (start < 0 || end < 0 || end <= start) {
    throw new Error('região dos dicionários não encontrada');
  }
  const code = html.slice(start, end)
    + '\n;({ pagePhrases, additionalPagePhrases, featurePhrases });';
  return vm.runInNewContext(code, Object.create(null));
}

const { pagePhrases, additionalPagePhrases, featurePhrases } = loadDictionaries();

// Mesma ordem de busca de localizeStaticPhrase no cliente.
function translate(source, lang) {
  const extended = (additionalPagePhrases[lang] || {})[source]
    || (featurePhrases[lang] || {})[source];
  if (extended) return extended;
  const index = { en: 0, es: 1, fr: 2, ru: 0, de: 0, hi: 0 }[lang];
  const entry = pagePhrases[source];
  return entry ? entry[index] : undefined;
}

function placeholders(text) {
  return Array.from(String(text).matchAll(/\{(\w+)\}/g), (m) => m[1]).sort().join(',');
}

// Literais simples (aspas simples/duplas) nas chamadas de tradução.
const literalRe = /(?:localizeStaticPhrase|translateFeaturePhrase)\(\s*('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")/g;
const phrases = new Set();
for (const match of html.matchAll(literalRe)) {
  phrases.add(vm.runInNewContext(match[1], Object.create(null)));
}
if (phrases.size < 100) {
  throw new Error('poucos literais extraídos (' + phrases.size + '); extração quebrou?');
}

const langs = ['en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'];
// Beta 286 (500#497): nos +4, so vale traducao real em
// additionalPagePhrases/featurePhrases (nunca o ingles do
// pagePhrases, que o cliente usa como fallback temporario).
function translateRealPlus4(source, lang) {
  return (additionalPagePhrases[lang] || {})[source]
    || (featurePhrases[lang] || {})[source] || undefined;
}
const problems = [];
for (const phrase of phrases) {
  for (const lang of langs) {
    const translated = (lang === 'zh' || lang === 'uk' || lang === 'tr' || lang === 'ar')
      ? translateRealPlus4(phrase, lang) : translate(phrase, lang);
    if (!translated) {
      problems.push(lang + ' sem tradução: ' + phrase);
    } else if (placeholders(translated) !== placeholders(phrase)) {
      problems.push(lang + ' placeholders divergem: ' + phrase + ' -> ' + translated);
    }
  }
}
if (problems.length) {
  console.error('i18n_coverage_test FALHOU (' + problems.length + '):');
  for (const problem of problems.slice(0, 30)) console.error(' - ' + problem);
  process.exit(1);
}
console.log('i18n_coverage_test ok: ' + phrases.size + ' frases x ' + langs.length + ' idiomas');
