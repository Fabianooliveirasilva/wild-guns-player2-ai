# Onde paramos (2026-12-14)

Fases 1 a 4 e 6 feitas; Fase 5 (sobrevivência) parcial; Fase 7 em andamento: documentação de instalação e uso feita, **falta validar no Windows** (roteiro no fim de `docs/TESTING.md`).

O jogador fez duas partidas pausando para orientar (implementação e refino) e uma terceira no modo hard.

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

Visto nas gravações: a dinamite é pega com um toque no Y e, soltando e apertando de novo, arremessada em 0,47 s.

Corrigidos na segunda partida, **sem confirmação posterior em jogo**:
- coronhada no ar embaixo de drones, mira alta neles e alvo fora da tela;
- orbes brancas (também machucam paradas no chão);
- distância do robô alto;
- garras do último chefe (mergulho previsto pela velocidade; sem laço com elas na tela);
- passada com faca do chefe voador (pulo cronometrado desde o pouso).

## Partida no hard
10 quedas em ~28 minutos gravados, nenhuma presa em laço, por garra ou por orbe, sem causa dominante: 3 com impacto de tiros no chão, 2 com o objeto `0x60` correndo pelo chão (a coronhada sai tarde), 1 tiro rápido, 1 labareda, 1 míssil e outras sem causa clara. As vidas (`$7E1FB6`) não mudaram nas gravações, então não servem para contar mortes; conte quedas (`$7E1104` = `0x10`).

Ajustes feitos durante e depois dessa partida, **sem confirmação em jogo**:
- com 5 bombas, soltar uma quando houver 5 ou mais inimigos;
- torres laterais do chefe final: mira ~40 px abaixo da posição na memória;
- rajada do chefe aranha: ficar no canto mais próximo (rolando até lá);
- robôs dourados (`0x30`): lutar do canto da tela (andar até não avançar mais);
- mísseis (`0x40`) entram na esquiva de bombas.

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
- Chefe voador: espera 1,0 s no canto e atravessa a ~360 px/s (três passadas gravadas).
- V Gun reconhecida por um único episódio gravado (`$7E1FAC` = `0x16`).
- Preso em laço/rede: só o estado `$7E1104` = `0x1C` é reconhecido.
- Dinamite: alcance de 130 px e prazo de 1,1 s para buscá-la; o segundo toque duplo de reserva talvez seja desnecessário.

## Problemas conhecidos
- Objeto `0x60` (categoria `0x03`) vindo pelo chão: a coronhada começa tarde. Testar um alcance maior, como o do carrinho.
- A posição da câmera é desconhecida; "canto" é deduzido (fases sem rolagem) ou descoberto andando.
- O laço deixa a Annie parada por ~0,9 s (estado `0x0C`); em outras lutas com ataque rápido ele pode ser fatal.
- Muitos toques seguidos no Y lançam o laço: perto de um item usar toques isolados ou o ritmo da coronhada (3 e pausa).
- Inimigos sem altura própria (`aim_heights`) podem receber a mira alta demais, como os drones verdes.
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

Estados da Annie (`$7E1104`): `0x0C` laço, `0x16` pegando dinamite, `0x18` arremessando, `0x1C` presa.

Golpe recebido: categoria do objeto 1 (`$7E1006`) passa de `0x1E` para `0x1F` (também ocorre no rolamento). Queda: `$7E1104` = `0x10`.
