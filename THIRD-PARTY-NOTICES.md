# Third-party notices — repository `daniespiritub/daid`

This repository holds the historical source of *DaniVex Mobilador*, the
predecessor of DaiD, plus the third-party programs it was built with. The
DaiD installer is published under Releases and carries its own, up-to-date
`THIRD-PARTY-NOTICES.md` inside the program folder.

The source code, images and texts written by DANIVEX are © 2026 DANIVEX,
all rights reserved, and are covered by `LICENSE.txt`. The third-party files
listed below are **not** covered by `LICENSE.txt`: each keeps its own licence,
and DANIVEX claims no authorship over them. They are redistributed unmodified.

*El código de DANIVEX está bajo `LICENSE.txt`. Los componentes de terceros
listados aquí conservan su propia licencia; los textos completos están en la
carpeta `LICENSES` y junto a cada binario.*

Last reviewed: 2026-12-10.

## Python dependencies

The packages in `requirements*.txt` (CustomTkinter, Pillow, psutil, pypresence
and others) are **not** included in this repository; they are downloaded from
PyPI under their own licences when you build.

## Modern edition — `resources/scrcpy`, `resources/modern/scrcpy` (scrcpy 4.0 package)

| Component | Version | Licence | Text | Source |
|---|---|---|---|---|
| scrcpy (`scrcpy.exe`, `scrcpy-server`) — © Genymobile, © Romain Vimont | 4.0 | Apache-2.0 | `LICENSE.txt` in each folder, `LICENSES/third-party/Apache-2.0.txt` | https://github.com/Genymobile/scrcpy/releases/tag/v4.0 |
| FFmpeg (`avcodec-62`, `avformat-62`, `avutil-60`, `swresample-6`) | 8.1.1, LGPL build (no `--enable-gpl`, no `--enable-nonfree`) | LGPL-2.1-or-later | `LICENSES/third-party/LGPL-2.1.txt`, `FFmpeg-LICENSE.md` | https://ffmpeg.org/releases/ffmpeg-8.1.1.tar.xz (SHA-256 `b6863adde98898f42602017462871b5f6333e65aec803fdd7a6308639c52edf3`); build recipe: https://github.com/Genymobile/scrcpy/blob/v4.0/app/deps/ffmpeg.sh |
| dav1d (statically linked in `avcodec-62`) — © VideoLAN and dav1d authors | 1.5.3 | BSD-2-Clause | `LICENSES/third-party/dav1d-BSD-2-Clause.txt` | https://code.videolan.org/videolan/dav1d/-/archive/1.5.3/dav1d-1.5.3.tar.gz |
| zlib (statically linked) — © Jean-loup Gailly and Mark Adler | as built by scrcpy 4.0 | Zlib | not required for binaries | https://zlib.net |
| SDL3 (`SDL3.dll`) — © Sam Lantinga | 3.4.8 | Zlib | `LICENSES/third-party/SDL3-Zlib.txt` | https://github.com/libsdl-org/SDL/releases/tag/release-3.4.8 |
| libusb (`libusb-1.0.dll`) | 1.0.29 | LGPL-2.1-or-later | `LICENSES/third-party/LGPL-2.1.txt`, `libusb-AUTHORS.txt` | https://github.com/libusb/libusb/archive/refs/tags/v1.0.29.tar.gz (SHA-256 `7c2dd39c0b2589236e48c93247c986ae272e27570942b4163cb00a060fcf1b74`) |
| `adb.exe`, `AdbWinApi.dll`, `AdbWinUsbApi.dll` (Android SDK Platform-Tools) — © Google LLC / Android Open Source Project | 37.0.0 (as in the scrcpy 4.0 package; also in `resources/platform-tools`, `resources/modern/platform-tools`) | Android Software Development Kit License Agreement (binaries); Apache-2.0 and others for the open-source parts | `NOTICE.txt` in the platform-tools folders, https://developer.android.com/studio/terms |

## Legacy edition — `resources/legacy` (Windows 7 / 8 / 8.1)

| Component | Version | Licence | Text | Source |
|---|---|---|---|---|
| scrcpy (`scrcpy.exe`, `scrcpy-server`) | 2.5 | Apache-2.0 | `resources/legacy/scrcpy/LICENSE.txt` | https://github.com/Genymobile/scrcpy/releases/tag/v2.5 |
| FFmpeg (`avcodec-61`, `avformat-61`, `avutil-59`, `swresample-5`) | 7.0.1, LGPL build | LGPL-2.1-or-later | `LICENSES/third-party/LGPL-2.1.txt`, `FFmpeg-LICENSE.md` | https://ffmpeg.org/releases/ffmpeg-7.0.1.tar.xz (SHA-256 `bce9eeb0f17ef8982390b1f37711a61b4290dc8c2a0c1a37b5857e85bfb0e4ff`); build recipe: https://github.com/Genymobile/scrcpy/blob/v2.5/app/deps/ffmpeg.sh |
| SDL2 (`SDL2.dll`) — © Sam Lantinga | 2.30.4 | Zlib | `LICENSES/third-party/SDL2-Zlib.txt` | https://github.com/libsdl-org/SDL/releases/tag/release-2.30.4 |
| libusb (`libusb-1.0.dll`) | 1.0.27 | LGPL-2.1-or-later | `LICENSES/third-party/LGPL-2.1.txt`, `libusb-AUTHORS.txt` | https://github.com/libusb/libusb/archive/refs/tags/v1.0.27.tar.gz (SHA-256 `e8f18a7a36ecbb11fb820bd71540350d8f61bcd9db0d2e8c18a6fb80b214a3de`) |
| Android SDK Platform-Tools (`adb`, `fastboot`, `sqlite3`, `mke2fs`, `make_f2fs`, `etc1tool`, `hprof-conv`, `libwinpthread-1.dll`) | 35.0.0 | Android Software Development Kit License Agreement; Apache-2.0, BSD, public domain (SQLite) and others for the open-source parts | `resources/legacy/platform-tools/NOTICE.txt` | https://developer.android.com/tools/releases/platform-tools |

## LGPL source offer

FFmpeg and libusb are dynamically linked and redistributed unmodified, as
built by the scrcpy project. The exact source code is available at the links
above (the SHA-256 values are the ones pinned by the scrcpy build recipes).
If a link stops working, write to DANIVEX through https://danivex.com/legal
and we will send the corresponding source for at least three years after the
last distribution, at no charge beyond the cost of delivery. You may replace
these DLLs with your own builds.

## Trademarks

Free Fire and Garena are trademarks of Garena International / Sea Ltd.
Android and Google are trademarks of Google LLC. Discord, TikTok, YouTube,
Ko-fi and PayPal are trademarks of their owners. DaiD and DaniVex Mobilador
are not affiliated with, sponsored or endorsed by any of them.
