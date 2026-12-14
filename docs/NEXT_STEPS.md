# Onde paramos (2026-12-14)

Fases 1 a 4 e 6 feitas; Fase 5 (sobrevivência) parcial; Fase 7 (instalação, documentação final, Windows) não começada.

O jogador fez uma partida do começo ao último chefe, pausando para orientar. O comportamento de cada fase e chefe foi implementado a partir dessas pausas.

## Como rodar
```
python3 apps/desktop/main.py    # janela
python3 scripts/run_annie.py    # sem janela
python3 scripts/record.py       # sem janela, gravando a memória
python3 -m pytest               # testes
```
Rode só **um** programa que controla a Annie por vez. Depois de mudar o código, é preciso reiniciá-lo.

## Situação da confirmação em jogo
A maioria das regras foi testada com testes automáticos e replay das gravações, mas **o jogador não confirmou uma a uma** em jogo. Confirmado: a bomba com X nas duas torres (contador de 3 para 2); laço no robô torre (sessão anterior).

Corrigidos depois de o jogador ver falhar (a versão final não foi reconfirmada): pulo/rolamento contra o fogo, desvio dos tiros do drone marrom, altura da mira nas luzes do trem.

## Onde ficam os dados de cada inimigo
`profiles/wild_guns/memory_map.json`:
- `sub_bosses`: identificados por categoria e tipo (altura da mira, altura do laço, distância a manter, coronhada).
- `weak_points`: pontos fracos de chefes, identificados só pelo tipo (mira exata, sem desistir).
- `items`, `bomb_types`, `hazard_types`, `claw_type`, `flame_type`, `dynamite_type`, `gun_boss`, `bonus_stage`, `vulcan`, `tied`: casos especiais.

Para um inimigo novo: pausar com ele na tela, ler o tipo e a categoria na tabela de objetos e acrescentar uma entrada. Muitos chefes aparecem com o contador de animação inativo (`ignore_counter`) ou com categoria de efeito (`any_category`).

## Estimativas a ajustar
- Intervalo do laço: 6 s (a duração do efeito nunca foi medida).
- Distâncias mantidas de robôs vermelhos, verdes, torres e drone marrom.
- Alturas de mira e de laço dos subchefes.
- Passada com faca do chefe voador: velocidade nunca gravada antes do ajuste.
- V Gun reconhecida por um único episódio gravado (`$7E1FAC` = `0x16`).
- Preso em laço/rede: só o estado `$7E1104` = `0x1C` é reconhecido.
- Dinamite devolvida com toques no Y: suposição, não confirmada.

## Problemas conhecidos
- Fase bônus: os alvos vermelhos (dão dinheiro) não foram identificados, então não têm prioridade.
- Bônus da mina: o mineiro com o carrinho não apareceu em gravação.
- Último chefe aranha: não se detecta quando ele cobre a parte verde; o laço pode ser desperdiçado.
- Itens (dinheiro, arma, bomba "B") têm o mesmo tipo na memória; todos são coletados.
- Carrinho da fase do trem às vezes para fora do alcance da coronhada; ela não anda até ele.
- Metralhadora: sinal fraco na memória; só rola com 3+ tiros juntos.
- Explosões de chefe podem ser tratadas como inimigos.
- A bomba é o botão **X** (`Button.X`); no RetroArch do jogador o `A` enviado pelo controle virtual não gastou bomba. O jogo pode ignorar um toque de 0,1 s: segurar 0,3 s.

## Ferramentas de investigação
`scripts/record.py [SAIDA] [--seconds N]` grava cada quadro em `logs/sessions/*.pkl.gz` (fora do git). Ao pausar o RetroArch (P), a pausa é numerada e uma captura de tela é salva; para reler uma sessão, usar `load()` do próprio script.

Golpe recebido: categoria do objeto 1 (`$7E1006`) passa de `0x1E` para `0x1F` (também ocorre no rolamento). Queda: `$7E1104` = `0x10`.
