# Third-party parts of Wardrobe Studio Setup

| Part | Where | Author | Licence | What it does here |
|---|---|---|---|---|
| vicerpf 0.3.3 (+ Wardrobe Studio patches: sorted TOC on add, `edit`) | `tools/vicerpf/vicerpf.exe` | Ethan Aldrich | MIT | reads the game's archives (keys from your own game exe), writes the rebuilt archives |
| forge9 (`psin.rs`, inside vicerpf) | in vicerpf.exe | nineforge0 | MIT | PSIN reader |
| bcpack-rs (inside vicerpf) | in vicerpf.exe | Ahmet Dedeler | MIT OR Apache-2.0 | texture decoding (not used by the setup) |
| 248 Rust crates (inside vicerpf) | in vicerpf.exe | many | all permissive: MIT and/or Apache-2.0 (most), Unicode-3.0 (18 icu / zerovec crates), BSD-3-Clause (ogg, subtle), ISC (rustls-webpki, untrusted), Apache-2.0 AND ISC (ring, with its OpenSSL / CRYPTOGAMS notice), CDLA-Permissive-2.0 (webpki-roots), Zlib, Unlicense OR MIT, 0BSD option | full list: `crates.tsv` (to be replaced by `cargo about` output with every licence text before release) |
| Python 3.12.10, the unchanged "embeddable package" from python.org | `python/` | Python Software Foundation | PSF-2.0, and the licences of the parts inside it (OpenSSL, SQLite, libffi, zlib and others): `python/LICENSE.txt` | runs setup.py and the writers |

The Python writers in `tools/psinw/` and `setup.py` are Wardrobe Studio's own code. The recipe holds no game files:
item and template ids, hashes, our own names and prices, and our own pictures of the hairstyles (`ttdb_ui.ttpf`). The game's files are read from your own game when the
setup runs and are never part of the download.
