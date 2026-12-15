# Testes

## Automatizados
```
python3 -m pytest            # unitários (sem emulador)
python3 -m pytest -m emulator  # integração (exige RetroArch aberto) — ainda não há testes
```

## Fase 1 — validação manual

Ambiente: Linux Mint 21.3, RetroArch 1.22.2 (flatpak), core Snes9x, Wild Guns (USA) crc32 85d8d14.
Ferramenta: `scripts/manual_p2_test.py`.

| Critério | Resultado | Data |
|---|---|---|
| Jogo abre normalmente | ✅ | 2026-12-13 |
| Comunicação NCI (`GET_STATUS`) | ✅ | 2026-12-13 |
| Leitura de RAM (`READ_CORE_RAM`) | ✅ mediana 16,7 ms, máx. 21 ms (100 amostras, 256 bytes) | 2026-12-13 |
| `READ_CORE_MEMORY` | ❌ "no memory map defined" (o Snes9x não expõe mapa) | 2026-12-13 |
| Annie responde a andar, atirar, mirar e pular | ✅ confirmado visualmente pelo usuário | 2026-12-13 |
| Clint continua sob controle humano | ✅ | 2026-12-13 |
| Interrupção imediata (`release_all` com o pacote de limpeza) | ✅ a Annie para com um único pacote | 2026-12-13 |
| Mecânicas (pulo, segundo B no ar, laço, botão A) | ✅ ver TECHNICAL_RESEARCH, seção 3 | 2026-12-13 |
| Windows | ⏳ pendente (validação pelo usuário) | |

Observações:
- Testes feitos com os cheats P1/P2 Invincibility ligados (só para não precisar reiniciar o jogo).
- A leitura de RAM leva cerca de 1 quadro, porque o RetroArch processa comandos uma vez por quadro.
- Na primeira execução a Annie não reagiu; depois que o jogo foi reiniciado, reagiu. Hipótese: o jogo não estava numa fase com o P2 ativo. **Lembrete para o uso:** iniciar a IA só com a fase em andamento.

## Fase 2 — validação (parcial)
| Critério | Resultado | Data |
|---|---|---|
| Posições de Clint, Annie e miras iguais à tela | ✅ 4/4 em quadro pausado (chefe) | 2026-12-13 |
| Leituras válidas ao vivo | ✅ 300/300, 16,7 ms cada | 2026-12-13 |
| Vidas e bombas | ✅ conferidas com o HUD | 2026-12-13 |
| Inimigos (regra categoria + contador) | ⚠️ parcial: detecta inimigos comuns, drones e o núcleo de chefe; **falso positivo** em explosões de chefe. Taxa de acerto ainda não medida em amostra independente de fase comum | 2026-12-13 |
| Projéteis | ⏳ Fase 5 | |
| Janela de depuração (`scripts/debug_view.py`) | ⏳ conferência visual pendente | |

## Fase 3 — primeiro agente de combate
Ferramenta: `scripts/run_annie.py`, com os cheats de invencibilidade ligados.

| Critério | Resultado | Data |
|---|---|---|
| Identifica alvos, mira e atira | ✅ placar da Annie subiu: +2440 (30 s), +3760 (60 s), +3390 (60 s); fases diferentes, não comparáveis entre si | 2026-12-13 |
| Frequência de decisão | ✅ 60/s | 2026-12-13 |
| Movimentação / reposicionamento | ⏳ coberto por teste unitário; conferência visual pendente | |
| Sem comportamento repetitivo | ⏳ conferência visual pendente | |
| Salto | ⏳ adiado para a Fase 5 (depende da detecção de projéteis) | |
| Sub-chefe (fase da ponte metálica) | ✅ derrotado; Annie +2030 e Clint +70 no trecho final. Exigiu ler a partir do objeto 4 (o sub-chefe usa o objeto 7). Ela ainda mira nos pés dele | 2026-12-13 |
| Chefe da cúpula roxa | ✅ derrotado com a Annie e o Clint. Exigiu: Y vertical acima de 255, categoria `0x34` com contador `FFFF`, prioridade para o chefe e mira no centro | 2026-12-13 |
| Fase da mina de ouro | ✅ investigado: o script já tinha encerrado, não era travamento | 2026-12-13 |

## Fase 4 — cooperação
| Critério | Resultado | Data |
|---|---|---|
| Acompanha o Clint / não fica distante | ✅ observado: Annie foi de 94 px para 136 px de distância, dentro do limite de 140, seguindo-o pela tela | 2026-12-13 |
| Robô gigante da mina de ouro | ✅ destruído; placar da Annie +2570 em ~50 s | 2026-12-13 |
| Defende o Clint (prioriza quem está perto dele) | ⚠️ só teste unitário; a luta tinha um único inimigo | |
| Não disputa o alvo do Clint | ⚠️ só teste unitário | |
| Não atrapalha a movimentação | ⏳ avaliação do usuário | |
| Alterna combate e sobrevivência | ⏳ Fase 5 | |

## Fase 5 — sobrevivência (parcial), sem invencibilidade da Annie
| Versão do desvio | Golpes | Alertas | Observação |
|---|---|---|---|
| Só balas, pulo duplo | 1 em 90 s não previsto | 1 | não via o explosivo de chão |
| Balas e explosivo, pulo duplo | 3 | 15–17 | os 3 após alerta: fugiu para a parede ou foi atingida no ar |
| Andar para balas, pular explosivo, aprende paredes | 2 em ~1,9 min | 1 | os 2 golpes **não foram previstos** (ataques desconhecidos) |

Os trechos de jogo são diferentes, então as linhas **não são comparáveis**. Taxa de detecção ainda não medida. Bomba: só teste unitário.

### Fase 5 — sessões longas (5 min, 5 min, 3 min; trechos diferentes)
| Versão | Golpes / min de jogo | Observação |
|---|---|---|
| Andar/pular (base) | 12 em 3,6 min (3,3/min) | 4 golpes de inimigo caindo do alto, 2 de formação voadora |
| + previsão de queda (só inimigos ativos) | 16 em 3,8 min (4,2/min) | fases mais difíceis; quedas com contador inativo não eram vistas |
| + todos os objetos que caem, velocidade recente, esquiva dupla na bomba, coronhada | 6 em 2,8 min (2,1/min); 4 se descontar 2 com o jogo congelado | quedas avisadas ~0,48 s antes na reprodução das gravações |

- Coronhada (tocar Y com inimigo colado): **sem efeito medido** (19 ocasiões, +10 pontos no total). Falta confirmar como ela funciona no jogo.
- Formação voadora na altura da cabeça: sem solução.
- Coronhada revisada (bandido da faca fica ~80 px acima da base; |dx| ≤ 20; séries de 3 toques): na fase dos bandidos de faca, 22 ocasiões em 1,2 min de jogo, pontos em algumas (+20, +40, +10) e nenhum golpe de faca registrado. Amostra pequena.
- Golpes restantes nessa sessão: bomba rolando com a Annie encurralada na borda direita (2), balas (2), 1 com o jogo congelado.
- Coronhada com alcance medido (24 px, pela pose `$7E1104` = 0x0A quando ela não está atirando), sem pausa; laço com pausa em alvos vivos há 2,5 s e chefes: 2 min na fase dos bandidos de faca → 31 séries de coronhada, 3 laços, 5 esquivas, 0 bombas pegas; **7 golpes em 1,9 min** (1 com jogo congelado). Sem melhora mensurável ainda; amostra pequena.
- Balas lentas ("limões") como alvos prioritários: só teste unitário.

### Ataques não avisados (gravações de 3 min, rec13 e rec14)
- 37 golpes sem aviso: 12 de inimigos pulando de meia altura (categoria `07`), 14 de tiros rápidos (categoria `1F`, tipo `$7E1000+4i` = `0x32`).
- Previsão por "entrada no corpo" (movimento linear, 0,5 s): reprodução das gravações → 15 sem aviso.
- Tiros rápidos: sinal ruidoso. Com largura 12 px, 21 de 47 golpes avisados com ~93 alarmes (≈ 1 em 4,5 real). Precisa de validação ao vivo.
- Ao vivo (3 min): com esquiva contra tiros rápidos, 9,2 golpes/min e 52 esquivas (atirando 51% do tempo), contra 8,3 golpes/min e 21 esquivas sem ela. **Desligada**; a previsão de inimigos pulando de meia altura foi mantida. Os tiros rápidos (`1F`/`0x32`) ficam como pista para investigar.

## Fase 6 — interface
| Critério | Resultado | Data |
|---|---|---|
| Janela abre, inicia, para e fecha | ✅ teste automatizado no Linux (captura da janela) | 2026-12-13 |
| Parar e fechar soltam os botões | ✅ testes unitários com controle falso | 2026-12-13 |
| Configurações persistentes e valores inválidos | ✅ testes unitários | 2026-12-13 |
| Interface não bloqueia a IA | ✅ a IA roda em linha de execução própria | 2026-12-13 |
| Uso com o jogo, cooperação e dificuldade perceptíveis | ⏳ avaliação do usuário | |
| Windows | ⏳ pendente | |

### Rolamento (substitui o pulo e o "pulo duplo")
- As medições anteriores de golpes usaram a transição `0x1E`→`0x1F` como marcador; agora o rolamento também produz `0x1F`, então a contagem deve excluir os momentos de rolamento.
- Testado por teste unitário; taxa ao vivo com o rolamento ⏳ pendente.

### Ajustes por observação do jogador
- O gatilho de rolamento "bandido se aproximando" gerava 30 dos 46 rolamentos em 3 min → removido.
- Bandido da faca: toques contínuos em Y enquanto ele estiver a ≤ 36 px (desiste após 3 s sem pontos).
- Laço: mira no corpo (-36 px) antes de lançar; mira na cabeça de alvos resistentes: -80, -56, -36, -20.
- Metralhadora: só rola com 3+ tiros rápidos chegando juntos. Nas gravações: 42% dos alarmes antecederam um golpe (contra 26% com 1 tiro), ~3 rolamentos/min, cobre poucos golpes (8 de 67).
- Todos ⏳ pendentes de validação ao vivo.
- Rolamento contra o bandido da faca vinha da regra de queda: agora só rola com descida rápida (≥150 px/s); a regra de "pulo de meia altura" foi removida. Nas gravações da fase da faca os alarmes de queda foram de 6-7 para 0.
- O objeto `0x03` era o bandido da faca (captura de tela), tratado por engano como bomba: a Annie fugia dele com o rolamento. Removidas as regras de bomba no chão e de pegar a bomba. Reprodução de 90 s gravados: 14 rolamentos por esse motivo → 0. ⏳ validação ao vivo.
- Laço no robô (torre): ✅ confirmado pelo jogador em jogo, em 2026-12-14.

## Fase 7 — roteiro de validação no Windows
Siga o README e marque o resultado.

| # | Passo | Esperado | Resultado |
|---|---|---|---|
| 1 | `py -m pytest` (após `py -m pip install pytest`) | todos os testes passam | |
| 2 | `py apps\desktop\main.py` sem o RetroArch | janela abre; "Sem resposta do RetroArch" | |
| 3 | Abrir o Wild Guns | "Wild Guns rodando" | |
| 4 | **Iniciar a Annie** numa fase de dois jogadores | ela anda, mira e atira | |
| 5 | Jogar com o Clint ao mesmo tempo | o Player 1 responde normalmente | |
| 6 | **Parar a Annie** e fechar a janela | nenhum botão do Player 2 fica preso | |
| 7 | Se algo falhar | anexar `logs\annie.log` | |
