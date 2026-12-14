from dataclasses import dataclass, field, replace
import json
import os
from pathlib import Path

from batch import FolderSong
from lyrics import parse_lyrics, save_text


TERMINAL_STATES = {'saved', 'missing', 'error'}


def default_state_path() -> Path:
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'Stroki' / 'library.json'


def _absolute_path(value) -> Path | None:
    if isinstance(value, str) and value and '\x00' not in value:
        path = Path(value)
        if path.is_absolute():
            return path
    return None


def _entries(value):
    return value.items() if isinstance(value, dict) else ()


def _load_draft(data):
    if not isinstance(data, dict) or not isinstance(data.get('text'), str):
        return None
    text = data['text']
    if data.get('marks'):
        try:
            lines = parse_lyrics('\n'.join(data['lines']))
            marks, ends, word_timed = data['marks'], data['ends'], data['word_timed']
            if not (len(lines) == len(marks) == len(ends) == len(word_timed)):
                raise ValueError('incomplete timing data')
            for line, row, end, timed in zip(lines, marks, ends, word_timed):
                if (type(timed) is not bool or not isinstance(row, list)
                        or len(row) != (len(line.words) if timed else 1)
                        or any(type(mark) is not int or mark < 0 for mark in row)
                        or type(end) is not int or end < 0):
                    raise ValueError('invalid timing row')
            cues = {int(row): value for row, value in data['cues'].items()
                    if type(value) is int and value >= 0 and 0 <= int(row) < len(lines)}
            weak = frozenset((row, word) for row, word in data['weak']
                             if type(row) is int and type(word) is int
                             and 0 <= row < len(marks) and 0 <= word < len(marks[row]))
            return text, lines, marks, ends, word_timed, cues, weak
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
    return text, [], [], [], [], {}, frozenset()


def _save_draft(draft):
    text, lines, marks, ends, word_timed, cues, weak = draft
    return {'text': text, 'lines': [line.text for line in lines], 'marks': marks,
            'ends': ends, 'word_timed': word_timed, 'cues': cues, 'weak': sorted(weak)}


@dataclass
class FolderState:
    track: Path | None = None
    position: int = 0
    filter: str = 'Все статусы'
    outcomes: dict[Path, dict] = field(default_factory=dict)

    def remember(self, song: FolderSong):
        if song.state in TERMINAL_STATES:
            self.outcomes[song.audio] = {'state': song.state, 'note': song.note,
                                        'transcript': str(song.transcript) if song.transcript else None,
                                        'lrc': str(song.lrc) if song.lrc else None}
        else:
            self.outcomes.pop(song.audio, None)

    def restore(self, song: FolderSong) -> FolderSong:
        outcome = self.outcomes.get(song.audio)
        if outcome is None:
            return song
        transcript, lrc = (_absolute_path(outcome.get(key)) for key in ('transcript', 'lrc'))
        if (transcript, lrc) != (song.transcript, song.lrc):
            return song
        state = outcome['state']
        if ((state == 'saved' and song.state == 'existing')
                or (state != 'saved' and song.state in ('stopped', 'missing'))):
            return replace(song, state=state, note=outcome['note'])
        return song


class LibraryState:
    def __init__(self, path: Path):
        self.path = path
        self.active = None
        self.card_destination = None
        self.mark = None
        self.accent = None
        self.ui_language = None
        self.folders: dict[Path, FolderState] = {}
        self.drafts = {}
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, ValueError):
            return
        if not isinstance(data, dict):
            return
        self.card_destination = _absolute_path(data.get('card_destination'))
        if isinstance(data.get('mark'), str):
            self.mark = data['mark']
        if isinstance(data.get('accent'), str):
            self.accent = data['accent']
        if isinstance(data.get('ui_language'), str):
            self.ui_language = data['ui_language']
        for folder, record in _entries(data.get('folders')):
            path = _absolute_path(folder)
            if path is None or not isinstance(record, dict):
                continue
            track = _absolute_path(record.get('track'))
            position, status = record.get('position'), record.get('filter')
            current = FolderState(track if track and track.is_relative_to(path) else None,
                                  position if type(position) is int and position > 0 else 0,
                                  status if isinstance(status, str) else 'Все статусы')
            for audio, outcome in _entries(record.get('outcomes')):
                audio = _absolute_path(audio)
                if (audio and audio.is_relative_to(path) and isinstance(outcome, dict)
                        and outcome.get('state') in ('saved', 'missing', 'error')
                        and isinstance(outcome.get('note'), str)):
                    current.outcomes[audio] = outcome
            self.folders[path] = current
        active = _absolute_path(data.get('active'))
        self.active = active if active in self.folders else next(iter(self.folders), None)
        for audio, draft in _entries(data.get('drafts')):
            path = _absolute_path(audio)
            if path is not None and (decoded := _load_draft(draft)) is not None:
                self.drafts[path] = decoded

    def save(self):
        data = {
            'active': str(self.active) if self.active else None,
            'card_destination': str(self.card_destination) if self.card_destination else None,
            'mark': self.mark,
            'accent': self.accent,
            'ui_language': self.ui_language,
            'folders': {
                str(folder): {'track': str(state.track) if state.track else None, 'position': state.position,
                              'filter': state.filter, 'outcomes': {str(p): result for p, result in state.outcomes.items()}}
                for folder, state in self.folders.items()
            },
            'drafts': {str(audio): _save_draft(draft) for audio, draft in self.drafts.items()},
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        save_text(self.path, json.dumps(data, ensure_ascii=False))
