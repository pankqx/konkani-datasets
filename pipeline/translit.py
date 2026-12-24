"""Convert Konkani between Kannada script and Devanagari.

The two Brahmic blocks line up letter for letter (Devanagari = Kannada - 0x380),
with three Konkani-specific adjustments:

* Kannada has short and long e/o (ಎ/ಏ, ಒ/ಓ); Konkani Devanagari has one of each (ए, ओ).
* Mangalorean Kannada-script Konkani marks a word-final dead consonant with a virama
  (ಏಕ್); Devanagari Konkani leaves it bare (एक). The virama is dropped going to
  Devanagari and added back to a bare word-final consonant going to Kannada.
* Kannada-only letters (ೞ, ಱ) and length marks have no Devanagari match and map to
  their nearest letters.
"""
import re

OFFSET = 0x380
KN_TO_DEV_SPECIAL = {
    "\u0C8E": "\u090F",  # ಎ -> ए
    "\u0C92": "\u0913",  # ಒ -> ओ
    "\u0CC6": "\u0947",  # ೆ -> े
    "\u0CCA": "\u094B",  # ೊ -> ो
    "\u0CDE": "\u0933",  # ೞ -> ळ
    "\u0CB1": "\u0930",  # ಱ -> र
    "\u0CD5": "", "\u0CD6": "",  # length marks
    "\u0CE6": "\u0966", "\u0CE7": "\u0967", "\u0CE8": "\u0968", "\u0CE9": "\u0969", "\u0CEA": "\u096A",
    "\u0CEB": "\u096B", "\u0CEC": "\u096C", "\u0CED": "\u096D", "\u0CEE": "\u096E", "\u0CEF": "\u096F",
}
DEV_TO_KN_SPECIAL = {
    "\u090F": "\u0C8F",  # ए -> ಏ
    "\u0913": "\u0C93",  # ओ -> ಓ
    "\u0947": "\u0CC6",  # े -> ೆ (Mangalorean writing mostly uses the short sign)
    "\u094B": "\u0CCA",  # ो -> ೊ
    "\u0911": "\u0C92", "\u0949": "\u0CCA",  # ऑ / ॉ (English o) -> ಒ / ೊ
    "\u0964": ".", "\u0965": ".",            # danda: Kannada-script Konkani uses a full stop
}
KN_CONSONANT = re.compile(r"[\u0C95-\u0CB9\u0CDE]$")
DEV_CONSONANT = "\u0915-\u0939\u0958-\u095F"


def _map(ch, special, lo, hi, offset):
    if ch in special:
        return special[ch]
    if lo <= ord(ch) <= hi:
        return chr(ord(ch) + offset)
    return ch


def kannada_to_devanagari(text):
    text = re.sub(r"\u0CCD(?=[^\u0C80-\u0CFF\u200C\u200D]|$)", "", text)  # drop word-final virama
    text = text.replace("\u200C", "").replace("\u200D", "")
    return "".join(_map(c, KN_TO_DEV_SPECIAL, 0x0C80, 0x0CFF, -OFFSET) for c in text)


def devanagari_to_kannada(text, final_virama=True):
    out = "".join(_map(c, DEV_TO_KN_SPECIAL, 0x0900, 0x097F, OFFSET) for c in text)
    if final_virama:  # bare word-final consonant -> add virama (Mangalorean convention)
        out = re.sub(r"([\u0C95-\u0CB9\u0CDE])(?=[^\u0C80-\u0CFF]|$)", "\\1\u0CCD", out)
    return out


if __name__ == "__main__":
    for s in ["ಹಾಂವ್ ತುಕಾ ಏಕ್ ಗಜಾಲ್ ಸಾಂಗ್ತಾಂ.", "ಮ್ಹಜೆಂ ನಾಂವ್ ರೊನಾಲ್ಡ್ ಆನಿ ಹಾಂವ್ ಮಂಗ್ಳುರಾಂತ್ ರಾವ್ತಾಂ."]:
        d = kannada_to_devanagari(s)
        print(s, "->", d, "->", devanagari_to_kannada(d))
