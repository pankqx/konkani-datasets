"""Normalise Kannada-script Konkani text and split it into sentences."""
import re
import unicodedata

KN = "\u0C80-\u0CFF"
# OCR often reads anusvara (ಂ) as the Kannada digit zero (೦) inside words.
ZERO_IN_WORD = re.compile(rf"(?<=[{KN}])\u0CE6|\u0CE6(?=[{KN}])")
SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:!?\u0964\u0965)\]”’])")
SPACE_AFTER_OPEN = re.compile(r"([(\[“‘])\s+")
MULTISPACE = re.compile(r"[ \t\u00A0]+")
HYPHEN_BREAK = re.compile(rf"([{KN}])-\n([{KN}])")
SENT_END = re.compile(r"(?<=[.!?\u0964\u0965])\s+")
STRAY = re.compile(r"[\u200B\uFEFF\u00AD]")  # zero-width space, BOM, soft hyphen


def normalise(text):
    text = unicodedata.normalize("NFC", text)
    text = STRAY.sub("", text)
    text = ZERO_IN_WORD.sub("\u0C82", text)
    text = HYPHEN_BREAK.sub(r"\1\2", text)
    return text


def paragraphs(text):
    """Join OCR line wraps: blank lines separate paragraphs, single newlines do not."""
    for block in re.split(r"\n\s*\n", text):
        p = MULTISPACE.sub(" ", block.replace("\n", " ")).strip()
        if p:
            yield p


def tidy(sentence):
    s = SPACE_BEFORE_PUNCT.sub(r"\1", sentence)
    s = SPACE_AFTER_OPEN.sub(r"\1", s)
    return MULTISPACE.sub(" ", s).strip(" -|_*•")


def sentences(text):
    for p in paragraphs(normalise(text)):
        for s in SENT_END.split(SPACE_BEFORE_PUNCT.sub(r"\1", p)):
            s = tidy(s)
            if s:
                yield s
