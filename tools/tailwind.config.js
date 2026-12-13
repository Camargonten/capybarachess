// Beta 293 (item 5): config do Tailwind v3 estatico. Sem tema
// customizado (o CDN usava o padrao). Safelist: classes arbitrarias
// com virgula que o extrator de conteudo nao captura.
module.exports = {
  content: ['./templates/**/*.html', './static/*.js'],
  safelist: [
    'drop-shadow-[0_0_14px_rgba(251,191,36,.6)]',
    'drop-shadow-[0_0_14px_rgba(255,255,255,.6)]',
    'drop-shadow-[0_0_15px_rgba(234,179,8,0.8)]',
    'drop-shadow-[0_0_25px_rgba(234,179,8,0.9)]',
    'max-w-[min(96vw,560px)]'
  ],
  theme: { extend: {} },
  plugins: []
};
