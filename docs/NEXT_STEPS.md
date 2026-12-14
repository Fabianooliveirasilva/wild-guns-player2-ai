# Onde paramos (2026-12-14)

Fases 1 a 4 e 6 feitas; Fase 5 (sobrevivência) parcial; Fase 7 (instalação, documentação final, Windows) não começada.

## Como rodar
```
python3 apps/desktop/main.py    # janela
python3 scripts/run_annie.py    # sem janela
python3 -m pytest               # testes
```
Rode só **um** programa que controla a Annie por vez. Depois de mudar o código, é preciso reiniciá-lo.

## Confirmado em jogo pelo jogador
- A Annie joga, segue o Clint, derrota chefes.
- Laço pega o robô (torre).

## Aguardando confirmação em jogo
- Coronhada no bandido da faca (categoria `0x03`), sem rolar antes.
- Laço fora de hora em bandidos comuns (se ocorrer: reduzir os toques da coronhada de 3 para 2).
- Mira na cabeça do robô alto; rolamento nas rajadas de metralhadora.
- Efeito das opções Cooperação e Dificuldade na janela.

## Problemas conhecidos
- Metralhadora: sinal fraco na memória; só rola com 3+ tiros juntos.
- Bombas: ainda não identificadas na memória (a categoria `0x03` era o bandido, não bomba).
- Explosões de chefe podem ser tratadas como inimigos.

## Ferramentas de investigação
`scripts/record.py SAIDA [--seconds N]` grava a memória de cada quadro enquanto a Annie joga.
Golpe recebido: categoria do objeto 1 (`$7E1006`) passa de `0x1E` para `0x1F` (também ocorre no rolamento).
Para identificar um objeto novo: pausar o jogo (tecla P) com ele na tela e ler a tabela de objetos.
