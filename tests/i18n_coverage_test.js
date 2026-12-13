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

// Beta 293 (item 6): dicionarios moram em static/i18n/<idioma>.js.
// Carrega todos e monta as mesmas estruturas que applyI18nData
// monta no cliente (pagePhrases com indices en/es/fr).
function loadDictionaries() {
  const pagePhrases = {};
  const additionalPagePhrases = {};
  const featurePhrases = {};
  const pageIndex = { en: 0, es: 1, fr: 2 };
  for (const lang of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
    const code = fs.readFileSync(
      path.join(__dirname, '..', 'static', 'i18n', lang + '.js'), 'utf8');
    const sandbox = { window: {} };
    vm.runInNewContext(code, sandbox);
    const dict = sandbox.window.__capybaraI18n[lang];
    if (lang in pageIndex) {
      for (const [source, translated] of Object.entries(dict.page || {})) {
        if (!pagePhrases[source]) pagePhrases[source] = [];
        pagePhrases[source][pageIndex[lang]] = translated;
      }
    }
    if (dict.additional && Object.keys(dict.additional).length) {
      additionalPagePhrases[lang] = dict.additional;
    }
    if (dict.feature && Object.keys(dict.feature).length) {
      featurePhrases[lang] = dict.feature;
    }
  }
  return { pagePhrases, additionalPagePhrases, featurePhrases };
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
