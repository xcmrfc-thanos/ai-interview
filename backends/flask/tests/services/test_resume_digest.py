import json

from services.context_service import ContextService, resume_digest


def test_digest_prefers_ai_analysis_and_drops_raw_text():
    parsed = {
        "extracted_text": "原文" * 5000,
        "converted_files": {"md": "x.md"},
        "ai_analysis": {"姓名": "林一", "技能": ["Go", "Redis"], "项目": [{"名称": "交易链路重构", "成果": "P99 降 70%"}], "空": ""},
    }
    digest = resume_digest(parsed)
    assert "交易链路重构" in digest and "P99 降 70%" in digest and "Go、Redis" in digest
    assert "原文原文" not in digest and "x.md" not in digest
    assert len(digest) <= 2501


def test_digest_falls_back_to_text_and_is_bounded():
    digest = resume_digest({"extracted_text": "经历" * 3000, "keywords": ["Python"]})
    assert digest.startswith("技能关键词: Python")
    assert len(digest) <= 2501


def test_context_budget_keeps_knowledge_with_large_resume():
    class Plan:
        job_description = "负责高并发服务"

    class Resume:
        parsed_data = {"extracted_text": "经历" * 20000}

    context = ContextService.assemble(
        "缓存击穿怎么处理", Plan(), Resume(), [],
        [{"item_id": 7, "title": "Redis 缓存击穿", "answer_points": ["互斥锁"], "standard_answer": "逻辑过期", "source": "笔记"}],
    )
    # 原实现：简历 JSON 超预算时先把知识挤掉、再从中间截断简历
    assert context["knowledge_item_ids"] == [7]
    assert len(context["text"]) < 4500
    json.dumps(context["sections"], ensure_ascii=False)
