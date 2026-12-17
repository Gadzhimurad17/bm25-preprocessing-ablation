from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Name = Literal["original", "extended", "external", "extended_v2", "miracl_ru"]


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)
    q: str = Field(min_length=1, max_length=300)
    dataset: Name = "original"
    mask: int = Field(default=11, ge=0, le=15, strict=True)
    k: Literal[1, 3, 5, 10, 20] = 5
    k1: float = Field(default=1.5, gt=0, le=10)
    b: float = Field(default=0.75, ge=0, le=1)
    algorithm: Literal["BM25", "Boolean", "TF-IDF"] = "BM25"
    tokenizer: Literal["space", "tech", "hyphen", "regex"] | None = None
    normalize_yo: bool = False
    stemming: bool = False
    after: bool = False
    extended: bool = False
    custom: str = Field(default="", max_length=300)


class Pair(BaseModel):
    a: Params
    b: Params
