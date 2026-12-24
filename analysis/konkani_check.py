"""Quick, rule-based checks on Kannada-script text: is it Konkani or Kannada, and is it readable?

Konkani written in Kannada script (Mangalorean) and the Kannada language share one
script, so script detection alone cannot separate them. Two signals do:

* Each language has frequent function words that the other lacks (ಆನಿ, ಹಾಂವ್, ಆಸಾ vs
  ಮತ್ತು, ಅವರು, ಇದೆ). This is the main test.
* Mangalorean Konkani words often end in a virama (್): ಹಾಂವ್, ಏಕ್. Saraswat (GSB)
  Konkani, like Kannada, ends words in vowels, so word endings only label the style.

OCR readability is estimated from junk characters and broken letter sequences
(a vowel sign or virama with no consonant before it).
"""
import re

KONKANI_WORDS = set("""
ಆನಿ ಹಾಂವ್ ಹಾಂವೆಂ ತುಂ ತೊ ತಿ ತೆಂ ಆಮಿ ತುಮಿ ಕಿತೆಂ ಕಶೆಂ ಕಿತ್ಯಾ ಆಸಾ ಆಸಾತ್ ಆಸ್ಲೊ ಆಸ್ಲಿ ಆಸ್ಲೆಂ
ನಾ ನಾಂತ್ ಜಾಲ್ಯಾರ್ ಪೂಣ್ ಮ್ಹಣ್ ಮ್ಹಣ್ತಾ ಮ್ಹಣಾಲೊ ಮ್ಹಜೆಂ ಮ್ಹಜ್ಯಾ ಮ್ಹಜೊ ಮ್ಹಜಿ ತುಜೆಂ ತುಜ್ಯಾ ತಾಚೆಂ
ತಾಚ್ಯಾ ತಾಣೆಂ ತಿಣೆಂ ಹ್ಯಾ ತ್ಯಾ ಏಕ್ ದೋನ್ ಜಾಲೊ ಜಾಲಿ ಜಾಲೆಂ ಜಾಲ್ಲೆಂ ಜಾತಾ ಕರುನ್ ಕೆಲೆಂ ಸಾಂಗ್ಲೆಂ
ಥಂಯ್ ಖಾತಿರ್ ವರ್ವಿಂ ಭಿತರ್ ಸಂಗಿಂ ಹೆಂ ಹಿ ಹೊ ಆಜ್ ದೆವ್ ಅಶೆಂ ತಶೆಂ ಕೊಣೆಂ ಜಾವ್ನ್ ಆಸ್ಚೆಂ ಆಮ್ಚೆಂ
ಆಮ್ಚ್ಯಾ ತುಮ್ಚೆಂ ತುಮ್ಚ್ಯಾ ಕರ್ತಾ ಕರ್ತಾತ್ ಕರ್ಚೆಂ ಮಾತ್ ಸಯ್ತ್ ಉಪ್ರಾಂತ್ ಆದಿಂ ಆತಾಂ
ಜಾಲ್ಲೊ ಜಾಲ್ಲೆ ಜಾಲ್ಲಿ ತಾಣೆ ಕೆಲ್ಲ ಕೆಲ್ಲೆ ದಿತ್ತಾ ಮೊಣು ಕಳ್ತಾ ಕೋರ್ನು ಜಾವ್ನು ಆಸ್ಸ ಆಸ್ಸಾ ಹಾಂವು
ತುಕ್ಕಾ ಮಕ್ಕಾ ತಾಕ್ಕಾ ಆಮ್ಗೆಲೆ ತುಗೆಲೆ ಮ್ಹಾಕಾ ತುಕಾ ತಾಕಾ ತಿಕಾ ಆಮ್ಕಾಂ ತುಮ್ಕಾಂ ತಾಂಕಾಂ
""".split())

KANNADA_WORDS = set("""
ಮತ್ತು ಹಾಗೂ ಈ ಅವರು ಅವನು ಅವಳು ಇದು ಅದು ಎಂದು ಎಂಬ ನಾನು ನೀನು ನಾವು ಇದೆ ಇಲ್ಲ ಮಾಡಿ ಮಾಡಿದ
ಆಗಿ ಆದರೆ ಹೇಳಿದ ಬಂದ ಎಲ್ಲ ಒಂದು ಎರಡು ಮೇಲೆ ಜೊತೆ ಬಗ್ಗೆ ಅವರ ಇವರು ಕೂಡ ಅಲ್ಲ ಇರುವ ನಮ್ಮ ನಿಮ್ಮ
ಅವರಿಗೆ ಅದರ ಇದರ ಎಂಬುದು ಹೀಗೆ ಹಾಗೆ ಏನು ಯಾಕೆ ಹೇಗೆ ಇತ್ತು ಇದ್ದ ಆಯಿತು ಮಾಡುವ ಬೇಕು ಸಹ
""".split())

KANNADA_LETTERS = re.compile(r"[\u0C80-\u0CFF]+")
CONSONANT = "\u0C95-\u0CB9\u0CDE\u0CBC"           # consonants and nukta
SIGN = "\u0CBE-\u0CCD"                               # vowel signs and virama
# Broken OCR: a vowel sign or virama with no consonant before it, or anusvara/visarga
# opening a word. (Anusvara after a vowel sign, as in ಬೆಂ, is normal.)
BROKEN = re.compile(rf"(^|[^{CONSONANT}\u200C\u200D])[{SIGN}]|^[\u0C82\u0C83]")
ALLOWED_OTHER = re.compile(r"[\s0-9.,;:!?'\"()\-–—“”‘’/%\u0964\u0965\u200C\u200D]")


def words(text):
    return KANNADA_LETTERS.findall(text)


def check(text):
    """Return language and OCR-quality signals for a block of Kannada-script text."""
    ws = words(text)
    n = len(ws) or 1
    virama_final = sum(w.endswith("\u0CCD") for w in ws) / n
    kon = sum(w in KONKANI_WORDS for w in ws)
    kan = sum(w in KANNADA_WORDS for w in ws)
    broken_early = sum(1 for w in ws if BROKEN.search(w)) / n
    if not ws:
        verdict = "empty"
    elif broken_early > 0.25:
        verdict = "unreadable"
    elif kon >= 2 * kan and kon >= 0.005 * len(ws):
        verdict = "konkani"
    elif kan >= 2 * kon and kan >= 0.005 * len(ws):
        verdict = "kannada"
    else:
        verdict = "unclear"
    nonspace = [c for c in text if not c.isspace()]
    junk = sum(1 for c in nonspace
               if not ("\u0C80" <= c <= "\u0CFF" or ALLOWED_OTHER.match(c) or c.isascii())) / (len(nonspace) or 1)
    broken = sum(1 for w in ws if BROKEN.search(w)) / n
    # Mangalorean (mostly Catholic) writing ends many words in a virama (ಏಕ್); Saraswat (GSB)
    # writing ends them in a vowel (ವೊಚ್ಚುನು). Both are Konkani.
    style = "mangalorean" if virama_final >= 0.12 else "saraswat"
    return {"words": len(ws), "virama_final": round(virama_final, 3), "style": style, "konkani_hits": kon,
            "kannada_hits": kan, "verdict": verdict, "junk_ratio": round(junk, 3),
            "broken_word_ratio": round(broken, 3)}
