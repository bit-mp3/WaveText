from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
import os
import re
import tempfile
import unicodedata

from i18n import tr

COUNTDOWN_SECONDS = 3
LONG_PAUSE_MS = 10_000
LRC_TIME = r'\d+:[0-5]\d(?:[.,]\d{1,3})?'
LINE_TAG = re.compile(rf'\[({LRC_TIME})\]')
WORD_TAG = re.compile(rf'<({LRC_TIME})>')


@dataclass(frozen=True)
class Word:
    start: int
    stop: int
    key: str


@dataclass(frozen=True)
class Line:
    text: str
    words: tuple[Word, ...]


@dataclass(frozen=True)
class SavedLyrics:
    lines: list[Line]
    marks: list[list[int]]
    ends: list[int]
    word_timed: list[bool]
    countdowns: dict[int, int]


class TimingWarnings(int):
    """The warning count together with the affected (line, word) indexes."""

    def __new__(cls, positions):
        positions = frozenset(positions)
        warning = super().__new__(cls, len(positions))
        warning.positions = positions
        return warning


def key(text: str) -> str:
    normalized = unicodedata.normalize('NFKC', text).casefold()
    return ''.join(char for char in normalized if char.isalnum()).replace('ё', 'е')


def parse_lyrics(text: str) -> list[Line]:
    lines = []
    for raw in text.splitlines():
        value = raw.strip()
        if not value or re.fullmatch(r'\[[^\[\]]+\]', value):
            continue
        words = tuple(
            Word(match.start(), match.end(), normalized)
            for match in re.finditer(r'\S+', value)
            if (normalized := key(match.group()))
        )
        if words:
            lines.append(Line(value, words))
    if not lines:
        raise ValueError(tr('Вставьте текст песни или откройте файл TXT.'))
    return lines


def time_ms(value: float) -> int:
    if not isfinite(value):
        raise ValueError(tr('Получена недопустимая метка времени.'))
    return max(0, round(value * 1000))


def recover_timings(
    lines: list[Line], aligned: Iterable[tuple[str, float, float]], duration: int
) -> tuple[list[list[int]], list[int], int]:
    rendered = []
    character_starts, character_ends = [], []
    previous = 0
    for text, start, end in aligned:
        normalized = key(text)
        if not normalized:
            continue
        start_ms = min(duration, max(previous, time_ms(start)))
        end_ms = min(duration, max(start_ms, time_ms(end)))
        rendered.append(normalized)
        character_starts.extend([start_ms] * len(normalized))
        character_ends.extend([end_ms] * len(normalized))
        previous = start_ms

    expected = ''.join(word.key for line in lines for word in line.words)
    if ''.join(rendered) != expected:
        raise ValueError(tr('Модель не смогла сопоставить весь текст. Проверьте язык и версию песни.'))

    marks, line_ends, weak_positions = [], [], set()
    cursor = 0
    previous = -1
    for row_index, line in enumerate(lines):
        line_start = cursor
        row = []
        for word_index, word in enumerate(line.words):
            end = cursor + len(word.key)
            mark = character_starts[cursor]
            if character_ends[cursor] <= mark or mark <= previous:
                weak_positions.add((row_index, word_index))
            row.append(mark)
            previous = mark
            cursor = end
        marks.append(row)
        line_ends.append(max(character_ends[line_start:cursor]))
    weak = TimingWarnings(weak_positions)
    if weak * 2 > sum(len(line.words) for line in lines):
        raise ValueError(tr('В записи не удалось найти время для большинства слов. Проверьте текст и язык или попробуйте более точную модель.'))
    return marks, line_ends, weak


def countdown_starts(line_starts: list[int], line_ends: list[int]) -> dict[int, int]:
    countdowns = {}
    last_vocal_end = 0
    for index, (start, end) in enumerate(zip(line_starts, line_ends, strict=True)):
        if start - last_vocal_end >= LONG_PAUSE_MS:
            countdowns[index] = start - COUNTDOWN_SECONDS * 1000
        last_vocal_end = max(last_vocal_end, end)
    return countdowns


def format_stamp(milliseconds: int) -> str:
    minutes, centiseconds = divmod((milliseconds + 5) // 10, 6000)
    seconds, fraction = divmod(centiseconds, 100)
    return f'{minutes:02d}:{seconds:02d}.{fraction:02d}'


def parse_stamp(stamp: str) -> int:
    match = re.fullmatch(r'(\d+):([0-5]\d)[.,](\d{1,3})', stamp.strip())
    if match is None:
        raise ValueError(tr('Введите время в формате 00:12.50.'))
    minutes, seconds, fraction = match.groups()
    return (int(minutes) * 60 + int(seconds)) * 1000 + int(fraction.ljust(3, '0'))


def render_lrc(lines: list[Line], marks: list[list[int]], enhanced: bool,
               countdowns: Mapping[int, int] | None = None, word_timed: list[bool] | None = None) -> str:
    output = []
    for index, (line, times) in enumerate(zip(lines, marks, strict=True)):
        if countdowns and index in countdowns:
            for second in range(COUNTDOWN_SECONDS):
                stamp = format_stamp(countdowns[index] + second * 1000)
                word_tag = f'<{stamp}>' if enhanced and (word_timed is None or word_timed[index]) else ''
                output.append(f'[{stamp}]{word_tag}{COUNTDOWN_SECONDS - second}')
        text = line.text
        if enhanced and (word_timed is None or word_timed[index]):
            pieces = []
            cursor = 0
            for word, mark in zip(line.words, times, strict=True):
                # Put leading punctuation after the first time tag so the player
                # highlights it together with the first word.
                if cursor == 0:
                    pieces += [f'<{format_stamp(mark)}>', text[:word.stop]]
                else:
                    pieces += [text[cursor:word.start], f'<{format_stamp(mark)}>', text[word.start:word.stop]]
                cursor = word.stop
            pieces.append(text[cursor:])
            text = ''.join(pieces)
        output.append(f'[{format_stamp(times[0])}]{text}')
    return '\n'.join(output) + '\n'


def read_lyrics(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        text = data.decode('utf-16')
    else:
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = data.decode('cp1251')
    return text.replace('\r\n', '\n').replace('\r', '\n')


def read_lrc(path: Path) -> SavedLyrics:
    text = read_lyrics(path)
    offset_tag = re.search(r'^\[offset\s*:\s*([+-]?\d+)\]', text, re.MULTILINE | re.IGNORECASE)
    offset = -int(offset_tag[1]) if offset_tag else 0

    def milliseconds(stamp: str) -> int:
        return parse_stamp(stamp if '.' in stamp or ',' in stamp else stamp + '.0')

    rows = []
    for raw in text.splitlines():
        starts = []
        while match := LINE_TAG.match(raw):
            starts.append(milliseconds(match[1]))
            raw = raw[match.end():].lstrip()
        if starts and raw:
            pieces = WORD_TAG.split(raw)
            line_text = ''.join(pieces[::2])
            if not key(line_text) or re.fullmatch(r'\[[^\[\]]+\]', line_text.strip()):
                continue
            line = parse_lyrics(line_text)[0]
            word_stamps = [milliseconds(stamp) for stamp in pieces[1::2]]
            if len(word_stamps) == len(line.words) + 1 and not pieces[-1].strip():
                word_stamps.pop()
            has_words = len(word_stamps) == len(line.words)
            for start in starts:
                delta = start - starts[0] + offset
                start = max(0, start + offset)
                marks = [max(start, stamp + delta) for stamp in word_stamps] if has_words else [start] * len(line.words)
                rows.append((start, line, marks, has_words))
    rows.sort(key=lambda row: row[0])
    if not rows:
        raise ValueError(tr('В LRC нет строк с таймкодами.'))

    lines, marks, ends, word_timed = [], [], [], []
    countdowns = {}
    index = 0
    while index < len(rows):
        start, line, word_marks, has_words = rows[index]
        group = rows[index:index + COUNTDOWN_SECONDS + 1]
        if (len(group) == COUNTDOWN_SECONDS + 1 and start >= LONG_PAUSE_MS - COUNTDOWN_SECONDS * 1000
                and all(group[step][0] == start + step * 1000 and group[step][1].text == str(COUNTDOWN_SECONDS - step)
                        for step in range(COUNTDOWN_SECONDS)) and group[-1][0] == start + COUNTDOWN_SECONDS * 1000):
            countdowns[len(lines)] = start
            index += COUNTDOWN_SECONDS
            continue
        index += 1
        following = rows[index][0] if index < len(rows) else max(word_marks)
        word_marks = sorted(min(mark, following) for mark in word_marks)
        word_marks[0] = start
        lines.append(line)
        marks.append(word_marks)
        ends.append(following)
        word_timed.append(has_words)
    for row, start in countdowns.items():
        if row:
            ends[row - 1] = max(marks[row - 1][-1], start + COUNTDOWN_SECONDS * 1000 - LONG_PAUSE_MS)
    return SavedLyrics(lines, marks, ends, word_timed, countdowns)


def save_text(path: Path, text: str, *, replace_existing: bool = True) -> None:
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                     dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(text)
            handle.close()
            if replace_existing:
                temporary.replace(path)
            elif os.name == 'nt':
                # On Windows rename fails atomically if the destination exists.
                temporary.rename(path)
            else:
                path.hardlink_to(temporary)
        finally:
            temporary.unlink(missing_ok=True)


save_lrc = save_text
