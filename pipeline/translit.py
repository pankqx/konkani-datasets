"""Convert Konkani between Kannada script and Devanagari.

The two Brahmic blocks line up letter for letter (Devanagari = Kannada - 0x380),
with three Konkani-specific adjustments:

* Kannada has short and long e/o (ಎ/ಏ, ಒ/ಓ); Konkani Devanagari has one of each (ए, ओ).
* Mangalorean Kannada-script Konkani marks a word-final dead consonant with a virama
  (ಏಕ್); Devanagari Konkani leaves it bare (एक). The virama is dropped going to
  Devanagari and added back to a bare word-final consonant going to Kannada.
* Goan Devanagari spells a word-final i/u long (आनी); Mangalorean Kannada script spells it
  short (ಆನಿ). The two are swapped at word end.
* Kannada-only letters (ೞ, ಱ) and length marks have no Devanagari match and map to
  their nearest letters.

Goan Devanagari text (such as BPCC) also leaves out the vowel that is dropped inside a
word in speech (करचो is said karcho), while Mangalorean writing shows it (ಕರ್ಚೊ).
devanagari_to_kannada(..., schwa_deletion=True) adds those viramas by a simple rule: an
inherent vowel between a vowel and a single consonant that carries a vowel is dropped,
scanning right to left, never in the first or last syllable. Use it for Goan sources only,
not for text that came from Kannada script in the first place.
"""
import re
import unicodedata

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
    "\u090D": "\u0C8E", "\u0945": "\u0CC6",  # ऍ / ॅ (English a, as in सॅट) -> ಎ / ೆ
    "\u0972": "\u0C85",                      # ॲ -> ಅ
    "\u0934": "\u0CB3",                      # ऴ -> ಳ
    "\u0950": "\u0C93\u0C82",                # ॐ -> ಓಂ
    "\u0964": ".", "\u0965": ".", "\u0970": ".",  # danda, abbreviation sign: full stop
}
WORD_END = r"(?=[^\u0C80-\u0CFF\u200C\u200D]|$)"
DEV_WORD_END = r"(?=[^\u0900-\u097F\u200C\u200D]|$)"
DEV_C = "[\u0915-\u0939]\u093C?"
DEV_AKSHARA = re.compile(
    f"((?:{DEV_C}\u094D)*{DEV_C})([\u093E-\u094C\u0962\u0963\u094D]?)([\u0900-\u0903]*)"
    "|([\u0904-\u0914\u0960\u0961\u0972][\u0900-\u0903]*)|(.)", re.S)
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
    text = re.sub("\u0CBF" + WORD_END, "\u0CC0", text)  # final short i/u -> long, as Goan spelling
    text = re.sub("\u0CC1" + WORD_END, "\u0CC2", text)
    return "".join(_map(c, KN_TO_DEV_SPECIAL, 0x0C80, 0x0CFF, -OFFSET) for c in text)


def _delete_schwa(word):
    parts = []  # [text, consonants, kind] with kind "schwa", "vowel" or "dead"
    for m in DEV_AKSHARA.finditer(word):
        cluster, sign, mods, vowel, other = m.groups()
        if cluster:
            kind = "dead" if sign == "\u094D" else ("schwa" if not sign and not mods else "vowel")
            parts.append([m.group(0), cluster.count("\u094D") + 1, kind])
        else:
            parts.append([m.group(0), 0, "vowel" if vowel else "other"])
    if any(p[2] == "other" for p in parts):
        return word
    for i in range(len(parts) - 2, 0, -1):
        cur, prev, nxt = parts[i], parts[i - 1], parts[i + 1]
        last_bare = i + 1 == len(parts) - 1 and nxt[2] == "schwa"
        if (cur[2] == "schwa" and cur[1] == 1 and prev[2] != "dead" and nxt[1] == 1
                and nxt[2] in ("schwa", "vowel") and not last_bare):
            cur[0] += "\u094D"
            cur[2] = "dead"
    return "".join(p[0] for p in parts)


def devanagari_to_kannada(text, final_virama=True, schwa_deletion=False):
    text = unicodedata.normalize("NFC", text)  # splits क़ etc. into letter + nukta, which Kannada has
    text = text.replace("\u200C", "").replace("\u200D", "")
    if schwa_deletion:
        text = re.sub(r"[\u0900-\u0963\u0972]+", lambda m: _delete_schwa(m.group(0)), text)
    text = re.sub("\u0940" + DEV_WORD_END, "\u093F", text)  # final long i/u -> short
    text = re.sub("\u0942" + DEV_WORD_END, "\u0941", text)
    out = "".join(_map(c, DEV_TO_KN_SPECIAL, 0x0900, 0x097F, OFFSET) for c in text)
    if final_virama:  # bare word-final consonant -> add virama (Mangalorean convention)
        out = re.sub(r"([\u0C95-\u0CB9\u0CDE])(?=[^\u0C80-\u0CFF]|$)", "\\1\u0CCD", out)
    return out


LENGTH_FREE = str.maketrans({"\u0940": "\u093F", "\u0942": "\u0941", "\u0908": "\u0907", "\u090A": "\u0909"})


def for_model(kannada):
    """Kannada-script Konkani as fine-tuned models read it: Devanagari with long and short
    i/u merged. Mangalorean writing marks vowel length unevenly (ಪುಣ್ for Goan पूण, "but"), so
    merging lets a model trained on Goan pairs recognise Mangalorean words. Only for model
    input; text the model writes keeps its vowels."""
    return kannada_to_devanagari(kannada).translate(LENGTH_FREE)


def leftover(text):
    """Characters a conversion to Kannada could not place (still Devanagari or unassigned)."""
    return [c for c in text if "\u0900" <= c <= "\u097F" or ("\u0C80" <= c <= "\u0CFF" and unicodedata.category(c) == "Cn")]


if __name__ == "__main__":
    for s in ["ಹಾಂವ್ ತುಕಾ ಏಕ್ ಗಜಾಲ್ ಸಾಂಗ್ತಾಂ.", "ಮ್ಹಜೆಂ ನಾಂವ್ ರೊನಾಲ್ಡ್ ಆನಿ ಹಾಂವ್ ಮಂಗ್ಳುರಾಂತ್ ರಾವ್ತಾಂ."]:
        d = kannada_to_devanagari(s)
        print(s, "->", d, "->", devanagari_to_kannada(d))
