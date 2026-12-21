# Cambios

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
