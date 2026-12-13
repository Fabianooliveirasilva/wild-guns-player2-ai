# Changelog

## [Não lançado] — Fase 2 (parcial)
### Adicionado
- Busca de endereços na RAM (`scripts/ram_search.py`).
- Leitura do estado do jogo (`StateReader`, `GameState`) e mapa de memória em `profiles/wild_guns/`.
- Janela de depuração (`scripts/debug_view.py`).
- Leitura de inimigos (empírica; ver limitações em `docs/TECHNICAL_RESEARCH.md`).

## Fase 1
### Adicionado
- Controle do Player 2 via Network RetroPad do RetroArch (`RemotePad`), validado no jogo.
- Cliente da Network Control Interface (`NciClient`) com leitura de RAM via `READ_CORE_RAM`.
- Mapeamento de botões SNES e ações do Wild Guns.
- Script de validação manual `scripts/manual_p2_test.py`.
- Levantamento técnico e plano da Fase 1.
