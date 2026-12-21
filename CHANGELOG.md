# Cambios

## 8.1.0
- **Iconos reales del .exe** (256 px) en el mezclador, la barra de volumen (OSD) y la bandeja. En 8.0 no se
  llegaba a leer el ejecutable y salía la inicial.
- **Selector de icono** con búsqueda en Google Imágenes: copia o arrastra cualquier imagen y se ajusta sola a
  PNG de 256×256 con fondo transparente. Si el .exe no se puede leer (juegos con antitrampas), Echoz busca el
  logo en internet automáticamente.
- **Historial de apps**: cada app que suena se recuerda, así puedes configurar CS2 (tecla, icono, fijarla)
  sin tenerlo abierto. Sección «Detectadas antes» con buscador.
- **Avisos multimedia** (cada uno opcional): cambio de canción —también cuando termina sola— con la portada
  del álbum, y reproducir/pausar.
- La barra de volumen aparece en **la pantalla del juego** (o en la principal, a elegir).
- **Actualizaciones desde la app**: Echoz busca versiones nuevas en GitHub, las descarga y se reinicia solo
  (opcional; también hay un botón «Buscar ahora» en Ajustes). La configuración se mantiene.
- Corregido: si asignabas la propia tecla Play/Pausa a «Reproducir/pausar» sin bloquear teclas, Windows y
  Echoz mandaban la orden dos veces y no hacía nada.
- Tests de integración que se ejecutan en Windows real (hook de teclado, iconos, audio).

## 8.0.0
Reescritura completa con PySide6 (Qt).

- Nueva interfaz: barra lateral, tarjeta de estado siempre visible, tema oscuro/claro y color de acento.
- Nuevo logo, OSD estilo Windows 11 e icono de bandeja con el icono de la app y un anillo de volumen.
- Hook de teclado propio con watchdog: se acabó el "script muerto" tras arrancar el PC.
- Control multimedia con la API de Windows dirigido a la app elegida; muestra la canción.
- Ducking rediseñado: varias apps de voz y de música, medidor en vivo, restauración garantizada.
- Nuevos atajos: siguiente/anterior app, silenciar app, combinaciones con Ctrl/Shift/Alt/Win.
- Iconos reales de los ejecutables, con opción de icono personalizado.
- Guardado automático; migración de la configuración de v7.
- Instancia única, registro de errores en `%USERPROFILE%\.echoz\echoz.log`.
- Build automático de `Echoz.exe` en GitHub Actions.

## 7.1
Última versión con Tkinter (código recuperado del ejecutable, en `legacy/`).
