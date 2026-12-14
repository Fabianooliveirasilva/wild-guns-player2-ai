# Levantamento Técnico — Wild Guns Player 2 AI

Data: 2026-12-13 · Status: **aguardando aprovação**

Legenda: ✅ verificado · 🔬 depende de experimento (validar na Fase 1) · ❌ descartado

---

## 1. Ambiente (máquina de desenvolvimento)

| Item | Resultado |
|---|---|
| SO | Linux Mint 21.3 (base Ubuntu 22.04), x86_64, sessão **X11** |
| Python | 3.10.12 (pip 22.0.2) |
| Git | 2.56.1 (a pasta ainda não é repositório) |
| Compilador | gcc 11.4 |
| RetroArch | **não instalado** (flatpak disponível) |
| OpenCV | não instalado |
| `/dev/uinput` | `crw------- root` → sem acesso para o usuário (exigiria regra udev = alteração do SO) |
| Windows | não há máquina Windows neste ambiente → validação prática no Windows depende do usuário |

## 2. Integração com o emulador (RetroArch + Snes9x)

O RetroArch **não tem uma API pública completa**. Há duas interfaces de rede nativas que, juntas, cobrem o que o projeto precisa, **sem drivers e iguais no Linux e no Windows**.

### 2.1. Network Control Interface (NCI) — leitura de estado ✅
- Ativação: `network_cmd_enable = "true"`, porta UDP `network_cmd_port` (padrão 55355).
- Comandos de texto via UDP: `READ_CORE_MEMORY <addr> <n>`, `PAUSE_TOGGLE`, `FRAMEADVANCE`, `SCREENSHOT`, `GET_STATUS` etc.
- `READ_CORE_MEMORY` lê a memória do console pelo mapa de memória do core; os desenvolvedores recomendam esse comando em vez do antigo `READ_CORE_RAM`.
- 🔬 Confirmar que o core Snes9x expõe o mapa de memória (caso contrário, o comando retorna `no memory map defined`).
- Fonte: https://docs.libretro.com/development/retroarch/network-control-interface/

### 2.2. Network RetroPad (Remote RetroPad) — entrada do Player 2 🔬
- O RetroArch pode receber o estado dos botões de um jogador específico via UDP (Settings → Network → "Network RetroPad", ativado **por usuário**). Basta ativar só para o User 2; o User 1 continua no controle físico.
- Isso atende diretamente às exigências "IA não assume o P1" e "controle físico independente".
- Configuração: `network_remote_enable`, `network_remote_enable_user_p2`, `network_remote_base_port` (55400 + índice do usuário, segundo o código-fonte).
- ⚠️ **O formato do pacote não tem documentação oficial.** Pelo código-fonte (`input_remote`), cada mensagem é uma struct `{int port, device, index, id; uint16 state}`. Uma nota de terceiros diz que o formato pode mudar entre versões. **Esse é o maior risco da Fase 1** e será o primeiro experimento.
- Fontes: https://docs.libretro.com/library/remote_retropad/ · código-fonte do RetroArch (`input/input_remote.c`, a confirmar na versão instalada)

### 2.3. Alternativas de controle virtual avaliadas
| Opção | Linux | Windows | Avaliação |
|---|---|---|---|
| **Network RetroPad (RetroArch)** | ✅ | ✅ | **Escolhida**: sem driver, sem permissão de root, isolada por jogador |
| uinput (python-evdev) | ✅ | ❌ | Fallback no Linux; exige regra udev (alteração do SO, só com autorização) |
| ViGEmBus | ❌ | ⚠️ | **Projeto encerrado e arquivado (EOL)**, sem atualizações. ❌ |
| VirtualPad / VIIPER | — | ⚠️ | Sucessores possíveis, mas com licença incerta (VirtualPad) ou arquitetura USBIP complexa (VIIPER). Ficam só como fallback documentado |
| SDL2/SDL3 | — | — | Joysticks virtuais do SDL existem só dentro do próprio processo; não são vistos pelo RetroArch. ❌ |

Fontes: https://docs.nefarius.at/projects/ViGEm/End-of-Life/ · https://github.com/Alia5/VIIPER

## 3. Controles de Wild Guns (SNES)

| Botão (padrão) | Ação | Status |
|---|---|---|
| Y | Atirar (segurar = tiro contínuo). Enquanto Y está pressionado, o D-pad move **a mira** e o personagem fica parado | ✅ (guias) |
| D-pad sem Y | Personagem anda para os lados | ✅ (guias) |
| B | Pular | ✅ |
| X | Bomba | ✅ |
| Laço | Toques rápidos em Y (6 toques de ~50 ms) | ✅ testado no jogo |
| Movimento especial no ar | Segundo B durante o pulo; com direção segurada, vai para aquele lado. Provável esquiva/rolamento | ✅ testado no jogo (efeito exato a detalhar) |
| ← ou ↓ + B a partir do chão | Pulo normal; nenhum efeito especial | ✅ testado no jogo |
| A | Nenhum efeito observado | ✅ testado no jogo |

- Os botões podem ser remapeados em Options; a IA vai assumir o mapeamento padrão e validá-lo.
- **Consequência para a IA:** mirar e andar disputam o mesmo D-pad. O agente precisa alternar entre os modos "atirando/mirando" e "movendo/esquivando". É a principal restrição do comportamento.
- Fontes: https://almarsguides.com/retro/walkthroughs/snes/games/wildguns/misc/controls/ · https://www.nintendolife.com/games/snes/wild_guns · https://strategywiki.org/wiki/Wild_Guns/Controls (página incompleta)

## 4. Percepção: leitura de RAM × visão computacional

| Critério | RAM (`READ_CORE_MEMORY`) | Visão computacional (OpenCV + captura de tela) |
|---|---|---|
| Precisão das posições | Exata | Aproximada; sofre com sprites sobrepostos, efeitos e piscadas |
| Custo de CPU | Mínimo (alguns pacotes UDP por quadro) | Alto (captura + template matching a 60 fps) |
| Dependências | Nenhuma (biblioteca padrão) | opencv-python, numpy, mss |
| Linux/Windows | Idêntico | A captura de janela muda entre sistemas e depende da escala da tela |
| Trabalho inicial | Mapear os endereços da RAM (posições de Clint, Annie, inimigos e projéteis) | Recortar templates de cada sprite e calibrar |
| Risco | Não há mapa de RAM público do Wild Guns; será preciso descobrir os endereços | Muitos falsos positivos/negativos (o próprio prompt pede "não declarar concluído sem testes reais") |

**Recomendação:** usar a **RAM como fonte principal** do Game State. A justificativa técnica (regra 5) é a precisão exata, o custo quase nulo e o comportamento idêntico nos dois sistemas.
O OpenCV fica só como **fallback** para dados que não forem encontrados na RAM e para o overlay de depuração. Só será instalado quando houver necessidade comprovada.
A camada de percepção terá uma interface única, de modo que a troca de fonte não afeta o motor de IA.
**Essa troca altera a seção 5.2 do prompt e precisa da sua aprovação.**

Como os endereços serão descobertos: um script que tira snapshots da RAM pelo NCI e compara (diff) após ações controladas, por exemplo mover Annie e conferir qual byte mudou. Os endereços validados ficam em `profiles/wild_guns/memory_map.json`.

## 5. Arquitetura recomendada

```
RetroArch+Snes9x
   │  UDP 55355 (NCI: leitura da RAM)          ▲ UDP 5540x (Network RetroPad, só P2)
   ▼                                          │
integrations/retroarch ──► perception ──► core/game_state ──► agents/annie ──► controllers/
   (cliente UDP)          (RAM → objetos)   (detectado/estimado/   (FSM + prioridades)   (estado dos botões,
                                             desconhecido)                                  liberação segura)
                                    apps/desktop (Fase 6) apenas observa e comanda start/stop
```
- Laço único, sincronizado por quadro: ler a RAM → atualizar o estado → decidir → enviar os botões.
- **Python 3.10, só biblioteca padrão** (`socket`, `struct`, `json`, `logging`, `threading`) + `pytest`.
- A IA usa uma FSM com prioridades (estados do prompt, seção 8). Não há LLM nem RL.
- Interface (Fase 6): `tkinter` (já vem com o Python e funciona nos dois sistemas). A decisão será reavaliada na Fase 6.
- Agentes do Claude Code: **não vou usar os 6 subagentes**, por custo de tokens (pedido seu de usar o mínimo de recursos). Os papéis (arquiteto, QA etc.) viram checklists de revisão em cada entrega.
- MCP: nenhum necessário. GitHub MCP só se houver repositório remoto.

## 6. Riscos

| # | Risco | Mitigação |
|---|---|---|
| R1 | Formato do Network RetroPad não documentado ou variável entre versões | Primeiro experimento da Fase 1 (spike). Fallback: uinput no Linux, VIIPER no Windows |
| R2 | Snes9x sem mapa de memória para `READ_CORE_MEMORY` | Testar `READ_CORE_RAM`; em último caso, usar visão computacional |
| R3 | Endereços de RAM do Wild Guns desconhecidos | Ferramenta de diff de RAM; mapear primeiro só o essencial (P1, P2, inimigos) |
| R4 | Latência do UDP a 60 fps | Medir na Fase 1 (o tráfego é em localhost, então deve ser baixa); definir a meta depois da medição |
| R5 | Sem Windows para testes | Código só com biblioteca padrão; validação no Windows feita pelo usuário com roteiro |
| R6 | Mecânicas de esquiva/laço não confirmadas | Testar no jogo e documentar antes de usar na IA |

## 6.1. Resultados dos experimentos (Fase 1)
- **R1 resolvido:** o formato do pacote foi confirmado no código-fonte da v1.22.2 (`struct remote_message`, 20 bytes; o P2 usa a porta 55401) e validado no jogo. O RetroArch aplica **um pacote por quadro por jogador**, então só as mudanças de botão são enviadas.
- **R2 confirmado:** `READ_CORE_MEMORY` falha ("no memory map defined"). O `READ_CORE_RAM` funciona e lê os 128 KiB de WRAM (deslocamento 0 = $7E:0000) em cerca de 1 quadro.

- **Endereços de RAM** (vindos do cheat oficial `Wild Guns (USA).cht` e confirmados pela leitura no jogo): invencibilidade P1/P2 `$7E1C80`/`$7E1C84`, bombas `$7E1FA0`/`$7E1FA4`, vidas `$7E1FB2`/`$7E1FB6`.

## 6.2. Mapa de memória (Fase 2)
Tabela de objetos: X em `$7E1600 + 4*i`, Y em `$7E1700 + 4*i`; cada entrada é [fração, pixel baixo, pixel alto, não usado].
Objetos: 0 Clint, 1 Annie, 2 mira do Clint, 3 mira da Annie (conferidos contra capturas de tela).
As coordenadas são do **cenário**: na fase do bar a tela estava deslocada 128 px; no chefe, 0 px. O endereço da câmera ainda não foi identificado (a IA só precisa de posições relativas; a câmera afeta apenas o desenho sobre a tela).
Demais objetos (4 a 63; um sub-chefe foi visto no objeto 7): inimigos, balas, explosões e avisos dividem os mesmos índices.
- Categoria em `$7E1002 + 4*i`: bit 3 ligado = bala, explosão ou aviso (`0F`, `1E`, `1F`); desligado = candidato a inimigo (`04`, `07`, `24`, `34`).
- Contador de animação em `$7E1402 + 4*i`: `0` ou `FFFF` = entrada morta ou inativa. **Não são pontos de vida** (alterna a cada quadro).
- Categoria `0x34` (cúpula de chefe, drone grande): é alvo mesmo com contador `FFFF`, e a posição é o centro. Amostra pequena.
- Fases com rolagem vertical: o Y passa de 255 (visto: 512 + Y da tela).
- Regra usada: categoria sem o bit 3 **e** contador válido. A regra é empírica.
- Limitações conhecidas: explosões da morte de um chefe aparecem como inimigos; a posição registrada pode ficar alguns pixels deslocada do centro do sprite; balas ainda não são lidas (Fase 5).

Placar: 24 bits em `$7E1FD0` (Clint) e `$7E1FD4` (Annie), guardado dividido por 10. É o sinal de acerto usado pela IA.

## 6.3. Sobrevivência (Fase 5, medido no jogo)
- Balas inimigas: categoria `0x1E` em movimento; linha reta; cerca de 1,1 s do disparo ao impacto, a uns 40 px acima da base da Annie.
- **Correção:** a categoria `0x03` é o **bandido da faca** correndo pelo chão (confirmado por captura de tela), e não um explosivo. Alvo da coronhada; as bombas do jogo ainda não foram identificadas na memória.
- Golpe recebido: a categoria do objeto 1 passa de `0x1E` para `0x1F`, com arremesso (o Y sobe).
- Andar: ~112 px/s. Pulo: sobe 69 px, ~0,75 s no ar. Segundo B: pulo duplo (até 108 px, ~1,2 s). **Não há invencibilidade observada**; não serve como esquiva.
- Pose da Annie em `$7E1104`: `0x02` parada, `0x0A` arma levantada (atirando, ou inimigo a < 24 px sem atirar = alcance da coronhada).
- Inimigos que caem do alto têm contador de animação `FFFF` durante a queda.
- Dicas do jogador: coronhada com 2-3 toques em Y colada no inimigo; laço (toques rápidos) prende por alguns segundos; balas lentas podem ser abatidas e enchem a barra da arma especial; bomba no pé: esquiva dupla, ou pegar ficando em cima e 2 toques em Y (arremessa na mira).
- **Esquiva (rolamento), dica do jogador, medida no jogo:** com Y apertado, direção + um toque em B = rolamento baixo (sobe 12 px, ~0,4 s, ~80 px para o lado), invencível (categoria da Annie vira `0x1F`). Sem Y, o B é um pulo alto (69 px) sem proteção. Por isso, `0x1F` também ocorre no rolamento, não só ao ser atingida.
- Ainda há ataques não identificados (ver TESTING.md).

Robô (torre que anda, fase do restaurante): categoria `0x24` com tipo `0x8E` em `$7E1000+4i`; base no chão (Y 160), ~50 px de altura. Recebe o laço assim que a mira chega nele.

## 7. O que já está comprovado e o que depende de experimento
- **Comprovado (por documentação):** existência do NCI e do `READ_CORE_MEMORY`; existência do Network RetroPad por usuário; mapeamento padrão Y/B/X; ViGEm encerrado.
- **Depende de experimento:** formato do pacote do Network RetroPad; mapa de memória do Snes9x; endereços de RAM do Wild Guns; esquiva e laço; latência.
