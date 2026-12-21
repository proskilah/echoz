<p align="center"><img src="docs/logo.png" width="96" alt="Echoz"></p>

<h1 align="center">Echoz</h1>
<p align="center"><b>Volumen por aplicación con atajos globales, pensado para jugar.</b><br>
Baja Spotify o Discord sin salir del juego y sin tocar el volumen del juego.</p>

---

## ¿Para qué sirve?

Estás en partida y la música está demasiado alta, o tus amigos de Discord se oyen demasiado. Bajar el volumen
general no sirve (también bajas el juego) y salir del juego para abrir el mezclador de Windows es un rollo.

Con Echoz:

1. Pulsas **Insert** para activar el control.
2. Pulsas la tecla de una app (por ejemplo **S** para Spotify) para elegirla.
3. Las teclas **Vol + / Vol −** de tu teclado o de tus auriculares cambian **solo el volumen de esa app**.

Funciona con **SteelSeries Sonar** y cualquier configuración con varias salidas (VB-Cable, Voicemeeter…):
Echoz busca las apps en todas tus salidas de audio, no solo en la predeterminada.

![Mezclador](docs/mixer.png)

## Funciones

| | |
|---|---|
| **Mezclador** | Volumen, silencio y medidor de nivel en vivo de cada app, con su icono real. |
| **Atajos globales** | Activar/pausar, elegir app, subir/bajar volumen, siguiente/anterior app, silenciar, modo focus y control multimedia. Admite combinaciones (`Ctrl+Shift+S`…). |
| **Modo focus** | Silencia todo excepto la app que controlas, y al salir devuelve el sonido solo a las que silenció. |
| **Multimedia** | Siguiente/anterior/pausa dirigidos a la app que elijas (p. ej. Spotify) aunque no tenga el foco. Avisa al cambiar de canción (con portada) y al pausar o reanudar; cada aviso es opcional. |
| **Historial** | Recuerda cada app que ha sonado: configura CS2 sin tenerlo abierto. |
| **Iconos** | Icono real del .exe en alta resolución, o búscalo en Google Imágenes y pégalo: se ajusta solo. |
| **Ducking** | Cuando alguien habla en Discord, Spotify baja solo y vuelve a subir cuando se calla. |
| **OSD** | Barra flotante sobre el juego al cambiar el volumen, estilo Windows 11. No roba el foco. |
| **Bandeja** | El icono muestra la app que controlas con un anillo de volumen. |

![Ducking](docs/ducking.png)

![OSD e iconos de bandeja](docs/osd_tray.png)

| Detectadas antes | Selector de icono |
|---|---|
| ![](docs/history.png) | ![](docs/icon_picker.png) |

## Instalación

Descarga **`Echoz.exe`** de [Releases](https://github.com/proskilah/echoz/releases) y ábrelo. No necesita instalación.
A partir de la 8.1, Echoz se actualiza solo desde la propia app (Ajustes → Actualizaciones).

> Tu configuración de versiones anteriores (`%USERPROFILE%\.echoz\config.json`) se importa sola la primera vez.

## Problemas conocidos de v7 que se corrigen en v8

- **El script "se moría" tras encender el PC** y había que reiniciar Echoz. Windows elimina en silencio los hooks de
  teclado lentos (pasa mucho al arrancar) y la librería `keyboard` nunca los reinstalaba. Ahora el hook es propio,
  responde al instante y se reinstala solo cada 10 s.
- **Siguiente/anterior canción fallaban a veces.** Las teclas multimedia simuladas no llevaban la marca de tecla
  extendida. Ahora se usa la API de control multimedia de Windows (y, si no está, la tecla bien simulada).
- Asignar una tecla podía dejar todos los atajos bloqueados si la primera pulsación detectada era "soltar".
- El modo focus quitaba el silencio también a las apps que tú ya habías silenciado.
- Al desactivar el ducking o cerrar Echoz, la música podía quedarse baja. Ahora se restaura siempre.
- Iconos descargados de internet → ahora se usa el icono real del ejecutable.
- Los cambios ya no requieren pulsar "Guardar": se guardan al momento.

## Desarrollo

```bash
pip install -r requirements-dev.txt
python -m echoz            # ejecutar
python -m echoz --demo     # interfaz con audio simulado (sirve en cualquier SO)
pytest -q                  # tests
pyinstaller echoz.spec     # genera dist/Echoz.exe
```

Cada push a `master` compila `Echoz.exe` en GitHub Actions (pestaña *Actions → Build → Artifacts*).
Para publicar una versión: crea una etiqueta `vX.Y.Z` y la release con el `.exe` se genera sola.

### Estructura

```
echoz/
  core/            lógica sin interfaz
    audio.py         sesiones de audio por app en todas las salidas (pycaw)
    audio_service.py hilo de audio: volumen, focus, ducking, reinicio automático
    hotkeys.py       hook de teclado global con watchdog
    media.py         control multimedia (Windows SMTC + respaldo)
    ducking.py       motor de ducking (lógica pura, con tests)
    controller.py    estado y acciones
  ui/              interfaz (PySide6)
  config.py        ajustes + migración desde v7
legacy/echoz_v7.py versión anterior (Tkinter), como referencia
```

