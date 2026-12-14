# WaveText

[English](README.md) · [Русский](README.ru.md) · **Español**

Sincroniza la letra de una canción con la grabación y guarda un archivo LRC junto al audio. Puedes ajustar cada frase mientras escuchas la canción o procesar todas las pistas de una carpeta.

**[Descargar WaveText 1.0.0 para Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v1.0.0/WaveText-1.0.0-vinyl-windows-x64.zip)** · [Notas de la versión y SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v1.0.0)

La interfaz está disponible en español, inglés y ruso. Puedes sincronizar canciones en **16 idiomas**. El archivo ZIP incluye los dos modelos y funciona sin instalar Python.

![Editor con las marcas de tiempo de cada frase y la forma de onda](docs/images/editor-es.png)

## Cambiar el idioma de la interfaz

En el menú de la esquina superior derecha, junto a **Aspecto**, elige **Español**, **English** o **Русский**. El cambio es inmediato y se conserva al volver a abrir WaveText. Los perfiles nuevos usan el idioma de Windows o el inglés si ese idioma no está disponible. Los perfiles existentes conservan el idioma elegido.

Puedes cambiar de idioma mientras se procesa la cola. Se mantienen las pistas seleccionadas, los borradores y el idioma de la canción. También se traducen los errores de búsqueda guardados y los informes abiertos. Los cuadros de diálogo y mensajes del sistema pueden aparecer en el idioma de Windows.

## Crear un archivo LRC

1. Descomprime todo el ZIP. Entra en la carpeta `WaveText` y abre `WaveText.exe`. Conserva la carpeta `_internal` junto al ejecutable. Para actualizar, descomprime el ZIP en una carpeta nueva. WaveText recuperará tu perfil automáticamente.
2. Pulsa **Abrir audio**. Si guardas `Noche.flac` y `Noche.txt` en la misma carpeta, WaveText cargará la letra. También puedes pegarla, elegir otro archivo con **Abrir TXT** o pulsar **Buscar en línea**. Repite los estribillos tal como suenan en la grabación.
3. En **Idioma**, elige **Español** para una canción en español. Selecciona **Rápido** (base) o **Preciso** (small). Pulsa **Sincronizar pista**.
4. Pulsa **Escuchar**. Haz clic en una frase, una palabra o la forma de onda para saltar a ese punto. Revisa las marcas rojas. Puedes introducir un tiempo o pulsar **Usar posición** para usar la posición actual.
5. Elige **Por línea** o **Por palabra** y pulsa **Guardar LRC**. Copia `Noche.lrc` y `Noche.flac` en la misma carpeta del reproductor.

Prueba primero el modo por líneas. La compatibilidad con Enhanced LRC depende del reproductor y del firmware. Si la voz se interrumpe durante diez segundos o más, puedes activar una cuenta atrás de tres segundos.

### Seguir la letra

El reproductor está arriba en **Editor**, **Pistas** y **Archivos**. La línea actual aparece sobre la forma de onda. Las frases largas se ajustan al ancho de la ventana. Si hay tiempos por palabra, la palabra actual aparece subrayada y en el color elegido. Cuando no hay tiempos, queda más espacio para la biblioteca.

### Revisar los tiempos y comparar letras

Durante la reproducción, **Tiempos** resalta la línea que suena. Despliega una línea roja para ver las palabras con tiempos dudosos o repetidos. En pausa, haz doble clic en una palabra para escuchar desde ese punto. Al ajustar el inicio de una línea, todas sus palabras se desplazan juntas.

Si ya tienes una letra, pulsa **Comparar**. Elige una versión en cada lista para ver las diferencias. Pulsa **Usar la letra de la derecha** para llevarla al editor. Si una fuente devuelve un LRC o un TTML, WaveText extrae la letra y calcula los tiempos a partir de tu grabación.

## Procesar una carpeta

![Selección de pistas sin LRC](docs/images/tracks-es.png)

En **Pistas**, pulsa **Abrir carpeta**. La lista incluye las subcarpetas. Haz clic o pulsa la barra espaciadora para marcar una pista. Al acotar la búsqueda se desmarcan las pistas ocultas. Haz doble clic o pulsa Intro para abrir el editor.

| Botón | Función |
| --- | --- |
| **Elegir todo** o Ctrl+A | Seleccionar todas las pistas visibles. |
| **Sin LRC** / **Con LRC** | Seleccionar pistas sin LRC o con LRC. |
| **En espera** / **Sin letra** / **Errores** | Seleccionar pistas pendientes, sin letra o con errores. |
| **Crear LRC** | Procesar la selección. Los LRC existentes se conservan de forma predeterminada. |
| **Pausa** / **Reanudar** | Pausar la cola cuando terminen las tareas en curso o reanudarla. |
| **A la tarjeta** | Revisar las pistas y las letras antes de copiarlas a la tarjeta de memoria. |

Puedes cambiar de pestaña sin alterar la cola en curso. Para sustituir un LRC, activa **Sustituir LRC existentes** y confirma la operación. El archivo solo se sustituye si la sincronización termina correctamente. Los cambios del borrador tienen prioridad sobre la letra del LRC existente. Pulsa **Parar tras la pista** para terminar la pista en curso y conservar los archivos ya creados. Para reintentar las que fallaron, pulsa **Errores**, revisa el modelo y elige **Crear LRC**.

Elige el color de la interfaz en **Aspecto** en la barra superior. El logotipo de vinilo y el icono de la ventana cambian de color al mismo tiempo. WaveText recuerda tu elección.

## Carpetas y trabajo guardado

En **Editor**, abre una carpeta de música y pulsa **Procesar carpeta** para incluir las subcarpetas. Tiene prioridad el TXT con el mismo nombre que la canción en su propia carpeta. Si el TXT está en otra subcarpeta y solo hay una coincidencia, WaveText también puede usarlo. Si existe una carpeta `YMD` en las descargas de Chrome, el selector puede abrirse allí.

Mientras se procesan las letras locales, WaveText puede hacer dos búsquedas en paralelo. Guarda cada letra encontrada en un TXT, sincroniza una pista a la vez y escribe el LRC junto al audio. Puedes escuchar otra canción mientras se procesa la cola.

| En el editor | Función |
| --- | --- |
| **Todos los estados** | Filtra la lista. **LRC existente** indica que ya había un archivo. **LRC guardado** indica que WaveText lo escribió. Elige una canción para consultar el motivo de un error o una omisión. |
| **Buscar** | Busca por artista o título en todas las carpetas guardadas. Haz doble clic en un resultado para abrirlo en su carpeta. |
| **Duplicados** | Agrupa los archivos de audio de contenido idéntico. Comprueba la ubicación de cada copia y si tiene LRC antes de decidir cuál conservar. |

Para guardar un álbum por separado, elige su subcarpeta con **Abrir carpeta**. Al volver a abrir WaveText se recuperan la carpeta, la pista, la posición de reproducción, el filtro y los borradores con sus tiempos. Si desconectas una unidad, su carpeta sigue en la lista. Vuelve a elegirla cuando la conectes.

![Archivos duplicados por grupo y disponibilidad de LRC](docs/images/duplicates-es.png)

## Organizar archivos y copiar música a una tarjeta

- En **Archivos**, haz doble clic en una carpeta para abrirla o en una canción para editarla. **Nueva carpeta** y **Mover…** permiten organizar las pistas con sus TXT y LRC. **A la papelera…** pide confirmación antes de enviarlos a la papelera de Windows.
- En **Editor**, Ctrl+A selecciona las pistas visibles. En **Archivos**, selecciona las canciones de la carpeta actual. Si no seleccionas nada, se copiará la lista completa. Revísala y elige **Solo con LRC** para omitir las canciones sin letra sincronizada.
- WaveText recuerda la carpeta de destino y conserva los archivos existentes si hay conflictos. Consulta los motivos en **Avisos**. **Revisar tarjeta** examina las subcarpetas sin modificar archivos. Detecta canciones sin LRC, LRC sin audio, problemas de decodificación y letras ilegibles.

## Formatos e idiomas

WaveText admite FLAC, MP3, WAV, M4A, Ogg, Opus, AIFF, WMA y otros formatos compatibles con las bibliotecas de FFmpeg incluidas. Elige el idioma de la voz entre ruso, inglés, español, francés, alemán, italiano, portugués, ucraniano, polaco, japonés, coreano, chino, turco, neerlandés, hindi y árabe. El menú **Idioma**, junto a **Modelo**, solo afecta a la sincronización.

## Uso sin conexión y privacidad

Desactiva **Letra en línea** para trabajar sin conexión. La búsqueda de letras que faltan está activada de forma predeterminada. Puede enviar el nombre del artista, título, álbum y duración a LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub y Pesni.net. El audio se procesa en tu equipo.

WaveText guarda carpetas, preferencias y borradores en `%LOCALAPPDATA%\Stroki\library.json`. Puede leer la configuración local de descargas de Chrome para elegir la carpeta inicial.

## Proyecto

Para ejecutar el código fuente en Windows, abre `Start.cmd` con Python 3.10 o 3.11 de 64 bits y Tcl/Tk. La primera ejecución instala las dependencias y cada modelo se descarga al usarlo por primera vez.

[Compilación](BUILD.md) · [Historial](CHANGELOG.md) · [Componentes de terceros](THIRD_PARTY.md) · [Informar de un problema](https://github.com/bit-mp3/WaveText/issues/new)

Al informar de un error, indica la versión de Windows, el formato de audio y los pasos para reproducirlo. Omite las rutas privadas, la música, las letras completas y la configuración personal.
