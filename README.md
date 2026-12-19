# Sonando

Widget de escritorio para Windows que muestra la canción que está sonando y te deja controlarla sin abrir la app de música. Funciona con Spotify, YouTube Music, Apple Music y otras apps.

Es un proyecto de código abierto: cualquiera puede descargarlo, usarlo, revisar cómo está hecho y modificarlo a su gusto.

---

## ¿Qué es?

Sonando es un reproductor pequeño que vive en la esquina inferior izquierda de la pantalla, siempre encima de las demás ventanas. Muestra la carátula, el nombre de la canción, el artista y cuánto lleva sonando, y tiene los botones para pausar, cambiar de canción y subir o bajar el volumen.

No depende de una sola app: sigue a la que esté sonando en ese momento, ya sea Spotify, YouTube Music en el navegador, Apple Music, VLC o el Reproductor multimedia de Windows. El fondo del widget toma el color de la carátula de cada canción, y con un atajo de teclado lo escondes o lo vuelves a mostrar cuando quieras.

## ¿En qué te ayuda?

- Controlas la música sin cambiar de ventana: no tienes que buscar la app cada vez que quieres pausar o saltar una canción.
- Siempre sabes qué está sonando: la canción y la carátula quedan a la vista.
- Cambias de canción desde cualquier programa: con `Ctrl + Alt + A` y `Ctrl + Alt + D`, incluso con el widget oculto.
- No estorba: con `Ctrl + Alt + S` o el botón — desaparece y, si cambia la canción, te avisa con una cajita que se va sola.
- Tienes tus álbumes y playlists favoritos a un clic, sin buscarlos.

## Funciones

- Carátula, título y artista de la canción. Si el título es largo, se desplaza para leerse completo.
- Barra de progreso con el tiempo de la canción. Con un clic saltas a esa parte, si la app lo permite.
- Play/pausa, canción anterior, siguiente y modo aleatorio (el aleatorio aparece solo en las apps que lo permiten).
- Barra de volumen que cambia solo el volumen de la app que suena, no el de todo Windows.
- Silencio con un clic en el ícono del volumen.
- Animación suave al mostrarse y ocultarse.
- Aviso de canción nueva cuando el widget está oculto.
- Lista de álbumes y playlists de Spotify y YouTube Music, que se abren con un clic.
- Atajos desde cualquier programa: `Ctrl + Alt + S` muestra u oculta el widget (se puede cambiar), `Ctrl + Alt + A` vuelve a la canción anterior y `Ctrl + Alt + D` pasa a la siguiente.
- `Espacio` pausa o reanuda la canción cuando el widget está seleccionado.
- Ícono junto al reloj de Windows, con menú.
- Inicia junto con Windows (se puede desactivar al instalar).

## Cómo se usa

| Botón | Qué hace |
|---|---|
| ⏮ | Vuelve a la canción anterior |
| ▶ / ⏸ | Reproduce o pausa |
| ⏭ | Pasa a la siguiente canción |
| 🔀 | Activa o desactiva el modo aleatorio (se pone verde cuando está activo) |
| Barra de progreso | Haz clic para saltar a esa parte de la canción |
| 🔉 | Silencia o devuelve el sonido |
| Barra de volumen | Haz clic o arrástrala para cambiar el volumen |
| ♫ | Abre la lista de álbumes y playlists |
| — | Oculta el widget (vuelve con el atajo o desde el ícono junto al reloj) |
| ✕ | Cierra el widget y la app de música (si es un navegador, no lo cierra) |

También puedes cambiar el volumen con la rueda del mouse encima del widget.

Para guardar un álbum o playlist, copia su link desde Spotify o YouTube Music (Compartir → Copiar enlace), abre la lista con ♫, pega el link y aprieta Agregar. Con clic derecho sobre uno lo quitas de la lista.

Con clic derecho sobre el widget aparece un menú para apagar los avisos, cambiar el atajo, ocultarlo o cerrar solo el widget. El ícono junto al reloj tiene las mismas opciones.

Algunas cosas dependen de cada app: si una app no informa el tiempo de la canción, no aparece la barra de progreso, y si no permite el modo aleatorio, no aparece ese botón. Con YouTube Music en el navegador, el volumen afecta a todo el navegador y no solo a esa pestaña.

## Descarga e instalación

1 Entra a [Releases](https://github.com/Alonozxd/Sonando/releases) y descarga el instalador de la última versión.

2 Ábrelo y sigue los pasos. No necesita permisos de administrador.

3 Si Windows muestra "Windows protegió su PC", elige Más información → Ejecutar de todas formas. Aparece porque la app no tiene firma digital, que tiene un costo anual.

Si tienes activado el Control inteligente de aplicaciones de Windows 11, el instalador va a quedar bloqueado, porque esa protección no deja abrir programas sin firma digital.

## Código abierto: descárgalo y modifícalo

Todo el código está en este repositorio, en el archivo `sonando.py`. Puedes descargarlo, revisarlo, cambiar lo que quieras y crear tu propia versión.

Para probarlo desde el código:

1 Instala [Python 3](https://www.python.org).

2 Instala lo que usa la app:
```
pip install winsdk pycaw pillow pystray
```

3 Ejecútalo:
```
python sonando.py
```

Para convertirlo en un programa `.exe` (necesitas `icono.ico` y `version_info.txt` en la misma carpeta):
```
pip install pyinstaller
python -m PyInstaller --noconfirm --noconsole --onedir --name Sonando --icon icono.ico --collect-all winsdk --hidden-import pystray._win32 --version-file version_info.txt sonando.py
```

Y para crear el instalador, abre `instalador.iss` con [Inno Setup](https://jrsoftware.org/isinfo.php) y aprieta F9.

Si haces una mejora, puedes proponerla con un Pull Request o contar tu idea en [Issues](https://github.com/Alonozxd/Sonando/issues).

## Hecho con ayuda de inteligencia artificial

Este proyecto lo desarrollé con ayuda de inteligencia artificial (Claude, de Anthropic). Yo decidí qué hacer y cómo debía verse y funcionar la app. La IA me ayudó a ordenar el código y a resolver los errores que no podía arreglar por mi cuenta.

El código está comentado en español y ordenado por secciones, para que cualquiera que esté aprendiendo pueda entender cómo funciona.

## Con qué está hecha

| Herramienta | Para qué se usa |
|---|---|
| [Python 3](https://www.python.org) | Lenguaje en el que está escrita la app |
| Tkinter | La ventana del widget, los botones y la lista de álbumes (viene con Python) |
| [winsdk](https://pypi.org/project/winsdk/) | Saber qué está sonando y controlar la reproducción |
| [pycaw](https://pypi.org/project/pycaw/) | Cambiar el volumen solo de la app que suena |
| [Pillow](https://pypi.org/project/pillow/) | Las carátulas, los bordes redondeados y el logo |
| [pystray](https://pypi.org/project/pystray/) | El ícono junto al reloj de Windows |
| ctypes | Hablar con Windows: atajos de teclado y tamaño de la pantalla |
| [PyInstaller](https://pyinstaller.org) | Convertir el código en un programa `.exe` |
| [Inno Setup](https://jrsoftware.org/isinfo.php) | Crear el instalador |

## Privacidad

- Solo se conecta a internet cuando agregas un álbum o playlist, para pedirle a Spotify o YouTube el nombre y la carátula.
- No necesita cuenta ni inicio de sesión: lee la canción desde Windows, igual que los controles que aparecen al cambiar el volumen.
- Para separar YouTube Music de los videos de YouTube, lee los nombres de las pestañas del navegador. Esa información no sale de tu PC ni se guarda.
- Todo se guarda en tu PC: el atajo, las opciones, la lista de álbumes y sus carátulas quedan en `%APPDATA%\Sonando`.

Este proyecto no está afiliado a Spotify, YouTube ni Apple.

## Capturas

### El widget en el escritorio
![Sonando en el escritorio](capturas/sonando_principal.gif)

### Barra de progreso, volumen y repetir
![Barra de progreso, volumen y botón de repetir](capturas/sonando_controles.gif)

### Aviso de canción nueva
![Aviso de canción nueva](capturas/sonando_aviso.gif)

### Lista de álbumes y playlists
![Lista de álbumes y playlists](capturas/sonando_albumes.gif)
