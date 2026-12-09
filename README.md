# lm-instagram

Fila de publicação do Instagram @larangeiraemiranda (Larangeira & Miranda Sociedade de Advogados).

- `queue.json`: posts aprovados. Cada item: `id`, `publish_at` (ex.: `2026-12-14T12:15:00-03:00`), `type` (`IMAGE`, `CAROUSEL` ou `REELS`), `caption`, `media` (caminhos em `media/`), `cover` (reels, opcional), `status` (`pendente`, `publicado`, `falhou`, `expirado`, `cancelado`), `approved_by`.
- O GitHub Actions (`.github/workflows/publish.yml`) roda a cada 15 minutos e publica pela API oficial do Instagram os itens `pendente` cujo horário já chegou. Atrasos de até ~1 h do GitHub são possíveis. Itens com mais de 6 h de atraso viram `expirado` e não saem sozinhos.
- Para cancelar um post antes do horário: mude o `status` dele para `cancelado`.
- Mídias ficam públicas neste repositório (GitHub Pages) a partir do agendamento.
- O token fica só no segredo `IG_TOKEN` (Settings → Secrets → Actions). Nunca coloque o token em arquivo.
