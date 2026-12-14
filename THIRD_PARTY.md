# WaveText third-party components

The Windows archive includes the Python runtime, audio libraries and two local speech models. The components below retain their respective licenses. See the license files under `licenses` and `_internal` in the extracted folder.

## Speech alignment

- [OpenAI Whisper](https://github.com/openai/whisper) supplies the original speech models. WaveText uses the CTranslate2 conversions of [base](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66) and [small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) by SYSTRAN. The source repository records the file digests in `models.lock.json`.
- [stable-ts](https://github.com/jianfch/stable-ts), [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [CTranslate2](https://github.com/OpenNMT/CTranslate2) perform alignment and inference.
- [PyTorch](https://github.com/pytorch/pytorch), [TorchAudio](https://github.com/pytorch/audio), [NumPy](https://github.com/numpy/numpy), [ONNX Runtime](https://github.com/microsoft/onnxruntime) and [Tokenizers](https://github.com/huggingface/tokenizers) provide supporting libraries.

## Runtime and audio

- [Python](https://www.python.org/), [Tcl/Tk](https://www.tcl.tk/) and [PyInstaller](https://github.com/pyinstaller/pyinstaller) provide the desktop runtime and packaging.
- [PyAV](https://github.com/PyAV-Org/PyAV) handles audio decoding and resampling. Its Windows wheel includes shared [FFmpeg](https://ffmpeg.org/) libraries and codecs in `_internal/av.libs`. See [PyAV's build sources](https://github.com/PyAV-Org/pyav-ffmpeg) and [FFmpeg sources](https://ffmpeg.org/download.html).

## Online services

LRCLIB, Lyrics.ovh, Better Lyrics, LyricsHub and Pesni.net are independent services. The release includes no music library, user accounts, API credentials or catalog of song lyrics.
