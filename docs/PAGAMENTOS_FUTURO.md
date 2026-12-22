# Pagamentos futuros — estado atual e desenho

Compra com dinheiro real está **desligada** (`PAYMENTS_ENABLED = False`
em `core/packs.py`). Enquanto desligada:

- a loja não mostra pacotes nem preços em R$ (a tela esconde a seção
  e o payload de `/shop/catalog` devolve `packs.items = []`);
- `POST /shop/packs/<pack_id>/checkout` responde **503**
  (`payments_unavailable`) e nenhum caminho credita moeda;
- os pacotes internos (`PACKS`, preços em centavos já definidos pelo
  Gabriel) ficam só no servidor, para quando ele mandar ligar;
- as tabelas `payment_orders` e `payment_events` existem inertes
  (nenhum código grava nelas) para o desenho futuro não exigir
  migração às pressas.

O inventário jurídico/fiscal do que falta antes de cobrar está em
`docs/VENDA_E_PAGAMENTOS.md` (CNPJ/nota, CDC e arrependimento de
7 dias, Google Play Billing no Android, LGPD com provedor, menores).
Este documento é o desenho técnico, não parecer jurídico.

## Desenho quando ligar (por último, a pedido do Gabriel)

1. **Provedor** (Pix/cartão) escolhido e contratado; cartão nunca
   passa pelo servidor do jogo, só pelo provedor.
2. **Pedido**: `payment_orders` ganha o pedido com `pack_id`, valor
   em centavos vindo do servidor (`PACKS`, nunca do cliente),
   moeda BRL, status (`pending`, `paid`, `failed`, `refunded`,
   `chargeback`) e id do provedor.
3. **Confirmação**: só o webhook assinado do provedor (gravado em
   `payment_events`, idempotente por id do evento) credita moeda,
   uma vez, com linha no `wallet_ledger` (`kind = 'pack_purchase'`)
   na mesma transação. Retorno do navegador nunca credita.
4. **Idades**: conta de criança e trava Kids já são barradas na
   loja pela guarda (`core/age_gate.py`); adolescente só compra com
   a regra que o Gabriel definir com o jurídico (consentimento do
   responsável).
5. **Reembolso/arrependimento**: fluxo de suporte com estorno pelo
   provedor e débito/ajuste registrado no extrato; item consumível
   já gasto segue a regra que estiver nos Termos de compra da época.
6. **Termos**: antes de ligar, publicar termos de compra (moeda
   virtual sem valor monetário, sem saque, prazos, chargeback) e
   subir a versão dos Termos para novo aceite.
7. **Testes**: sandbox do provedor, webhook duplicado/forjado,
   pedido pago sem crédito, crédito sem pedido, reembolso e
   chargeback, tudo com banco descartável antes de produção.
