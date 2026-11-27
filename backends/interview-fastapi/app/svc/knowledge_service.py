"""个人知识库服务（自 Flask services/knowledge_service.py 移植）。"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db.models import KnowledgeItem, utc_now
from app.svc.retrieval import bm25_rank, query_terms, tokenize

SUPPORTED_SUFFIXES = {".json", ".md", ".markdown", ".txt"}
LIST_FIELDS = ("role_tags", "tech_tags", "answer_points", "follow_ups", "pitfalls")
# SQLite 旧版本单条语句参数上限 999，IN 查询按此分批
_IN_CHUNK = 500


class KnowledgeService:
    def __init__(self, db: Session):
        self.db = db

    def create_item(self, user_id: int, raw_item: dict) -> dict:
        data = _normalize_item(raw_item)
        content_hash = _content_hash(data)
        existing = self.db.scalar(
            select(KnowledgeItem).where(
                KnowledgeItem.user_id == user_id,
                KnowledgeItem.content_hash == content_hash,
            )
        )
        if existing is not None:
            raise ValueError("相同标题和问题的知识条目已存在")
        item = KnowledgeItem(user_id=user_id, content_hash=content_hash)
        _apply(item, data)
        self.db.add(item)
        self.db.flush()
        return _serialize(item)

    def update_item(self, item: KnowledgeItem, changes: dict) -> dict:
        current = _serialize(item)
        editable = {
            "title", "question", "category", "difficulty", "role_tags", "tech_tags",
            "core_conclusion", "answer_points", "standard_answer", "follow_ups",
            "pitfalls", "source", "source_url", "is_enabled",
        }
        current.update({key: value for key, value in changes.items() if key in editable})
        data = _normalize_item(current)
        content_hash = _content_hash(data)
        duplicate = self.db.scalar(
            select(KnowledgeItem).where(
                KnowledgeItem.user_id == item.user_id,
                KnowledgeItem.content_hash == content_hash,
            )
        )
        if duplicate is not None and duplicate.item_id != item.item_id:
            raise ValueError("相同标题和问题的知识条目已存在")
        item.content_hash = content_hash
        item.updated_at = utc_now()
        _apply(item, data)
        self.db.flush()
        return _serialize(item)

    def search(
        self,
        user_id: int,
        query: str,
        tech_tags=None,
        role_tags=None,
        difficulty=None,
        limit: int = 50,
    ) -> list[dict]:
        candidates = self.db.scalars(
            select(KnowledgeItem).where(
                KnowledgeItem.user_id == user_id,
                KnowledgeItem.is_enabled.is_(True),
            )
        ).all()
        tech = [str(tag) for tag in tech_tags or [] if tag]
        if not str(query or "").strip():
            # 无关键词：按标签 / 难度过滤后列出（列表页浏览）
            wanted = {tag.casefold() for tag in tech}
            picked = [
                item for item in candidates
                if (not wanted or wanted & {t.casefold() for t in item.tech_tags or []})
                and (not difficulty or item.difficulty == difficulty)
            ]
            return [_serialize(item) for item in sorted(picked, key=lambda i: i.item_id)[: max(limit, 1)]]
        # BM25（中文两字切分），与 Flask / Java 同一检索
        by_id = {item.item_id: item for item in candidates}
        expanded = " ".join([str(query)] + tech + [str(tag) for tag in role_tags or [] if tag])
        ranked = bm25_rank(expanded, [(item.item_id, _fields(item)) for item in candidates], top_k=max(limit, 1))
        own = set(query_terms(query))
        return [
            _serialize(by_id[item_id]) for item_id, _ in ranked
            if own & {t for text, _w in _fields(by_id[item_id]) for t in tokenize(text)}
        ]

    def stats(self, user_id: int) -> dict:
        # SQL 聚合计数，避免为了数条数把整表（含长文本/JSON 列）加载进内存
        total, enabled = self.db.execute(
            select(
                func.count(),
                func.coalesce(func.sum(case((KnowledgeItem.is_enabled.is_(True), 1), else_=0)), 0),
            ).where(KnowledgeItem.user_id == user_id)
        ).one()
        return {"total": total, "enabled": enabled, "disabled": total - enabled}

    def import_file(self, user_id: int, path: Path) -> dict:
        items = parse_knowledge_file(path)
        source = path.name
        for item in items:
            item.setdefault("source", source)
        return self.import_items(user_id, items)

    def import_items(self, user_id: int, items: list) -> dict:
        stats = {"created": 0, "updated": 0, "skipped": 0, "failed": 0}
        prepared = []
        for raw_item in items:
            try:
                data = _normalize_item(raw_item)
                prepared.append((_content_hash(data), data))
            except (TypeError, ValueError, KeyError):
                stats["failed"] += 1

        # 一次（分批）IN 查询取回已存在条目，替代逐条 SELECT 的 N+1。
        # 新建条目也登记进来：同一文件内重复的条目按“更新”处理，
        # 否则 autoflush=False 下第二条会再 INSERT 一次，flush 时撞唯一约束。
        by_hash = self._existing_by_hash(user_id, [content_hash for content_hash, _ in prepared])
        for content_hash, data in prepared:
            existing = by_hash.get(content_hash)
            if existing is not None:
                _apply(existing, data)
                existing.updated_at = utc_now()
                stats["updated"] += 1
            else:
                item = KnowledgeItem(user_id=user_id, content_hash=content_hash)
                _apply(item, data)
                self.db.add(item)
                by_hash[content_hash] = item
                stats["created"] += 1
        self.db.flush()
        return stats

    def _existing_by_hash(self, user_id: int, hashes: list[str]) -> dict:
        unique = list(dict.fromkeys(hashes))
        found: dict = {}
        for start in range(0, len(unique), _IN_CHUNK):
            chunk = unique[start:start + _IN_CHUNK]
            rows = self.db.scalars(
                select(KnowledgeItem).where(
                    KnowledgeItem.user_id == user_id,
                    KnowledgeItem.content_hash.in_(chunk),
                )
            )
            found.update({row.content_hash: row for row in rows})
        return found


def parse_knowledge_file(path: Path) -> list:
    source_path = Path(path)
    if source_path.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError("仅支持 JSON、Markdown 和 TXT 知识文件")
    content = source_path.read_text(encoding="utf-8").strip()
    if not content:
        return []
    suffix = source_path.suffix.lower()
    if suffix == ".json":
        value = json.loads(content)
        items = value if isinstance(value, list) else value.get("items", [value])
        if not all(isinstance(item, dict) for item in items):
            raise ValueError("JSON 知识文件必须包含对象列表")
        return items
    if suffix in {".md", ".markdown"}:
        return _parse_markdown(content, source_path.name)
    return [{
        "title": source_path.stem,
        "question": source_path.stem,
        "standard_answer": content,
        "source": source_path.name,
    }]


def _normalize_item(raw):
    if not isinstance(raw, dict):
        raise TypeError("知识条目必须是对象")
    title = str(raw.get("title", "")).strip()
    question = str(raw.get("question", title)).strip()
    if not title or not question:
        raise ValueError("知识条目缺少标题或问题")
    data = {
        "title": title,
        "question": question,
        "category": _text(raw.get("category")),
        "difficulty": _text(raw.get("difficulty")),
        "core_conclusion": _text(raw.get("core_conclusion")),
        "standard_answer": _text(raw.get("standard_answer")),
        "source": _text(raw.get("source")),
        "source_url": _text(raw.get("source_url")),
        "is_enabled": bool(raw.get("is_enabled", True)),
    }
    for field in LIST_FIELDS:
        value = raw.get(field, [])
        data[field] = [str(item).strip() for item in value if str(item).strip()] if isinstance(value, list) else []
    return data


def _apply(item, data):
    for field, value in data.items():
        setattr(item, field, value)


def _content_hash(data):
    identity = f"{data['title'].casefold()}\n{data['question'].casefold()}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def _fields(item):
    return [
        (item.title or "", 3),
        (item.question or "", 3),
        (" ".join(item.tech_tags or []) + " " + (item.category or ""), 2),
        (" ".join(item.answer_points or []) + " " + (item.core_conclusion or ""), 1),
        (item.standard_answer or "", 1),
    ]


def _serialize(item):
    return {
        "item_id": item.item_id,
        "title": item.title,
        "question": item.question,
        "category": item.category,
        "difficulty": item.difficulty,
        "role_tags": item.role_tags or [],
        "tech_tags": item.tech_tags or [],
        "core_conclusion": item.core_conclusion,
        "answer_points": item.answer_points or [],
        "standard_answer": item.standard_answer,
        "follow_ups": item.follow_ups or [],
        "pitfalls": item.pitfalls or [],
        "source": item.source,
        "source_url": item.source_url,
        "is_enabled": item.is_enabled,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


def _parse_markdown(content, source):
    matches = list(re.finditer(r"^##\s+(.+?)\s*$", content, re.MULTILINE))
    if not matches:
        title_match = re.search(r"^#\s+(.+?)\s*$", content, re.MULTILINE)
        title = title_match.group(1) if title_match else Path(source).stem
        return [{"title": title, "question": title, "standard_answer": content, "source": source}]
    items = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        title = match.group(1).strip()
        answer = content[match.end():end].strip()
        items.append({"title": title, "question": title, "standard_answer": answer, "source": source})
    return items


def _text(value):
    text = str(value or "").strip()
    return text or None
