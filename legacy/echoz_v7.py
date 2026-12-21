import tkinter as tk

from tkinter import ttk, messagebox, colorchooser, filedialog
import ttkbootstrap as tb

from ttkbootstrap.constants import *

import keyboard

import threading

import queue

import pystray

from pystray import MenuItem as item

from PIL import Image, ImageTk, ImageDraw, ImageFont

# ==========================================
# AUDIO (pycaw / WASAPI)
# ==========================================

from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, IAudioMeterInformation, IAudioSessionControl2, AudioSession

from pycaw.constants import EDataFlow, DEVICE_STATE

import comtypes

import ctypes

from ctypes import wintypes

import os

import sys

import json

import time

import winreg

import requests

import io

# ==========================================
# IDENTIDAD DE LA APP (icono en la barra de tareas)
# ==========================================

myappid = 'echoz.audio.controller.v7.1'
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except:
    pass


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath('.')

    return os.path.join(base_path, relative_path)


USER_DATA_DIR = os.path.join(os.path.expanduser('~'), '.echoz')

if not os.path.exists(USER_DATA_DIR):
    try:
        os.makedirs(USER_DATA_DIR)
    except:
        pass

CONFIG_FILE = os.path.join(USER_DATA_DIR, 'config.json')

ICONS_DIR = os.path.join(USER_DATA_DIR, 'icons')

if not os.path.exists(ICONS_DIR):
    try:
        os.makedirs(ICONS_DIR)
    except:
        pass

APP_DOMAINS = {
    'steam': 'steampowered.com', 'csgo': 'counter-strike.net', 'cs2': 'counter-strike.net',
    'vlc': 'videolan.org', 'obs64': 'obsproject.com', 'firefox': 'mozilla.org',
    'chrome': 'google.com/chrome', 'msedge': 'microsoft.com/edge', 'discord': 'discord.com',
    'spotify': 'spotify.com', 'valorant': 'playvalorant.com',
    'winword': 'office.com', 'excel': 'office.com', 'powerpnt': 'office.com',
    'photoshop': 'adobe.com', 'code': 'visualstudio.com', 'explorer': 'microsoft.com',
    'whatsapp': 'whatsapp.com', 'telegram': 'telegram.org', 'opera': 'opera.com',
    'leagueclient': 'leagueoflegends.com', 'brave': 'brave.com',
}

# ==========================================
# WINAPI
# ==========================================

user32 = ctypes.windll.user32

VK_MEDIA_NEXT_TRACK, VK_MEDIA_PREV_TRACK, VK_MEDIA_PLAY_PAUSE = 176, 177, 179

VK_VOLUME_DOWN, VK_VOLUME_UP = 174, 175

KEYEVENTF_KEYUP = 2


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [('vkCode', wintypes.DWORD), ('scanCode', wintypes.DWORD),
                ('flags', wintypes.DWORD), ('time', wintypes.DWORD),
                ('dwExtraInfo', ctypes.POINTER(ctypes.c_ulong))]


LowLevelKeyboardProc = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

# ==========================================
# ESTADO GLOBAL
# ==========================================

ui_queue, audio_command_queue = queue.Queue(), queue.Queue()
global script_active, focus_mode_active, active_process, tray_icon, hook_ref
global is_assigning_key, unsaved_changes, last_known_volume
script_active = focus_mode_active = False
active_process = tray_icon = hook_ref = None
process_controls, x_buttons_refs, label_refs, key_btn_refs = [], [], [], []
is_assigning_key = unsaved_changes = False
downloading_icons = set()
last_known_volume = 0

config_data = {
    'language': 'es', 'theme': 'dark', 'start_with_windows': False, 'minimize_on_close': False,
    'start_minimized': False, 'suppress_keys': False, 'show_osd': True,
    'osd_fg_color': '#dcb4f2', 'osd_bg_color': '#606060', 'osd_win_color': '#202020',
    'sync_windows_color': False, 'osd_position': 'Bottom', 'osd_opacity': 1.0, 'osd_timeout': 1.8,
    'mono_icons': False,
    'ducking_enabled': False, 'duck_priority_app': '', 'duck_target_app': '',
    'duck_threshold': 0.05, 'duck_dim_level': 0.3, 'duck_attack': 0.2, 'duck_release': 1.5,
    'keys': {'toggle_script': 'insert', 'focus_mode': None, 'volume_up': 'volume up',
             'volume_down': 'volume down', 'next_track': None, 'prev_track': None, 'play_pause': None},
    'processes': [],
}

# ==========================================
# TRADUCCIONES
# ==========================================

LANG = {
    'es': {
        'title': 'Echoz',
        'add': 'Añadir Proceso',
        'rem': 'Quitar Último',
        'refresh': 'Refrescar',
        'assign': 'Asignar',
        'enabled': 'SCRIPT: ACTIVADO',
        'disabled': 'SCRIPT: DESACTIVADO',
        'saved': 'Guardado',
        'unsaved': 'Guardar Cambios',
        'global': 'Ajustes Globales',
        'mixer': 'Mezclador',
        'appearance': 'Apariencia',
        'opt_win': 'Iniciar con Windows',
        'opt_min_close': 'Minimizar al Cerrar',
        'opt_start_min': 'Iniciar Minimizado',
        'opt_show_osd': 'Mostrar barra volumen (OSD)',
        'opt_sync_color': 'Sincronizar Windows',
        'reset_col': 'Restablecer Colores',
        'col_fg': 'Barra',
        'col_bg': 'Fondo',
        'col_win': 'Caja',
        'duck_title': 'Config. Ducking',
        'duck_btn': '⚙ Configurar Ducking',
        'duck_quick': 'Activar Ducking',
        'duck_prio': 'App Prioritaria (Voz):',
        'duck_target': 'App a Atenuar (Música):',
        'duck_sens': 'Sensibilidad:',
        'duck_dim': 'Reducción (%):',
        'duck_attack': 'Tiempo de Ataque (s):',
        'duck_release': 'Tiempo Recuperación (s):',
        'opt_suppress': 'Bloquear función original de atajos',
        'osd_pos': 'Posición OSD',
        'osd_opac': 'Opacidad OSD',
        'osd_time': 'Tiempo en pantalla (s)',
        'opt_mono_icons': 'Iconos Monocromáticos',
        'tt_mono': 'Filtra los iconos para adaptarlos al tema oscuro o claro.',
        'tt_suppress': 'Evita que las teclas hagan su función por defecto.',
        'tt_focus': 'Silencia TODAS las apps excepto la que tienes seleccionada.',
        'tt_ducking': 'Baja el volumen automáticamente cuando alguien habla.',
        'tt_icon_change': 'Click Izquierdo: Cambiar icono\nClick Derecho: Restablecer original',
        'waiting': 'Pulsar...',
        'toggle': 'Activar / Desactivar Script',
        'focus': 'Modo Focus (Silenciar resto)',
        'vol_up': 'Subir Volumen',
        'vol_down': 'Bajar Volumen',
        'next': 'Siguiente Canción',
        'prev': 'Canción Anterior',
        'play': 'Reproducir / Pausar',
        'tab_controls': 'Controles',
        'tab_appearance': 'Apariencia',
        'tab_ducking': 'Ducking',
        'tab_system': 'Sistema',
        'help_title': 'Ayuda - Echoz',
        'help_text': '• Toggle: Activa o Desactiva el control general.\n• Mixer: Añade procesos para controlarlos individualmente.\n• Iconos: Click Izquierdo para elegir de la web/local. Click Derecho para resetear.\n\nTodo se guarda automáticamente en tu carpeta de usuario (.echoz).',
        'choose_icon': 'Elegir Icono para ',
        'loading_icons': 'Buscando opciones en la web...',
        'local_file': '📁 Archivo Local...',
        'no_web_icons': 'No se encontraron iconos web.',
    },
    'en': {
        'title': 'Echoz',
        'add': 'Add Process',
        'rem': 'Remove Last',
        'refresh': 'Refresh',
        'assign': 'Assign',
        'enabled': 'SCRIPT: ENABLED',
        'disabled': 'SCRIPT: DISABLED',
        'saved': 'Saved',
        'unsaved': 'Save Changes',
        'global': 'Global Settings',
        'mixer': 'Mixer',
        'appearance': 'Appearance',
        'opt_win': 'Start with Windows',
        'opt_min_close': 'Minimize on Close',
        'opt_start_min': 'Start Minimized',
        'opt_show_osd': 'Show Volume Bar (OSD)',
        'opt_sync_color': 'Sync Windows Color',
        'reset_col': 'Reset Colors',
        'col_fg': 'Bar',
        'col_bg': 'Background',
        'col_win': 'Box',
        'duck_title': 'Ducking Config',
        'duck_btn': '⚙ Configure Ducking',
        'duck_quick': 'Enable Ducking',
        'duck_prio': 'Priority App (Voice):',
        'duck_target': 'Target App (Music):',
        'duck_sens': 'Sensitivity:',
        'duck_dim': 'Reduction (%):',
        'duck_attack': 'Attack Time (s):',
        'duck_release': 'Release Time (s):',
        'opt_suppress': 'Block original shortcut function',
        'osd_pos': 'OSD Position',
        'osd_opac': 'OSD Opacity',
        'osd_time': 'Time on screen (s)',
        'opt_mono_icons': 'Monochrome Icons',
        'tt_mono': 'Filters icons to match your current theme.',
        'tt_suppress': 'Prevents keys from performing their default OS function.',
        'tt_focus': 'Mutes ALL apps except the selected one.',
        'tt_ducking': 'Automatically lowers music volume smoothly when voice is detected.',
        'tt_icon_change': 'Left Click: Change icon\nRight Click: Reset to original',
        'waiting': 'Press...',
        'toggle': 'Toggle Script ON/OFF',
        'focus': 'Focus Mode (Mute others)',
        'vol_up': 'Volume Up',
        'vol_down': 'Volume Down',
        'next': 'Next Track',
        'prev': 'Previous Track',
        'play': 'Play / Pause',
        'tab_controls': 'Controls',
        'tab_appearance': 'Appearance',
        'tab_ducking': 'Ducking',
        'tab_system': 'System',
        'help_title': 'Help - Echoz',
        'help_text': '• Toggle: Enable or Disable global control.\n• Mixer: Add processes to control them individually.\n• Icons: Left Click to pick from web/local. Right Click to reset.\n\nEverything is saved automatically in your user folder (.echoz).',
        'choose_icon': 'Choose Icon for ',
        'loading_icons': 'Searching for options online...',
        'local_file': '📁 Local File...',
        'no_web_icons': 'No web icons found.',
    },
    'fr': {
        'title': 'Echoz',
        'add': 'Ajouter Processus',
        'rem': 'Retirer Dernier',
        'refresh': 'Actualiser',
        'assign': 'Assigner',
        'enabled': 'SCRIPT: ACTIVÉ',
        'disabled': 'SCRIPT: DÉSACTIVÉ',
        'saved': 'Enregistré',
        'unsaved': 'Enregistrer Modifs',
        'global': 'Paramètres Globaux',
        'mixer': 'Mélangeur',
        'appearance': 'Apparence',
        'opt_win': 'Démarrer avec Windows',
        'opt_min_close': 'Minimiser à la fermeture',
        'opt_start_min': 'Démarrer Minimisé',
        'opt_show_osd': 'Afficher la barre (OSD)',
        'opt_sync_color': 'Sync Couleur Windows',
        'reset_col': 'Réinitialiser',
        'col_fg': 'Barre',
        'col_bg': 'Fond',
        'col_win': 'Boîte',
        'duck_title': 'Config Ducking',
        'duck_btn': '⚙ Configurer Ducking',
        'duck_quick': 'Activer Ducking',
        'duck_prio': 'App Prioritaire (Voix):',
        'duck_target': 'App Cible (Musique):',
        'duck_sens': 'Sensibilité:',
        'duck_dim': 'Réduction (%):',
        'duck_attack': "Temps d'attaque (s):",
        'duck_release': 'Relâchement (s):',
        'opt_suppress': "Bloquer la fonction d'origine",
        'osd_pos': 'Position OSD',
        'osd_opac': 'Opacité OSD',
        'osd_time': "Temps à l'écran (s)",
        'opt_mono_icons': 'Icônes Monochromes',
        'tt_mono': 'Filtre les icônes pour le thème actuel.',
        'tt_suppress': "Empêche les touches d'effectuer leur fonction par défaut.",
        'tt_focus': 'Rend muettes TOUTES les apps sauf celle sélectionnée.',
        'tt_ducking': 'Baisse le volume de la musique quand une voix est détectée.',
        'tt_icon_change': "Clic Gauche: Changer l'icône\nClic Droit: Réinitialiser l'icône",
        'waiting': 'Appuyez...',
        'toggle': 'Activer / Désactiver Script',
        'focus': 'Mode Focus (Muet autres)',
        'vol_up': 'Augmenter Volume',
        'vol_down': 'Baisser Volume',
        'next': 'Piste Suivante',
        'prev': 'Piste Précédente',
        'play': 'Lecture / Pause',
        'tab_controls': 'Contrôles',
        'tab_appearance': 'Apparence',
        'tab_ducking': 'Ducking',
        'tab_system': 'Système',
        'help_title': 'Aide - Echoz',
        'help_text': '• Toggle: Activer ou Désactiver le contrôle global.\n• Mixer: Ajouter des processus pour contrôle individuel.\n• Icônes: Clic G pour choisir, Clic D pour réinitialiser.\n\nTout est sauvegardé automatiquement dans (.echoz).',
        'choose_icon': 'Choisir Icône pour ',
        'loading_icons': "Recherche d'options...",
        'local_file': '📁 Fichier Local...',
        'no_web_icons': 'Aucune icône web trouvée.',
    },
    'it': {
        'title': 'Echoz',
        'add': 'Aggiungi Processo',
        'rem': 'Rimuovi Ultimo',
        'refresh': 'Aggiorna',
        'assign': 'Assegna',
        'enabled': 'SCRIPT: ATTIVO',
        'disabled': 'SCRIPT: DISATTIVATO',
        'saved': 'Salvato',
        'unsaved': 'Salva Modifiche',
        'global': 'Impostazioni Globali',
        'mixer': 'Mixer',
        'appearance': 'Aspetto',
        'opt_win': 'Avvia con Windows',
        'opt_min_close': 'Riduci in chiusura',
        'opt_start_min': 'Avvia ridotto',
        'opt_show_osd': 'Mostra barra volume (OSD)',
        'opt_sync_color': 'Sincronizza Colore',
        'reset_col': 'Reimposta Colori',
        'col_fg': 'Barra',
        'col_bg': 'Sfondo',
        'col_win': 'Riquadro',
        'duck_title': 'Config Ducking',
        'duck_btn': '⚙ Configura Ducking',
        'duck_quick': 'Abilita Ducking',
        'duck_prio': 'App Prioritaria (Voce):',
        'duck_target': 'App Bersaglio (Musica):',
        'duck_sens': 'Sensibilità:',
        'duck_dim': 'Riduzione (%):',
        'duck_attack': 'Tempo Attacco (s):',
        'duck_release': 'Tempo Rilascio (s):',
        'opt_suppress': 'Blocca funzione originale',
        'osd_pos': 'Posizione OSD',
        'osd_opac': 'Opacità OSD',
        'osd_time': 'Tempo su schermo (s)',
        'opt_mono_icons': 'Icone Monocromatiche',
        'tt_mono': 'Filtra le icone in base al tema attuale.',
        'tt_suppress': 'Impedisce alle scorciatoie di eseguire la loro funzione.',
        'tt_focus': 'Disattiva TUTTE le app tranne quella selezionata.',
        'tt_ducking': 'Abbassa automaticamente il volume della musica quando si parla.',
        'tt_icon_change': 'Clic Sinistro: Cambia icona\nClic Destro: Ripristina icona',
        'waiting': 'Premi...',
        'toggle': 'Attiva / Disattiva Script',
        'focus': 'Modalità Focus (Muta altre)',
        'vol_up': 'Alza Volume',
        'vol_down': 'Abbassa Volume',
        'next': 'Traccia Successiva',
        'prev': 'Traccia Precedente',
        'play': 'Riproduci / Pausa',
        'tab_controls': 'Controlli',
        'tab_appearance': 'Aspetto',
        'tab_ducking': 'Ducking',
        'tab_system': 'Sistema',
        'help_title': 'Aiuto - Echoz',
        'help_text': '• Toggle: Abilita o Disabilita il controllo globale.\n• Mixer: Aggiungi processi per controllo individuale.\n• Icone: Clic S per web/locale, Clic D per ripristinare.\n\nTutto viene salvato automaticamente in (.echoz).',
        'choose_icon': 'Scegli Icona per ',
        'loading_icons': 'Ricerca opzioni sul web...',
        'local_file': '📁 File Locale...',
        'no_web_icons': 'Nessuna icona web trovata.',
    },
    'ru': {
        'title': 'Echoz',
        'add': 'Добавить Процесс',
        'rem': 'Удалить Последний',
        'refresh': 'Обновить',
        'assign': 'Назначить',
        'enabled': 'СКРИПТ: ВКЛЮЧЕН',
        'disabled': 'СКРИПТ: ВЫКЛЮЧЕН',
        'saved': 'Сохранено',
        'unsaved': 'Сохранить',
        'global': 'Глобальные настройки',
        'mixer': 'Микшер',
        'appearance': 'Внешний вид',
        'opt_win': 'Запускать с Windows',
        'opt_min_close': 'Сворачивать при закрытии',
        'opt_start_min': 'Запуск свернутым',
        'opt_show_osd': 'Показывать OSD',
        'opt_sync_color': 'Синхр. цвет Windows',
        'reset_col': 'Сбросить Цвета',
        'col_fg': 'Полоса',
        'col_bg': 'Фон',
        'col_win': 'Окно',
        'duck_title': 'Настройка Ducking',
        'duck_btn': '⚙ Настроить Ducking',
        'duck_quick': 'Включить Ducking',
        'duck_prio': 'Приоритет (Голос):',
        'duck_target': 'Цель (Музыка):',
        'duck_sens': 'Чувствительность:',
        'duck_dim': 'Снижение (%):',
        'duck_attack': 'Время атаки (с):',
        'duck_release': 'Восстановление (с):',
        'opt_suppress': 'Блокировать функцию клавиш',
        'osd_pos': 'Позиция OSD',
        'osd_opac': 'Прозрачность OSD',
        'osd_time': 'Время на экране (с)',
        'opt_mono_icons': 'Монохромные иконки',
        'tt_mono': 'Адаптирует иконки в зависимости от темы.',
        'tt_suppress': 'Блокирует стандартное действие клавиш ОС.',
        'tt_focus': 'Отключает звук ВСЕХ приложений, кроме выбранного.',
        'tt_ducking': 'Снижает громкость музыки, когда кто-то говорит.',
        'tt_icon_change': 'ЛКМ: Изменить иконку\nПКМ: Сбросить иконку',
        'waiting': 'Нажмите...',
        'toggle': 'Вкл / Выкл Скрипт',
        'focus': 'Режим Фокуса',
        'vol_up': 'Громкость вверх',
        'vol_down': 'Громкость вниз',
        'next': 'Следующий трек',
        'prev': 'Предыдущий трек',
        'play': 'Играть / Пауза',
        'tab_controls': 'Управление',
        'tab_appearance': 'Вид',
        'tab_ducking': 'Дакинг',
        'tab_system': 'Система',
        'help_title': 'Помощь - Echoz',
        'help_text': '• Toggle: Вкл/Выкл глобальный контроль.\n• Mixer: Управление отдельными приложениями.\n• Иконки: ЛКМ для выбора, ПКМ для сброса.\n\nНастройки сохраняются автоматически в (.echoz).',
        'choose_icon': 'Выбрать иконку для ',
        'loading_icons': 'Поиск вариантов в сети...',
        'local_file': '📁 Локальный Файл...',
        'no_web_icons': 'Иконки не найдены.',
    },
}


# ==========================================
# UTILIDADES UI
# ==========================================


class ToolTip:

    def __init__(self, widget, text_key):
        self.widget, self.text_key, self.tw = widget, text_key, None

        self.widget.bind('<Enter>', self.enter)

        self.widget.bind('<Leave>', self.leave)

    def enter(self, event=None):
        x, y, _, _ = self.widget.bbox('insert')

        x += self.widget.winfo_rootx() + 25

        y += self.widget.winfo_rooty() + 10

        self.tw = tk.Toplevel(self.widget)

        self.tw.wm_overrideredirect(True)

        self.tw.attributes('-topmost', True)

        self.tw.wm_geometry(f'+{x}+{y}')

        text = LANG[config_data.get('language', 'es')].get(self.text_key, 'Info')

        tk.Label(self.tw, text=text, justify='left', background='#2c3e50', foreground='white',
                 relief='solid', borderwidth=1, font=('Segoe UI', 9)).pack(ipadx=8, ipady=4)

    def leave(self, event=None):
        if self.tw:
            self.tw.destroy()
            self.tw = None


def add_tooltip(parent, text_key):
    lbl = tk.Label(parent, text=' ❔ ', fg='#3498db', cursor='hand2')

    ToolTip(lbl, text_key)
    return lbl


def create_x_icon(color):
    img = Image.new('RGBA', (14, 14), (0, 0, 0, 0)); draw = ImageDraw.Draw(img)

    draw.line((3, 3, 11, 11), fill=color, width=2); draw.line((3, 11, 11, 3), fill=color, width=2)

    return ImageTk.PhotoImage(img)


def get_key_display(k):
    if not k: return '...'

    s = str(k).upper()

    if s == 'VOLUME UP': return 'VOL +'
    if s == 'VOLUME DOWN': return 'VOL -'
    return s


def get_windows_accent_color():
    try:

        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software\\Microsoft\\Windows\\DWM')

        val, _ = winreg.QueryValueEx(key, 'AccentColor'); winreg.CloseKey(key)

        return f'#{val & 255:02x}{val >> 8 & 255:02x}{val >> 16 & 255:02x}'

    except: return '#2ecc71'

# ==========================================
# ICONOS
# ==========================================


def get_icon_urls(clean_name):
    urls_to_try = []

    if 'valorant' in clean_name: urls_to_try.append('https://upload.wikimedia.org/wikipedia/commons/thumb/f/f7/Valorant_logo_-_pink_color_version.svg/512px-Valorant_logo_-_pink_color_version.svg.png')

    elif 'opera' in clean_name and 'gx' in clean_name: urls_to_try.append('https://upload.wikimedia.org/wikipedia/commons/thumb/5/53/Opera_GX_Icon.svg/512px-Opera_GX_Icon.svg.png')

    elif 'opera' in clean_name: urls_to_try.append('https://upload.wikimedia.org/wikipedia/commons/thumb/d/d5/Opera_O_logo.svg/512px-Opera_O_logo.svg.png')

    elif 'discord' in clean_name: urls_to_try.append('https://assets-global.website-files.com/6257adef93867e50d84d30e2/636e0a6a49cf127bf92de1e2_icon_clyde_blurple_RGB.png')

    elif 'spotify' in clean_name: urls_to_try.append('https://upload.wikimedia.org/wikipedia/commons/thumb/1/19/Spotify_logo_without_text.svg/512px-Spotify_logo_without_text.svg.png')

    domain = APP_DOMAINS.get(clean_name, f'{clean_name}.com')

    if 'riot' in clean_name: domain = 'riotgames.com'

    urls_to_try.append(f'https://logo.clearbit.com/{domain}')

    urls_to_try.append(f'https://icons.duckduckgo.com/ip3/{domain}.ico')

    urls_to_try.append(f'https://www.google.com/s2/favicons?domain={domain}&sz=128')

    urls_to_try.append(f'https://ui-avatars.com/api/?name={clean_name}&background=random&size=128&color=fff&rounded=true')

    seen = set()

    return [x for x in urls_to_try if not (x in seen or seen.add(x))]


def fetch_online_icon(process_name):
    clean_name = process_name.lower().replace('.exe', '')

    if clean_name in downloading_icons: return

    downloading_icons.add(clean_name)

    urls = get_icon_urls(clean_name)

    for url in urls:
        try:

            res = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=5)

            if res.status_code == 200:

                img = Image.open(io.BytesIO(res.content)).convert('RGBA')

                if img.size[0] > 16:

                    img.save(os.path.join(ICONS_DIR, f'{clean_name}.png'), 'PNG')

                    ui_queue.put(('refresh_icons', process_name))

                    break

        except: continue

    downloading_icons.discard(clean_name)


def make_monochrome(img):
    color = (255, 255, 255) if config_data['theme'] == 'dark' else (0, 0, 0)

    alpha = img.split()[3]

    solid = Image.new('RGBA', img.size, color + (255,))

    solid.putalpha(alpha)

    return solid


def get_real_icon(process_name, size=(32, 32)):
    if not process_name: return None

    path = os.path.join(ICONS_DIR, f"{process_name.lower().replace('.exe', '')}.png")

    if os.path.exists(path):
        try:

            img = Image.open(path).convert('RGBA').resize(size, Image.Resampling.LANCZOS)

            if config_data.get('mono_icons', False):

                img = make_monochrome(img)

            return ImageTk.PhotoImage(img)

        except: pass

    if process_name.lower().replace('.exe', '') not in downloading_icons:

        threading.Thread(target=fetch_online_icon, args=(process_name,), daemon=True).start()

    return None


def mark_unsaved(*args):
    global unsaved_changes
    unsaved_changes = True
    try:
        btn_save.config(text=LANG[config_data['language']]['unsaved'], bootstyle=DANGER)

    except: pass


def mark_saved():
    global unsaved_changes
    unsaved_changes = False
    try:
        btn_save.config(text=LANG[config_data['language']]['saved'], bootstyle=SUCCESS)

    except: pass

# ==========================================
# COLORES OSD
# ==========================================


def pick_fg_color():
    color = colorchooser.askcolor(initialcolor=config_data.get('osd_fg_color', '#dcb4f2'))[1]

    if color: config_data['osd_fg_color'] = color; btn_fg_swatch.config(bg=color); mark_unsaved()


def pick_bg_color():
    color = colorchooser.askcolor(initialcolor=config_data.get('osd_bg_color', '#606060'))[1]

    if color: config_data['osd_bg_color'] = color; btn_bg_swatch.config(bg=color); mark_unsaved()


def pick_win_color():
    color = colorchooser.askcolor(initialcolor=config_data.get('osd_win_color', '#202020'))[1]

    if color: config_data['osd_win_color'] = color; btn_win_swatch.config(bg=color); mark_unsaved()


def reset_colors():
    config_data.update({'osd_fg_color': '#dcb4f2', 'osd_bg_color': '#606060', 'osd_win_color': '#202020'})

    btn_fg_swatch.config(bg='#dcb4f2'); btn_bg_swatch.config(bg='#606060'); btn_win_swatch.config(bg='#202020')

    mark_unsaved()


def toggle_sync_color():
    if var_sync_color.get():

        win_color = get_windows_accent_color()

        config_data['osd_fg_color'] = win_color

        btn_fg_swatch.config(bg=win_color)

    mark_unsaved()

# ==========================================
# OSD ESTILO WINDOWS 11
# ==========================================


class Win11OSD(tb.Toplevel):

    def __init__(self, master):
        super().__init__(master)

        self.withdraw(); self.overrideredirect(True); self.attributes('-topmost', True)

        self.transparent_key = '#000001'

        self.attributes('-transparentcolor', self.transparent_key); self.config(bg=self.transparent_key)

        self.w, self.h = 260, 52

        self.canvas = tk.Canvas(self, width=self.w, height=self.h, bg=self.transparent_key, highlightthickness=0)

        self.canvas.pack(fill=BOTH, expand=True)

        self.fade_job = self.current_icon_img = self.current_proc_display = self.icon_canvas_id = None

        self.update_appearance()

    def round_rectangle(self, x1, y1, x2, y2, radius=25, **kwargs):
        pts = [x1 + radius, y1, x1 + radius, y1, x2 - radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius, x2, y1 + radius, x2, y2 - radius, x2, y2 - radius, x2, y2, x2 - radius, y2, x2 - radius, y2, x1 + radius, y2, x1 + radius, y2, x1, y2, x1, y2 - radius, x1, y2 - radius, x1, y1 + radius, x1, y1 + radius, x1, y1]

        return self.canvas.create_polygon(pts, **kwargs, smooth=True)

    def update_appearance(self):
        self.col_win = config_data.get('osd_win_color', '#202020')

        self.col_fg = config_data.get('osd_fg_color', '#dcb4f2')

        self.col_bg = config_data.get('osd_bg_color', '#606060')

        pos = config_data.get('osd_position', 'Bottom')

        x = (self.winfo_screenwidth() - self.w) // 2

        y = 50 if pos == 'Top' else (self.winfo_screenheight() - self.h) // 2 if pos == 'Center' else self.winfo_screenheight() - 140

        self.geometry(f'{self.w}x{self.h}+{x}+{y}')

        self.attributes('-alpha', config_data.get('osd_opacity', 1.0))

    def show(self, proc_name, vol, is_msg=False):
        if not config_data.get('show_osd', True): return

        if self.fade_job: self.after_cancel(self.fade_job); self.fade_job = None

        self.update_appearance(); self.canvas.delete('all')

        self.current_proc_display = proc_name

        # Caja
        self.round_rectangle(2, 2, self.w - 2, self.h - 2, radius=24, fill=self.col_win, outline='')

        icon_x, center_y = 28, self.h // 2

        # Icono
        r_icon = get_real_icon(proc_name)

        if r_icon:

            self.current_icon_img = r_icon

            self.icon_canvas_id = self.canvas.create_image(icon_x, center_y, image=self.current_icon_img, anchor='center')

        else:

            txt_color = 'black' if config_data['theme'] == 'light' and self.col_win == '#ffffff' else 'white'

            self.icon_canvas_id = self.canvas.create_text(icon_x, center_y, text='🔊', font=('Segoe UI Emoji', 14), fill=txt_color)

        # Barra
        bar_x_start, bar_width = 58, self.w - 45 - 58

        self.canvas.create_text(bar_x_start, center_y - 10, text=proc_name.replace('.exe', '').capitalize()[:15], font=('Segoe UI', 8), fill='#dddddd', anchor='w')

        if vol != -1:

            display_val = int(vol * 100)

            self.round_rectangle(bar_x_start, center_y + 4, self.w - 45, center_y + 8, radius=4, fill=self.col_bg)

            if bar_width * vol > 4:

                self.round_rectangle(bar_x_start, center_y + 4, bar_x_start + bar_width * vol, center_y + 8, radius=4, fill=self.col_fg)

            self.canvas.create_text(self.w - 25, center_y + 6, text=str(display_val), font=('Segoe UI', 10, 'bold'), fill='white')

        self.deiconify(); self.lift()

        self.fade_job = self.after(int(config_data.get('osd_timeout', 1.8) * 1000), self.withdraw)

# ==========================================
# SESIONES DE AUDIO
# ==========================================


def collect_all_sessions():
    """Todas las sesiones de audio en cada salida (render). Necesario con Sonar /

    VB-Cable / varios endpoints: GetAllSessions() solo usa el dispositivo predeterminado."""
    sessions = []
    try:
        devices = AudioUtilities.GetAllDevices(
            EDataFlow.eRender.value,
            DEVICE_STATE.MASK_ALL.value,
        )
    except Exception:
        return sessions

    for dev in devices or []:
        try:
            mgr = dev.AudioSessionManager
        except Exception:
            continue
        if mgr is None:
            continue
        try:
            sessionEnumerator = mgr.GetSessionEnumerator()
            count = sessionEnumerator.GetCount()
        except Exception:
            continue
        for i in range(count):
            try:
                ctl = sessionEnumerator.GetSession(i)
                if ctl is None:
                    continue
                ctl2 = ctl.QueryInterface(IAudioSessionControl2)
                if ctl2 is None:
                    continue
                sessions.append(AudioSession(ctl2))
            except Exception:
                continue
    return sessions


tls_audio_sessions = threading.local()


def collect_all_sessions_cached(ttl=0.35):
    """Cache por hilo para reducir delay al hacer varios cambios seguidos.

    Importante: no reutiliza objetos COM entre threads.
    """
    try:
        now = time.time()
        last_ts = getattr(tls_audio_sessions, 'sessions_ts', 0.0)
        cache = getattr(tls_audio_sessions, 'sessions_cache', None)
        if cache is not None and now - last_ts < ttl:
            return cache
    except Exception:
        pass
    cache = collect_all_sessions()
    try:
        tls_audio_sessions.sessions_cache = cache
        tls_audio_sessions.sessions_ts = time.time()
    except Exception:
        pass
    return cache


def sessions_for_process(target_proc):
    """Sesiones cuyo proceso coincide con target_proc.

    Con Sonar, algunas sesiones virtuales pueden venir con `ProcessId=0`
    (pycaw entonces devuelve `Process=None`), pero aun así suelen tener
    `DisplayName`. Por eso ya no filtramos solo por `s.Process`.
    """
    def session_text_for_matching(sess):
        parts = []
        try:
            dn = getattr(sess, 'DisplayName', '') or ''
            if dn:
                parts.append(str(dn))
        except Exception:
            pass
        try:
            proc = getattr(sess, 'Process', None)
            if proc:
                parts.append(str(proc.name()))
        except Exception:
            pass
        try:
            pid = getattr(sess, 'ProcessId', 0) or 0
            if pid:
                parts.append(str(pid))
        except Exception:
            pass
        for attr in ('Identifier', 'InstanceIdentifier', 'GroupingParam'):
            try:
                v = getattr(sess, attr, None)
                if v:
                    parts.append(str(v))
            except Exception:
                continue
        return ' '.join(parts).lower()

    if not target_proc:
        return []

    raw = str(target_proc).lower().strip().replace('"', '').replace("'", '')

    raw = raw.replace('.exe', '').strip()

    norm = raw.replace(' ', '')

    search_variants = {raw, norm}

    # Alias habituales de Spotify
    if 'spotify' in raw or 'spotify' in norm:
        search_variants.update({'spotifywebhelper', 'spotifyapp', 'potifv'})

    if 'potifv' in raw or 'potifv' in norm:
        search_variants.update({'spotify', 'spotifywebhelper', 'spotifyapp'})

    found = []
    for s in collect_all_sessions_cached(ttl=0.15):
        try:
            stxt = session_text_for_matching(s)
            if any(v and v in stxt for v in search_variants):
                found.append(s)
        except Exception:
            continue

    return found

# ==========================================
# DUCKING AUTOMÁTICO
# ==========================================


def ducking_worker():
    comtypes.CoInitialize()

    current_multi, target_multi = 1.0, 1.0

    is_ducked, last_peak_time = False, 0

    p_meters, t_volumes = [], []

    last_session_refresh = 0

    last_applied_vols, base_vols = {}, {}

    duck_was_enabled = config_data.get('ducking_enabled', False)

    while True:
        try:

            duck_enabled = config_data.get('ducking_enabled', False)
            if not duck_enabled:

                # Al desactivar: restaurar el volumen original de la app atenuada
                if duck_was_enabled:
                    try:
                        t_name = config_data.get('duck_target_app', '').lower().replace('.exe', '')
                        if t_name:
                            for s in collect_all_sessions():
                                try:
                                    dn = (getattr(s, 'DisplayName', '') or '').lower()
                                    proc_name = (getattr(getattr(s, 'Process', None), 'name', lambda: '')() or '').lower()
                                    stxt = dn + ' ' + proc_name
                                except Exception:
                                    continue

                                if t_name and t_name in stxt:
                                    sid = None
                                    try:
                                        sid = s.InstanceIdentifier
                                    except Exception:
                                        sid = None

                                    if not sid:
                                        try:
                                            sid = f"{getattr(s, 'ProcessId', 0)}:{id(s._ctl)}"
                                        except Exception:
                                            sid = f'0:{id(s._ctl)}'

                                    if sid in base_vols:
                                        try:
                                            s.SimpleAudioVolume.SetMasterVolume(base_vols[sid], None)
                                        except Exception:
                                            continue
                    except Exception:
                        pass

                duck_was_enabled = duck_enabled
                is_ducked = False
                current_multi = 1.0
                time.sleep(0.5)
                continue
            duck_was_enabled = duck_enabled

            # ---------------------------------------------
            now = time.time()

            # Refrescar sesiones cada 3 s
            if now - last_session_refresh > 3.0:

                p_name = config_data.get('duck_priority_app', '').lower().replace('.exe', '')

                t_name = config_data.get('duck_target_app', '').lower().replace('.exe', '')

                if p_name and t_name:

                    p_meters.clear(); t_volumes.clear()

                    for s in collect_all_sessions():

                        try:
                            dn = (getattr(s, 'DisplayName', '') or '').lower()
                        except Exception:
                            dn = ''

                        try:
                            proc_name = (getattr(getattr(s, 'Process', None), 'name', lambda: '')() or '').lower()
                        except Exception:
                            proc_name = ''

                        stxt = dn + ' ' + proc_name

                        if p_name and p_name in stxt:
                            try:
                                p_meters.append(s._ctl.QueryInterface(IAudioMeterInformation))
                            except Exception:
                                continue

                        elif t_name and t_name in stxt:
                            sid = None
                            try:
                                sid = s.InstanceIdentifier
                            except Exception:
                                sid = None

                            if not sid:
                                try:
                                    sid = f"{getattr(s, 'ProcessId', 0)}:{id(s._ctl)}"
                                except Exception:
                                    sid = f'0:{id(s._ctl)}'

                            try:
                                t_volumes.append((sid, s.SimpleAudioVolume))
                            except Exception:
                                continue

                    last_session_refresh = now

            if not p_meters or not t_volumes:

                time.sleep(0.5)
                continue

            # Pico de la app prioritaria (voz)
            max_peak = 0.0

            for meter in p_meters:
                try:

                    peak = meter.GetPeakValue()

                    if peak > max_peak: max_peak = peak

                except: pass

            dim_level = config_data.get('duck_dim_level', 0.3)

            if max_peak > config_data.get('duck_threshold', 0.05):

                last_peak_time = now

                target_multi = max(0.0, 1.0 - dim_level)

                is_ducked = True

            elif is_ducked and now - last_peak_time > 0.5:

                target_multi = 1.0

                is_ducked = False

            # Suavizado (attack / release)
            dt = 0.02

            att = max(0.01, config_data.get('duck_attack', 0.2))

            rel = max(0.01, config_data.get('duck_release', 1.5))

            if current_multi > target_multi: current_multi = max(target_multi, current_multi - 1.0 / (att / dt))

            elif current_multi < target_multi: current_multi = min(target_multi, current_multi + 1.0 / (rel / dt))

            for sess_key, vol_ctrl in t_volumes:
                try:

                    current_vol = vol_ctrl.GetMasterVolume()

                    last_app_vol = last_applied_vols.get(sess_key, -1)

                    # El usuario cambió el volumen manualmente -> nueva base
                    if abs(current_vol - last_app_vol) > 0.015:

                        if current_multi > 0.01: base_vols[sess_key] = min(1.0, current_vol / current_multi)

                        else: base_vols[sess_key] = current_vol

                    if current_multi >= 0.99 and not is_ducked:

                        base_vols[sess_key] = current_vol

                    base_vol = base_vols.get(sess_key, 1.0)

                    new_vol = min(1.0, max(0.0, base_vol * current_multi))

                    if abs(new_vol - last_app_vol) > 0.002:

                        vol_ctrl.SetMasterVolume(new_vol, None)

                        last_applied_vols[sess_key] = new_vol

                except: pass

            time.sleep(dt)

        except Exception as e:

            time.sleep(1)

# ==========================================
# WORKER DE AUDIO (cola de comandos)
# ==========================================


def audio_worker():
    global last_known_volume
    comtypes.CoInitialize()

    while True:
        try:
            try:
                cmd = audio_command_queue.get(timeout=30)
            except queue.Empty:
                continue

            if cmd[0] == 'change_vol':

                target_proc, increase = cmd[1], cmd[2]

                matches = sessions_for_process(target_proc)

                if not matches:

                    ui_queue.put(('osd', (target_proc, 0, True)))
                    ui_queue.put(('status', (f'No match: {target_proc}', WARNING)))
                    ui_queue.put(('update_tray', None))
                    continue

                vols = []

                for s in matches:

                    try:

                        vols.append(s.SimpleAudioVolume.GetMasterVolume())

                    except Exception:

                        continue

                if not vols:

                    continue

                vol = max(vols)

                step = (0.02 if vol < 0.1 else 0.05) * (1 if increase else -1)

                new_vol = min(1.0, max(0.0, vol + step))

                for s in matches:

                    try:

                        s.SimpleAudioVolume.SetMasterVolume(new_vol, None)

                    except Exception:

                        continue

                last_known_volume = int(new_vol * 100)

                ui_queue.put(('osd', (target_proc, new_vol, False))); ui_queue.put(('update_tray', None))

            elif cmd[0] == 'get_vol':

                target_proc = cmd[1]

                matches = sessions_for_process(target_proc)

                if matches:

                    vols = []

                    for s in matches:

                        try:

                            vols.append(s.SimpleAudioVolume.GetMasterVolume())

                        except Exception:

                            continue

                    if vols:

                        vol = max(vols)

                        last_known_volume = int(vol * 100)

                        ui_queue.put(('osd', (target_proc, vol, False))); ui_queue.put(('update_tray', None))

                    else:

                        ui_queue.put(('osd', (target_proc, 0, True)))

                else:

                    ui_queue.put(('osd', (target_proc, 0, True)))

        except:

            time.sleep(1)


def change_volume(increase):
    if active_process: audio_command_queue.put(('change_vol', active_process, increase))


def toggle_focus():
    global focus_mode_active
    if not active_process: return
    try:

        comtypes.CoInitialize()

        focus_mode_active = not focus_mode_active

        search = active_process.lower().replace('.exe', '')

        for s in collect_all_sessions():
            try:
                dn = (getattr(s, 'DisplayName', '') or '').lower()
                proc = getattr(s, 'Process', None)
                pn = proc.name().lower() if proc else ''
                stxt = dn + ' ' + pn

                if focus_mode_active and search not in stxt:
                    s.SimpleAudioVolume.SetMute(1, None)
                elif not focus_mode_active:
                    s.SimpleAudioVolume.SetMute(0, None)
            except Exception:
                continue

        d = LANG[config_data.get('language', 'es')]

        if focus_mode_active:

            ui_queue.put(('osd', ('FOCUS ON', 0, True))); ui_queue.put(('status', (d.get('focus', 'FOCUS ON'), WARNING)))

        else:

            ui_queue.put(('status', (f"{d.get('enabled', 'ON')}: {active_process}", PRIMARY)))

        ui_queue.put(('update_tray', None))

    except: pass


def send_media_key_thread(vk_code):

    def _send():
        try: user32.keybd_event(vk_code, 0, 0, 0); time.sleep(0.05); user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)

        except: pass

    threading.Thread(target=_send, daemon=True).start()

# ==========================================
# HOOK DE TECLADO (teclas de volumen)
# ==========================================


def low_level_keyboard_handler(nCode, wParam, lParam):
    try:

        if nCode >= 0:

            vk = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents.vkCode

            is_vu = config_data['keys']['volume_up'] == 'volume up' and vk == VK_VOLUME_UP

            is_vd = config_data['keys']['volume_down'] == 'volume down' and vk == VK_VOLUME_DOWN

            if script_active and active_process and (is_vu or is_vd):

                if wParam == 256: change_volume(is_vu)

                return 1

    except: pass

    return user32.CallNextHookEx(None, nCode, wParam, ctypes.c_long(lParam))


def start_ll_hook():
    global hook_ref

    hook_ref = LowLevelKeyboardProc(low_level_keyboard_handler)

    user32.SetWindowsHookExW(13, hook_ref, None, 0)

    msg = wintypes.MSG()

    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:

        user32.TranslateMessage(ctypes.byref(msg)); user32.DispatchMessageW(ctypes.byref(msg))

# ==========================================
# HOTKEYS
# ==========================================


def register_hotkeys():
    if is_assigning_key: return

    try: keyboard.unhook_all()

    except: pass

    sup = config_data.get('suppress_keys', False)

    if config_data['keys']['toggle_script']:

        try: keyboard.add_hotkey(config_data['keys']['toggle_script'], lambda: ui_queue.put(('toggle', None)), suppress=sup)

        except: pass

    if script_active:

        if config_data['keys']['focus_mode']:

            try: keyboard.add_hotkey(config_data['keys']['focus_mode'], lambda: threading.Thread(target=toggle_focus).start(), suppress=sup)

            except: pass

        for k_id, vk in (('next_track', VK_MEDIA_NEXT_TRACK), ('prev_track', VK_MEDIA_PREV_TRACK), ('play_pause', VK_MEDIA_PLAY_PAUSE)):

            if config_data['keys'][k_id]:

                try: keyboard.add_hotkey(config_data['keys'][k_id], lambda c=vk: send_media_key_thread(c), suppress=sup)

                except: pass

        for p in config_data['processes']:

            if p['key'] and p['name']:

                try: keyboard.add_hotkey(p['key'], lambda n=p['name']: ui_queue.put(('set_proc', n)), suppress=sup)

                except: pass

        for k_id, cb in (('volume_up', lambda: change_volume(True)), ('volume_down', lambda: change_volume(False))):

            key = config_data['keys'][k_id]

            if key and str(key).lower() not in ('volume up', 'volume down'):

                try: keyboard.add_hotkey(key, cb, suppress=sup)

                except: pass


def perform_toggle():
    global script_active

    script_active = not script_active

    lbl_status.config(text=LANG[config_data['language']]['enabled'] if script_active else LANG[config_data['language']]['disabled'], bootstyle=SUCCESS if script_active else DANGER)

    if tray_icon: tray_icon.icon = create_tray_image()

    root.after(50, register_hotkeys)


def show_help():
    d = LANG[config_data.get('language', 'es')]

    messagebox.showinfo(d.get('help_title', 'Ayuda'), d.get('help_text', 'Texto de ayuda'))

# ==========================================
# SELECTOR DE ICONOS
# ==========================================


def open_icon_chooser(process_name):
    clean_name = process_name.lower().replace('.exe', '')

    if not clean_name: return

    d = LANG[config_data.get('language', 'es')]

    win = tb.Toplevel(root)

    win.title(f"{d.get('choose_icon', 'Elegir Icono para')} {clean_name.capitalize()}")

    win.geometry('550x220')

    win.transient(root)

    win.grab_set()

    lbl_info = tk.Label(win, text=d.get('loading_icons', 'Buscando opciones en la web...'), font=('Segoe UI', 10))

    lbl_info.pack(pady=20)

    frame_icons = tk.Frame(win)

    frame_icons.pack(pady=10)

    win.image_refs = []

    def fetch_and_show():
        urls = get_icon_urls(clean_name)[:5]

        downloaded_imgs = []

        for u in urls:
            try:

                res = requests.get(u, headers={'User-Agent': 'Mozilla/5.0'}, timeout=3)

                if res.status_code == 200:

                    img = Image.open(io.BytesIO(res.content)).convert('RGBA')

                    if img.size[0] > 16:

                        downloaded_imgs.append(img)

            except: continue

        def update_ui():
            lbl_info.pack_forget()

            if not downloaded_imgs:

                lbl_info.config(text=d.get('no_web_icons', 'No se encontraron iconos web.'))

                lbl_info.pack(pady=10)

            else:

                for img in downloaded_imgs:

                    tk_img = ImageTk.PhotoImage(img.resize((64, 64), Image.Resampling.LANCZOS))

                    win.image_refs.append(tk_img)

                    btn = tk.Button(frame_icons, image=tk_img, cursor='hand2', bd=0, command=lambda im=img: apply_icon(im))

                    btn.pack(side=LEFT, padx=15)

            btn_local = tb.Button(win, text=d.get('local_file', '📁 Archivo Local...'), bootstyle='secondary', command=open_local)

            btn_local.pack(side=BOTTOM, pady=20)

        win.after(0, update_ui)

    def apply_icon(pil_img):
        save_path = os.path.join(ICONS_DIR, f'{clean_name}.png')

        try:

            pil_img.resize((128, 128), Image.Resampling.LANCZOS).save(save_path, 'PNG')

            ui_queue.put(('refresh_icons', process_name))

        except: pass

        win.destroy()

    def open_local():
        filepath = filedialog.askopenfilename(title=d.get('choose_icon', 'Elegir'), filetypes=[('Imágenes', '*.png *.jpg *.jpeg *.ico')])

        if filepath:
            try:

                img = Image.open(filepath).convert('RGBA')

                apply_icon(img)

            except: pass

    threading.Thread(target=fetch_and_show, daemon=True).start()

# ==========================================
# CONFIGURACIÓN DE DUCKING (ventana)
# ==========================================


def open_ducking_config():
    d = LANG[config_data['language']]

    win = tb.Toplevel(root); win.title(d['duck_title']); win.geometry('400x480')

    v_prio = tk.StringVar(value=config_data.get('duck_priority_app', ''))

    v_target = tk.StringVar(value=config_data.get('duck_target_app', ''))

    v_thresh = tk.DoubleVar(value=config_data.get('duck_threshold', 0.05))

    v_dim = tk.DoubleVar(value=config_data.get('duck_dim_level', 0.3))

    v_attack = tk.DoubleVar(value=config_data.get('duck_attack', 0.2))

    v_release = tk.DoubleVar(value=config_data.get('duck_release', 1.5))

    procs = get_sys_procs()

    tb.Label(win, text=d['duck_prio']).pack(pady=(15, 0)); ttk.Combobox(win, textvariable=v_prio, values=procs).pack(fill=X, padx=20)

    tb.Label(win, text=d['duck_target']).pack(pady=(10, 0)); ttk.Combobox(win, textvariable=v_target, values=procs).pack(fill=X, padx=20)

    tb.Label(win, text=d['duck_sens']).pack(pady=(15, 0)); tb.Scale(win, variable=v_thresh, from_=0.01, to=0.5).pack(fill=X, padx=20)

    tb.Label(win, text=d['duck_dim']).pack(pady=(10, 0)); tb.Scale(win, variable=v_dim, from_=0.0, to=1.0).pack(fill=X, padx=20)

    tb.Label(win, text=d['duck_attack']).pack(pady=(10, 0)); tb.Scale(win, variable=v_attack, from_=0.05, to=1.0).pack(fill=X, padx=20)

    tb.Label(win, text=d['duck_release']).pack(pady=(10, 0)); tb.Scale(win, variable=v_release, from_=0.5, to=5.0).pack(fill=X, padx=20)

    def save_duck():
        config_data.update({'duck_priority_app': v_prio.get(), 'duck_target_app': v_target.get(), 'duck_threshold': v_thresh.get(), 'duck_dim_level': v_dim.get(), 'duck_attack': v_attack.get(), 'duck_release': v_release.get()})

        mark_unsaved(); win.destroy()

    tb.Button(win, text=d['saved'], command=save_duck, bootstyle='success').pack(pady=20)

# ==========================================
# TEMA / IDIOMA
# ==========================================


def update_x_buttons_color():
    img = create_x_icon('white' if config_data['theme'] == 'dark' else 'black')

    bg = '#222222' if config_data['theme'] == 'dark' else '#ffffff'

    for btn in x_buttons_refs:

        try: btn.config(image=img, bg=bg); btn.image = img

        except: pass


def toggle_theme_update():
    config_data.update({'theme': 'light' if config_data['theme'] == 'dark' else 'dark'})

    tb.Style(theme='darkly' if config_data['theme'] == 'dark' else 'flatly')

    ui_queue.put(('update_text', None))

    ui_queue.put(('refresh_icons_all', None))


def toggle_mono_icons():
    mark_unsaved()

    ui_queue.put(('refresh_icons_all', None))


def on_language_change(event):
    config_data['language'] = var_lang.get()

    mark_unsaved()

    ui_queue.put(('update_text', None))

# ==========================================
# ASIGNACIÓN DE TECLAS
# ==========================================


def listen_key(key_id, btn_widget, process_idx):
    global is_assigning_key

    ev = keyboard.read_event(suppress=True)

    if ev.event_type == 'down':

        k = ev.name

        if process_idx is not None:

            process_controls[process_idx]['key'] = config_data['processes'][process_idx]['key'] = k

            ui_queue.put(('btn', (btn_widget, get_key_display(k))))

        else:

            if k.lower() in ('volume up', 'subir volumen'): k = 'volume up'

            if k.lower() in ('volume down', 'bajar volumen'): k = 'volume down'

            config_data['keys'][key_id] = k

            ui_queue.put(('update_text', None))

        is_assigning_key = False

        ui_queue.put(('rehook', None)); ui_queue.put(('mark_unsaved', None))

        time.sleep(0.3)


def start_assign_key(key_id, btn_widget, process_idx=None):
    global is_assigning_key

    is_assigning_key = True; keyboard.unhook_all()
    try:

        btn_widget.config(text=LANG[config_data['language']]['waiting'], style='warning.TButton')

    except: pass

    threading.Thread(target=listen_key, args=(key_id, btn_widget, process_idx), daemon=True).start()

# ==========================================
# MEZCLADOR (filas de procesos)
# ==========================================


def get_sys_procs():
    try:

        comtypes.CoInitialize()

        names = []

        for x in collect_all_sessions():
            try:
                dn = getattr(x, 'DisplayName', '') or ''
                if x.Process:
                    try:
                        pn = x.Process.name()
                        if pn:
                            names.append(pn)
                    except Exception:
                        pass

                    if dn:
                        names.append(str(dn))

                else:
                    if dn:
                        names.append(str(dn))
            except Exception:
                continue

        return sorted(set(names))

    except Exception:

        return []


def rearrange_process_grid():
    for i, p in enumerate(process_controls):

        p['frame'].grid_forget(); p['frame'].grid(row=i % 7, column=i // 7, padx=10, pady=5, sticky='ew')


def update_row_icon(idx, name):
    r_icon = get_real_icon(name, size=(24, 24))

    if r_icon:

        process_controls[idx]['icon_lbl'].config(image=r_icon); process_controls[idx]['icon_lbl'].image = r_icon

    else:

        img = ImageTk.PhotoImage(Image.new('RGBA', (24, 24), (0, 0, 0, 0)))

        process_controls[idx]['icon_lbl'].config(image=img); process_controls[idx]['icon_lbl'].image = img


def add_row_ui(name=None, key=None):
    bg = '#222222' if config_data['theme'] == 'dark' else '#ffffff'

    f = tk.Frame(scroll_inner, bg=bg)

    # Icono
    lbl_icon = tk.Label(f, bg=bg, cursor='hand2')

    lbl_icon.pack(side=LEFT, padx=(5, 5))

    ToolTip(lbl_icon, 'tt_icon_change')

    # Selector de proceso
    vals = get_sys_procs()

    if name and name not in vals: vals.append(name)

    cb = ttk.Combobox(f, values=sorted(vals), font=('Segoe UI', 9), width=18)

    cb.pack(side=LEFT, padx=(0, 5))

    if name: cb.set(name)

    def on_icon_left_click(e):

        idx = next((i for i, pc in enumerate(process_controls) if pc['frame'] == f), -1)

        if idx != -1:

            sel = cb.get()

            if sel: open_icon_chooser(sel)

    def on_icon_right_click(e):

        idx = next((i for i, pc in enumerate(process_controls) if pc['frame'] == f), -1)

        if idx != -1:

            sel = cb.get()

            if not sel: return

            clean_name = sel.lower().replace('.exe', '')

            save_path = os.path.join(ICONS_DIR, f'{clean_name}.png')
            if os.path.exists(save_path):
                try:

                    os.remove(save_path)

                except: pass

            downloading_icons.discard(clean_name)

            update_row_icon(idx, sel)

    lbl_icon.bind('<Button-1>', on_icon_left_click)

    lbl_icon.bind('<Button-3>', on_icon_right_click)

    def on_combo_select(e):

        mark_unsaved()

        idx = next((i for i, pc in enumerate(process_controls) if pc['frame'] == f), -1)

        if idx != -1:

            sel = cb.get()

            config_data['processes'][idx]['name'] = sel

            update_row_icon(idx, sel)

            if script_active and sel: ui_queue.put(('set_proc', sel))

    cb.bind('<<ComboboxSelected>>', on_combo_select)

    # Botón de tecla
    idx = len(process_controls)

    btn = ttk.Button(f, text=get_key_display(key) if key else LANG[config_data['language']]['assign'], style='Contrast.TButton')

    btn.config(command=lambda i=idx, b=btn: start_assign_key(None, b, i))

    btn.pack(side=LEFT, padx=(0, 5))

    # Botón X (quitar tecla)
    btn_x = tk.Label(f, cursor='hand2', bg=bg); btn_x.pack(side=LEFT)

    btn_x.bind('<Button-1>', lambda e, i=idx: (process_controls[i].update({'key': None}), config_data['processes'][i].update({'key': None}), process_controls[i]['btn'].config(text=LANG[config_data['language']]['assign']), mark_unsaved(), register_hotkeys()))

    x_buttons_refs.append(btn_x)

    process_controls.append({'frame': f, 'cb': cb, 'btn': btn, 'key': key, 'name': name, 'icon_lbl': lbl_icon})

    update_row_icon(idx, name)

    if len(config_data['processes']) <= idx: config_data['processes'].append({'name': name, 'key': key}); mark_unsaved()

    rearrange_process_grid(); update_x_buttons_color()


def rem_row_ui():
    if process_controls:

        p = process_controls.pop(); config_data['processes'].pop(); p['frame'].destroy(); x_buttons_refs.pop()

        rearrange_process_grid(); mark_unsaved(); register_hotkeys()


def refresh_proc_list():
    vals = get_sys_procs()

    for p in process_controls:

        curr = p['cb'].get()

        nv = sorted(list(set(vals + ([curr] if curr else []))))

        p['cb'].config(values=nv)

    register_hotkeys()

# ==========================================
# BUCLE DE UI (procesa la cola)
# ==========================================


def ui_loop():
    global active_process

    pending_osd = {}
    try:

        for _ in range(10):

            msg, data = ui_queue.get_nowait()

            if msg == 'osd': pending_osd[data[0]] = data

            elif msg == 'toggle': perform_toggle()

            elif msg == 'set_proc':

                active_process = data

                lbl_status.config(text=f'Activo: {data}', bootstyle=PRIMARY)

                if tray_icon: tray_icon.icon = create_tray_image()

                osd.show(data, -1); audio_command_queue.put(('get_vol', data))

            elif msg == 'status': lbl_status.config(text=data[0], bootstyle=data[1])

            elif msg == 'btn': data[0].config(text=data[1], style='Contrast.TButton')

            elif msg == 'rehook': register_hotkeys()

            elif msg == 'update_text': update_ui_text_now()

            elif msg == 'mark_unsaved': mark_unsaved()

            elif msg == 'update_tray' and tray_icon: tray_icon.icon = create_tray_image()

            elif msg == 'refresh_icons_all':

                for idx, p in enumerate(process_controls): update_row_icon(idx, p['name'])

            elif msg == 'refresh_icons':

                proc_name = data

                if osd.winfo_ismapped() and getattr(osd, 'current_proc_display', None) == proc_name:

                    r_icon = get_real_icon(proc_name)

                    if r_icon and osd.icon_canvas_id:

                        osd.canvas.itemconfig(osd.icon_canvas_id, image=r_icon)

                        osd.current_icon_img = r_icon

                for idx, p in enumerate(process_controls):

                    if p['name'] == proc_name: update_row_icon(idx, proc_name)

    except: pass

    if pending_osd: osd.show(*pending_osd[list(pending_osd.keys())[-1]])

    root.after(30, ui_loop)


def update_ui_text_now():
    d = LANG.get(config_data.get('language', 'es'), LANG['es'])

    root.title(d['title']); lbl_title.config(text=d['title'])

    lf_glob.config(text=d['global']); lf_mix.config(text=d['mixer'])

    btn_add.config(text=d['add']); btn_rem.config(text=d['rem']); btn_ref.config(text=d['refresh'])

    btn_save.config(text=d['unsaved'] if unsaved_changes else d['saved'], bootstyle=DANGER if unsaved_changes else SUCCESS)

    # Checkbuttons
    chk_win.config(text=d['opt_win']); chk_min.config(text=d['opt_min_close']); chk_start.config(text=d['opt_start_min'])

    chk_osd.config(text=d['opt_show_osd']); chk_sync.config(text=d['opt_sync_color'])

    chk_suppress.config(text=d['opt_suppress']); chk_mono.config(text=d['opt_mono_icons'])

    lbl_osd_pos.config(text=d['osd_pos']); lbl_osd_opac.config(text=d['osd_opac']); lbl_osd_time.config(text=d['osd_time'])

    # Ducking (el botón de config puede no existir)
    b = globals().get('btn_duck_cfg')
    if b:
        try:
            b.config(text=d.get('duck_btn', 'Duck'))
        except Exception:
            pass
    try:
        chk_duck_main.config(text=d.get('duck_quick', 'Duck'))
    except Exception:
        pass

    btn_reset.config(text=d['reset_col'])

    lbl_fg_txt.config(text=d['col_fg']); lbl_bg_txt.config(text=d['col_bg']); lbl_win_txt.config(text=d['col_win'])

    lbl_status.config(text=d['enabled'] if script_active else d['disabled'], bootstyle=SUCCESS if script_active else DANGER)

    for lbl, k_id in label_refs:

        map_ = {'toggle_script': 'toggle', 'focus_mode': 'focus', 'volume_up': 'vol_up', 'volume_down': 'vol_down', 'next_track': 'next', 'prev_track': 'prev', 'play_pause': 'play'}

        if k_id in map_: lbl.config(text=d[map_[k_id]])

    for btn, k_id in key_btn_refs:

        val = config_data['keys'].get(k_id)

        btn.config(text=get_key_display(val) if val else d['assign'])

    for p in process_controls: p['btn'].config(text=get_key_display(p['key']) if p['key'] else d['assign'])

    try:

        notebook.tab(0, text=d.get('tab_controls', 'Controles'))

        notebook.tab(1, text=d.get('tab_appearance', 'Apariencia'))

        notebook.tab(2, text=d.get('tab_ducking', 'Ducking'))

        notebook.tab(3, text=d.get('tab_system', 'Sistema'))

    except: pass

    # Colores de los widgets tk "clásicos" según el tema
    bg, fg = ('#222222', 'white') if config_data['theme'] == 'dark' else ('#ffffff', 'black')

    for frame in (tab_controls, tab_appearance, tab_ducking, tab_system):

        for child in frame.winfo_children():
            try:

                if isinstance(child, tk.Frame): child.config(bg=bg)

            except: pass

            for sub in child.winfo_children():
                try:

                    if isinstance(sub, tk.Label) and sub.cget('cursor') != 'hand2' and not getattr(sub, 'image', None):

                        sub.config(bg=bg, fg=fg)

                except: pass

    for p in process_controls: p['icon_lbl'].config(bg=bg)

    update_x_buttons_color()

# ==========================================
# CONFIGURACIÓN (guardar / cargar)
# ==========================================


def save_config():
    for i, p in enumerate(process_controls): config_data['processes'][i]['name'] = p['cb'].get()

    config_data.update({

        'language': var_lang.get(), 'start_with_windows': var_start_win.get(), 'minimize_on_close': var_min_close.get(),

        'start_minimized': var_start_min.get(), 'show_osd': var_show_osd.get(), 'sync_windows_color': var_sync_color.get(),

        'ducking_enabled': var_ducking_enabled.get(), 'suppress_keys': var_suppress_keys.get(),

        'osd_position': var_osd_pos.get(), 'osd_opacity': var_osd_opac.get(), 'osd_timeout': var_osd_time.get(),

        'mono_icons': var_mono_icons.get()

    })
    try:

        with open(CONFIG_FILE, 'w') as f: json.dump(config_data, f)

        mark_saved(); osd.update_appearance(); register_hotkeys()

        key_path = 'Software\\Microsoft\\Windows\\CurrentVersion\\Run'

        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)

        exe_path = sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(sys.argv[0])

        if var_start_win.get(): winreg.SetValueEx(key, 'Echoz', 0, winreg.REG_SZ, f'"{exe_path}"')

        else:
            try:
                winreg.DeleteValue(key, 'Echoz')

            except: pass

    except: pass


def load_config():
    if os.path.exists(CONFIG_FILE):
        try:

            with open(CONFIG_FILE, 'r') as f: config_data.update(json.load(f))

            var_lang.set(config_data.get('language', 'es')); var_start_win.set(config_data.get('start_with_windows', False))

            var_min_close.set(config_data.get('minimize_on_close', False)); var_start_min.set(config_data.get('start_minimized', False))

            var_show_osd.set(config_data.get('show_osd', True)); var_sync_color.set(config_data.get('sync_windows_color', False))

            var_ducking_enabled.set(config_data.get('ducking_enabled', False))
            var_duck_priority_app.set(config_data.get('duck_priority_app', ''))
            var_duck_target_app.set(config_data.get('duck_target_app', ''))
            var_duck_threshold.set(config_data.get('duck_threshold', 0.05))
            var_duck_dim_level.set(config_data.get('duck_dim_level', 0.3))
            var_duck_attack.set(config_data.get('duck_attack', 0.2))
            var_duck_release.set(config_data.get('duck_release', 1.5))
            var_suppress_keys.set(config_data.get('suppress_keys', False))

            var_osd_pos.set(config_data.get('osd_position', 'Bottom'))

            var_osd_opac.set(config_data.get('osd_opacity', 1.0)); var_osd_time.set(config_data.get('osd_timeout', 1.8))

            var_mono_icons.set(config_data.get('mono_icons', False))

            # Tema

            tb.Style(theme='darkly' if config_data.get('theme', 'dark') == 'dark' else 'flatly')

            config_data['processes'] = []

            for p in json.load(open(CONFIG_FILE)).get('processes', []): add_row_ui(p['name'], p['key'])

            mark_saved()

        except: pass

    register_hotkeys()

    if var_start_min.get(): root.withdraw()

# ==========================================
# BANDEJA DEL SISTEMA
# ==========================================


def create_tray_image():
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0)); draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((0, 0, 64, 64), radius=15, fill=(30, 30, 30, 255))

    if not script_active:

        draw.rectangle((18, 15, 26, 49), fill='#e74c3c'); draw.rectangle((38, 15, 46, 49), fill='#e74c3c')

    elif focus_mode_active:

        draw.ellipse((8, 18, 56, 46), fill='#8e44ad'); draw.ellipse((22, 22, 42, 42), fill='white'); draw.ellipse((28, 28, 36, 36), fill='#2c3e50')

    elif active_process:

        f1, f2 = (ImageFont.truetype('arialbd.ttf', s) for s in (26, 18)) if os.name == 'nt' else (ImageFont.load_default(), ImageFont.load_default())

        draw.text((32, 20), f'{last_known_volume}', font=f1, fill='#3498db', anchor='mm')

        draw.text((32, 48), active_process[:3].upper(), font=f2, fill='white', anchor='mm')

        draw.ellipse((50, 50, 60, 60), fill='#2ecc71', outline='#202020', width=2)

    else:

        f = ImageFont.truetype('arialbd.ttf', 30) if os.name == 'nt' else ImageFont.load_default()

        draw.text((32, 32), 'ON', font=f, fill='#2ecc71', anchor='mm')

    return img


def create_control_row(parent, key_id, tooltip_key=None):
    bg = '#222222' if config_data['theme'] == 'dark' else '#ffffff'

    frame = tk.Frame(parent, bg=bg); frame.pack(fill=X, pady=5)

    f_left = tk.Frame(frame, bg=bg); f_left.pack(side=LEFT, fill=X)

    lbl = ttk.Label(f_left, text='...', font=('Segoe UI', 10), background=bg); lbl.pack(side=LEFT)

    label_refs.append((lbl, key_id))

    if tooltip_key: add_tooltip(f_left, tooltip_key).pack(side=LEFT, padx=5)

    bx = tk.Label(frame, cursor='hand2', bg=bg); bx.pack(side=RIGHT, padx=5)

    # Botón de asignar tecla
    btn = ttk.Button(frame, style='Contrast.TButton', width=12)

    btn.config(command=lambda btn_ref=btn, k_ref=key_id: start_assign_key(k_ref, btn_ref))

    btn.pack(side=RIGHT, padx=5)

    key_btn_refs.append((btn, key_id))

    # Botón X (quitar tecla)

    bx.bind('<Button-1>', lambda e: (config_data['keys'].update({key_id: None}), ui_queue.put(('update_text', None)), ui_queue.put(('rehook', None)), mark_unsaved())); x_buttons_refs.append(bx)

    return btn


def start_tray():
    global tray_icon

    tray_icon = pystray.Icon('Echoz', create_tray_image(), 'Echoz', pystray.Menu(item('Abrir', lambda: root.deiconify()), item('Salir', lambda: os._exit(0))))

    tray_icon.run()

# ==========================================
# MAIN
# ==========================================

if __name__ == '__main__':
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

    root = tb.Window(themename='darkly'); root.title('Echoz'); root.geometry('1000x900')
    try:
        root.iconbitmap(resource_path('logo.ico'))
    except:
        pass

    # Variables
    var_lang = tk.StringVar(value='es')

    var_start_win, var_min_close, var_start_min = tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar()

    var_show_osd, var_sync_color, var_ducking_enabled, var_suppress_keys = tk.BooleanVar(value=True), tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar()

    var_osd_pos, var_osd_opac, var_osd_time = tk.StringVar(value='Bottom'), tk.DoubleVar(value=1.0), tk.DoubleVar(value=1.8)

    var_mono_icons = tk.BooleanVar(value=False)

    # Ducking
    var_duck_priority_app = tk.StringVar(value=config_data.get('duck_priority_app', ''))
    var_duck_target_app = tk.StringVar(value=config_data.get('duck_target_app', ''))
    var_duck_threshold = tk.DoubleVar(value=config_data.get('duck_threshold', 0.05))
    var_duck_dim_level = tk.DoubleVar(value=config_data.get('duck_dim_level', 0.3))
    var_duck_attack = tk.DoubleVar(value=config_data.get('duck_attack', 0.2))
    var_duck_release = tk.DoubleVar(value=config_data.get('duck_release', 1.5))

    # OSD

    osd = Win11OSD(root)

    # --- CABECERA ---

    f_head = tb.Frame(root); f_head.pack(fill=X, padx=20, pady=(10, 5))

    # Título centrado

    title_frame = tb.Frame(f_head)

    title_frame.pack(side=TOP, fill=X)

    lbl_title = tb.Label(title_frame, text='Echoz', font=('Bahnschrift', 22, 'bold'), bootstyle='info')

    lbl_title.pack(side=TOP, anchor='center')

    # Opciones (arriba a la derecha)

    f_opts = tb.Frame(f_head); f_opts.place(relx=1.0, rely=0.0, anchor='ne')

    tb.Button(f_opts, text='?', bootstyle='info-outline', command=show_help, width=3).pack(side=LEFT, padx=2)

    tb.Button(f_opts, text='☀️', bootstyle='secondary-outline', command=toggle_theme_update, width=3).pack(side=LEFT, padx=2)

    # Idioma

    cb_lang = ttk.Combobox(f_opts, textvariable=var_lang, values=['es', 'en', 'fr', 'it', 'ru'], width=4, state='readonly')

    cb_lang.bind('<<ComboboxSelected>>', on_language_change)

    cb_lang.pack(side=LEFT, padx=2)

    # --- CUERPO ---

    body = tb.Frame(root); body.pack(fill=BOTH, expand=True, padx=20, pady=10)

    # ==========================================
    # PANEL IZQUIERDO: AJUSTES GLOBALES
    # ==========================================

    lf_glob = ttk.LabelFrame(body, text='Ajustes Globales', style='Card.TLabelframe'); lf_glob.pack(side=LEFT, fill=Y, padx=(0, 20), ipadx=5, ipady=5)

    notebook = ttk.Notebook(lf_glob); notebook.pack(fill=BOTH, expand=True, padx=5, pady=5)

    # --- Pestaña: Controles ---

    tab_controls = tb.Frame(notebook); notebook.add(tab_controls, text='Controles')

    create_control_row(tab_controls, 'toggle_script')

    create_control_row(tab_controls, 'focus_mode', 'tt_focus')

    # Bloquear función original

    f_sup = tk.Frame(tab_controls); f_sup.pack(fill=X, pady=15)

    chk_suppress = tb.Checkbutton(f_sup, variable=var_suppress_keys, bootstyle='round-toggle', command=mark_unsaved); chk_suppress.pack(side=LEFT, anchor='w')

    add_tooltip(f_sup, 'tt_suppress').pack(side=LEFT, padx=5)

    # Separador

    tb.Separator(tab_controls).pack(fill=X, pady=10)

    # Rejilla de botones de volumen / media

    def grid_btn(p, k, r, c):
        f = tk.Frame(p); f.grid(row=r, column=c, sticky='ew', padx=5, pady=5); p.columnconfigure(c, weight=1)

        l = ttk.Label(f, text='...'); l.pack(side=TOP, anchor='w', pady=(0, 2)); label_refs.append((l, k))

        fi = tk.Frame(f); fi.pack(side=TOP, fill=X)

        b = ttk.Button(fi, style='Contrast.TButton')

        b.config(command=lambda btn_ref=b, k_ref=k: start_assign_key(k_ref, btn_ref))

        b.pack(side=LEFT, fill=X, expand=True)

        key_btn_refs.append((b, k))

        bx = tk.Label(fi, cursor='hand2'); bx.pack(side=RIGHT, padx=5); bx.bind('<Button-1>', lambda e: (config_data['keys'].update({k: None}), ui_queue.put(('update_text', None)), mark_unsaved())); x_buttons_refs.append(bx)

    f_vol = tb.Frame(tab_controls); f_vol.pack(fill=X); grid_btn(f_vol, 'volume_up', 0, 0); grid_btn(f_vol, 'volume_down', 0, 1)

    f_med = tb.Frame(tab_controls); f_med.pack(fill=X, pady=5); grid_btn(f_med, 'prev_track', 0, 0); grid_btn(f_med, 'play_pause', 0, 1); grid_btn(f_med, 'next_track', 0, 2)

    # --- Pestaña: Apariencia ---

    tab_appearance = tb.Frame(notebook); notebook.add(tab_appearance, text='Apariencia')

    chk_osd = tb.Checkbutton(tab_appearance, variable=var_show_osd, bootstyle='round-toggle', command=mark_unsaved); chk_osd.pack(side=TOP, anchor='w', pady=10)

    # Colores

    f_col = tk.Frame(tab_appearance); f_col.pack(fill=X, pady=5)

    # Barra

    fc_fg = tk.Frame(f_col); fc_fg.pack(side=LEFT, padx=(0, 10))

    lbl_fg_txt = ttk.Label(fc_fg, text='Barra', font=('Segoe UI', 8)); lbl_fg_txt.pack(side=LEFT, padx=(0, 2))

    btn_fg_swatch = tk.Button(fc_fg, text='', command=pick_fg_color, relief='solid', width=3); btn_fg_swatch.pack(side=LEFT)

    # Fondo

    fc_bg = tk.Frame(f_col); fc_bg.pack(side=LEFT, padx=(0, 10))

    lbl_bg_txt = ttk.Label(fc_bg, text='Fondo', font=('Segoe UI', 8)); lbl_bg_txt.pack(side=LEFT, padx=(0, 2))

    btn_bg_swatch = tk.Button(fc_bg, text='', command=pick_bg_color, relief='solid', width=3); btn_bg_swatch.pack(side=LEFT)

    # Caja

    fc_win = tk.Frame(f_col); fc_win.pack(side=LEFT, padx=(0, 10))

    lbl_win_txt = ttk.Label(fc_win, text='Caja', font=('Segoe UI', 8)); lbl_win_txt.pack(side=LEFT, padx=(0, 2))

    btn_win_swatch = tk.Button(fc_win, text='', command=pick_win_color, relief='solid', width=3); btn_win_swatch.pack(side=LEFT)

    # Sincronizar / restablecer

    f_opts_col = tb.Frame(tab_appearance); f_opts_col.pack(fill=X, pady=(10, 10))

    chk_sync = tb.Checkbutton(f_opts_col, variable=var_sync_color, bootstyle='round-toggle', command=toggle_sync_color)

    chk_sync.pack(side=LEFT, anchor='w')

    btn_reset = tb.Button(f_opts_col, text='↺', bootstyle='secondary-outline', command=reset_colors, width=3); btn_reset.pack(side=RIGHT)

    # Separador

    tb.Separator(tab_appearance).pack(fill=X, pady=5)

    # Iconos monocromáticos

    f_mono = tk.Frame(tab_appearance); f_mono.pack(fill=X, pady=(0, 10))

    chk_mono = tb.Checkbutton(f_mono, variable=var_mono_icons, bootstyle='round-toggle', command=toggle_mono_icons)

    chk_mono.pack(side=LEFT, anchor='w')

    add_tooltip(f_mono, 'tt_mono').pack(side=LEFT, padx=5)

    # Posición / opacidad / tiempo del OSD

    lbl_osd_pos = tk.Label(tab_appearance, text='Posición OSD'); lbl_osd_pos.pack(anchor='w', pady=(5, 0))

    cb_osd_pos = ttk.Combobox(tab_appearance, textvariable=var_osd_pos, values=['Top', 'Center', 'Bottom'], state='readonly')

    cb_osd_pos.pack(fill=X, pady=(0, 10)); cb_osd_pos.bind('<<ComboboxSelected>>', lambda e: mark_unsaved())

    lbl_osd_opac = tk.Label(tab_appearance, text='Opacidad OSD'); lbl_osd_opac.pack(anchor='w')

    tb.Scale(tab_appearance, variable=var_osd_opac, from_=0.1, to=1.0, command=lambda e: mark_unsaved()).pack(fill=X, pady=(0, 10))

    lbl_osd_time = tk.Label(tab_appearance, text='Tiempo en pantalla (s)'); lbl_osd_time.pack(anchor='w')

    tb.Scale(tab_appearance, variable=var_osd_time, from_=1.0, to=5.0, command=lambda e: mark_unsaved()).pack(fill=X, pady=(0, 10))

    # --- Pestaña: Ducking ---

    tab_ducking = tb.Frame(notebook); notebook.add(tab_ducking, text='Ducking')

    f_dk = tb.Frame(tab_ducking); f_dk.pack(fill=BOTH, expand=True, padx=10, pady=10)

    duck_values = get_sys_procs()
    duck_mark_last_ts = [0.0]

    def duck_update_config(live_mark_unsaved=False):
        config_data.update({
            'duck_priority_app': var_duck_priority_app.get(),
            'duck_target_app': var_duck_target_app.get(),
            'duck_threshold': float(var_duck_threshold.get()),
            'duck_dim_level': float(var_duck_dim_level.get()),
            'duck_attack': float(var_duck_attack.get()),
            'duck_release': float(var_duck_release.get()),
        })
        if live_mark_unsaved:
            now = time.time()
            if now - duck_mark_last_ts[0] > 0.6:
                mark_unsaved()
                duck_mark_last_ts[0] = now

    def set_duck_controls_state():
        enabled = bool(var_ducking_enabled.get())
        state_cb = 'readonly' if enabled else 'disabled'
        state_other = NORMAL if enabled else DISABLED
        try:
            cb_prio.config(state=state_cb)
            cb_target.config(state=state_cb)
        except Exception:
            pass
        try:
            s_thresh.config(state=state_other)
            s_dim.config(state=state_other)
            s_attack.config(state=state_other)
            s_release.config(state=state_other)
        except Exception:
            return

    def on_duck_toggle():
        config_data['ducking_enabled'] = bool(var_ducking_enabled.get())
        mark_unsaved()
        set_duck_controls_state()
        ui_queue.put(('update_tray', None))

    # Activar ducking
    chk_duck_main = tb.Checkbutton(f_dk, variable=var_ducking_enabled, bootstyle='round-toggle', command=on_duck_toggle)
    chk_duck_main.pack(side=TOP, anchor='w')
    add_tooltip(f_dk, 'tt_ducking').pack(side=TOP, anchor='w', padx=5, pady=(2, 10))

    # Apps
    apps_row = tb.Frame(f_dk); apps_row.pack(side=TOP, fill=X, pady=5)
    tb.Label(apps_row, text='Voz (Voice):').pack(side=LEFT, padx=(0, 8))
    cb_prio = ttk.Combobox(apps_row, values=sorted(duck_values), textvariable=var_duck_priority_app, state='readonly', width=20)
    cb_prio.pack(side=LEFT, padx=(0, 16))
    tb.Label(apps_row, text='Música (Target):').pack(side=LEFT, padx=(0, 8))
    cb_target = ttk.Combobox(apps_row, values=sorted(duck_values), textvariable=var_duck_target_app, state='readonly', width=20)
    cb_target.pack(side=LEFT)

    def on_apps_change(_=None):
        duck_update_config(live_mark_unsaved=True)

    cb_prio.bind('<<ComboboxSelected>>', on_apps_change)
    cb_target.bind('<<ComboboxSelected>>', on_apps_change)

    # Sliders
    sliders = tb.Frame(f_dk); sliders.pack(side=TOP, fill=X, pady=10)

    tb.Label(sliders, text='Sensibilidad (threshold)').pack(anchor='w')
    s_thresh = tb.Scale(sliders, variable=var_duck_threshold, from_=0.01, to=0.5, command=lambda e: duck_update_config(live_mark_unsaved=True))
    s_thresh.pack(fill=X, pady=6)

    tb.Label(sliders, text='Reducción (dim level)').pack(anchor='w')
    s_dim = tb.Scale(sliders, variable=var_duck_dim_level, from_=0.0, to=1.0, command=lambda e: duck_update_config(live_mark_unsaved=True))
    s_dim.pack(fill=X, pady=6)

    tb.Label(sliders, text='Ataque (attack) en segundos').pack(anchor='w')
    s_attack = tb.Scale(sliders, variable=var_duck_attack, from_=0.05, to=1.0, command=lambda e: duck_update_config(live_mark_unsaved=True))
    s_attack.pack(fill=X, pady=6)

    tb.Label(sliders, text='Recuperación (release) en segundos').pack(anchor='w')
    s_release = tb.Scale(sliders, variable=var_duck_release, from_=0.5, to=5.0, command=lambda e: duck_update_config(live_mark_unsaved=True))
    s_release.pack(fill=X, pady=6)

    # Estado inicial
    duck_update_config(live_mark_unsaved=False)
    set_duck_controls_state()

    # --- Pestaña: Sistema ---

    tab_system = tb.Frame(notebook); notebook.add(tab_system, text='Sistema')

    chk_win = tb.Checkbutton(tab_system, variable=var_start_win, bootstyle='round-toggle', command=mark_unsaved); chk_win.pack(anchor='w', pady=5)

    chk_min = tb.Checkbutton(tab_system, variable=var_min_close, bootstyle='round-toggle', command=mark_unsaved); chk_min.pack(anchor='w', pady=5)

    chk_start = tb.Checkbutton(tab_system, variable=var_start_min, bootstyle='round-toggle', command=mark_unsaved); chk_start.pack(anchor='w', pady=5)

    # Guardar

    btn_save = tb.Button(lf_glob, text='Guardar', bootstyle=SUCCESS, command=save_config); btn_save.pack(fill=X, padx=10, pady=10)

    # ==========================================
    # PANEL DERECHO: MEZCLADOR
    # ==========================================

    lf_mix = ttk.LabelFrame(body, text='Mezclador', style='Card.TLabelframe'); lf_mix.pack(side=LEFT, fill=BOTH, expand=True, ipadx=5, ipady=5)

    right_inner = tb.Frame(lf_mix); right_inner.pack(fill=BOTH, expand=True, padx=10, pady=5)

    # Acciones

    f_acts = tb.Frame(right_inner); f_acts.pack(fill=X, pady=(0, 10))

    btn_add = tb.Button(f_acts, text='+', bootstyle=PRIMARY, command=add_row_ui, width=15); btn_add.pack(side=LEFT, padx=5, fill=X, expand=True)

    btn_rem = tb.Button(f_acts, text='-', bootstyle=WARNING, command=rem_row_ui, width=15); btn_rem.pack(side=LEFT, padx=5, fill=X, expand=True)

    btn_ref = tb.Button(f_acts, text='Ref', bootstyle=INFO, command=refresh_proc_list, width=12); btn_ref.pack(side=RIGHT)

    # Lista con scroll

    container_scroll = tb.Frame(right_inner)

    container_scroll.pack(fill=BOTH, expand=True)

    canv = tk.Canvas(container_scroll, highlightthickness=0)

    scroll_y = ttk.Scrollbar(container_scroll, orient='vertical', command=canv.yview)

    scroll_x = ttk.Scrollbar(container_scroll, orient='horizontal', command=canv.xview)

    scroll_inner = tb.Frame(canv)

    scroll_inner.bind('<Configure>', lambda e: canv.configure(scrollregion=canv.bbox('all')))

    canv.create_window((0, 0), window=scroll_inner, anchor='nw')

    canv.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    scroll_y.pack(side=RIGHT, fill=Y)

    scroll_x.pack(side=BOTTOM, fill=X)

    canv.pack(side=LEFT, fill=BOTH, expand=True)

    # ==========================================
    # PIE: ESTADO
    # ==========================================

    footer_frame = tb.Frame(root, padding=(10, 10))

    footer_frame.pack(fill=X)

    lbl_status = tb.Label(footer_frame, text='...', font=('Segoe UI', 14, 'bold'), anchor='center')

    lbl_status.pack(fill=X)

    # Hilos

    threading.Thread(target=audio_worker, daemon=True).start()

    threading.Thread(target=ducking_worker, daemon=True).start()

    threading.Thread(target=start_ll_hook, daemon=True).start()

    threading.Thread(target=start_tray, daemon=True).start()

    # Carga inicial

    load_config()

    btn_fg_swatch.config(bg=config_data.get('osd_fg_color', '#2ecc71')); btn_bg_swatch.config(bg=config_data.get('osd_bg_color', '#454545')); btn_win_swatch.config(bg=config_data.get('osd_win_color', '#202020'))

    osd.update_appearance(); ui_loop(); update_ui_text_now()

    # Cerrar

    root.protocol('WM_DELETE_WINDOW', lambda: root.withdraw() if var_min_close.get() else (root.destroy(), os._exit(0)))

    root.mainloop()
