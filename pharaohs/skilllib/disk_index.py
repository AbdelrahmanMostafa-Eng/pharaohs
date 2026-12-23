"""Persist BM25 document statistics for a locally initialized project."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from .registry import SkillRecord
from .router import FIELD_WEIGHTS, _Document, _Index


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _header(key: str, payload: bytes) -> bytes:
    return ('{"schema_version":1,"source_hash":"' + key + '","payload_hash":"' + _hash(payload) + '","data":').encode()


def _key(records: list[SkillRecord]) -> str:
    rows = [
        (r.id, r.name, r.slug, r.summary, r.description, r.domains, r.capabilities, r.keywords, r.inputs, r.outputs)
        for r in records
    ]
    return _hash(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def cached_index(root: Path, records: list[SkillRecord]) -> _Index | None:
    from ..project_policy import local_path

    directory = local_path(str(root / ".pharaohs"))
    if not directory.is_dir():
        return None
    file = local_path(str(directory / "router-index-v1.json"))
    key = _key(records)
    try:
        if file.stat().st_size < 64_000_000:
            header, payload = file.read_bytes().split(b"\n", 1)
            payload = payload.removesuffix(b"}\n")
            if header == _header(key, payload):
                data = json.loads(payload)
                if len(data["docs"]) == len(records):
                    index = _Index.__new__(_Index)
                    index.average_length = data["average_length"]
                    index.unseen_idf = data["unseen_idf"]
                    index.idf = data["idf"]
                    index.documents = [
                        _Document(r, {}, d[0], d[1], d[2]) for r, d in zip(records, data["docs"], strict=True)
                    ]
                    return index
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    index = _Index(records)
    docs = []
    for doc in index.documents:
        best = {t: max(doc.fields, key=lambda f: FIELD_WEIGHTS[f] * doc.fields[f].get(t, 0)) for t in doc.weighted}
        docs.append((doc.weighted, doc.length, best))
    payload = json.dumps(
        {"docs": docs, "idf": index.idf, "average_length": index.average_length, "unseen_idf": index.unseen_idf},
        separators=(",", ":"),
    ).encode()
    temp: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(_header(key, payload) + b"\n" + payload + b"}\n")
        os.replace(temp, file)
    except OSError:
        pass
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return index
