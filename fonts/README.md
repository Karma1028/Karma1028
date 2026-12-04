# Fonts — The Karma Times

All typefaces in this directory are distributed under the **SIL Open Font License 1.1 (OFL)** and downloaded directly from [github.com/google/fonts](https://github.com/google/fonts):

1. **UnifrakturMaguntia** (`UnifrakturMaguntia-Book.ttf`, licence `OFL-UnifrakturMaguntia.txt`)
   - Source: `https://raw.githubusercontent.com/google/fonts/main/ofl/unifrakturmaguntia/UnifrakturMaguntia-Book.ttf`
   - Usage: Newspaper masthead nameplate (`The Karma Times`).
2. **Playfair Display** (`PlayfairDisplay-Variable.ttf`, licence `OFL-PlayfairDisplay.txt`)
   - Source: `https://raw.githubusercontent.com/google/fonts/main/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf`
   - Usage: Lead & article headlines (`wght=900` and `wght=700` pinned via `fontTools.varLib.instancer`) and drop caps.
3. **Libre Caslon Text** (`LibreCaslonText-Regular.ttf`, `LibreCaslonText-Italic.ttf`, licence `OFL-LibreCaslonText.txt`)
   - Source: `https://raw.githubusercontent.com/google/fonts/main/ofl/librecaslontext/`
   - Usage: Body columns, dateline small caps, decks, bylines, captions, and letters.
4. **IBM Plex Mono** (`IBMPlexMono-Medium.ttf`, licence `OFL-IBMPlexMono.txt`)
   - Source: `https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexmono/IBMPlexMono-Medium.ttf`
   - Usage: Ticker tape, market figures, stat chips, weather ear, and edition metadata.

At press time, `scripts/press.py` subsets each font to the exact glyphs used in each SVG (`fontTools.subset`, `flavor="woff"`) and embeds it as a `data:font/woff;base64,...` URI so every SVG renders identically without external network requests.
