"""Prepare and verify the two model snapshots used by the portable build."""
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.models'


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(block)
    return sha.hexdigest()


def prepare():
    models = json.loads((ROOT / 'models.lock.json').read_text(encoding='utf-8'))
    for size, spec in models.items():
        repo = f'Systran/faster-whisper-{size}'
        snapshot = CACHE / ('models--' + repo.replace('/', '--')) / 'snapshots' / spec['revision']
        if not all((snapshot / name).is_file() for name in spec['files']):
            from huggingface_hub import snapshot_download
            snapshot_download(repo_id=repo, revision=spec['revision'], cache_dir=CACHE,
                              allow_patterns=list(spec['files']), token=False)
        for name, expected in spec['files'].items():
            if digest(snapshot / name) != expected:
                raise ValueError(f'Checksum mismatch for {size}/{name}')
        print(f'{size}: verified {len(spec["files"])} files')


if __name__ == '__main__':
    prepare()
