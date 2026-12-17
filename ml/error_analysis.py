from .evaluation import measure
from .preprocessing import trace


def inspect(model, q: str, labels: dict, k: int) -> dict:
    ranking = model.rank(q)
    return dict(
        tokens=trace(q, model.config)["tokens"],
        top=ranking[:k],
        positions={
            i: next((r for r, (doc, _) in enumerate(ranking, 1) if doc == i), None)
            for i in labels
        },
        scores=measure(ranking, labels, k),
    )


def compare(models: list, q: dict, labels: dict, k: int, a: int, b: int) -> dict:
    text = q["text"]
    left, right = [inspect(models[i], text, labels, k) for i in (a, b)]
    diff = {m: v - left["scores"][m] for m, v in right["scores"].items()}
    flags = []
    if not right["top"]:
        flags.append("Пусто")
    if not right["scores"]["HitRate"]:
        flags.append("Нет попаданий")
    for mask, label in [(2, "Леммы"), (4, "Стоп-слова"), (8, "Токенизация")]:
        if (
            inspect(models[b | mask], text, labels, k)["scores"]["nDCG"]
            < inspect(models[b & ~mask], text, labels, k)["scores"]["nDCG"]
        ):
            flags.append(label + " снижают nDCG")
    if any(
        t not in inspect(models[8], text, labels, k)["tokens"]
        for t in text.split()
        if any(x in t for x in "-+#./")
    ):
        flags.append("Regex изменил техническую запись")
    scores = dict(left["top"])
    return dict(
        query=text,
        id=q["id"],
        labels=labels,
        A=left,
        B=right,
        delta=diff,
        score_delta={i: s - scores[i] for i, s in right["top"] if i in scores},
        flags=flags,
    )
