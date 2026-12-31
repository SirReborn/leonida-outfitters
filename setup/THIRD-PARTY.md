# Third-party parts of Wardrobe Studio Setup

| Part | Where | Author | Licence | What it does here |
|---|---|---|---|---|
| vicerpf 0.3.3 (+ Wardrobe Studio patches: sorted TOC on add, `edit`) | `tools/vicerpf/vicerpf.exe` | Ethan Aldrich | MIT | reads the game's archives (keys from your own game exe), writes the rebuilt archives |
| vicerpf's core library, changed (row order, cutting entries out, new entries after a pattern) | in `wssign.exe` in `tools/studio`, `tools/storesign`, `tools/bagmodels` and `tools/npcbags`, and the file reader `tools/studio/gamefile.py`, written after it | Ethan Aldrich | MIT | puts our small archives (store sign, bags, studio room) into the copy of data.rpf the setup makes |
| VISE, layout of its model writer (`drawable_write.py`) | followed in `tools/studio/shellmodel.py` and `tools/storesign/sign_model.py` | letilav0 | MIT | how a changed model file is written |
| forge9 (`psin.rs`, inside vicerpf) | in vicerpf.exe | nineforge0 | MIT | PSIN reader |
| bcpack-rs (inside vicerpf) | in vicerpf.exe | Ahmet Dedeler | MIT OR Apache-2.0 | texture decoding (not used by the setup) |
| 248 Rust crates (vicerpf's build: 212 linked into it, 36 used only while compiling), and Microsoft's WebView2 loader | in vicerpf.exe | many | all permissive: MIT and/or Apache-2.0 (most), Unicode-3.0 (icu / zerovec crates and others), BSD-3-Clause (ogg, subtle, the WebView2 loader), ISC (rustls-webpki, untrusted), Apache-2.0 AND ISC (ring, with its OpenSSL / CRYPTOGAMS notices), CDLA-Permissive-2.0 (webpki-roots), Zlib, Unlicense OR MIT, 0BSD option | every crate with its copyright line and licence text: `CRATE-LICENCES.txt` |
| 29 Rust crates (inside `wssign.exe`) | in `wssign.exe` | many | all permissive: MIT OR Apache-2.0 (most), MIT (generic-array, simd-adler32, zmij), Unlicense OR MIT (memchr), MIT OR Zlib OR Apache-2.0 (miniz_oxide), 0BSD OR MIT OR Apache-2.0 (adler2) | compression, checksums and reading JSON; licence texts in `CRATE-LICENCES.txt` |
| Python 3.12.10, the unchanged "embeddable package" from python.org | `python/` | Python Software Foundation | PSF-2.0, and the licences of the parts inside it (OpenSSL, SQLite, libffi, zlib and others): `python/LICENSE.txt` | runs setup.py and the writers |

## Our vehicles
The claw marks on the Paragon are from [Triple scratches](https://game-icons.net/1x1/lorc/triple-scratches.html) by Lorc, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Changes were made.

## Our own code
The Python writers in `tools/psinw/`, `tools/studio/` and `setup.py` are Wardrobe Studio's own code. The recipe holds no game files:
item and template ids, hashes, our own names and prices, and our own pictures: tiles of the hairstyles and nails (`ttdb_ui.ttpf`), contact lenses and nail designs (`ttdb_peds.ttpf`). The game's files are read from your own game when the
setup runs and are never part of the download.

## Contact lenses
All 145 looks are drawn by our own scripts, from numbers. No photo and no picture of another mod or shop is in them.

## Nail designs
28 of the 111 designs hold shapes traced from the 32 pictures below. We cut the shape out, traced its outline, reduced it to a few tones
and changed the colors. The pictures themselves are not in the download. The other 83 designs are drawn by our own scripts, from numbers.

The 3 scans marked CC BY 2.0 are from the Biodiversity Heritage Library. Their pages on Wikimedia Commons name that licence beside the public
domain of the old books, so we credit them under it. **Changes were made:** traced, reduced to a few tones and recolored. The Biodiversity Heritage Library and the other sources did not make or
approve this mod. Each picture keeps its own licence.

| Picture | By | Licence | Used in |
|---|---|---|---|
| [American entomology, Plate 40](https://commons.wikimedia.org/wiki/File:American_entomology_%28Plate_40%29_%286026032895%29.jpg) | Thomas Say; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Blue Butterfly Garden |
| [Ichthyologie, Plate 205 (1796)](https://commons.wikimedia.org/wiki/File:Ichthyologie;_ou,_Histoire_naturelle_des_poissons_%28Plate_205%29_%286918446678%29.jpg) | Marcus Elieser Bloch; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Coral Reef Fish |
| [The wonders of the animal kingdom, Plate 26 (1830)](https://commons.wikimedia.org/wiki/File:The_wonders_of_the_animal_kingdom_%28Plate_26%29_%288073874329%29.jpg) | Robert Huish; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | White Egret Marsh |
| [Honey Bee, NIH BioArt 626](https://commons.wikimedia.org/wiki/File:Honey_Bee_%28NIH_BioArt_626_-_660710%29.png) | Ryan Kissinger. Courtesy of NIAID | Public domain | Honey Bee Comb |
| [Chaetodon fremblii (1903)](https://commons.wikimedia.org/wiki/File:Chaetodon_fremblii.jpg) | David Starr Jordan and Barton Warren Evermann; NOAA Photo Library | Public domain (work of the US government) | Coral Reef Fish |
| [Pink Cherry Blossom](https://commons.wikimedia.org/wiki/File:Pink_Cherry_Blossom.jpg) | photographer not known; pxhere | CC0 | Cherry Blossom Branch |
| [Coccinella quinquepunctata, from Beetles of Russia (1905 to 1915)](https://commons.wikimedia.org/wiki/File:Coccinella.quinquepunctata.jacobs24.jpg) | G. G. Jacobson (book); artist not known | Public domain | Ladybug Daisy Day |
| [Dagger, DP159260](https://commons.wikimedia.org/wiki/File:Dagger_MET_DP159260.jpg) | The Metropolitan Museum of Art | CC0 | Rose Dagger Black |
| [Nature neighbors, Plate 266 (1914)](https://commons.wikimedia.org/wiki/File:Nature_neighbors_%28Plate_266%29_%286276925194%29.jpg) | N. M. Banta and others; scan: Biodiversity Heritage Library | Public domain in the United States; other countries not checked | Seashell Shore |
| [Nature neighbors, Plate 501 (1914)](https://commons.wikimedia.org/wiki/File:Nature_neighbors_%28Plate_501%29_%286276924246%29.jpg) | N. M. Banta and others; scan: Biodiversity Heritage Library | Public domain in the United States; other countries not checked | Sea Turtle Swim |
| [The waterlilies, Plate 26 (1905)](https://commons.wikimedia.org/wiki/File:The_waterlilies_%28Plate_26%29_%286914803470%29.jpg) | Henry S. Conrad; scan: Biodiversity Heritage Library | Public domain in the United States; other countries not checked | Luna Moth Night |
| [Osteographia, ornament N055711-34 (1733)](https://commons.wikimedia.org/wiki/File:Osteographia,_or_the_anatomy_of_the_bones_Fleuron_N055711-34.png) | William Cheselden; scan: Fleuron, Cambridge University Library | Public domain | Bone Study Black |
| [Osteographia, ornament N055711-7 (1733)](https://commons.wikimedia.org/wiki/File:Osteographia,_or_the_anatomy_of_the_bones_Fleuron_N055711-7.png) | William Cheselden; scan: Fleuron, Cambridge University Library | Public domain | Bone Study Black |
| [The book of butterflies, sphinxes and moths, Plate XVII (1832)](https://commons.wikimedia.org/wiki/File:The_book_of_butterflies,_sphinxes_and_moths_%28Plate_XVII%29_%286800118626%29.jpg) | Brown; scan: Biodiversity Heritage Library | Public domain | Blue Butterfly Garden |
| [N158 (hibiscus)](https://commons.wikimedia.org/wiki/File:N158_w1150_-_Flickr_-_BioDivLibrary.jpg) | Biodiversity Heritage Library | Public domain | Blue Butterfly Garden |
| [n254 (scallop shells)](https://www.flickr.com/photos/61021753@N02/8550783359) | Biodiversity Heritage Library | Public domain mark | Beach Towel Stripes |
| [Rosa gallica purpuro-violacea magna (1824)](https://commons.wikimedia.org/wiki/File:Redoute_-_Rosa_gallica_purpuro-violacea_magna.jpg) | Pierre-Joseph Redouté | Public domain | Blackberry Blossom, Cherry Gingham, Citrus Blossom Grove, Orange Slices, Pink Rose Garden, Rose Dagger Black |
| [Rosa gallica flore giganteo](https://commons.wikimedia.org/wiki/File:Redoute_-_Rosa_gallica_flore_giganteo_-_brighter.jpg) | Pierre-Joseph Redouté; brightened by Ashaio | Public domain | Pink Rose Garden |
| [Hexacoralla (1904)](https://commons.wikimedia.org/wiki/File:Haeckel_Hexacoralla.jpg) | Ernst Haeckel | Public domain | Coral Reef Fish |
| [Actias luna, from Field Book of Insects (1918)](https://commons.wikimedia.org/wiki/File:Actias_Luna_Fieldbookofinsec00lutz_0195.jpg) | Edna Libby Beutenmüller | Public domain | Luna Moth Night |
| [Leucanthemum vulgare](https://commons.wikimedia.org/wiki/File:Leucanthemum_vulgare15.06.07.JPG) | Victor M. Vicente Selvas | Public domain, given by the author | Ladybug Daisy Day, White Daisies |
| [Viola tricolor pansy flower](https://commons.wikimedia.org/wiki/File:Viola_tricolor_pansy_flower_close_up.jpg) | Photos Public Domain | Public domain, given by the author | Pansy Faces, Pressed Dark Pansies |
| [Turtle](https://commons.wikimedia.org/wiki/File:Turtle_%28PSF%29.png) | Pearson Scott Foresman | Public domain, given by the publisher | Sea Turtle Swim, White Egret Marsh |
| [Snowy Heron, or White Egret (1835)](https://commons.wikimedia.org/wiki/File:Robert_Havell_after_John_James_Audubon,_Snowy_Heron,_or_White_Egret,_1835,_NGA_32380.jpg) | Robert Havell after John James Audubon; National Gallery of Art | CC0 | White Egret Marsh |
| [Black-and-white Holstein cows](https://wordpress.org/photos/photo/4796b09d5f/) | lolodango, WordPress Photo Directory | CC0 | Soft Cow Print |
| [v12 463 Great Libellula](https://www.flickr.com/photos/97947597@N00/51554500297) | thecmn | Public Domain Mark | Scarab Shell |
| [Dahlia Flower](https://www.flickr.com/photos/89918055@N05/53125183428) | JOHN K THORNE | Public Domain Mark | Black Dahlia |
| [Chrysaora hysoscella](https://commons.wikimedia.org/wiki/File:Haeckel-Chrysaora-hysoscella.jpg) | Ernst Haeckel | Public domain | Night Jellyfish |
| [Ghost Orchid](https://commons.wikimedia.org/wiki/File:Ghost_Orchid_%2819492799873%29.jpg) | USFWS/Southeast | Public domain | Ghost Orchid |
| [Sitting cat silhouette with eye](https://commons.wikimedia.org/wiki/File:Sitting_cat_silhouette_with_eye.svg) | State Government of Victoria | Public domain | Midnight Kitten |
| [17th c Sun and Moon Engraved Image](https://commons.wikimedia.org/wiki/File:17th_c_Sun_and_Moon_Engraved_Image,_hand-colored.jpg) | Author not known | Public domain | Sun and Moon Cards |
| [Waterslang, kikkers en padden, RP-P-1896-A-19056 (1581 to 1656)](https://commons.wikimedia.org/wiki/File:Waterslang,_kikkers_en_padden,_RP-P-1896-A-19056.jpg) | Rijksmuseum | CC0 | Fine Line Serpent |
