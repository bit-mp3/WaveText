"""Package a clean WaveText one-folder build and verify its ZIP and model hashes."""
from argparse import ArgumentParser
from importlib.metadata import distributions
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from prepare_models import ROOT, digest


def extra_licenses():
    yield Path(sys.base_prefix) / 'LICENSE.txt', 'licenses/Python.txt'
    for package in distributions():
        name = package.metadata['Name']
        if name.lower() in ('pip', 'pyinstaller-hooks-contrib', 'pefile', 'altgraph', 'pywin32-ctypes'):
            continue
        for item in package.files or ():
            if '..' in item.parts or item.is_absolute() or len(item.parts) > 3:
                continue
            if item.name.upper().split('.')[0] not in ('LICENSE', 'COPYING', 'NOTICE', 'THIRDPARTYNOTICES'):
                continue
            if item.suffix.lower() not in ('', '.md', '.txt', '.rst'):
                continue
            yield Path(package.locate_file(item)), f'licenses/{name}/{item.name}'


def package(folder, output):
    models = json.loads((ROOT / 'models.lock.json').read_text(encoding='utf-8'))
    for size, spec in models.items():
        for filename, expected in spec['files'].items():
            path = folder / '_internal' / 'models' / size / filename
            if digest(path) != expected:
                raise ValueError(f'Unexpected model data in {path.name}')

    files = {'WaveText.exe': folder / 'WaveText.exe', 'THIRD_PARTY.md': ROOT / 'THIRD_PARTY.md'}
    for path in sorted((folder / '_internal').rglob('*')):
        if path.is_symlink() or path.suffix.lower() in ('.flac', '.mp3', '.lrc', '.ogg', '.wav', '.key', '.log'):
            raise ValueError(f'Unexpected file in build: {path.name}')
        if path.name.lower() in ('library.json', '.env', 'direct_url.json'):
            raise ValueError(f'Local state found: {path.name}')
        if path.is_file():
            files[path.relative_to(folder).as_posix()] = path
    for path, target in extra_licenses():
        if path.is_file():
            files.setdefault(target, path)

    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, 'x', compression=ZIP_DEFLATED, compresslevel=3) as archive:
        for target, path in files.items():
            archive.write(path, 'WaveText/' + target)
    with ZipFile(output) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f'Bad ZIP entry: {bad}')
    checksum = digest(output)
    output.with_suffix('.zip.sha256').write_text(f'{checksum}  {output.name}\n', encoding='ascii')
    print(f'{len(files)} files, {output.stat().st_size} bytes, SHA-256 {checksum}')


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    package(args.folder, args.output)
