import json
from dataclasses import asdict
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from experiments.study import study
from ml.preprocessing import Config

from .repository import ROOT, dataset
from .schemas import Name, Pair, Params
from .service import SearchService, execute, preprocess, search

app = FastAPI(title="BM25 Lab")
legacy = SearchService()


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse({"detail": str(exc)}, 422)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/configurations")
def configurations():
    return [asdict(Config.from_mask(i)) for i in range(16)]


@app.get("/api/datasets")
def datasets():
    return [
        dict(
            name=n,
            count=len(dataset(n).docs),
            queries=len(dataset(n).queries),
            meta=dataset(n).meta,
        )
        for n in ["original", "extended", "extended_v2", "external", "miracl_ru"]
        if (ROOT / "data" / n / "metadata.json").exists() or n == "original"
    ]


@app.get("/api/report")
def report():
    return legacy.report


@app.get("/api/search")
def find(
    q: str = Query(min_length=1, max_length=300, pattern=r"\S"),
    mask: int = Query(ge=0, le=15),
    dataset: Name = "original",
    k: int = Query(5, ge=1, le=20),
    k1: float = Query(1.5, gt=0, le=10),
    b: float = Query(0.75, ge=0, le=1),
):
    return search(Params(q=q, mask=mask, dataset=dataset, k=k, k1=k1, b=b))


app.post("/api/explain")(search)
app.post("/api/preprocess")(preprocess)


@app.post("/api/compare")
def compare(pair: Pair):
    if (pair.a.q, pair.a.dataset, pair.a.k) != (pair.b.q, pair.b.dataset, pair.b.k):
        raise ValueError("Нужен общий запрос, корпус и K")
    return [search(pair.a), search(pair.b)]


def saved(name):
    path = ROOT / "results" / name
    signature = tuple((p.name, p.stat().st_mtime_ns) for p in sorted(path.glob("*.json")))
    return _saved(name, dataset(name).checksum, signature)


@lru_cache(6)
def _saved(name, checksum, signature):
    ds = dataset(name)
    path = ROOT / "results" / name / "report.json"
    if not path.exists():
        if name == "miracl_ru":
            raise HTTPException(404, "Запустите CLI и сохраните results/miracl_ru")
        return study(ds, stats=True)
    r = json.loads(path.read_text("utf8"))
    if ds.checksum != r["checksum"]:
        raise HTTPException(409, "Изменился корпус. Пересчитайте отчёт.")
    if r["k"] not in (1, 3, 5, 10, 20):
        raise HTTPException(409, "Неизвестная глубина")
    return r


@app.get("/api/experiments/{name}/final")
def final(name: Name):
    r = saved(name)
    path = ROOT / "results" / name / "report.json"
    test_path = path.with_name("test.json")
    if test_path.exists():
        test = json.loads(test_path.read_text("utf8"))
        plan = json.loads(path.with_name("frozen.json").read_text("utf8"))
        if plan["checksum"] != dataset(name).checksum or plan["k"] != r["k"]:
            raise HTTPException(409, "Неверный план")
        if set(test["results"]) != set(plan["runs"]) or any(
            any(row[k] != v for k, v in plan["runs"][key].items())
            for key, row in test["results"].items()
        ):
            raise HTTPException(409, "Параметры не совпадают")
        return dict(
            tests=test["tests"],
            count=len(test["queries"]),
            scores={
                key: {m: row[m] for m in ["mask", "k1", "b", "nDCG", "MRR", "Recall"]}
                for key, row in test["results"].items()
            },
        )
    return None


@app.exception_handler(FileNotFoundError)
async def missing(request, exc):
    return JSONResponse({"detail": "Нет локальной коллекции. Проверьте подготовку данных."}, 404)


@app.get("/api/colon")
def colon():
    from experiments.diagnostics import variant

    ds = dataset("extended")
    p = Params(q="очередь", mask=1, dataset="extended")
    return [search(p), execute(p, variant(ds, "B"), True)]


@app.get("/api/research")
def research():
    folder = ROOT / "results/audit"
    return dict(
        studies=json.loads((folder / "research.json").read_text("utf8")),
        audit={
            k: json.loads((folder / (k + ".json")).read_text("utf8"))
            for k in ("extended", "extended_v2")
        },
    )


@app.get("/api/experiments/{name}")
def experiment(name: Name):
    return saved(name)


@app.get("/api/experiments/{name}/export")
def export(name: Name):
    saved(name)
    path = ROOT / "results" / name / "summary.csv"
    if not path.exists():
        raise HTTPException(404, "Нет сохранённой таблицы")
    return FileResponse(path, filename=name + ".csv")


@app.get("/api/experiments/{name}/{section}")
def subset(name: Name, section: str):
    if section not in ("errors", "effects", "interactions"):
        raise HTTPException(404)
    return saved(name)[section]


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
