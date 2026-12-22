# Retenção por inatividade — decisão formal (volta 3 dos juízes, 354/355)

## Regra

Conta comum ou de adolescente sem atividade por 24 meses pode ser
excluída; conta de criança, por 12 meses. Entrar na conta renova o
prazo. Admin e responsável de criança existente não são excluídos
pela rotina; data ilegível/ausente não exclui (fail-safe).

## Decisão (sem custo novo sem ordem do Gabriel)

- **Não** foi criado cron agendado pago no Render nem em outro
  serviço. Cron pode ter custo no plano; ativar é decisão pessoal
  do Gabriel e **não trava esta entrega**.
- O que roda hoje: varredura **oportunista** no servidor
  (`core/retention.py`, no máximo 1x/dia por processo, teto de 20
  contas por rodada, em thread) e o script manual
  `scripts/retention.py` (dry-run por padrão; `--apply` exclui).
- Pendência do Gabriel, quando ele quiser garantia de data:
  configurar o cron do host rodando
  `python3 scripts/retention.py --apply` (ex.: 1x/dia) ou mandar
  criar o cron pago. Até lá, nada é ativado por conta própria.

## O que a política promete (sem garantia)

Termos (`/termos`), Política de Privacidade (`/privacidade`) e a
página de exclusão dizem que a conta **pode** ser excluída após o
prazo, que a rotina agendada ainda não foi configurada pelo
responsável e que **não há data exata garantida** de exclusão por
inatividade enquanto o cron não existir. Nenhum texto promete
exclusão em dia certo.
