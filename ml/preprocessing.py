import re
from dataclasses import dataclass
from functools import lru_cache

import snowballstemmer
from pymorphy3 import MorphAnalyzer

MORPH = MorphAnalyzer()
STOP = set("а в во и из к на по с со для как при от у о об или через".split())


@lru_cache(maxsize=20000)
def lemma(word):
    if not re.fullmatch("[а-яё]+", word.lower()):
        return word
    normal = MORPH.parse(word.lower())[0].normal_form
    if word.isupper():
        return normal.upper()
    return normal.capitalize() if word.istitle() else normal


PATTERNS = {
    "space": r"\S+",
    "regex": r"\w+",
    "hyphen": r"\w+(?:[-‑]\w+)*",
    "tech": r"(?i)c\+\+|c#|\.net\b|\w+(?:[./‑-]\w+)*",
}
EXTRA = set(
    "что это где который чтобы какие можно зачем почему ли когда между есть какому каким".split()
)


@dataclass(frozen=True)
class Config:
    lowercase: bool = False
    lemmatization: bool = False
    remove_stopwords: bool = False
    tokenizer: str = "space"
    normalize_yo: bool = False
    stemming: bool = False
    extended: bool = False
    custom: tuple[str, ...] = ()
    after: bool = False

    @classmethod
    def from_mask(cls, mask: int, **kwargs):
        if type(mask) is not int or not 0 <= mask <= 15:
            raise ValueError("Маска 0–15")
        return cls(
            bool(mask & 1),
            bool(mask & 2),
            bool(mask & 4),
            kwargs.pop("tokenizer", None) or ("regex" if mask & 8 else "space"),
            **kwargs,
        )

    def mask(self) -> int:
        if self.tokenizer not in ("space", "regex") or any(
            (self.after, self.normalize_yo, self.extended, self.custom, self.stemming)
        ):
            raise ValueError("Нет точного аналога")
        return (
            self.lowercase
            + 2 * self.lemmatization
            + 4 * self.remove_stopwords
            + 8 * (self.tokenizer == "regex")
        )


@lru_cache(20000)
def stem(w: str) -> str:
    s = snowballstemmer.stemmer("russian").stemWord(w.lower())
    return s.upper() if w.isupper() else s.capitalize() if w.istitle() else s


def trace(text: str, c: Config) -> dict:
    if c.stemming and c.lemmatization:
        raise ValueError("Выберите леммы или стемминг")
    matches = list(re.finditer(PATTERNS[c.tokenizer], text))
    words = [m.group() for m in matches]
    result = {"исходный": text, "токенизация": words}
    if c.lowercase:
        words = [w.lower() for w in words]
    if c.normalize_yo:
        words = [w.replace("ё", "е").replace("Ё", "Е") for w in words]
    result["регистр и ё"] = words
    pairs = list(enumerate(words))

    def transform(items):
        fn = lemma if c.lemmatization else stem if c.stemming else None
        if not fn:
            return items
        changed = [(i, fn(w)) for i, w in items]
        result["лемматизация" if c.lemmatization else "стемминг"] = [w for _, w in changed]
        return changed

    if c.after:
        pairs = transform(pairs)
    stop = (
        (STOP | (EXTRA if c.extended else set()) | {x.lower() for x in c.custom})
        if c.remove_stopwords
        else set()
    )
    result["удалено"] = [w for i, w in pairs if w.lower() in stop]
    pairs = [(i, w) for i, w in pairs if w.lower() not in stop]
    result["после фильтрации"] = [w for _, w in pairs]
    if not c.after:
        pairs = transform(pairs)
    result["tokens"] = [w for i, w in pairs]
    result["spans"] = [matches[i].span() for i, w in pairs]
    return result


@lru_cache(12000)
def tokens(text: str, c: Config) -> tuple:
    return tuple(trace(text, c)["tokens"])


def tokenize(text: str, mask: int) -> list[str]:
    return list(tokens(text, Config.from_mask(mask)))
