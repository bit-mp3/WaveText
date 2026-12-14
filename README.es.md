# WaveText

[English](README.md) · [Русский](README.ru.md) · **Español**

Sincroniza la letra de una canción con la grabación y guarda un archivo LRC junto al audio. Puedes ajustar cada frase mientras escuchas la canción o procesar todas las pistas de una carpeta.

**[Descargar WaveText 1.1.0 para Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v1.1.0/WaveText-1.1.0-windows-x64.zip)** · [Notas de la versión y SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v1.1.0)

La interfaz está disponible en **español**, **inglés** y **ruso**. Puedes sincronizar canciones en **16 idiomas**. El archivo ZIP incluye los dos modelos y funciona sin instalar Python.

![Editor con las marcas de tiempo de cada frase y la forma de onda](docs/images/editor-es.png)

## Cambiar el idioma de la interfaz

En el menú de la esquina superior derecha, junto a **Aspecto**, elige **Español**, **English** o **Ruso**. El cambio es inmediato y se conserva al volver a abrir WaveText. Los perfiles nuevos usan el idioma de Windows o el inglés si ese idioma no está disponible. Los perfiles de la versión 1.0.0 se abren en ruso.

Puedes cambiar de idioma mientras se procesa la cola. Se mantienen las pistas seleccionadas, los borradores y el idioma de la canción. Los cuadros de diálogo y mensajes del sistema pueden aparecer en el idioma de Windows.

## Crear un archivo LRC

1. Descomprime todo el ZIP. Entra en la carpeta `WaveText` y abre `WaveText.exe`. Conserva la carpeta `_internal` junto al ejecutable.
2. Pulsa **Abrir audio**. Si guardas `Noche.flac` y `Noche.txt` en la misma carpeta, WaveText cargará la letra. También puedes pegarla o pulsar **Buscar en línea**. Repite los estribillos tal como suenan en la grabación.
3. En **Idioma**, elige **Español** para una canción en español. Selecciona **Rápido** (base) o **Preciso** (small). Pulsa **Sincronizar pista**.
4. Pulsa **Escuchar**. Haz clic en una frase, una palabra o la forma de onda para saltar a ese punto. Revisa las marcas rojas. Puedes introducir un tiempo o pulsar **Usar posición** para usar la posición actual.
5. Elige **Por línea** o **Por palabra** y pulsa **Guardar LRC**. Copia `Noche.lrc` y `Noche.flac` en la misma carpeta del reproductor.

Prueba primero el modo por líneas. La compatibilidad con Enhanced LRC depende del reproductor y del firmware. Si la voz se interrumpe durante diez segundos o más, puedes activar una cuenta atrás de tres segundos.

## Procesar una carpeta

![Selección de pistas sin LRC](docs/images/tracks-es.png)

En **Pistas**, pulsa **Abrir carpeta**. La lista incluye las subcarpetas. Haz clic o pulsa la barra espaciadora para marcar una pista. El doble clic o Intro abre el editor.

| Botón | Función |
| --- | --- |
| **Elegir todo** o Ctrl+A | Seleccionar todas las pistas visibles. |
| **Sin LRC** / **Con LRC** | Seleccionar pistas sin LRC o con LRC. |
| **En espera** / **Sin letra** / **Errores** | Seleccionar pistas pendientes, sin letra o con errores. |
| **Crear LRC** | Procesar la selección. Los LRC existentes se conservan de forma predeterminada. |
| **Pausa** / **Reanudar** | Pausar la cola cuando terminen las tareas en curso o reanudarla. |
| **A la tarjeta** | Revisar las pistas y las letras antes de copiarlas a la tarjeta de memoria. |

Puedes cambiar de pestaña sin alterar la cola en curso. Para sustituir un LRC, activa **Sustituir LRC existentes** y confirma la operación. En **Archivos** puedes mover canciones con sus archivos TXT y LRC o enviarlas a la papelera de Windows.

En **Aspecto** puedes elegir el color de la interfaz y el icono de la ventana. WaveText guarda ambas preferencias.

## Formatos e idiomas

WaveText admite FLAC, MP3, WAV, M4A, Ogg, Opus, AIFF, WMA y otros formatos compatibles con las bibliotecas de FFmpeg incluidas. Elige el idioma de la voz entre ruso, inglés, español, francés, alemán, italiano, portugués, ucraniano, polaco, japonés, coreano, chino, turco, neerlandés, hindi y árabe. El menú **Idioma**, junto a **Modelo**, solo afecta a la sincronización.

## Uso sin conexión y privacidad

Desactiva **Letra en línea** para trabajar sin conexión. La búsqueda de letras que faltan está activada de forma predeterminada. Puede enviar el nombre del artista, título, álbum y duración a LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub y Pesni.net. El audio se procesa en tu equipo.

WaveText guarda carpetas, preferencias y borradores en `%LOCALAPPDATA%\Stroki\library.json`. Puede leer la configuración local de descargas de Chrome para elegir la carpeta inicial.

[Compilación](BUILD.md) · [Historial](CHANGELOG.md) · [Componentes de terceros](THIRD_PARTY.md) · [Informar de un problema](https://github.com/bit-mp3/WaveText/issues/new)
