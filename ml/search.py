import re
from collections import Counter, defaultdict
from functools import lru_cache
from math import log1p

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


def tokenize(text, mask):
    words = re.findall(r"\w+", text) if mask & 8 else text.split()
    if mask & 1:
        words = [w.lower() for w in words]
    if mask & 4:
        words = [w for w in words if w.lower() not in STOP]
    return [lemma(w) for w in words] if mask & 2 else words


class BM25:
    def __init__(self, docs, mask, k1=1.5, b=0.75):
        self.mask = mask
        self.index = defaultdict(list)
        tokens = {i: tokenize(d, mask) for i, d in docs.items()}
        n = len(tokens)
        avg = sum(map(len, tokens.values())) / n or 1
        df = Counter(t for words in tokens.values() for t in set(words))
        for i, words in tokens.items():
            norm = k1 * (1 - b + b * len(words) / avg)
            for term, freq in Counter(words).items():
                idf = log1p((n - df[term] + .5) / (df[term] + .5))
                self.index[term].append((i, idf * freq * (k1 + 1) / (freq + norm)))

    def rank(self, query):
        scores = Counter()
        for term in dict.fromkeys(tokenize(query, self.mask)):
            for i, weight in self.index.get(term, ()):
                scores[i] += weight
        return sorted(scores.items(), key=lambda p: (-p[1], p[0]))
