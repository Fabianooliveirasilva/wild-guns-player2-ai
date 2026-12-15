# Changelog

## [Não lançado] — Fase 7 (em andamento)
### Adicionado
- Instalação, configuração, uso e problemas comuns no README; roteiro de validação no Windows.
- README em inglês, português e espanhol, com imagens do jogo.
- Licença MIT.

## Ajustes por partidas guiadas
### Adicionado
- Regras por chefe e subchefe (tabela no perfil), itens, fases bônus, dinamite devolvida e bombas.
- Esquivas de chamas, bombas, garras, laços e investidas.
- Gravação em disco durante a partida, com pausas numeradas.

## Fase 6
### Adicionado
- Janela (`apps/desktop/main.py`): iniciar/parar, status do emulador e da Annie, comandos enviados, cooperação e dificuldade, erros.
- IA em linha de execução separada (`src/services/agent_service.py`) e configurações persistentes.

## Fase 5 (parcial)
### Adicionado
- Previsão de balas e explosivos de chão, com desvio (`src/agents/annie/dodge.py`).
- Uso de bomba contra várias ameaças simultâneas.
- Gravação quadro a quadro (`scripts/record.py`).

## Fase 4
### Adicionado
- Prioridade para inimigos perto do Clint, sem disputar o alvo da mira dele.
- Acompanhamento do Clint com passos curtos durante o combate.

## Fase 3
### Adicionado
- Agente de combate (`src/agents/annie/combat.py`) e `scripts/run_annie.py`.
- Leitura do placar, usado como sinal de acerto.

## Fase 2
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
