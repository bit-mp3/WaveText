import json
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, copy_metadata


root = Path(SPECPATH)
entry = root / 'stroki.py'

datas = collect_data_files('faster_whisper')
datas.append((str(root / 'assets' / 'marks' / 'colors'), 'assets/marks/colors'))
datas.extend((str(path), 'assets/marks') for pattern in ('*-40.png', '*.ico')
             for path in (root / 'assets' / 'marks').glob(pattern))
for package in ('faster-whisper', 'stable-ts', 'ctranslate2', 'av', 'torch', 'torchaudio'):
    datas.extend(copy_metadata(package))

models = json.loads((root / 'models.lock.json').read_text(encoding='utf-8'))
for size, model in models.items():
    cache = root / '.models' / f'models--Systran--faster-whisper-{size}'
    snapshot = cache / 'snapshots' / model['revision']
    for filename in model['files']:
        source = snapshot / filename
        if not source.is_file():
            raise FileNotFoundError(source)
        datas.append((str(source), f'models/{size}'))

a = Analysis(
    [str(entry)],
    pathex=[str(root)],
    binaries=collect_dynamic_libs('ctranslate2'),
    datas=datas,
    hiddenimports=['tiktoken_ext.openai_public'],
    excludes=['whisper', 'numba', 'llvmlite', 'pytest', 'IPython', 'matplotlib', 'tensorflow'],
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='WaveText',
    console=False,
    upx=False,
    icon=str(root / 'assets' / 'marks' / '4-Sync.ico'),
    version=str(root / 'assets' / 'wavetext-version.txt'),
)
coll = COLLECT(exe, a.binaries, a.datas, name='WaveText', upx=False)
