from __future__ import annotations

import hashlib
import math
import re

from .models import KnowledgePoint


def build_vector_index(points: list[KnowledgePoint], dimensions: int = 32) -> dict[str, object]:
    vectors = []
    for point in points:
        text = " ".join([point.name, point.chapter, point.teaching_goal, point.evidence])
        vector = _hash_vector(text, dimensions)
        vectors.append(
            {
                "kp_id": point.kp_id,
                "name": point.name,
                "chapter": point.chapter,
                "vector": vector,
                "source_ref": point.source_ref,
            }
        )
    return {
        "index_type": "hashing_vector_index",
        "dimensions": dimensions,
        "metric": "cosine",
        "items": vectors,
    }


def _hash_vector(text: str, dimensions: int) -> list[float]:
    vec = [0.0] * dimensions
    tokens = re.findall(r"[\w\u4e00-\u9fff]+", text.lower())
    for token in tokens:
        digest = hashlib.sha1(token.encode("utf-8")).digest()
        idx = digest[0] % dimensions
        sign = 1.0 if digest[1] % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(value * value for value in vec)) or 1.0
    return [round(value / norm, 6) for value in vec]
