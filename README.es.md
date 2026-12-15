# Wild Guns Player 2 AI

[English](README.md) · [Português](README.pt-BR.md) · **Español**

Una IA juega con Annie (jugador 2) en Wild Guns (SNES), en RetroArch. Tú juegas con Clint (jugador 1).

Annie dispara, acompaña a su compañero, esquiva, usa el lazo, el culatazo y las bombas, y tiene reglas propias para varios jefes. No es invencible: mira las [limitaciones](#limitaciones).

## Imágenes
| Fase del pueblo | Subjefe del desierto |
|---|---|
| <img src="docs/images/town.png" alt="Fase del pueblo" width="400"> | <img src="docs/images/desert.png" alt="Subjefe del desierto" width="400"> |
| **Jefe de la ametralladora** | **Robot de la mina** |
| <img src="docs/images/gun-boss.png" alt="Jefe de la ametralladora" width="400"> | <img src="docs/images/mine-robot.png" alt="Robot de la mina" width="400"> |

Imágenes de Wild Guns, © Natsume. Este proyecto no está afiliado ni respaldado por Natsume.

## Requisitos
- RetroArch 1.22 o posterior, con el core **Snes9x**.
- Python 3.10 o posterior.
- La ROM **Wild Guns (USA)** (CRC32 `85d8d14`), obtenida legalmente. No forma parte de este repositorio. Otras versiones usan otras direcciones de memoria y no funcionan.

No hay más dependencias: el programa usa solo la biblioteca estándar de Python.

## Instalación

### Linux
```
flatpak install flathub org.libretro.RetroArch
sudo apt install python3-tk          # necesario para la ventana
```
En RetroArch, instala el core Snes9x con el actualizador en línea.

### Windows
1. Instala RetroArch con el instalador oficial y el core Snes9x con el actualizador en línea.
2. Instala Python desde python.org, marcando **Add Python to PATH**. La biblioteca de la ventana (tkinter) ya viene incluida.
3. En los comandos siguientes, usa `py` en lugar de `python3`.

Windows **todavía no se ha probado**. Sigue la lista de comprobación de [docs/TESTING.md](docs/TESTING.md) (en portugués).

## Configuración de RetroArch
En *Settings → Network*, activa **Network Commands** y **Network RetroPad**, este último **solo para el User 2**.

Si los nombres del menú son distintos, cierra RetroArch y revisa estas líneas en `retroarch.cfg`:
```
network_cmd_enable = "true"
network_cmd_port = "55355"
network_remote_enable = "true"
network_remote_base_port = "55400"
network_remote_enable_user_p1 = "false"
network_remote_enable_user_p2 = "true"
pause_nonactive = "false"
```
La última línea evita que el juego se pause cuando haces clic en la ventana de Annie.

Los controles del juego deben ser los predeterminados: **Y** dispara, **B** salta, **X** lanza la bomba.

## Cómo jugar
1. Abre Wild Guns en RetroArch y empieza una partida de **dos jugadores**.
2. En la carpeta del proyecto, abre la ventana:
   ```
   python3 apps/desktop/main.py
   ```
3. Haz clic en **Iniciar a Annie** (iniciar). **Parar a Annie** (detener), o cerrar la ventana, suelta todos los botones del jugador 2.

La ventana está en portugués. Sus dos opciones se aplican al volver a iniciar:

| Opción | Valores | Efecto |
|---|---|---|
| Cooperação (cooperación) | Baixa, Normal, Alta (baja, normal, alta) | Cuánto prioriza Annie a los enemigos cercanos a Clint y cuánto se queda a su lado |
| Dificuldade (dificultad) | Fácil, Normal, Máxima | Tiempo de reacción: 0,45 s, 0,2 s, inmediato |

Sin ventana: `python3 scripts/run_annie.py` (Ctrl+C para detener).

Ejecuta **un solo** programa que controle a Annie a la vez.

## Problemas frecuentes
| Síntoma | Qué revisar |
|---|---|
| "Sem resposta do RetroArch" (RetroArch no responde) | RetroArch abierto y *Network Commands* activado en el puerto 55355 |
| "O jogo não é o Wild Guns" (el juego no es Wild Guns) | El contenido cargado |
| Annie no se mueve | *Network RetroPad* activado para el User 2; una fase en curso con el jugador 2 |
| "Jogo pausado" (juego en pausa) al hacer clic en la ventana | `pause_nonactive = "false"` |
| Errores | `logs/annie.log` |

## Limitaciones
- El comportamiento se ajustó jugando; varias reglas aún no están confirmadas en el juego. La lista está en [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md).
- Se desconoce la posición de la cámara, lo que limita el cálculo de las esquinas de la pantalla.
- Los enemigos nuevos, sin regla propia, se tratan como enemigos comunes.

## Desarrollo
```
pip install pytest
python3 -m pytest
python3 scripts/record.py    # juega grabando la memoria, para analizarla
```
Los documentos del proyecto están escritos en portugués:
- [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md): situación actual y pendientes.
- [docs/TECHNICAL_RESEARCH.md](docs/TECHNICAL_RESEARCH.md): protocolos y mapa de memoria.
- [profiles/wild_guns/memory_map.json](profiles/wild_guns/memory_map.json): direcciones y reglas por enemigo.

## Licencia
[MIT](LICENSE): cualquiera puede usar, modificar y compartir este proyecto, conservando el aviso de derechos de autor. Cubre el código y la documentación, no el juego ni sus imágenes, que pertenecen a Natsume.
