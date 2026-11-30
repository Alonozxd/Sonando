#Imports

import asyncio #permite esperar las respuestas de windows
import threading #permite hacer dos cosas a la vez
import ctypes #Deja usar funciondes de windows
import ctypes.wintypes as wintypes #tipos de datos de windows
import io #Convierte bytes de la cartula en algo que Pillow puede puede abrir como imagen
import os #maneja rutas y carpetas , arma la ruta del archivo de configuracion
import json #Guarda y lee el atajo configurado en el archivo jason
import queue #Una fila de mensajes entre hilos
import subprocess #Ejecuta comandos de Windows , se usa para cerrar la app de musica con taskkill
import time #Mide el tiempo para que avance la barra de progreso
import re #Busca el codigo del album o playlist dentro del link
import html #Limpia los textos que vienen de paginas web
import urllib.request #Se conecta a internet para pedir el nombre y la caratula de un album
import urllib.parse #Arma las direcciones de esas consultas
import tkinter as tk #Crea la ventana
import tkinter.font as tkfont #Mide cuanto ocupa un texto cortado
from datetime import datetime, timezone #Calcula en que segundo va la cancion

import pystray #Icono junto al reloj de windows
from PIL import Image, ImageTk, ImageDraw, ImageOps #Caratulas, bordes redondeados y logo
from pycaw.pycaw import AudioUtilities #Volumen de cada aplicacion

from winsdk.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Estado,
) #Sesion multimedia de windows: que esta sonando y como controlarlo
from winsdk.windows.storage.streams import Buffer, DataReader, InputStreamOptions #Lee la caratula


#Variables glovales

#--- Archivos y configuracion
CARPETA_DATOS = os.path.join(os.environ.get("APPDATA", "."), "Sonando")
CARPETA_ANTIGUA = os.path.join(os.environ.get("APPDATA", "."), "SpotifyWidget")
RUTA_CONFIG = os.path.join(CARPETA_DATOS, "config.json")
CARPETA_PORTADAS = os.path.join(CARPETA_DATOS, "portadas")
CONFIG_DEFECTO = {"mods": 0x0002 | 0x0001, "vk": 0x53, "texto": "Ctrl + Alt + S",
                  "albumes": [], "avisos": True}

#--- Atajos de teclado (0x0002 = Ctrl, 0x0001 = Alt, 0x41 = A, 0x44 = D)
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_NOREPEAT = 0x4000
ATAJOS_FIJOS = {
    2: (0x0002 | 0x0001, 0x41, "prev"),
    3: (0x0002 | 0x0001, 0x44, "next"),
}
MODIFICADORES = {"Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R",
                 "Win_L", "Win_R", "Meta_L", "Meta_R"}

#--- Apps de musica: nombre que se muestra segun el identificador que entrega windows
NOMBRES_APPS = [("spotify", "Spotify"), ("applemusic", "Apple Music"), ("msedge", "Edge"),
                ("chrome", "Chrome"), ("308046b0af4a39cb", "Firefox"), ("firefox", "Firefox"),
                ("opera", "Opera"), ("brave", "Brave"), ("vivaldi", "Vivaldi"), ("vlc", "VLC"),
                ("zunemusic", "Reproductor multimedia"), ("amazon", "Amazon Music"),
                ("deezer", "Deezer"), ("tidal", "Tidal")]
CLASES_NAVEGADOR = {"Chrome_WidgetWin_1", "MozillaWindowClass"}
UIA_TIPO_PESTANA = 50019
UIA_TIPO_DOCUMENTO = 50030
IDS_NAVEGADORES = ("chrome", "msedge", "308046b0af4a39cb", "firefox", "opera", "brave", "vivaldi")
NAVEGADORES = {"chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe", "vivaldi.exe"}
ALIAS_PROCESOS = {"308046b0af4a39cb": "firefox"}

#--- Tamaños y posiciones del widget normal
ANCHO, ALTO = 390, 162
TAM_PORTADA = 96
MARGEN = (ALTO - TAM_PORTADA) // 2
TEXTO_X = MARGEN + TAM_PORTADA + 16
TEXTO_ANCHO = ANCHO - TEXTO_X - 22
APP_Y = 14
TITULO_Y = 32
ARTISTA_Y = 52
PROGRESO_Y = 72
BOTONES_Y = 104
VOLUMEN_Y = 140
PROG_X1 = TEXTO_X + 34
PROG_X2 = ANCHO - 54
BARRA_X1 = TEXTO_X + 24
BARRA_X2 = ANCHO - 46
CENTRO = TEXTO_X + (ANCHO - 20 - TEXTO_X) / 2
PASO = 50
SEPARACION_BORDE = 12

#--- Tamaño del aviso de cancion nueva
AVISO_ANCHO, AVISO_ALTO = 270, 64
TAM_AVISO = 44

#--- Colores
TRANSPARENTE = "#010101"
FONDO_BASE = "#181818"
FONDO_HOVER = "#2a2a2a"
VERDE = "#1DB954"
GRIS = "#888888"

#--- Panel de albumes y playlists
TAM_MINI = 38
PANEL_CAB = 36
PANEL_FILA = 50
PANEL_PIE = 50
PANEL_MAX = 5
TEXTO_GUIA = "Pega un link de Spotify o YouTube Music…"
NOMBRE_SERVICIO = {"spotify": "Spotify", "youtube": "YouTube Music"}
COLOR_SERVICIO = {"spotify": "#1DB954", "youtube": "#FF4E45"}

#--- Estado del programa (estas cambian mientras funciona)
loop = asyncio.new_event_loop()
eventos = queue.Queue()
manager = None
app_actual = ""
ultima_clave = None
lecturas_portada = 0
sesiones_audio = []
config = {}
animando = False
visible = True
hay_musica = False
pendiente = None
ticks = 0

#--- Estado del volumen
arrastrando_volumen = False
silenciado = False
volumen_actual = 0.0
ultimo_volumen = None
cursor_en_barra = False

#--- Estado de lo que se muestra
ultima_portada = 0
ultimo_texto = None
ultima_app = None
aleatorio_soportado = False
ultimo_aleatorio = None
color_aleatorio = GRIS

#--- Estado de la barra de progreso
prog_base = 0.0
prog_momento = 0.0
prog_duracion = 0.0
prog_sonando = False
prog_salta = False
ultimo_progreso = None

#--- Estado del titulo que se desplaza
marq_x = 0
marq_dir = -1
marq_pausa = 0
marq_largo = 0

#--- Estado del aviso, el panel y las imagenes guardadas
aviso = None
aviso_turno = 0
panel = None
panel_canvas = None
entrada = None
desplazamiento = 0
fotos_albumes = {}
mascaras = {}
revisados = {}
uia = None


#Funciones

#--- Hilo de fondo: ejecuta las tareas de windows sin congelar la ventana

def ejecutar(coro):
    return asyncio.run_coroutine_threadsafe(coro, loop)


#--- Sesion multimedia: que app suena y que cancion es

#Devuelve un nombre facil de leer para la app (por ejemplo "Spotify" o "Chrome")
def nombre_amigable(id_app):
    clave = id_app.lower()
    for parte, nombre in NOMBRES_APPS:
        if parte in clave:
            return nombre
    base = id_app.split("!")[0]
    if base.lower().endswith(".exe"):
        base = base[:-4]
    return base.split(".")[-1].split("_")[0] or "App"


#Conecta con UI Automation de windows (sirve para leer los nombres de las pestañas del navegador)
def obtener_uia():
    global uia
    if uia is None:
        import comtypes
        import comtypes.client
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen.UIAutomationClient import CUIAutomation, IUIAutomation
        uia = comtypes.client.CreateObject(CUIAutomation, interface=IUIAutomation)
    return uia


#Devuelve los nombres de todas las pestañas abiertas en los navegadores
#(recorre solo la barra del navegador, sin entrar al contenido de las paginas)
def nombres_pestanas():
    automatizacion = obtener_uia()
    recorredor = automatizacion.ControlViewWalker
    nombres = []
    ventana = recorredor.GetFirstChildElement(automatizacion.GetRootElement())
    while ventana:
        if ventana.CurrentClassName in CLASES_NAVEGADOR:
            pendientes = [(ventana, 0)]
            revisados_ventana = 0
            while pendientes and revisados_ventana < 1500:
                elemento, nivel = pendientes.pop()
                revisados_ventana += 1
                tipo = elemento.CurrentControlType
                if tipo == UIA_TIPO_PESTANA:
                    nombres.append(elemento.CurrentName or "")
                    continue
                if tipo == UIA_TIPO_DOCUMENTO or nivel >= 20:
                    continue
                hijo = recorredor.GetFirstChildElement(elemento)
                while hijo:
                    pendientes.append((hijo, nivel + 1))
                    hijo = recorredor.GetNextSiblingElement(hijo)
        ventana = recorredor.GetNextSiblingElement(ventana)
    return nombres


#Deja solo letras y numeros en minuscula, para comparar textos aunque cambien simbolos o espacios
def normalizar(texto):
    return " ".join(re.sub(r"[^\w]+", " ", (texto or "").lower()).split())


#Decide con los nombres de las pestañas si lo que suena es de YouTube Music (True),
#de YouTube normal (False) o si no se puede saber (None)
def segun_pestanas(titulo):
    try:
        nombres = [normalizar(n) for n in nombres_pestanas()]
    except Exception:
        return None
    buscado = normalizar(titulo)[:30]
    con_titulo = [n for n in nombres if buscado and buscado in n]
    if any("youtube music" in n for n in con_titulo):
        return True
    if any("youtube" in n for n in con_titulo):
        return False
    hay_music = any("youtube music" in n for n in nombres)
    hay_youtube = any("youtube" in n and "youtube music" not in n for n in nombres)
    if hay_music and not hay_youtube:
        return True
    if hay_youtube and not hay_music:
        return False
    return None


#Revisa si la caratula es cuadrada (las portadas de musica suelen serlo; las de video no)
async def caratula_cuadrada(info):
    datos = await leer_portada(info)
    if not datos:
        return None
    ancho, alto = Image.open(io.BytesIO(datos)).size
    return abs(ancho / alto - 1) < 0.15


#Lo que suena en un navegador cuenta como musica si:
#1) trae album, o 2) su pestaña es de YouTube Music, o 3) no hay pestaña clara pero la caratula es cuadrada
#Si la respuesta es "no", se vuelve a revisar unas veces (la pestaña tarda un poco en cambiar de nombre)
async def es_musica(s):
    id_app = s.source_app_user_model_id
    if not any(n in id_app.lower() for n in IDS_NAVEGADORES):
        return True
    try:
        info = await s.try_get_media_properties_async()
        if info.album_title:
            return True
        clave = (id_app, info.title, info.artist)
        resultado, momento, intentos = revisados.get(clave, (None, 0, 0))
        if resultado or (intentos >= 5) or (time.monotonic() - momento < 2):
            return bool(resultado)
        decision = segun_pestanas(info.title)
        if decision is None:
            decision = await caratula_cuadrada(info)
        if len(revisados) > 200:
            revisados.clear()
        revisados[clave] = (bool(decision), time.monotonic(), intentos + 1)
        return bool(decision)
    except Exception:
        return False


#Elige la app a seguir: la que esta sonando, y si ninguna suena, la ultima que se uso
async def obtener_sesion():
    global manager, app_actual
    if manager is None:
        manager = await MediaManager.request_async()
    sesiones = [s for s in manager.get_sessions() if await es_musica(s)]
    if not sesiones:
        app_actual = ""
        return None
    sonando = [s for s in sesiones if s.get_playback_info().playback_status == Estado.PLAYING]
    ids_sonando = {s.source_app_user_model_id for s in sonando}
    anterior = next((s for s in sesiones if s.source_app_user_model_id == app_actual), None)
    if anterior is not None and (app_actual in ids_sonando or not sonando):
        elegida = anterior
    elif sonando:
        actual = manager.get_current_session()
        if actual is not None and actual.source_app_user_model_id in ids_sonando:
            elegida = actual
        else:
            elegida = sonando[0]
    else:
        actual = manager.get_current_session()
        ids = {s.source_app_user_model_id for s in sesiones}
        if actual is not None and actual.source_app_user_model_id in ids:
            elegida = actual
        else:
            elegida = sesiones[0]
    app_actual = elegida.source_app_user_model_id
    return elegida


#Lee los bytes de la caratula que entrega windows
async def leer_portada(info):
    if info.thumbnail is None:
        return None
    stream = await info.thumbnail.open_read_async()
    buf = Buffer(stream.size)
    await stream.read_async(buf, buf.capacity, InputStreamOptions.READ_AHEAD)
    reader = DataReader.from_buffer(buf)
    datos = bytearray(buf.length)
    reader.read_bytes(datos)
    return bytes(datos)


#Calcula en que segundo va la cancion y cuanto dura (0 si la app no lo informa)
def posicion_y_duracion(s, estado=None):
    try:
        linea = s.get_timeline_properties()
        duracion = (linea.end_time - linea.start_time).total_seconds()
        if duracion <= 0:
            return 0.0, 0.0
        posicion = linea.position.total_seconds()
        estado = estado or s.get_playback_info()
        if estado.playback_status == Estado.PLAYING:
            try:
                actualizado = linea.last_updated_time
                if actualizado.tzinfo is None:
                    ahora = datetime.now(timezone.utc).replace(tzinfo=None)
                else:
                    ahora = datetime.now(timezone.utc)
                posicion += (ahora - actualizado).total_seconds()
            except Exception:
                pass
        return max(0.0, min(posicion, duracion)), duracion
    except Exception:
        return 0.0, 0.0


#Junta todo lo que se muestra de la cancion actual
async def leer_cancion():
    global ultima_clave, lecturas_portada
    s = await obtener_sesion()
    if s is None:
        ultima_clave = None
        return None
    info = await s.try_get_media_properties_async()
    estado = s.get_playback_info()
    posicion, duracion = posicion_y_duracion(s, estado)
    clave = (s.source_app_user_model_id, info.title, info.artist)
    nueva = clave != ultima_clave
    if nueva:
        ultima_clave = clave
        lecturas_portada = 4
    portada = False
    if lecturas_portada > 0:
        lecturas_portada -= 1
        try:
            portada = await leer_portada(info)
        except Exception:
            portada = None
    return {
        "app": s.source_app_user_model_id,
        "titulo": info.title or "Sin título",
        "artista": info.artist or "",
        "sonando": estado.playback_status == Estado.PLAYING,
        "portada": portada,
        "aleatorio": bool(estado.is_shuffle_active),
        "soporta_aleatorio": bool(estado.controls.is_shuffle_enabled),
        "posicion": posicion,
        "duracion": duracion,
        "soporta_saltar": bool(estado.controls.is_playback_position_enabled),
        "nueva": nueva,
    }


#Botones de reproduccion: play/pausa, siguiente, anterior y aleatorio
async def accion(nombre):
    s = await obtener_sesion()
    if s is None:
        return
    if nombre == "play":
        await s.try_toggle_play_pause_async()
    elif nombre == "next":
        await s.try_skip_next_async()
    elif nombre == "prev":
        posicion, duracion = posicion_y_duracion(s)
        if duracion > 0 and posicion > 3:
            await s.try_skip_previous_async()
            await asyncio.sleep(0.15)
        await s.try_skip_previous_async()
    elif nombre == "aleatorio":
        activo = bool(s.get_playback_info().is_shuffle_active)
        await s.try_change_shuffle_active_async(not activo)


#Salta a un segundo de la cancion (windows lo pide en unidades de 100 nanosegundos)
async def saltar_a(segundos):
    s = await obtener_sesion()
    if s is not None:
        await s.try_change_playback_position_async(int(segundos * 10_000_000))


#--- Volumen de la app que esta sonando

#Busca en el mezclador de windows los sonidos que pertenecen a la app actual
def refrescar_sesiones_audio():
    global sesiones_audio
    clave = app_actual.lower()
    for codigo, proceso in ALIAS_PROCESOS.items():
        if codigo in clave:
            clave += " " + proceso
    try:
        sesiones_audio = []
        for s in AudioUtilities.GetAllSessions():
            if s.Process:
                nombre = s.Process.name().lower().removesuffix(".exe")
                if len(nombre) >= 3 and nombre in clave:
                    sesiones_audio.append(s)
    except Exception:
        sesiones_audio = []


#Devuelve (volumen, silenciado) de la app actual
def leer_audio():
    for s in sesiones_audio:
        try:
            control = s.SimpleAudioVolume
            return control.GetMasterVolume(), bool(control.GetMute())
        except Exception:
            pass
    return None, False


#Cambia el volumen y/o el silencio de la app actual
def poner_audio(volumen=None, mute=None):
    for s in sesiones_audio:
        try:
            control = s.SimpleAudioVolume
            if volumen is not None:
                control.SetMasterVolume(volumen, None)
            if mute is not None:
                control.SetMute(int(mute), None)
        except Exception:
            pass


#Vuelve a leer el volumen de la app y lo dibuja
def refrescar_audio():
    global silenciado
    refrescar_sesiones_audio()
    volumen, silenciado = leer_audio()
    if volumen is not None:
        dibujar_volumen(volumen)


#--- Configuracion guardada en config.json

def cargar_config():
    if not os.path.exists(CARPETA_DATOS) and os.path.exists(CARPETA_ANTIGUA):
        try:
            os.rename(CARPETA_ANTIGUA, CARPETA_DATOS)
        except Exception:
            pass
    datos = json.loads(json.dumps(CONFIG_DEFECTO))
    try:
        with open(RUTA_CONFIG, encoding="utf-8") as f:
            datos.update(json.load(f))
    except Exception:
        pass
    return datos


def guardar_config():
    os.makedirs(CARPETA_DATOS, exist_ok=True)
    with open(RUTA_CONFIG, "w", encoding="utf-8") as f:
        json.dump(config, f)


#--- Ayudas de dibujo

#Esquina inferior izquierda, justo encima de la barra de tareas
def posicion_esquina(alto=ALTO):
    area = RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(area), 0)
    return area.left + SEPARACION_BORDE, area.bottom - alto - SEPARACION_BORDE


#Puntos de un rectangulo con esquinas redondeadas
def puntos_redondeados(x1, y1, x2, y2, r):
    return [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]


def rect_redondeado(x1, y1, x2, y2, r, lienzo=None, **kw):
    return (lienzo or canvas).create_polygon(puntos_redondeados(x1, y1, x2, y2, r),
                                             smooth=True, **kw)


#Circulo con bordes suaves (se dibuja 4 veces mas grande y se achica)
def circulo_suave(diametro, color):
    grande = diametro * 4
    img = Image.new("RGBA", (grande, grande), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((0, 0, grande - 1, grande - 1), fill=color)
    return ImageTk.PhotoImage(img.resize((diametro, diametro), Image.LANCZOS))


#Mascara para redondear imagenes (se guarda para no calcularla de nuevo)
def mascara(tam, radio):
    if (tam, radio) not in mascaras:
        grande = Image.new("L", (tam * 4, tam * 4), 0)
        ImageDraw.Draw(grande).rounded_rectangle((0, 0, tam * 4 - 1, tam * 4 - 1),
                                                 radio * 4, fill=255)
        mascaras[(tam, radio)] = grande.resize((tam, tam), Image.LANCZOS)
    return mascaras[(tam, radio)]


#Recorta una imagen cuadrada y le redondea las esquinas
def redondear(img, tam, radio):
    img = ImageOps.fit(img.convert("RGB"), (tam, tam)).convert("RGBA")
    img.putalpha(mascara(tam, radio))
    return img


#Corta un texto con "…" si no cabe en el ancho
def recortar(texto, fuente, ancho):
    if fuente.measure(texto) <= ancho:
        return texto
    while texto and fuente.measure(texto + "…") > ancho:
        texto = texto[:-1]
    return texto + "…"


#Color de fondo: el color promedio de la caratula, oscurecido
def color_fondo(img):
    r, g, b = img.convert("RGB").resize((1, 1)).getpixel((0, 0))
    r, g, b = (max(14, int(c * 0.35)) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


#Convierte segundos a texto "3:45"
def formato_tiempo(segundos):
    segundos = int(segundos)
    return f"{segundos // 60}:{segundos % 60:02d}"


def cursor_mano(item):
    canvas.tag_bind(item, "<Enter>", lambda e: canvas.config(cursor="hand2"), add="+")
    canvas.tag_bind(item, "<Leave>", lambda e: canvas.config(cursor=""), add="+")


#Cambia el color de un item al pasar el mouse encima
def efecto_hover(item, normal, encima):
    canvas.tag_bind(item, "<Enter>", lambda e: canvas.itemconfig(item, fill=encima))
    canvas.tag_bind(item, "<Leave>", lambda e: canvas.itemconfig(item, fill=normal))
    cursor_mano(item)


#Crea un boton de texto (⏮, ⏭, etc.)
def boton(x, y, texto, comando, tam=13, color="white"):
    item = canvas.create_text(x, y, text=texto, fill=color, font=("Segoe UI Symbol", tam))
    canvas.tag_bind(item, "<Button-1>", lambda e: comando())
    efecto_hover(item, color, VERDE)
    return item


#Cambia el boton de play a verde o blanco
def hover_play(encima):
    canvas.itemconfig(circulo, image=circulo_verde if encima else circulo_blanco)


#Dibuja el logo (vinilo morado con barras). En tamaños chicos se simplifica
def dibujar_logo(tam, chico=None):
    k = tam * 8 / 110
    chico = tam <= 40 if chico is None else chico
    img = Image.new("RGBA", (tam * 8, tam * 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def circulo_logo(r):
        return (k * (55 - r), k * (55 - r), k * (55 + r), k * (55 + r))

    d.ellipse(circulo_logo(50), fill="#26215C")
    if not chico:
        d.ellipse(circulo_logo(40), outline="#3C3489", width=max(1, round(2 * k)))
    d.ellipse(circulo_logo(34 if chico else 24), fill="#7F77DD")
    escala = 1.6 if chico else 1
    for x, y, ancho, alto in [(43, 52, 5, 10), (50, 44, 5, 22), (57, 48, 5, 16), (64, 53, 4, 8)]:
        x1, y1 = 55.5 + (x - 55.5) * escala, 55 + (y - 55) * escala
        x2, y2 = x1 + ancho * escala, y1 + alto * escala
        d.rounded_rectangle((k * x1, k * y1, k * x2, k * y2),
                            radius=k * ancho * escala / 2, fill="white")
    return img.resize((tam, tam), Image.LANCZOS)


#--- Estado de un item: visible u oculto

def estado_item(condicion=True):
    return "normal" if condicion else "hidden"


#--- Volumen: dibujo y mouse

def dibujar_volumen(v):
    global volumen_actual, ultimo_volumen
    volumen_actual = v
    if ultimo_volumen == (v, silenciado):
        return
    ultimo_volumen = (v, silenciado)
    x = BARRA_X1 + (BARRA_X2 - BARRA_X1) * v
    canvas.coords(barra_llena, BARRA_X1, VOLUMEN_Y, x, VOLUMEN_Y)
    canvas.coords(perilla, x, VOLUMEN_Y)
    canvas.itemconfig(barra_llena, state=estado_item(not silenciado))
    canvas.itemconfig(perilla, state=estado_item(not silenciado))
    if silenciado or v == 0:
        icono = "🔇"
    elif v < 0.5:
        icono = "🔉"
    else:
        icono = "🔊"
    canvas.itemconfig(icono_volumen, text=icono)


def en_barra(e):
    return BARRA_X1 - 10 <= e.x <= BARRA_X2 + 10 and abs(e.y - VOLUMEN_Y) <= 10


def alternar_mute(e=None):
    global silenciado
    silenciado = not silenciado
    poner_audio(mute=silenciado)
    dibujar_volumen(volumen_actual)


#Si estaba silenciado, devuelve el sonido (al mover la barra o la rueda)
def quitar_mute():
    global silenciado
    if silenciado:
        silenciado = False
        poner_audio(mute=False)


def volumen_desde_mouse(e):
    v = min(1.0, max(0.0, (e.x - BARRA_X1) / (BARRA_X2 - BARRA_X1)))
    quitar_mute()
    poner_audio(volumen=v)
    dibujar_volumen(v)


#--- Barra de progreso

#Guarda en que segundo va la cancion (solo se corrige si se desfasa)
def actualizar_progreso_base(datos):
    global prog_base, prog_momento, prog_duracion, prog_sonando, prog_salta
    desfase = abs(posicion_estimada() - datos["posicion"])
    if (datos["nueva"] or datos["sonando"] != prog_sonando or desfase > 1.5
            or round(datos["duracion"]) != round(prog_duracion)):
        prog_base = datos["posicion"]
        prog_momento = time.monotonic()
    prog_duracion = datos["duracion"]
    prog_sonando = datos["sonando"]
    prog_salta = datos["soporta_saltar"]


#Calcula el segundo actual sumando el tiempo que paso desde la ultima lectura
def posicion_estimada():
    if prog_duracion <= 0:
        return 0.0
    posicion = prog_base + (time.monotonic() - prog_momento if prog_sonando else 0)
    return min(posicion, prog_duracion)


def dibujar_progreso():
    global ultimo_progreso
    posicion = posicion_estimada()
    avance = posicion / prog_duracion if prog_duracion > 0 else 0
    x = PROG_X1 + (PROG_X2 - PROG_X1) * avance
    clave = (estado_item(prog_duracion > 0), int(x), int(posicion), int(prog_duracion))
    if clave == ultimo_progreso:
        return
    ultimo_progreso = clave
    canvas.itemconfig("progreso", state=clave[0])
    canvas.coords(barra_prog, PROG_X1, PROGRESO_Y, x, PROGRESO_Y)
    canvas.itemconfig(tiempo_ini, text=formato_tiempo(posicion))
    canvas.itemconfig(tiempo_fin, text=formato_tiempo(prog_duracion))


#Mueve la barra de progreso 4 veces por segundo
def animar_progreso():
    if visible:
        dibujar_progreso()
    root.after(250, animar_progreso)


def en_progreso(e):
    return (prog_salta and prog_duracion > 0
            and PROG_X1 - 6 <= e.x <= PROG_X2 + 6 and abs(e.y - PROGRESO_Y) <= 7)


#Salta a la parte de la cancion donde se hizo clic
def saltar_desde_mouse(e):
    global prog_base, prog_momento
    avance = min(1.0, max(0.0, (e.x - PROG_X1) / (PROG_X2 - PROG_X1)))
    prog_base = avance * prog_duracion
    prog_momento = time.monotonic()
    dibujar_progreso()
    ejecutar(saltar_a(prog_base))


#--- Titulo que se desplaza cuando no cabe

def preparar_titulo(titulo):
    global marq_x, marq_dir, marq_pausa, marq_largo
    titulo_lienzo.itemconfig(titulo_item, text=titulo)
    marq_largo = max(0, fuente_titulo.measure(titulo) - TEXTO_ANCHO)
    marq_x, marq_dir, marq_pausa = 0, -1, 60
    titulo_lienzo.coords(titulo_item, 0, 12)


#Mueve el titulo de un lado a otro, con una pausa en cada extremo
def mover_titulo():
    global marq_x, marq_dir, marq_pausa
    if marq_largo > 0 and visible:
        if marq_pausa > 0:
            marq_pausa -= 1
        else:
            marq_x += marq_dir
            if marq_x <= -marq_largo or marq_x >= 0:
                marq_x = max(-marq_largo, min(0, marq_x))
                marq_dir = -marq_dir
                marq_pausa = 60
            titulo_lienzo.coords(titulo_item, marq_x, 12)
        root.after(30, mover_titulo)
    else:
        root.after(300, mover_titulo)


#--- Mouse sobre el widget

def click(e):
    global arrastrando_volumen
    root.focus_force()
    if en_barra(e):
        arrastrando_volumen = True
        volumen_desde_mouse(e)
    elif en_progreso(e):
        saltar_desde_mouse(e)


def mover(e):
    if arrastrando_volumen:
        volumen_desde_mouse(e)


def soltar(e):
    global arrastrando_volumen
    arrastrando_volumen = False


#La rueda del mouse sube o baja el volumen de a 5%
def rueda(e):
    if not sesiones_audio:
        return
    v = min(1.0, max(0.0, volumen_actual + (0.05 if e.delta > 0 else -0.05)))
    quitar_mute()
    poner_audio(volumen=v)
    dibujar_volumen(v)


#Pinta de verde la barra que esta bajo el mouse
def pasar_mouse(e):
    global cursor_en_barra
    sobre_volumen = en_barra(e) or arrastrando_volumen
    sobre_progreso = en_progreso(e)
    canvas.itemconfig(barra_llena, fill=VERDE if sobre_volumen else "white")
    canvas.itemconfig(barra_prog, fill=VERDE if sobre_progreso else "white")
    if sobre_volumen or sobre_progreso:
        canvas.config(cursor="hand2")
        cursor_en_barra = True
    elif cursor_en_barra:
        canvas.config(cursor="")
        cursor_en_barra = False


#--- Mostrar los datos de la cancion

def poner_portada(datos):
    global foto_actual, foto_aviso, ultima_portada
    if datos == ultima_portada:
        return
    ultima_portada = datos
    if datos is None:
        foto_actual, foto_aviso = fotos_vacias
        color = FONDO_BASE
    else:
        img = Image.open(io.BytesIO(datos))
        foto_actual = ImageTk.PhotoImage(redondear(img, TAM_PORTADA, 14))
        foto_aviso = ImageTk.PhotoImage(redondear(img, TAM_AVISO, 8))
        color = color_fondo(img)
    canvas.itemconfig(portada_item, image=foto_actual)
    canvas.itemconfig(nota_item, state=estado_item(datos is None))
    canvas.itemconfig(fondo, fill=color)
    titulo_lienzo.config(bg=color)


def cambiar_texto(titulo, artista, icono):
    global ultimo_texto
    if ultimo_texto == (titulo, artista, icono):
        return
    if ultimo_texto is None or ultimo_texto[0] != titulo:
        preparar_titulo(titulo)
    ultimo_texto = (titulo, artista, icono)
    icono_bandeja.title = (f"{titulo} - {artista}" if artista else titulo)[:120]
    canvas.itemconfig(artista_item, text=recortar(artista, fuente_artista, TEXTO_ANCHO))
    canvas.itemconfig("icono_play", text=icono)


def cambiar_aleatorio(activo, soportado):
    global ultimo_aleatorio, color_aleatorio, aleatorio_soportado
    if ultimo_aleatorio == (activo, soportado):
        return
    ultimo_aleatorio = (activo, soportado)
    aleatorio_soportado = soportado
    color_aleatorio = VERDE if activo else GRIS
    canvas.itemconfig(boton_aleatorio, fill=color_aleatorio, state=estado_item(soportado))


#Muestra el nombre de la app que suena y vuelve a buscar su volumen
def cambiar_app(id_app):
    global ultima_app
    if id_app == ultima_app:
        return
    ultima_app = id_app
    canvas.itemconfig(app_item, text=nombre_amigable(id_app) if id_app else "")
    refrescar_audio()


def mostrar(datos):
    global hay_musica
    if datos is None:
        hay_musica = False
        cambiar_app("")
        cambiar_aleatorio(False, False)
        cambiar_texto("Sin música", "Reproduce algo en tu app de música", "▶")
        poner_portada(None)
        actualizar_progreso_base({"posicion": 0, "duracion": 0, "sonando": False,
                                  "soporta_saltar": False, "nueva": True})
        return
    hay_musica = True
    cambiar_app(datos["app"])
    cambiar_aleatorio(datos["aleatorio"], datos["soporta_aleatorio"])
    cambiar_texto(datos["titulo"], datos["artista"], "⏸" if datos["sonando"] else "▶")
    actualizar_progreso_base(datos)
    if datos["portada"] is not False:
        try:
            poner_portada(datos["portada"])
        except Exception:
            poner_portada(None)
    if datos["nueva"] and not visible:
        root.after(800, lambda: mostrar_aviso(datos["titulo"], datos["artista"]))


#--- Actualizacion periodica

#Si la lectura de windows ya termino, muestra el resultado
def recoger(intentos=30):
    global pendiente
    if pendiente is None:
        return
    if pendiente.done():
        try:
            mostrar(pendiente.result())
        except Exception:
            mostrar(None)
        pendiente = None
    elif intentos > 0:
        root.after(20, recoger, intentos - 1)


#Pide la cancion en este momento, sin esperar la siguiente vuelta
def refrescar_ahora():
    global pendiente
    if pendiente is None:
        pendiente = ejecutar(leer_cancion())
    recoger()


#Hace una accion y revisa enseguida para que el widget reaccione rapido
def accion_rapida(nombre):
    ejecutar(accion(nombre))
    root.after(150, refrescar_ahora)
    root.after(600, refrescar_ahora)


#Vuelta principal: lee la cancion cada medio segundo (cada 1 o 2 si esta oculto o sin musica)
def actualizar():
    global pendiente, ticks
    recoger(0)
    if pendiente is None:
        pendiente = ejecutar(leer_cancion())
    if visible and ticks % 4 == 0 and not arrastrando_volumen:
        refrescar_audio()
    ticks += 1
    if not visible:
        espera = 1000
    elif not hay_musica:
        espera = 2000
    else:
        espera = 500
    root.after(espera, actualizar)


#--- Animaciones y mostrar/ocultar

#Mueve una ventana en vertical y cambia su transparencia poco a poco (con frenado suave al final)
def animar(ventana, x, y_inicio, y_fin, alfa_inicio, alfa_fin, al_terminar=None, paso=0, pasos=12):
    avance = 1 - (1 - paso / pasos) ** 3
    try:
        ventana.geometry(f"+{x}+{round(y_inicio + (y_fin - y_inicio) * avance)}")
        ventana.attributes("-alpha", alfa_inicio + (alfa_fin - alfa_inicio) * avance)
    except tk.TclError:
        return
    if paso < pasos:
        root.after(15, animar, ventana, x, y_inicio, y_fin, alfa_inicio, alfa_fin,
                   al_terminar, paso + 1, pasos)
    elif al_terminar:
        al_terminar()


def terminar_animacion():
    global animando
    animando = False


def ocultar_del_todo():
    root.withdraw()
    terminar_animacion()


#Muestra el widget subiendo desde abajo, o lo oculta bajando y desvaneciendose
def alternar():
    global visible, animando
    if animando:
        return
    animando = True
    x, y = posicion_esquina()
    if visible:
        visible = False
        cerrar_panel(animado=True)
        animar(root, x, y, y + 24, 1.0, 0.0, ocultar_del_todo)
    else:
        visible = True
        cerrar_aviso()
        refrescar_ahora()
        refrescar_audio()
        root.attributes("-alpha", 0.0)
        root.geometry(f"+{x}+{y + 24}")
        root.deiconify()
        root.attributes("-topmost", True)
        root.focus_force()
        animar(root, x, y + 24, y, 0.0, 1.0, terminar_animacion)


#--- Aviso al cambiar de cancion (solo con el widget oculto)

def mostrar_aviso(titulo, artista):
    global aviso, aviso_turno
    if not config.get("avisos", True) or visible:
        return
    cerrar_aviso()
    aviso_turno += 1
    turno = aviso_turno
    aviso = tk.Toplevel(root)
    aviso.overrideredirect(True)
    aviso.attributes("-topmost", True)
    aviso.attributes("-transparentcolor", TRANSPARENTE)
    aviso.configure(bg=TRANSPARENTE)
    c = tk.Canvas(aviso, width=AVISO_ANCHO, height=AVISO_ALTO, bg=TRANSPARENTE,
                  highlightthickness=0)
    c.pack()
    rect_redondeado(0, 0, AVISO_ANCHO - 1, AVISO_ALTO - 1, 16, lienzo=c, fill=FONDO_BASE)
    c.create_image(10, AVISO_ALTO / 2, anchor="w", image=foto_aviso)
    texto_x = 10 + TAM_AVISO + 10
    ancho_texto = AVISO_ANCHO - texto_x - 12
    c.create_text(texto_x, 16, anchor="w", text="Ahora suena", fill=VERDE,
                  font=("Segoe UI", 8))
    c.create_text(texto_x, 33, anchor="w", fill="white", font=fuente_aviso,
                  text=recortar(titulo, fuente_aviso, ancho_texto))
    c.create_text(texto_x, 50, anchor="w", fill="#b3b3b3", font=fuente_artista,
                  text=recortar(artista, fuente_artista, ancho_texto))
    c.bind("<Button-1>", lambda e: (cerrar_aviso(), alternar()))
    x, y = posicion_esquina(AVISO_ALTO)
    aviso.attributes("-alpha", 0.0)
    aviso.geometry(f"{AVISO_ANCHO}x{AVISO_ALTO}+{x}+{y + 16}")
    animar(aviso, x, y + 16, y, 0.0, 1.0)
    root.after(3000, lambda: cerrar_aviso(turno, animado=True))


#Cierra el aviso (si viene un turno viejo, no cierra uno nuevo)
def cerrar_aviso(turno=None, animado=False):
    global aviso
    if turno is not None and turno != aviso_turno:
        return
    ventana, aviso = aviso, None
    if ventana is None:
        return
    if animado:
        x, y = ventana.winfo_x(), ventana.winfo_y()
        animar(ventana, x, y, y + 16, 1.0, 0.0, ventana.destroy, pasos=10)
    else:
        ventana.destroy()


def alternar_avisos(nuevo=None):
    config["avisos"] = (not config.get("avisos", True)) if nuevo is None else nuevo
    var_avisos.set(config["avisos"])
    guardar_config()
    icono_bandeja.update_menu()


#--- Mensajes que llegan de otros hilos (atajos, bandeja, busqueda de albumes)

def revisar_eventos():
    while not eventos.empty():
        evento = eventos.get()
        if isinstance(evento, tuple):
            tipo, dato = evento
            if tipo == "album_ok":
                config["albumes"].append(dato)
                guardar_config()
                if entrada is not None:
                    entrada.delete(0, "end")
                dibujar_panel()
            elif tipo == "album_error":
                dibujar_panel(dato)
        elif evento in ("prev", "next"):
            accion_rapida(evento)
        else:
            {"alternar": alternar, "config": abrir_config_atajo, "cerrar": salir,
             "cerrar_todo": cerrar_todo, "avisos": alternar_avisos}.get(evento, lambda: None)()
    try:
        root.after(20, revisar_eventos)
    except tk.TclError:
        pass


#--- Ventana para cambiar el atajo de mostrar/ocultar

def abrir_config_atajo():
    ventana = tk.Toplevel(root)
    ventana.title("Atajo de teclado")
    ventana.configure(bg=FONDO_BASE)
    ventana.attributes("-topmost", True)
    ventana.resizable(False, False)
    x, y = posicion_esquina()
    ventana.geometry(f"300x150+{x}+{y - 190}")

    tk.Label(ventana, text="Presiona el nuevo atajo", fg="#c8c8c8", bg=FONDO_BASE,
             font=("Segoe UI", 10)).pack(pady=(16, 4))
    etiqueta = tk.Label(ventana, text=config["texto"], fg="white", bg=FONDO_BASE,
                        font=("Segoe UI", 14, "bold"))
    etiqueta.pack()
    aviso_texto = tk.Label(ventana, text="", fg="#ff6b6b", bg=FONDO_BASE,
                           font=("Segoe UI", 8))
    aviso_texto.pack()

    nuevo = {}

    #Lee la combinacion presionada (tiene que llevar Ctrl, Alt o Shift)
    def tecla(e):
        if e.keysym in MODIFICADORES:
            return "break"
        mods = 0
        partes = []
        if e.state & 0x4:
            mods |= 0x0002
            partes.append("Ctrl")
        if e.state & 0x20000:
            mods |= 0x0001
            partes.append("Alt")
        if e.state & 0x1:
            mods |= 0x0004
            partes.append("Shift")
        if not mods:
            aviso_texto.config(text="Usa al menos Ctrl, Alt o Shift")
            return "break"
        partes.append(e.keysym.upper() if len(e.keysym) == 1 else e.keysym)
        nuevo.update(mods=mods, vk=e.keycode, texto=" + ".join(partes))
        etiqueta.config(text=nuevo["texto"])
        aviso_texto.config(text="")
        return "break"

    #Prueba registrar el atajo; si otro programa lo usa, deja el anterior
    def guardar():
        if not nuevo:
            ventana.destroy()
            return
        if any((m, v) == (nuevo["mods"], nuevo["vk"]) for m, v, _ in ATAJOS_FIJOS.values()):
            aviso_texto.config(text="Ese atajo se usa para cambiar de canción")
            return
        if atajo.registrar(nuevo["mods"], nuevo["vk"]):
            config.update(nuevo)
            guardar_config()
            ventana.destroy()
        else:
            atajo.registrar(config["mods"], config["vk"])
            aviso_texto.config(text="Ese atajo ya lo usa otro programa")

    botones_cfg = tk.Frame(ventana, bg=FONDO_BASE)
    botones_cfg.pack(pady=10)
    tk.Button(botones_cfg, text="Guardar", command=guardar, bg=VERDE, fg="black",
              relief="flat", width=10).pack(side="left", padx=4)
    tk.Button(botones_cfg, text="Cancelar", command=ventana.destroy, bg="#333",
              fg="white", relief="flat", width=10).pack(side="left", padx=4)

    ventana.bind("<KeyPress>", tecla)
    ventana.focus_force()


#--- Cerrar

def salir():
    try:
        icono_bandeja.stop()
    except Exception:
        pass
    atajo.detener()
    root.destroy()


#Cierra el widget y la app de musica (nunca cierra navegadores)
def cerrar_todo():
    refrescar_sesiones_audio()
    procesos = set()
    for s in sesiones_audio:
        try:
            procesos.add(s.Process.name())
        except Exception:
            pass
    if not procesos and "spotify" in app_actual.lower():
        procesos.add("Spotify.exe")
    for proceso in procesos:
        if proceso.lower() not in NAVEGADORES:
            subprocess.run(["taskkill", "/IM", proceso, "/F"],
                           creationflags=subprocess.CREATE_NO_WINDOW)
    salir()


#--- Panel de albumes y playlists (Spotify y YouTube Music)

def ruta_portada(id_album):
    return os.path.join(CARPETA_PORTADAS, f"{id_album}.jpg")


#Miniatura de la lista (se guarda para no cargarla cada vez)
def foto_album(id_album):
    if id_album not in fotos_albumes:
        try:
            img = Image.open(ruta_portada(id_album))
        except Exception:
            img = Image.new("RGB", (TAM_MINI, TAM_MINI), FONDO_HOVER)
        fotos_albumes[id_album] = ImageTk.PhotoImage(redondear(img, TAM_MINI, 6))
    return fotos_albumes[id_album]


#Reconoce el link: devuelve (servicio, tipo, codigo) o None
def leer_link(texto):
    if "spotify" in texto:
        encontrado = re.search(r"(album|playlist)[/:]([A-Za-z0-9]{22})", texto)
        if encontrado:
            return "spotify", encontrado.group(1), encontrado.group(2)
    if "youtube.com" in texto or "youtu.be" in texto:
        encontrado = re.search(r"[?&]list=([A-Za-z0-9_-]+)", texto)
        if encontrado:
            return "youtube", "playlist", encontrado.group(1)
    return None


#Descarga una pagina o imagen
def descargar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=8) as respuesta:
        return respuesta.read()


#Pide nombre, artista y caratula (corre en otro hilo para no congelar la ventana)
def buscar_album(servicio, tipo, id_album):
    try:
        if servicio == "spotify":
            url = f"https://open.spotify.com/{tipo}/{id_album}"
            consulta = "https://open.spotify.com/oembed?url=" + urllib.parse.quote(url, safe="")
        else:
            url = f"https://www.youtube.com/playlist?list={id_album}"
            consulta = ("https://www.youtube.com/oembed?format=json&url="
                        + urllib.parse.quote(url, safe=""))
        datos = json.loads(descargar(consulta))
        titulo = datos.get("title") or ("Playlist" if tipo == "playlist" else "Álbum")
        artista = datos.get("author_name", "").removesuffix(" - Topic")
        if servicio == "spotify":
            try:
                pagina = descargar(url).decode("utf-8", "ignore")
                encontrado = re.search(r'<meta property="og:description" content="([^"]*)"', pagina)
                if encontrado:
                    partes = html.unescape(encontrado.group(1)).split(" · ")
                    if tipo == "playlist":
                        artista = "Playlist · " + partes[1] if len(partes) > 1 else "Playlist"
                    else:
                        artista = partes[0]
            except Exception:
                pass
        if not artista:
            artista = "Playlist" if tipo == "playlist" else ""
        if datos.get("thumbnail_url"):
            imagen = descargar(datos["thumbnail_url"])
            os.makedirs(CARPETA_PORTADAS, exist_ok=True)
            with open(ruta_portada(id_album), "wb") as f:
                f.write(imagen)
        eventos.put(("album_ok", {"id": id_album, "servicio": servicio, "tipo": tipo,
                                  "titulo": titulo, "artista": artista}))
    except Exception:
        eventos.put(("album_error", "No se pudo obtener la información"))


def agregar_album():
    texto = entrada.get().strip()
    if not texto or texto == TEXTO_GUIA:
        dibujar_panel("Pega un link primero")
        return
    link = leer_link(texto)
    if link is None:
        dibujar_panel("Ese link no es de un álbum o playlist")
        return
    if any(a["id"] == link[2] for a in config["albumes"]):
        dibujar_panel("Ya está en tu lista")
        return
    threading.Thread(target=buscar_album, args=link, daemon=True).start()
    dibujar_panel("Buscando…")


def quitar_album(id_album):
    global desplazamiento
    config["albumes"] = [a for a in config["albumes"] if a["id"] != id_album]
    guardar_config()
    fotos_albumes.pop(id_album, None)
    try:
        os.remove(ruta_portada(id_album))
    except Exception:
        pass
    desplazamiento = max(0, min(desplazamiento, len(config["albumes"]) - PANEL_MAX))
    dibujar_panel()


#Abre el album en la app de Spotify o en YouTube Music
def abrir_album(album):
    id_album = album["id"]
    if album.get("servicio", "spotify") == "youtube":
        os.startfile(f"https://music.youtube.com/playlist?list={id_album}")
    else:
        tipo = album.get("tipo", "album")
        try:
            os.startfile(f"spotify:{tipo}:{id_album}")
        except Exception:
            os.startfile(f"https://open.spotify.com/{tipo}/{id_album}")
    cerrar_panel()


#Texto gris de ayuda dentro del cuadro para pegar el link
def guia_entrada(mostrar_guia):
    if mostrar_guia and not entrada.get():
        entrada.insert(0, TEXTO_GUIA)
        entrada.config(fg=GRIS)
    elif not mostrar_guia and entrada.get() == TEXTO_GUIA:
        entrada.delete(0, "end")
        entrada.config(fg="white")


def rueda_panel(e):
    global desplazamiento
    tope = max(0, len(config["albumes"]) - PANEL_MAX)
    desplazamiento = max(0, min(tope, desplazamiento + (-1 if e.delta > 0 else 1)))
    dibujar_panel()


def menu_quitar(e, id_album):
    menu_album = tk.Menu(panel, tearoff=0)
    menu_album.add_command(label="Quitar de la lista", command=lambda: quitar_album(id_album))
    menu_album.tk_popup(e.x_root, e.y_root)


#Dibuja el panel completo (se vuelve a dibujar cada vez que cambia algo)
def dibujar_panel(aviso_panel=""):
    if panel is None:
        return
    c = panel_canvas
    c.delete("all")
    albumes = config["albumes"]
    visibles = albumes[desplazamiento:desplazamiento + PANEL_MAX]
    filas = max(len(visibles), 1)
    alto = PANEL_CAB + filas * PANEL_FILA + PANEL_PIE
    c.config(height=alto)
    panel.geometry(f"{ANCHO}x{alto}+{root.winfo_x()}+{root.winfo_y() - alto - 8}")
    rect_redondeado(0, 0, ANCHO - 1, alto - 1, 20, lienzo=c, fill=FONDO_BASE)

    #Encabezado
    c.create_text(16, PANEL_CAB / 2, anchor="w", text="Tus álbumes y playlists",
                  fill="white", font=("Segoe UI", 10, "bold"))
    if aviso_panel:
        c.create_text(ANCHO - 40, PANEL_CAB / 2, anchor="e", text=aviso_panel,
                      fill="#ff9b9b", font=("Segoe UI", 8))
    elif len(albumes) > PANEL_MAX:
        fin = desplazamiento + len(visibles)
        c.create_text(ANCHO - 40, PANEL_CAB / 2, anchor="e", fill=GRIS,
                      text=f"{desplazamiento + 1}–{fin} de {len(albumes)}",
                      font=("Segoe UI", 8))
    boton_cerrar = c.create_text(ANCHO - 18, PANEL_CAB / 2, text="✕", fill="#777",
                                 font=("Segoe UI", 9))
    c.tag_bind(boton_cerrar, "<Button-1>", lambda e: cerrar_panel(animado=True))

    if not visibles:
        c.create_text(ANCHO / 2, PANEL_CAB + PANEL_FILA / 2, fill=GRIS,
                      text="Todavía no tienes nada guardado", font=("Segoe UI", 9))

    #Filas de la lista
    for i, album in enumerate(visibles):
        arriba = PANEL_CAB + i * PANEL_FILA
        etiqueta = f"fila{i}"
        servicio = album.get("servicio", "spotify")
        fila = rect_redondeado(10, arriba + 3, ANCHO - 10, arriba + PANEL_FILA - 3, 10,
                               lienzo=c, fill=FONDO_BASE, tags=etiqueta)
        c.create_image(16, arriba + PANEL_FILA / 2, anchor="w",
                       image=foto_album(album["id"]), tags=etiqueta)
        c.create_text(62, arriba + 18, anchor="w", fill="white", tags=etiqueta,
                      text=recortar(album["titulo"], fuente_fila, ANCHO - 170),
                      font=fuente_fila)
        c.create_text(62, arriba + 34, anchor="w", fill="#b3b3b3", tags=etiqueta,
                      text=recortar(album["artista"], fuente_artista, ANCHO - 90),
                      font=fuente_artista)
        c.create_text(ANCHO - 20, arriba + 18, anchor="e", tags=etiqueta,
                      text=NOMBRE_SERVICIO[servicio], fill=COLOR_SERVICIO[servicio],
                      font=("Segoe UI", 8))
        c.tag_bind(etiqueta, "<Enter>",
                   lambda e, f=fila: (c.itemconfig(f, fill=FONDO_HOVER), c.config(cursor="hand2")))
        c.tag_bind(etiqueta, "<Leave>",
                   lambda e, f=fila: (c.itemconfig(f, fill=FONDO_BASE), c.config(cursor="")))
        c.tag_bind(etiqueta, "<Button-1>", lambda e, a=album: abrir_album(a))
        c.tag_bind(etiqueta, "<Button-3>", lambda e, a=album["id"]: menu_quitar(e, a))

    #Cuadro para pegar el link y boton Agregar
    pie = PANEL_CAB + filas * PANEL_FILA
    c.create_window(16, pie + PANEL_PIE / 2 - 4, anchor="w", window=entrada,
                    width=ANCHO - 120, height=28)
    rect_redondeado(ANCHO - 96, pie + PANEL_PIE / 2 - 18, ANCHO - 16, pie + PANEL_PIE / 2 + 10,
                    8, lienzo=c, fill=VERDE, tags="agregar")
    c.create_text(ANCHO - 56, pie + PANEL_PIE / 2 - 4, text="Agregar", fill="#0b0b0b",
                  font=("Segoe UI", 9, "bold"), tags="agregar")
    c.tag_bind("agregar", "<Button-1>", lambda e: agregar_album())
    c.tag_bind("agregar", "<Enter>", lambda e: c.config(cursor="hand2"))
    c.tag_bind("agregar", "<Leave>", lambda e: c.config(cursor=""))


def abrir_panel():
    global panel, panel_canvas, entrada
    panel = tk.Toplevel(root)
    panel.overrideredirect(True)
    panel.attributes("-topmost", True)
    panel.attributes("-transparentcolor", TRANSPARENTE)
    panel.configure(bg=TRANSPARENTE)
    panel_canvas = tk.Canvas(panel, width=ANCHO, height=100, bg=TRANSPARENTE,
                             highlightthickness=0)
    panel_canvas.pack()
    entrada = tk.Entry(panel_canvas, bg=FONDO_HOVER, fg="white", insertbackground="white",
                       relief="flat", font=("Segoe UI", 9))
    entrada.bind("<Button-1>", lambda e: entrada.focus_force())
    entrada.bind("<FocusIn>", lambda e: guia_entrada(False))
    entrada.bind("<FocusOut>", lambda e: guia_entrada(True))
    entrada.bind("<Return>", lambda e: agregar_album())
    guia_entrada(True)
    panel.bind("<Escape>", lambda e: cerrar_panel(animado=True))
    panel.bind("<MouseWheel>", rueda_panel)
    panel.attributes("-alpha", 0.0)
    dibujar_panel()
    panel.update_idletasks()
    x, y = panel.winfo_x(), panel.winfo_y()
    animar(panel, x, y + 16, y, 0.0, 1.0, pasos=10)


#Cierra el panel; con animado=True baja y se desvanece antes de cerrarse
def cerrar_panel(animado=False):
    global panel, panel_canvas, entrada
    ventana = panel
    panel = None
    panel_canvas = None
    entrada = None
    if ventana is None:
        return
    if animado:
        x, y = ventana.winfo_x(), ventana.winfo_y()
        animar(ventana, x, y, y + 16, 1.0, 0.0, ventana.destroy, pasos=10)
    else:
        ventana.destroy()


def alternar_panel():
    if panel is None:
        abrir_panel()
    else:
        cerrar_panel(animado=True)


#Clases

#Registra los atajos de teclado en windows y los escucha en un hilo aparte
class Atajo:
    def __init__(self):
        self.hilo = None
        self.hilo_id = None

    #Registra el atajo de mostrar/ocultar (id 1) y los fijos; devuelve False si esta ocupado
    def registrar(self, mods, vk):
        self.detener()
        listo = threading.Event()
        resultado = {"ok": False}

        def escuchar():
            self.hilo_id = kernel32.GetCurrentThreadId()
            resultado["ok"] = bool(user32.RegisterHotKey(None, 1, mods | MOD_NOREPEAT, vk))
            if not resultado["ok"]:
                listo.set()
                return
            for id_atajo, (m, v, _) in ATAJOS_FIJOS.items():
                user32.RegisterHotKey(None, id_atajo, m | MOD_NOREPEAT, v)
            listo.set()
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    if msg.wParam == 1:
                        eventos.put("alternar")
                    elif msg.wParam in ATAJOS_FIJOS:
                        eventos.put(ATAJOS_FIJOS[msg.wParam][2])
            user32.UnregisterHotKey(None, 1)
            for id_atajo in ATAJOS_FIJOS:
                user32.UnregisterHotKey(None, id_atajo)

        self.hilo = threading.Thread(target=escuchar, daemon=True)
        self.hilo.start()
        listo.wait(2)
        return resultado["ok"]

    #Detiene el hilo y libera los atajos
    def detener(self):
        if self.hilo and self.hilo.is_alive():
            user32.PostThreadMessageW(self.hilo_id, WM_QUIT, 0, 0)
            self.hilo.join(1)


#Rectangulo de windows (se usa para saber donde esta la barra de tareas)
class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


#Programa principal

#--- Arranque: hilo de fondo y configuracion
threading.Thread(target=loop.run_forever, daemon=True).start()
config = cargar_config()

#--- Ventana sin bordes, siempre encima y con fondo transparente
root = tk.Tk()
root.overrideredirect(True)
root.attributes("-topmost", True)
root.attributes("-transparentcolor", TRANSPARENTE)
root.configure(bg=TRANSPARENTE)

canvas = tk.Canvas(root, width=ANCHO, height=ALTO, bg=TRANSPARENTE, highlightthickness=0)
canvas.pack()

#--- Fuentes
fuente_titulo = tkfont.Font(family="Segoe UI", size=12, weight="bold")
fuente_artista = tkfont.Font(family="Segoe UI", size=9)
fuente_fila = tkfont.Font(family="Segoe UI", size=10)
fuente_aviso = tkfont.Font(family="Segoe UI", size=10, weight="bold")

#--- Fondo y caratula
fondo = rect_redondeado(0, 0, ANCHO - 1, ALTO - 1, 26, fill=FONDO_BASE)
fotos_vacias = tuple(ImageTk.PhotoImage(redondear(Image.new("RGB", (t, t), FONDO_HOVER), t, r))
                     for t, r in ((TAM_PORTADA, 14), (TAM_AVISO, 8)))
foto_actual, foto_aviso = fotos_vacias
portada_item = canvas.create_image(MARGEN, MARGEN, anchor="nw", image=foto_actual)
nota_item = canvas.create_text(MARGEN + TAM_PORTADA / 2, MARGEN + TAM_PORTADA / 2,
                               text="♪", fill="#666", font=("Segoe UI", 28))

#--- Textos: app, titulo (en su propio lienzo para poder desplazarlo) y artista
app_item = canvas.create_text(TEXTO_X, APP_Y, anchor="w", text="", fill=GRIS,
                              font=("Segoe UI", 8))
titulo_lienzo = tk.Canvas(canvas, width=TEXTO_ANCHO, height=24, bg=FONDO_BASE,
                          highlightthickness=0)
titulo_item = titulo_lienzo.create_text(0, 12, anchor="w", text="", fill="white",
                                        font=fuente_titulo)
titulo_lienzo.bind("<MouseWheel>", rueda)
canvas.create_window(TEXTO_X, TITULO_Y, anchor="w", window=titulo_lienzo)
artista_item = canvas.create_text(TEXTO_X, ARTISTA_Y, anchor="w", text="", fill="#c8c8c8",
                                  font=fuente_artista)

#--- Barra de progreso
tiempo_ini = canvas.create_text(TEXTO_X, PROGRESO_Y, anchor="w", text="0:00", fill="#b3b3b3",
                                font=("Segoe UI", 8), tags="progreso")
canvas.create_line(PROG_X1, PROGRESO_Y, PROG_X2, PROGRESO_Y, fill="#555555", width=3,
                   capstyle="round", tags="progreso")
barra_prog = canvas.create_line(PROG_X1, PROGRESO_Y, PROG_X1, PROGRESO_Y, fill="white",
                                width=3, capstyle="round", tags="progreso")
tiempo_fin = canvas.create_text(ANCHO - 20, PROGRESO_Y, anchor="e", text="0:00",
                                fill="#b3b3b3", font=("Segoe UI", 8),
                                tags="progreso")

#--- Botones de reproduccion
boton(CENTRO - PASO, BOTONES_Y, "⏮", lambda: accion_rapida("prev"))
boton(CENTRO + PASO, BOTONES_Y, "⏭", lambda: accion_rapida("next"))

boton_aleatorio = canvas.create_text(CENTRO - PASO * 1.9, BOTONES_Y, text="🔀",
                                     fill=color_aleatorio, state="hidden",
                                     font=("Segoe UI Symbol", 11))
canvas.tag_bind(boton_aleatorio, "<Button-1>", lambda e: accion_rapida("aleatorio"))
canvas.tag_bind(boton_aleatorio, "<Enter>",
                lambda e: canvas.itemconfig(boton_aleatorio, fill="white"))
canvas.tag_bind(boton_aleatorio, "<Leave>",
                lambda e: canvas.itemconfig(boton_aleatorio, fill=color_aleatorio))
cursor_mano(boton_aleatorio)

circulo_blanco = circulo_suave(38, "white")
circulo_verde = circulo_suave(38, VERDE)
circulo = canvas.create_image(CENTRO, BOTONES_Y, image=circulo_blanco,
                              tags="play")
canvas.create_text(CENTRO + 1, BOTONES_Y, text="▶", fill="#111", font=("Segoe UI Symbol", 12),
                   tags=("play", "icono_play"))

#--- Volumen
icono_volumen = canvas.create_text(TEXTO_X + 8, VOLUMEN_Y, text="🔉", fill="#bbbbbb",
                                   font=("Segoe UI Symbol", 10))
canvas.tag_bind(icono_volumen, "<Button-1>", alternar_mute)
efecto_hover(icono_volumen, "#bbbbbb", VERDE)
canvas.create_line(BARRA_X1, VOLUMEN_Y, BARRA_X2, VOLUMEN_Y, fill="#555555", width=4,
                   capstyle="round")
barra_llena = canvas.create_line(BARRA_X1, VOLUMEN_Y, BARRA_X1, VOLUMEN_Y, fill="white",
                                 width=4, capstyle="round")
perilla_img = circulo_suave(12, "white")
perilla = canvas.create_image(BARRA_X1, VOLUMEN_Y, image=perilla_img)

#--- Boton del panel de albumes y boton de cerrar
boton_albumes = canvas.create_text(ANCHO - 24, VOLUMEN_Y, text="♫", fill="white",
                                   font=("Segoe UI Symbol", 12))
canvas.tag_bind(boton_albumes, "<Button-1>", lambda e: alternar_panel())
efecto_hover(boton_albumes, "white", VERDE)

cerrar = canvas.create_text(ANCHO - 18, 14, text="✕", fill="#777", font=("Segoe UI", 9))
canvas.tag_bind(cerrar, "<Button-1>", lambda e: cerrar_todo())
efecto_hover(cerrar, "#777", "white")

minimizar = canvas.create_text(ANCHO - 40, 13, text="—", fill="#777", font=("Segoe UI", 9))
canvas.tag_bind(minimizar, "<Button-1>", lambda e: alternar())
efecto_hover(minimizar, "#777", "white")

#--- Efectos del boton de play
canvas.tag_bind("play", "<Button-1>", lambda e: accion_rapida("play"))
canvas.tag_bind("play", "<Enter>", lambda e: hover_play(True))
canvas.tag_bind("play", "<Leave>", lambda e: hover_play(False))
cursor_mano("play")

#--- Eventos del mouse y teclado
canvas.bind("<Button-1>", click)
canvas.bind("<B1-Motion>", mover)
canvas.bind("<ButtonRelease-1>", soltar)
canvas.bind("<MouseWheel>", rueda)
canvas.bind("<Motion>", pasar_mouse, add="+")
root.bind("<space>", lambda e: accion_rapida("play"))

#--- Menu de clic derecho
var_avisos = tk.BooleanVar(value=config.get("avisos", True))
menu = tk.Menu(root, tearoff=0)
menu.add_checkbutton(label="Avisos de canción", variable=var_avisos,
                     command=lambda: alternar_avisos(var_avisos.get()))
menu.add_command(label="Cambiar atajo…", command=abrir_config_atajo)
menu.add_command(label="Ocultar", command=alternar)
menu.add_separator()
menu.add_command(label="Cerrar", command=salir)
canvas.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

#--- Icono junto al reloj (sus acciones pasan por la fila de eventos)
icono_bandeja = pystray.Icon(
    "Sonando",
    dibujar_logo(64, chico=True),
    "Sonando",
    pystray.Menu(
        pystray.MenuItem("Mostrar / ocultar", lambda: eventos.put("alternar"), default=True),
        pystray.MenuItem("Avisos de canción", lambda: eventos.put("avisos"),
                         checked=lambda item: config.get("avisos", True)),
        pystray.MenuItem("Cambiar atajo…", lambda: eventos.put("config")),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Cerrar widget", lambda: eventos.put("cerrar")),
        pystray.MenuItem("Cerrar widget y la app de música", lambda: eventos.put("cerrar_todo")),
    ),
)

#--- Atajos de teclado (si el guardado esta ocupado, vuelve al de fabrica)
atajo = Atajo()
if not atajo.registrar(config["mods"], config["vk"]):
    config.update({k: CONFIG_DEFECTO[k] for k in ("mods", "vk", "texto")})
    atajo.registrar(config["mods"], config["vk"])

#--- Primer dibujo y arranque de las vueltas periodicas
preparar_titulo("Sin música")
x, y = posicion_esquina()
root.geometry(f"{ANCHO}x{ALTO}+{x}+{y + 24}")
root.attributes("-alpha", 0.0)
canvas.itemconfig(nota_item, state="normal")
animando = True
root.after(100, lambda: animar(root, x, y + 24, y, 0.0, 1.0, terminar_animacion))
icono_bandeja.run_detached()
revisar_eventos()
actualizar()
animar_progreso()
mover_titulo()
root.mainloop()
