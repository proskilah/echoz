# Echoz v2.0 - Controlador de Audio para Windows

Un controlador de audio moderno y elegante para Windows con interfaz gráfica.

## Características

- **Control de volumen** por aplicación
- **Ecualizador** integrado
- **Atajos de teclado** personalizables
- **Integración con bandeja del sistema**
- **Soporte para múltiples dispositivos de audio**
- **Interfaz moderna** con temas personalizables

## Capturas de pantalla

![Echoz Screenshot](https://via.placeholder.com/800x400?text=Echoz+Screenshot)

## Instalación

### Descarga directa
Descarga `echoz.exe` desde la sección [Releases](https://github.com/proskilah/echoz/releases)

### Requisitos
- Windows 10/11
- No requiere instalación adicional

## Uso

1. Ejecuta `echoz.exe`
2. El icono aparecerá en la bandeja del sistema
3. Haz clic derecho para acceder a las opciones
4. Haz clic izquierdo para abrir el panel de control

## Atajos de teclado

| Atajo | Acción |
|-------|--------|
| `Ctrl + Shift + V` | Abrir/cerrar panel |
| `Ctrl + Shift + M` | Silenciar/cambiar |
| `Ctrl + Shift + Up` | Subir volumen |
| `Ctrl + Shift + Down` | Bajar volumen |

## Características técnicas

- Construido con Python y Tkinter
- Usa `pycaw` para control de audio de Windows
- Empaquetado con PyInstaller
- Soporte para temas claro/oscuro

## Desarrollo

### Requisitos de desarrollo
```bash
pip install tkinter ttkbootstrap pycaw pystray pillow keyboard
```

### Ejecutar desde código fuente
```bash
python echoz.py
```

### Compilar ejecutable
```bash
pyinstaller echoz.spec
```

## Licencia

MIT License - Libre para uso personal y comercial

## Autor

**Proskilah** - [GitHub](https://github.com/proskilah)

## Historial de versiones

- **v2.0** - Rediseño completo, nuevas características
- **v1.0** - Versión inicial

---

Si te gusta este proyecto, ¡dale una estrella!
