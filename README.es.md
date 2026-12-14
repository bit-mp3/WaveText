# WaveText

[English](README.md) · [Русский](README.ru.md) · **Español**

Sincroniza la letra de una canción con la grabación y guarda un archivo LRC junto al audio. Puedes ajustar cada frase mientras escuchas la canción o procesar todas las pistas de una carpeta.

**[Descargar WaveText 1.0.0 para Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v1.0.0/WaveText-1.0.0-windows-x64.zip)** · [Notas de la versión y SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v1.0.0)

La interfaz está en ruso. La sincronización admite 16 idiomas, incluido el español. El archivo ZIP incluye los dos modelos y funciona sin instalar Python.

![Editor con las marcas de tiempo de cada frase y la forma de onda](docs/images/editor.png)

## Crear un archivo LRC

1. Descomprime todo el ZIP. Entra en la carpeta `WaveText` y abre `WaveText.exe`. Conserva la carpeta `_internal` junto al ejecutable.
2. Pulsa **Открыть аудио** (Abrir audio). Si guardas `Noche.flac` y `Noche.txt` en la misma carpeta, WaveText cargará la letra. También puedes pegarla o pulsar **Найти онлайн** (Buscar en línea). Repite los estribillos tal como suenan en la grabación.
3. En **Язык** (Idioma), elige **Испанский** para una canción en español. Selecciona **Быстрая** (modelo rápido, base) o **Точнее** (modelo de mayor precisión, small). Pulsa **Синхронизировать трек** (Sincronizar pista).
4. Pulsa **Слушать** (Escuchar). Haz clic en una frase, una palabra o la forma de onda para saltar a ese punto. Revisa las marcas rojas. Puedes introducir un tiempo o pulsar **С позиции** para usar la posición actual.
5. Elige **По строкам** (por líneas) o **По словам** (por palabras) y pulsa **Сохранить LRC** (Guardar LRC). Copia `Noche.lrc` y `Noche.flac` en la misma carpeta del reproductor.

Prueba primero el modo por líneas. La compatibilidad con Enhanced LRC depende del reproductor y del firmware. Si la voz se interrumpe durante diez segundos o más, puedes activar una cuenta atrás de tres segundos.

## Procesar una carpeta

![Selección de pistas sin LRC](docs/images/tracks.png)

En **Треки** (Pistas), pulsa **Открыть папку** (Abrir carpeta). La lista incluye las subcarpetas. Haz clic o pulsa la barra espaciadora para marcar una pista. El doble clic o Intro abre el editor.

| Botón | Función |
| --- | --- |
| **Выделить все** o Ctrl+A | Seleccionar todas las pistas visibles. |
| **Без LRC** / **С LRC** | Seleccionar pistas sin LRC o con LRC. |
| **В ожидании** / **Без текста** / **Ошибки** | Seleccionar pistas pendientes, sin letra o con errores. |
| **Создать LRC** | Procesar la selección. Los LRC existentes se conservan de forma predeterminada. |
| **Пауза** / **Продолжить** | Pausar la cola cuando terminen las tareas en curso o reanudarla. |
| **На карту** | Revisar las pistas y las letras antes de copiarlas a la tarjeta de memoria. |

Puedes cambiar de pestaña sin alterar la cola en curso. Para sustituir un LRC, activa **Обновить готовые LRC** y confirma la operación. En **Файлы** (Archivos) puedes mover canciones con sus archivos TXT y LRC o enviarlas a la papelera de Windows.

[Cola en pausa](docs/images/queue.png) · [Colores e iconos](docs/images/colors.png)

## Formatos e idiomas

WaveText admite FLAC, MP3, WAV, M4A, Ogg, Opus, AIFF, WMA y otros formatos compatibles con las bibliotecas de FFmpeg incluidas. Elige el idioma de la voz entre ruso, inglés, español, francés, alemán, italiano, portugués, ucraniano, polaco, japonés, coreano, chino, turco, neerlandés, hindi y árabe. Los menús siguen en ruso.

## Uso sin conexión y privacidad

Desactiva **Текст из сети** (Letras en línea) para trabajar sin conexión. La búsqueda de letras que faltan está activada de forma predeterminada. Puede enviar el nombre del artista, título, álbum y duración a LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub y Pesni.net. El audio se procesa en tu equipo.

WaveText guarda carpetas, preferencias y borradores en `%LOCALAPPDATA%\Stroki\library.json`. Puede leer la configuración local de descargas de Chrome para elegir la carpeta inicial.

[Compilación](BUILD.md) · [Historial](CHANGELOG.md) · [Componentes de terceros](THIRD_PARTY.md) · [Informar de un problema](https://github.com/bit-mp3/WaveText/issues/new)
