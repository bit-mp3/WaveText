from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from threading import Lock
from time import monotonic, sleep
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from i18n import tr
from audio_engine import Track, audio_tags, track_identity


SEARCH_URL = 'https://lrclib.net/api/search'
OVH_URL = 'https://api.lyrics.ovh/v1'
BETTER_URL = 'https://api.betterlyrics.org/getLyrics'
HUB_URL = 'https://www.lyricshub.org'
PESNI_URL = 'https://www.pesni.net'
MAX_RESPONSE_BYTES = 2_000_000
MAX_LENGTH_DIFFERENCE = 2.5


class LyricsServiceError(RuntimeError):
    pass


class AudioDurationUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class LyricsMatch:
    text: str
    source: str


@dataclass
class ProviderState:
    next_request: float = 0.0
    blocked_until: float = 0.0
    failures: int = 0


def _key(value: str) -> str:
    text = unicodedata.normalize('NFKC', value).casefold()
    return ' '.join(''.join(char if char.isalnum() else ' ' for char in text).split())


def _probe(path: Path) -> tuple[str, str, str, float | None]:
    import av

    with av.open(str(path), mode='r', metadata_errors='ignore') as source:
        if not source.streams.audio:
            raise ValueError(tr('В файле нет доступной звуковой дорожки.'))
        stream = source.streams.audio[0]
        tags = audio_tags(source)
        duration = float(stream.duration * stream.time_base) if stream.duration and stream.time_base else None
        if duration is None and source.duration:
            duration = source.duration / av.time_base
    artist, title = track_identity(path, tags)
    return title, artist, tags.get('album', ''), duration


def _metadata(track: Track) -> tuple[str, str, str]:
    title, artist, album, _ = _probe(track.path)
    return title, artist, album


def _text(record: dict) -> str:
    plain = record.get('plainLyrics')
    if isinstance(plain, str) and plain.strip():
        return '\n'.join(plain.strip().splitlines())
    synced = record.get('syncedLyrics')
    if not isinstance(synced, str):
        return ''
    lines = []
    for line in synced.splitlines():
        text = re.sub(r'^(?:\[\d+:\d{2}(?:[.,]\d+)?\]\s*)+', '', line.strip())
        if text != line.strip() and text:
            lines.append(re.sub(r'<\d+:\d{2}(?:[.,]\d+)?>', '', text))
    return '\n'.join(lines)


def _lrclib_candidates(records: list, title: str, artist: str, album: str, duration: float):
    title_key, artist_key, album_key = map(_key, (title, artist, album))
    candidates = []
    for record in records:
        if not isinstance(record, dict) or record.get('instrumental'):
            continue
        name, performer, release = (record.get(field) or '' for field in ('trackName', 'artistName', 'albumName'))
        if not all(isinstance(value, str) for value in (name, performer, release)):
            continue
        length = record.get('duration')
        if not isinstance(length, (int, float)) or not abs(length - duration) <= MAX_LENGTH_DIFFERENCE:
            continue
        performer_key = _key(performer)
        if _key(name) != title_key or (artist_key and performer_key != artist_key):
            continue
        text = _text(record)
        if text:
            candidates.append((_key(release) == album_key, performer_key, text))
    return candidates


def _choose(records: list, title: str, artist: str, album: str, duration: float) -> str | None:
    candidates = _lrclib_candidates(records, title, artist, album, duration)
    album_key = _key(album)
    if album_key and any(album_matches for album_matches, _, _ in candidates):
        candidates = [candidate for candidate in candidates if candidate[0]]
    distinct = {(performer, text) for _, performer, text in candidates}
    return distinct.pop()[1] if len(distinct) == 1 else None


def _artist_key(name: str) -> str:
    normalized = _key(name)
    return 'хаски' if normalized in ('husky', 'haski', 'khaski') else normalized


def _structured_objects(value):
    if isinstance(value, dict):
        yield value
        yield from _structured_objects(value.get('@graph'))
    elif isinstance(value, list):
        for item in value:
            yield from _structured_objects(item)


class LyricsPage(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.links = []
        self.recordings = []
        self._link = None
        self._script = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'a' and attributes.get('href'):
            self._link = (attributes['href'], [])
        elif tag == 'script' and attributes.get('type') == 'application/ld+json':
            self._script = []

    def handle_data(self, text):
        if self._link is not None:
            self._link[1].append(text)
        if self._script is not None:
            self._script.append(text)

    def handle_endtag(self, tag):
        if tag == 'a' and self._link is not None:
            href, text = self._link
            self.links.append((href, ''.join(text).strip()))
            self._link = None
        elif tag == 'script' and self._script is not None:
            try:
                self.recordings.extend(_structured_objects(json.loads(''.join(self._script))))
            except (ValueError, RecursionError):
                pass
            self._script = None


def _page_links(page: LyricsPage, origin: str, pattern: str):
    origin_host = urlsplit(origin).netloc
    for href, label in page.links:
        try:
            url = urlsplit(urljoin(origin, href))
        except ValueError:
            continue
        if url.scheme == 'https' and url.netloc == origin_host and re.fullmatch(pattern, url.path):
            yield url._replace(query='', fragment='').geturl(), label


def _credit_matches(value, artist: str) -> bool:
    credits = value if isinstance(value, list) else [value]
    return any(isinstance(credit, dict) and isinstance(credit.get('name'), str)
               and _artist_key(credit['name']) == _artist_key(artist) for credit in credits)


def _hub_slug(url: str) -> str:
    slug = unquote(urlsplit(url).path.rstrip('/').rsplit('/', 1)[-1])
    return slug.rsplit('-', 1)[0].replace('-', ' ')


def _recording_length(value) -> float | None:
    parts = re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?', str(value))
    if not parts or not any(parts.groups()):
        return None
    hours, minutes, seconds = (float(part or 0) for part in parts.groups())
    return hours * 3600 + minutes * 60 + seconds


def _ttml_text(value: str) -> str:
    if '<!DOCTYPE' in value.upper():
        return ''
    try:
        document = ElementTree.fromstring(value)
    except ElementTree.ParseError:
        return ''
    lines = []
    for line in document.findall('.//{*}body//{*}p'):
        chunks = [line.text or '']
        for child in line:
            role = next((role for attribute, role in child.attrib.items() if attribute.endswith('}role')), '')
            if role not in ('x-translation', 'x-roman', 'translation'):
                chunks.append(''.join(child.itertext()))
            chunks.append(child.tail or '')
        text = ' '.join(''.join(chunks).split())
        if text:
            lines.append(text)
    return '\n'.join(lines)


class LyricsSearch:
    def __init__(self):
        self.lock = Lock()
        self.providers = {name: ProviderState() for name in ('LRCLIB', 'Lyrics.ovh', 'Better Lyrics', 'LyricsHub', 'Pesni.net')}

    def find(self, track: Track | Path, *, cancelled: Callable[[], bool] | None = None) -> LyricsMatch | None:
        return next(self._matches(track, cancelled, versions=False), None)

    def versions(self, track: Track | Path, *, cancelled: Callable[[], bool] | None = None):
        yield from self._matches(track, cancelled, versions=True)

    def _matches(self, track, cancelled, *, versions):
        if cancelled is not None and cancelled():
            return
        if isinstance(track, Path):
            title, artist, album, duration = _probe(track)
            if duration is None or duration <= 0:
                raise AudioDurationUnavailable(tr('Длительность записи отсутствует в метаданных.'))
        else:
            title, artist, album = _metadata(track)
            duration = track.duration / 1000
        if not _key(title):
            return

        params = {'track_name': title}
        if artist:
            params['artist_name'] = artist
        errors = []
        found = False
        try:
            records = self._fetch('LRCLIB', f'{SEARCH_URL}?{urlencode(params)}', list) or []
            if versions:
                options = _lrclib_candidates(records, title, artist, album, duration)
                if artist or len({performer for _, performer, _ in options}) <= 1:
                    options.sort(key=lambda result: not result[0])
                    for text in dict.fromkeys(text for _, _, text in options):
                        if cancelled is not None and cancelled():
                            return
                        found = True
                        yield LyricsMatch(text, 'LRCLIB')
            elif text := _choose(records, title, artist, album, duration):
                found = True
                yield LyricsMatch(text, 'LRCLIB')
        except LyricsServiceError as error:
            errors.append(str(error))

        if cancelled is not None and cancelled():
            return
        if _key(artist):
            url = f'{OVH_URL}/{quote(artist, safe="")}/{quote(title, safe="")}'
            try:
                result = self._fetch('Lyrics.ovh', url, dict)
                lyrics = result.get('lyrics') if result else None
                if isinstance(lyrics, str):
                    lines = lyrics.strip().splitlines()
                    if lines and re.match(r'^paroles de la chanson\b', lines[0], re.IGNORECASE):
                        lines = lines[1:]
                    text = '\n'.join(lines).strip()
                    if text:
                        found = True
                        yield LyricsMatch(text, 'Lyrics.ovh')
            except LyricsServiceError as error:
                errors.append(str(error))

            for name, provider in (('Better Lyrics', self._better), ('LyricsHub', self._hub), ('Pesni.net', self._pesni)):
                if cancelled is not None and cancelled():
                    return
                try:
                    text = provider(title, artist, album, duration)
                    if text:
                        found = True
                        yield LyricsMatch(text, name)
                except LyricsServiceError as error:
                    errors.append(str(error))

        if errors and not found:
            raise LyricsServiceError(' '.join(errors))

    def _better(self, title: str, artist: str, album: str, duration: float) -> str:
        query = urlencode({'s': title, 'a': artist, 'al': album or title, 'd': round(duration)})
        result = self._fetch('Better Lyrics', f'{BETTER_URL}?{query}', dict)
        ttml = result.get('ttml') if result else None
        return _ttml_text(ttml) if isinstance(ttml, str) else ''

    def _hub(self, title: str, artist: str, album: str, duration: float) -> str:
        query = urlencode({'mode': 'songs', 'q': title})
        html = self._fetch('LyricsHub', f'{HUB_URL}/search?{query}', str)
        tried = set()
        text = self._hub_recordings(html, title, artist, duration, tried)
        if text:
            return text

        query = urlencode({'mode': 'artists', 'q': artist})
        html = self._fetch('LyricsHub', f'{HUB_URL}/search?{query}', str)
        links = _page_links(LyricsPage(html or ''), HUB_URL, r'/artist/[^/]+-\d+/?')
        url = next((url for url, label in links if _artist_key(label) == _artist_key(artist)
                    or _artist_key(_hub_slug(url)) == _artist_key(artist)), None)
        if url is None:
            return ''
        html = self._fetch('LyricsHub', url, str)
        return self._hub_recordings(html, title, artist, duration, tried)

    def _hub_recordings(self, html, title: str, artist: str, duration: float, tried: set[str]) -> str:
        links = _page_links(LyricsPage(html or ''), HUB_URL, r'/lyrics/[^/]+/[^/]+-\d+/?')
        candidates = [url for url, label in links if url not in tried
                      and (_key(label) == _key(title) or _key(_hub_slug(url)) == _key(title))]
        candidates.sort(key=lambda url: _artist_key(unquote(urlsplit(url).path.split('/')[2]).replace('-', ' '))
                        != _artist_key(artist))
        for url in list(dict.fromkeys(candidates))[:3]:
            tried.add(url)
            html = self._fetch('LyricsHub', url, str)
            page = LyricsPage(html or '')
            for record in page.recordings:
                length = _recording_length(record.get('duration'))
                if (record.get('@type') != 'MusicRecording' or not length
                        or abs(length - duration) > MAX_LENGTH_DIFFERENCE):
                    continue
                if _key(str(record.get('name', ''))) != _key(title) or not _credit_matches(record.get('byArtist'), artist):
                    continue
                for download, _ in _page_links(page, HUB_URL, r'/download/[^/]+-\d+\.lrc'):
                    lrc = self._fetch('LyricsHub', download, str)
                    text = _text({'syncedLyrics': lrc})
                    if text:
                        return text
        return ''

    def _pesni(self, title: str, artist: str, album: str, duration: float) -> str:
        query = urlencode({'q': f'{artist} {title}'})
        html = self._fetch('Pesni.net', f'{PESNI_URL}/search?{query}', str)
        expected = {_key(f'{artist} {title}'), _key(f'{title} {artist}')}
        links = _page_links(LyricsPage(html or ''), PESNI_URL, r'/text/[^/]+/[^/]+/?')
        for url in list(dict.fromkeys(url for url, label in links if _key(label) in expected))[:2]:
            html = self._fetch('Pesni.net', url, str)
            for record in LyricsPage(html or '').recordings:
                if _key(str(record.get('name', ''))) != _key(title) or not _credit_matches(record.get('composer'), artist):
                    continue
                lyric = record.get('lyrics')
                if isinstance(lyric, dict):
                    lyric = lyric.get('text')
                if isinstance(lyric, str) and lyric.strip():
                    return '\n'.join(lyric.strip().splitlines())
        return ''

    def _fetch(self, provider: str, url: str, expected: type):
        state = self.providers[provider]
        # Pace request starts for each provider, even across concurrent searches.
        with self.lock:
            now = monotonic()
            if now < state.blocked_until:
                raise LyricsServiceError(tr('{0} временно недоступен. Повторите поиск позже.', provider))
            begin = max(now, state.next_request)
            state.next_request = begin + 1.5
        delay = begin - monotonic()
        if delay > 0:
            sleep(delay)
        with self.lock:
            if monotonic() < state.blocked_until:
                raise LyricsServiceError(tr('{0} временно недоступен. Повторите поиск позже.', provider))
        accept = 'text/html, text/plain' if expected is str else 'application/json'
        request = Request(url, headers={'User-Agent': 'WaveText/1.1.0', 'Accept': accept})
        try:
            with urlopen(request, timeout=8) as response:
                data = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            code = error.code
            retry_after = error.headers.get('Retry-After', '').strip() if error.headers else ''
            error.close()
            if code == 404 or (code == 401 and provider == 'Better Lyrics'):
                with self.lock:
                    state.failures = 0
                return None
            if code == 429:
                seconds = min(int(retry_after), 86400) if re.fullmatch(r'\d{1,8}', retry_after) else 60
                self._failed(state, max(1, seconds))
                raise LyricsServiceError(tr('{0} ограничил частоту запросов. Повторите поиск позже.', provider)) from error
            self._failed(state)
            raise LyricsServiceError(tr('{0} вернул ошибку HTTP {1}.', provider, code)) from error
        except (URLError, OSError) as error:
            self._failed(state)
            raise LyricsServiceError(tr('Связь с {0} недоступна.', provider)) from error
        try:
            result = None
            if len(data) <= MAX_RESPONSE_BYTES:
                result = data.decode('utf-8-sig') if expected is str else json.loads(data)
        except (ValueError, UnicodeError) as error:
            self._failed(state)
            raise LyricsServiceError(tr('{0} вернул ответ, который не удалось прочитать.', provider)) from error
        if not isinstance(result, expected):
            self._failed(state)
            raise LyricsServiceError(tr('{0} вернул ответ неожиданного формата.', provider))
        with self.lock:
            state.failures = 0
        return result

    def _failed(self, state: ProviderState, cooldown: int = 0) -> None:
        with self.lock:
            state.failures += 1
            if cooldown or state.failures >= 3:
                state.blocked_until = max(state.blocked_until, monotonic() + (cooldown or 30))
