import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlencode

from i18n import tr

def chrome_search(query: str) -> None:
    query = query.strip()
    if not query:
        raise ValueError(tr('Введите название трека или имя исполнителя.'))

    relative = Path('Google/Chrome/Application/chrome.exe')
    for variable in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
        base = os.environ.get(variable)
        if base:
            chrome = Path(base) / relative
            if chrome.is_file():
                url = 'https://music.yandex.ru/search?' + urlencode({'text': query})
                subprocess.Popen([str(chrome), url])
                return
    raise OSError(tr('Google Chrome не найден в стандартных папках Windows.'))


def chrome_download_folder() -> Path:
    fallback = Path.home() / 'Downloads'
    local = os.environ.get('LOCALAPPDATA')
    if local:
        chrome = Path(local) / 'Google/Chrome/User Data'
        try:
            state = json.loads((chrome / 'Local State').read_text(encoding='utf-8'))
            profile = state.get('profile', {}).get('last_used', 'Default')
            if Path(profile).name == profile:
                preferences = json.loads((chrome / profile / 'Preferences').read_text(encoding='utf-8'))
                saved = preferences.get('download', {}).get('default_directory')
                if saved and (folder := Path(saved)).is_absolute() and folder.is_dir():
                    return folder
        except (OSError, ValueError, TypeError, AttributeError):
            pass
    return fallback if fallback.is_dir() else Path.home()


def verify_flac(path: Path) -> None:
    import av

    try:
        with av.open(str(path), mode='r', metadata_errors='ignore') as source:
            if source.streams.audio and source.streams.audio[0].codec_context.name == 'flac':
                return
    except (OSError, av.error.FFmpegError) as error:
        raise ValueError(tr('Не удалось прочитать FLAC. Дождитесь окончания загрузки.')) from error
    raise ValueError(tr('Звуковая дорожка выбранного файла не в формате FLAC.'))
