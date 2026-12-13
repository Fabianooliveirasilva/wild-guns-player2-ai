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
| Interrupção imediata (Ctrl+C / `release_all`) | ⏳ pendente | |
| Windows | ⏳ pendente (validação pelo usuário) | |

Observações:
- A leitura de RAM leva cerca de 1 quadro, porque o RetroArch processa comandos uma vez por quadro.
- Na primeira execução a Annie não reagiu; depois que o jogo foi reiniciado, reagiu. Hipótese: o jogo não estava numa fase com o P2 ativo. **Lembrete para o uso:** iniciar a IA só com a fase em andamento.
