# Plano de Implementação

## Situação (2026-12-14)
| Fase | Entrega | Situação |
|---|---|---|
| 1 | Ambiente e controle do Player 2 | Concluída no Linux |
| 2 | Leitura do estado do jogo pela memória | Concluída |
| 3 | Agente de combate | Concluída |
| 4 | Cooperação com o Clint | Concluída |
| 5 | Sobrevivência | Parcial: várias regras sem confirmação em jogo |
| 6 | Janela para iniciar, parar e acompanhar | Concluída no Linux |
| 7 | Instalação, documentação final e Windows | Documentação feita; falta validar no Windows |

As pendências estão em [NEXT_STEPS.md](NEXT_STEPS.md) e os resultados das validações em [TESTING.md](TESTING.md).

## Fase 1 (plano original)

## Pré-requisitos (feitos pelo usuário ou com autorização)
1. Instalar o RetroArch (Linux: `flatpak install flathub org.libretro.RetroArch`; Windows: instalador oficial) e o core Snes9x pelo Online Updater.
2. Fornecer a ROM legal do Wild Guns. O caminho fica fora do repositório e é configurado em `config/local.json`, que está no `.gitignore`.
3. No RetroArch: ativar Network Commands (porta 55355) e Network RetroPad **somente para o User 2**.

## Etapas
| # | Entrega | Critério de aceitação |
|---|---|---|
| 1.1 | `git init`, `.gitignore`, `pyproject.toml` (sem dependências de runtime; dev: pytest), README mínimo | Repositório criado; ROMs ignoradas |
| 1.2 | **Spike R1**: `scripts/probe_remote_pad.py` envia "segurar →" para o P2 | Annie anda no jogo enquanto Clint responde ao controle físico. Formato do pacote documentado em `docs/` |
| 1.3 | **Spike R2**: `scripts/probe_memory.py` lê a RAM via NCI | `READ_CORE_MEMORY` retorna bytes; latência medida e registrada |
| 1.4 | `src/integrations/retroarch/nci_client.py` (UDP, timeout, reconexão) | Testes unitários com socket falso; teste de integração com o emulador real |
| 1.5 | `src/controllers/virtual_gamepad/remote_pad.py`: press, release, combinações, duração, `release_all()`, limite de taxa | Testes de bytes gerados; `release_all()` chamado em stop, exceção e Ctrl+C |
| 1.6 | `src/controllers/input_mapping/snes.py`: ações (SHOOT, JUMP, BOMB, direções) → botões | Teste de mapeamento; validação manual no jogo de Y/B/X e do D-pad com Y pressionado |
| 1.7 | `scripts/manual_p2_test.py`: sequência de teste com parada imediata | P1 e P2 jogam ao mesmo tempo; parar o script solta todos os botões do P2 na hora |
| 1.8 | Investigar esquiva e laço no jogo | Resultado documentado em `docs/TECHNICAL_RESEARCH.md` |

Observação: o script da 1.7 é uma **ferramenta de teste**, não a IA. A IA de verdade começa na Fase 3.

## Estratégia de testes (Fase 1)
- `tests/unit/`: geração de pacotes, mapeamento, liberação segura, timeout do cliente.
- `tests/integration/`: marcados com `@pytest.mark.emulator`, só rodam com o RetroArch aberto.
- Validação manual registrada em `docs/TESTING.md`: checklist dos critérios da Fase 1, no Linux (por mim, junto com você) e no Windows (por você).

## Entrega da Fase 1
Commit por etapa, CHANGELOG, latência medida, limitações encontradas e decisão final sobre a percepção (RAM ou OpenCV) para iniciar a Fase 2.
