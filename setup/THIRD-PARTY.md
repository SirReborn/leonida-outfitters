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

The Python writers in `tools/psinw/`, `tools/studio/` and `setup.py` are Wardrobe Studio's own code. The recipe holds no game files:
item and template ids, hashes, our own names and prices, and our own pictures: tiles of the hairstyles and nails (`ttdb_ui.ttpf`), contact lenses and nail designs (`ttdb_peds.ttpf`). The game's files are read from your own game when the
setup runs and are never part of the download.

## Contact lenses
All 145 looks are drawn by our own scripts, from numbers. No photo and no picture of another mod or shop is in them.

## Nail designs
30 of the 59 new designs hold shapes traced from the 50 pictures below. We cut the shape out, traced its outline, reduced it to a few flat
colors and changed the colors. The pictures themselves are not in the download. The other 29 designs (cat eyes, French tips, fades,
chrome, glitter, marble, plaid and others) are drawn by our own scripts, from numbers.

The seven scans marked CC BY 2.0 are from the Biodiversity Heritage Library. Their pages on Wikimedia Commons name that licence beside the public
domain of the old books, so we credit them under it. **Changes were made:** traced, reduced to flat colors and recolored. The Biodiversity Heritage Library and the other sources did not make or
approve this mod. Each picture keeps its own licence.

| Picture | By | Licence | Used in |
|---|---|---|---|
| [American entomology, Plate 40](https://commons.wikimedia.org/wiki/File:American_entomology_%28Plate_40%29_%286026032895%29.jpg) | Thomas Say; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Blue Butterfly Garden |
| [British birds and their eggs, Plate 59 (1909)](https://commons.wikimedia.org/wiki/File:British_birds_and_their_eggs_%28Plate_59%29_%288452405873%29.jpg) | J. Maclair Boraston; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Swallow Tattoo Flash |
| [Curtis's botanical magazine, Plate 4257 (1846)](https://commons.wikimedia.org/wiki/File:Curtis%27s_botanical_magazine_%28Plate_4257%29_%288572645448%29.jpg) | Curtis's Botanical Magazine, artist not named on the page; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Luna Moth Night |
| [Ichthyologie, Plate 205 (1796)](https://commons.wikimedia.org/wiki/File:Ichthyologie;_ou,_Histoire_naturelle_des_poissons_%28Plate_205%29_%286918446678%29.jpg) | Marcus Elieser Bloch; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Coral Reef Fish |
| [Ichthyologie, Plate 216 (1796)](https://commons.wikimedia.org/wiki/File:Ichthyologie;_ou,_Histoire_naturelle_des_poissons_%28Plate_216%29_%287064532071%29.jpg) | Marcus Elieser Bloch; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Coral Reef Fish |
| [Köhler's Medizinal-Pflanzen, Plate 2 (1887)](https://commons.wikimedia.org/wiki/File:K%C3%B6hler%27s_Medizinal-Pflanzen_in_naturgetreuen_Abbildungen_mit_kurz_erl%C3%A4uterndem_Texte_%28Plate_2%29_%287118307733%29.jpg) | F. E. Köhler and others; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | Citrus Blossom Grove, Orange Slices |
| [The wonders of the animal kingdom, Plate 26 (1830)](https://commons.wikimedia.org/wiki/File:The_wonders_of_the_animal_kingdom_%28Plate_26%29_%288073874329%29.jpg) | Robert Huish; scan: Biodiversity Heritage Library | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | White Egret Marsh |
| [Honey Bee, NIH BioArt 626](https://commons.wikimedia.org/wiki/File:Honey_Bee_%28NIH_BioArt_626_-_660710%29.png) | Ryan Kissinger. Courtesy of NIAID | Public domain | Honey Bee Comb |
| [Chaetodon fremblii (1903)](https://commons.wikimedia.org/wiki/File:Chaetodon_fremblii.jpg) | David Starr Jordan and Barton Warren Evermann; NOAA Photo Library | Public domain (work of the US government) | Coral Reef Fish |
| [Pomological Watercolor POM00004113 (1929)](https://commons.wikimedia.org/wiki/File:Pomological_Watercolor_POM00004113.jpg) | L. C. C. Krieger; U.S. Department of Agriculture Pomological Watercolor Collection, National Agricultural Library | Public domain (work of the US government) | Strawberry Picnic |
| [Pomological Watercolor POM00004192 (1891)](https://commons.wikimedia.org/wiki/File:Pomological_Watercolor_POM00004192.jpg) | William Henry Prestele; U.S. Department of Agriculture Pomological Watercolor Collection, National Agricultural Library | Public domain (work of the US government) | Strawberry Picnic |
| [Pomological Watercolor POM00004215 (1905)](https://commons.wikimedia.org/wiki/File:Pomological_Watercolor_POM00004215.jpg) | Bertha Heiges; U.S. Department of Agriculture Pomological Watercolor Collection, National Agricultural Library | Public domain (work of the US government) | Strawberry Picnic |
| [Watermelon slice, rawpixel 5908283](https://www.rawpixel.com/image/5908283/image-public-domain-plant-fruit) | author not known; rawpixel | CC0 as listed by Openverse; not confirmed on rawpixel | Watermelon Slices |
| [Holstein cow, rawpixel 6256539](https://www.rawpixel.com/image/6256539/image-vintage-public-domain-art) | author not known; rawpixel | CC0 as listed by Openverse; not confirmed on rawpixel | Soft Cow Print |
| [Bow clipart, rawpixel 6728793](https://www.rawpixel.com/image/6728793/vector-public-domain-ribbon-illustrations) | author not known; rawpixel | CC0 as listed by Openverse; not confirmed on rawpixel | Pink Satin Bows |
| [Pink Cherry Blossom](https://commons.wikimedia.org/wiki/File:Pink_Cherry_Blossom.jpg) | photographer not known; pxhere | CC0 | Cherry Blossom Branch |
| [Coccinella quinquepunctata, from Beetles of Russia (1905 to 1915)](https://commons.wikimedia.org/wiki/File:Coccinella.quinquepunctata.jacobs24.jpg) | G. G. Jacobson (book); artist not known | Public domain | Ladybug Daisy Day, Red Mushroom Ring |
| [Dagger, DP159260](https://commons.wikimedia.org/wiki/File:Dagger_MET_DP159260.jpg) | The Metropolitan Museum of Art | CC0 | Rose Dagger Black, Swallow Tattoo Flash |
| [Nature neighbors, Plate 266 (1914)](https://commons.wikimedia.org/wiki/File:Nature_neighbors_%28Plate_266%29_%286276925194%29.jpg) | N. M. Banta and others; scan: Biodiversity Heritage Library | Public domain in the United States; other countries not checked | Seashell Shore |
| [Nature neighbors, Plate 501 (1914)](https://commons.wikimedia.org/wiki/File:Nature_neighbors_%28Plate_501%29_%286276924246%29.jpg) | N. M. Banta and others; scan: Biodiversity Heritage Library | Public domain in the United States; other countries not checked | Beach Towel Stripes, Sea Turtle Swim, Seashell Shore |
| [The waterlilies, Plate 26 (1905)](https://commons.wikimedia.org/wiki/File:The_waterlilies_%28Plate_26%29_%286914803470%29.jpg) | Henry S. Conrad; scan: Biodiversity Heritage Library | Public domain in the United States; other countries not checked | White Egret Marsh |
| [Vintage illustrations by May Rivers, 127 (1894)](https://commons.wikimedia.org/wiki/File:Vintage_illustrations_by_Miss_May_Rivers_digitally_enhanced_by_rawpixel_127.jpg) | May Rivers; digitally enhanced by rawpixel | Public domain | Cherry Gingham |
| [Osteographia, ornament N055711-34 (1733)](https://commons.wikimedia.org/wiki/File:Osteographia,_or_the_anatomy_of_the_bones_Fleuron_N055711-34.png) | William Cheselden; scan: Fleuron, Cambridge University Library | Public domain | Bone Study Black |
| [Osteographia, ornament N055711-7 (1733)](https://commons.wikimedia.org/wiki/File:Osteographia,_or_the_anatomy_of_the_bones_Fleuron_N055711-7.png) | William Cheselden; scan: Fleuron, Cambridge University Library | Public domain | Bone Study Black |
| [Osteographia, body 2 (1733)](https://commons.wikimedia.org/wiki/File:William_Cheselden_body2.jpg) | William Cheselden, engraved by Gerard van der Gucht and Mr. Shinevoet | Public domain | Bone Study Black |
| [The book of butterflies, sphinxes and moths, Plate XVII (1832)](https://commons.wikimedia.org/wiki/File:The_book_of_butterflies,_sphinxes_and_moths_%28Plate_XVII%29_%286800118626%29.jpg) | Brown; scan: Biodiversity Heritage Library | Public domain | Blue Butterfly Garden |
| [N158 (hibiscus)](https://commons.wikimedia.org/wiki/File:N158_w1150_-_Flickr_-_BioDivLibrary.jpg) | Biodiversity Heritage Library | Public domain | Blue Butterfly Garden, Hot Pink Flamingo, Red Hibiscus Night |
| [n254 (scallop shells)](https://www.flickr.com/photos/61021753@N02/8550783359) | Biodiversity Heritage Library | Public domain mark | Pink Scallop Shells, Seashell Shore |
| [n18 (scallop shells)](https://www.flickr.com/photos/61021753@N02/5987292717) | Biodiversity Heritage Library | Public domain mark | Pink Scallop Shells |
| [n212 (scallop shells)](https://www.flickr.com/photos/61021753@N02/6031776303) | Biodiversity Heritage Library | Public domain mark | Pink Scallop Shells |
| [Naturgeschichte des Pflanzenreichs, Plate XXVII, Citrus limon](https://commons.wikimedia.org/wiki/File:Naturgeschichte_des_Pflanzenreichs_Tafel_XXVII-Citrus_limon.jpg) | Jacob Sturm (named with a question mark on the page); edited by Bff | Public domain | Citrus Blossom Grove, Orange Slices |
| [Ananas fructu ovato (1772)](https://commons.wikimedia.org/wiki/File:Ananas_fructu_ovato,_carne_albida_-_Carduus_Brasilianus,_foliis_Aloes._%28Pineapple%29_%28NYPL_b14444147-1125000%29.jpg) | scan: The New York Public Library | Public domain | Golden Pineapple |
| [Rosa gallica purpuro-violacea magna (1824)](https://commons.wikimedia.org/wiki/File:Redoute_-_Rosa_gallica_purpuro-violacea_magna.jpg) | Pierre-Joseph Redouté | Public domain | Pink Rose Garden, Rose Dagger Black, Swallow Tattoo Flash |
| [Rosa gallica flore giganteo](https://commons.wikimedia.org/wiki/File:Redoute_-_Rosa_gallica_flore_giganteo_-_brighter.jpg) | Pierre-Joseph Redouté; brightened by Ashaio | Public domain | Pink Rose Garden |
| [Hexacoralla (1904)](https://commons.wikimedia.org/wiki/File:Haeckel_Hexacoralla.jpg) | Ernst Haeckel | Public domain | Coral Reef Fish |
| [Amanita muscaria, from Pilze der Heimat (1913)](https://commons.wikimedia.org/wiki/File:Amanita-muscaria-gramberg-1913-pilzederheimatei00gram_0143.jpg) | Emil Doerstling | Public domain | Red Mushroom Ring |
| [Actias luna, from Field Book of Insects (1918)](https://commons.wikimedia.org/wiki/File:Actias_Luna_Fieldbookofinsec00lutz_0195.jpg) | Edna Libby Beutenmüller | Public domain | Luna Moth Night |
| [Leucanthemum vulgare](https://commons.wikimedia.org/wiki/File:Leucanthemum_vulgare15.06.07.JPG) | Victor M. Vicente Selvas | Public domain, given by the author | Ladybug Daisy Day, Strawberry Picnic, White Daisies |
| [Viola tricolor pansy flower](https://commons.wikimedia.org/wiki/File:Viola_tricolor_pansy_flower_close_up.jpg) | Photos Public Domain | Public domain, given by the author | Pansy Faces |
| [Turtle](https://commons.wikimedia.org/wiki/File:Turtle_%28PSF%29.png) | Pearson Scott Foresman | Public domain, given by the publisher | Sea Turtle Swim, White Egret Marsh |
| [Snowy Heron, or White Egret (1835)](https://commons.wikimedia.org/wiki/File:Robert_Havell_after_John_James_Audubon,_Snowy_Heron,_or_White_Egret,_1835,_NGA_32380.jpg) | Robert Havell after John James Audubon; National Gallery of Art | CC0 | White Egret Marsh |
| [American Flamingo (1838)](https://commons.wikimedia.org/wiki/File:Robert_Havell_after_John_James_Audubon,_American_Flamingo,_1838,_NGA_32572.jpg) | Robert Havell after John James Audubon; National Gallery of Art | CC0 | Hot Pink Flamingo |
| [White cowboy hat from Calgary](https://commons.wikimedia.org/wiki/File:White_cowboy_hat_from_Calgary.jpg) | RandomKatze | CC0 | Rodeo Cowgirl |
| [White cowboy boots](https://wordpress.org/photos/photo/52164ef564/) | vatoyiit, WordPress Photo Directory | CC0 | Rodeo Cowgirl |
| [At Nalı, Safranbolu (horseshoe)](https://commons.wikimedia.org/wiki/File:At_Nal%C4%B1,_Safranbolu_2014.jpg) | Hamdigumus | CC0 | Rodeo Cowgirl |
| [Black-and-white Holstein cows](https://wordpress.org/photos/photo/4796b09d5f/) | lolodango, WordPress Photo Directory | CC0 | Soft Cow Print |
| [Dried Monstera Deliciosa Leaf](https://commons.wikimedia.org/wiki/File:Dried_Monstera_Deliciosa_Leaf.jpg) | Bored Botanist | CC0 | Hot Pink Flamingo |
| [Full moon in Sagittarius](https://commons.wikimedia.org/wiki/File:Full_moon_in_Sagittarius.jpg) | Joselodos | CC0 | Luna Moth Night |
| [Reflets de la lumière sur la surface d'une piscine](https://commons.wikimedia.org/wiki/File:Reflets_de_la_lumi%C3%A8re_sur_la_surface_d%27une_piscine.JPG) | Benoît Prieur | CC0 | Pool Water, Sea Turtle Swim |
| [Vertebra of California gray whale](https://commons.wikimedia.org/wiki/File:Vertebra_of_California_gray_whale_-_Mendocino_Coast_Botanical_Gardens_-_DSC02162.JPG) | Daderot | CC0 | Bone Study Black |
