# Wild Guns Player 2 AI

[English](README.md) · **Português** · [Español](README.es.md)

Uma IA joga com a Annie (Player 2) em Wild Guns (SNES), no RetroArch. Você joga com o Clint (Player 1).

A Annie atira, acompanha o parceiro, esquiva, usa o laço, a coronhada e as bombas, e tem regras próprias para vários chefes. Ela não é invencível: veja as [limitações](#limitações).

## Imagens
| Fase da cidade | Subchefe do deserto |
|---|---|
| <img src="docs/images/town.png" alt="Fase da cidade" width="400"> | <img src="docs/images/desert.png" alt="Subchefe do deserto" width="400"> |
| **Chefe da metralhadora** | **Robô da mina** |
| <img src="docs/images/gun-boss.png" alt="Chefe da metralhadora" width="400"> | <img src="docs/images/mine-robot.png" alt="Robô da mina" width="400"> |

Imagens de Wild Guns, © Natsume. Este projeto não é afiliado nem endossado pela Natsume.

## O que é preciso
- RetroArch 1.22 ou mais novo, com o core **Snes9x**.
- Python 3.10 ou mais novo.
- A ROM **Wild Guns (USA)** (CRC32 `85d8d14`), obtida legalmente. Ela não faz parte deste repositório. Outras versões usam outros endereços de memória e não funcionam.

Não há outras dependências: o programa usa só a biblioteca padrão do Python.

## Instalação

### Linux
```
flatpak install flathub org.libretro.RetroArch
sudo apt install python3-tk          # necessário para a janela
```
No RetroArch, instale o core Snes9x pelo atualizador online.

### Windows
1. Instale o RetroArch pelo instalador oficial e o core Snes9x pelo atualizador online.
2. Instale o Python pelo site python.org, marcando **Add Python to PATH**. A janela (tkinter) já vem junto.
3. Nos comandos abaixo, use `py` no lugar de `python3`.

O Windows **ainda não foi testado**. Siga o roteiro em [docs/TESTING.md](docs/TESTING.md).

## Configuração do RetroArch
Em *Settings → Network*, ligue **Network Commands** e **Network RetroPad**, este **somente para o User 2**.

Se os nomes do menu forem diferentes, feche o RetroArch e confira estas linhas no `retroarch.cfg`:
```
network_cmd_enable = "true"
network_cmd_port = "55355"
network_remote_enable = "true"
network_remote_base_port = "55400"
network_remote_enable_user_p1 = "false"
network_remote_enable_user_p2 = "true"
pause_nonactive = "false"
```
A última linha impede que o jogo pause quando você clica na janela da Annie.

Os controles do jogo devem estar no padrão: **Y** atira, **B** pula, **X** solta a bomba.

## Como jogar
1. Abra o Wild Guns no RetroArch e comece uma partida de **dois jogadores**.
2. Na pasta do projeto, abra a janela:
   ```
   python3 apps/desktop/main.py
   ```
3. Clique em **Iniciar a Annie**. **Parar a Annie** (ou fechar a janela) solta todos os botões do Player 2.

A janela tem duas opções, que valem no próximo *Iniciar*:

| Opção | Efeito |
|---|---|
| Cooperação | Quanto a Annie prioriza inimigos perto do Clint e fica perto dele |
| Dificuldade | Tempo de reação: Fácil (0,45 s), Normal (0,2 s), Máxima (imediata) |

Sem janela: `python3 scripts/run_annie.py` (Ctrl+C para).

Rode **um só** programa que controle a Annie por vez.

## Problemas comuns
| Sintoma | O que conferir |
|---|---|
| "Sem resposta do RetroArch" | RetroArch aberto e *Network Commands* ligado na porta 55355 |
| "O jogo não é o Wild Guns" | O conteúdo carregado |
| A Annie não se mexe | *Network RetroPad* ligado para o User 2; uma fase em andamento com o Player 2 na partida |
| "Jogo pausado" ao clicar na janela | `pause_nonactive = "false"` |
| Erros | `logs/annie.log` |

## Limitações
- O comportamento foi ajustado jogando; várias regras ainda não foram confirmadas em jogo. A lista está em [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md).
- A posição da câmera é desconhecida, o que limita o cálculo de cantos da tela.
- Inimigos novos, sem regra própria, são tratados como comuns.

## Desenvolvimento
```
pip install pytest
python3 -m pytest
python3 scripts/record.py    # joga gravando a memória, para análise
```
- [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md): situação atual e pendências.
- [docs/TECHNICAL_RESEARCH.md](docs/TECHNICAL_RESEARCH.md): protocolos e mapa de memória.
- [profiles/wild_guns/memory_map.json](profiles/wild_guns/memory_map.json): endereços e regras por inimigo.

## Licença
[MIT](LICENSE): qualquer pessoa pode usar, modificar e compartilhar este projeto, mantendo o aviso de direitos autorais. Vale para o código e a documentação, não para o jogo nem suas imagens, que pertencem à Natsume.
