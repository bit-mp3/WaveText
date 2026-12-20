# WaveText

[English](README.md) · [Русский](README.ru.md) · **Español**

Sincroniza la letra de una canción y guarda el archivo LRC junto al audio. Escucha el resultado, ajusta las marcas de tiempo y copia la música con su letra a la tarjeta del reproductor.

**[Descargar WaveText 2.0.0-preview.2 para Windows x64](https://github.com/bit-mp3/WaveText/releases/download/v2.0.0-preview.2/WaveText-2.0.0-preview.2-windows-x64.zip)** · [Novedades y SHA-256](https://github.com/bit-mp3/WaveText/releases/tag/v2.0.0-preview.2)

Esta versión preliminar está escrita en C# con WPF. Extrae el ZIP en una carpeta nueva y abre `WaveText.exe` dentro de `WaveText`. Conserva los demás archivos y la carpeta `Engines` junto al programa. El paquete incluye .NET 10, FFmpeg y dos modelos de Whisper para CPU. No necesitas instalar Python ni .NET por separado.

**Para cambiar al español**, pulsa el engranaje (**Настройки**), elige **Español** en **Язык интерфейса** y pulsa **Применить**.

![Biblioteca, letra activa y editor de tiempos de WaveText](docs/images/native-es.png)

## Tu primera canción

1. Pulsa **Audio** o Ctrl+O. WaveText busca `Orilla.txt` junto a `Orilla.flac`. También puedes pegar el texto en **Letra** o pulsar **Buscar letra**.
2. Repite los estribillos en el orden de la grabación. En **Opciones de sincronización**, elige el idioma de la canción y el modelo. Prueba **Rápido** (base) o **Preciso** (small).
3. Pulsa **Sincronizar**. En **Tiempos**, pulsa una línea para escuchar ese fragmento. Revisa las marcas aproximadas en rojo. Haz doble clic para editar la línea.
4. Elige **Por línea** y pulsa **Guardar LRC**. Copia `Orilla.flac` y `Orilla.lrc` a la misma carpeta del reproductor. Si admite LRC mejorado, puedes elegir **Por palabra**.

## Si la letra aparece demasiado pronto

En **Ajustes**, prueba un **Retardo de la letra en el reproductor** de 150 ms. Las marcas se desplazan al guardar o copiar a la tarjeta. El audio y los tiempos del editor se conservan. Para los archivos que ya están en el reproductor, pulsa **Aplicar a archivos LRC existentes…**. Las copias de seguridad se guardan en `%LOCALAPPDATA%\WaveText.Native\LRC backups`.

## Trabajar con carpetas

- **Toda la carpeta** omite las canciones que ya tienen LRC. Para volver a sincronizar algunas pistas, selecciónalas, pulsa **Crear LRC** y confirma la sustitución.
- **Archivos** permite mover canciones con sus archivos TXT y LRC. La búsqueda de FLAC consulta la biblioteca y catálogos externos. La disponibilidad de las descargas depende de cada fuente.
- La interfaz está disponible en español, inglés y ruso. El reconocimiento ofrece 11 idiomas y detección automática.

## Actualización desde 1.0.0

Al abrirse por primera vez, WaveText importa las carpetas, los borradores y los ajustes disponibles en el perfil anterior. El nuevo perfil se guarda en `%LOCALAPPDATA%\WaveText.Native\session.json`. Ambas versiones usan los mismos archivos de música. Comprueba una canción antes de sustituir muchos LRC, sobre todo si la letra se repite o la voz se oye poco.

El reconocimiento se ejecuta en tu equipo. Las búsquedas en línea envían la consulta o datos de la canción a servicios externos. Para trabajar sin conexión, desactiva **Letra en línea** y usa textos locales.

[Compilación](BUILD.md) · [Componentes](THIRD_PARTY.md) · [Historial de versiones](CHANGELOG.md)
