# Wild Guns Player 2 AI

IA que controla Annie como Player 2 em Wild Guns (SNES), usando o RetroArch com o core Snes9x. Clint continua sob controle humano no Player 1.

Status: **Fase 6** (interface desktop). Veja [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md).

## Requisitos
- RetroArch 1.22+ com o core Snes9x.
- Python 3.10+ (só biblioteca padrão; `pytest` para os testes).
- ROM do Wild Guns obtida legalmente. **Ela não faz parte deste repositório.**

## Configuração do RetroArch (Linux e Windows)
Settings → Network:
- **Network Commands**: ligado, porta 55355.
- **Network RetroPad**: ligado, porta base 55400, habilitado **somente para o User 2**.

Salve a configuração e reinicie o RetroArch.

## Interface
No Linux é preciso o pacote `python3-tk` (no Windows o tkinter já vem com o Python).
Desligue **Configurações → Interface de usuário → Pausar conteúdo quando inativo**, senão o jogo pausa quando você clica na janela.
As escolhas ficam em `config/local.json` (fora do Git); erros são gravados em `logs/annie.log`.

## Uso
```
python3 -m pytest                      # testes unitários
python3 scripts/manual_p2_test.py      # teste com o jogo aberto (Ctrl+C para)
python3 apps/desktop/main.py          # janela: iniciar, parar e acompanhar a Annie
python3 scripts/run_annie.py           # mesma IA sem janela (Ctrl+C para)
```
