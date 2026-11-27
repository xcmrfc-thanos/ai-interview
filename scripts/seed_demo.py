"""演示数据种子：为 README 截图与界面验收生成一套虚构的求职者数据。

只写入 --database 指定的独立 SQLite 文件（默认 instance/demo.db），绝不触碰真实运行库。
所有公司、简历与问答均为虚构示例。

用法（仓库根目录）：
  py -3 scripts/seed_demo.py --database instance/demo.db
  AI_INTERVIEW_DATABASE_URL=sqlite:///demo.db py -3 backends/flask/app.py   # 用演示库启动
"""

import argparse
import hashlib
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Demo12345!"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database", default="instance/demo.db", help="演示库路径（相对仓库根）")
    args = parser.parse_args()
    db_path = (ROOT / args.database).resolve()
    if db_path.name == "ai_interview_local.db":
        sys.exit("拒绝写入真实运行库 ai_interview_local.db，请指定独立的演示库文件")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    os.environ["AI_INTERVIEW_DATABASE_URL"] = f"sqlite:///{db_path}"
    os.environ.setdefault("SPA_ENABLED", "0")
    sys.path.insert(0, str(ROOT / "backends" / "flask"))
    from app import app  # noqa: E402  建表在 import 时完成
    from models import db
    from models.Applicant import Applicant
    from models.CopilotSession import CopilotSession
    from models.CopilotTurn import CopilotTurn
    from models.InterviewPlan import InterviewPlan
    from models.KnowledgeItem import KnowledgeItem
    from models.MockInterview import MockInterview
    from models.MockInterviewTurn import MockInterviewTurn
    from models.PreparationPack import PreparationPack
    from models.Resume import Resume
    from models.Review import Review
    from models.User import User
    from utils.auth_security import hash_password

    now = datetime.now(timezone.utc)
    with app.app_context():
        user = User(email=DEMO_EMAIL, password=hash_password(DEMO_PASSWORD), role="applicant")
        db.session.add(user)
        db.session.flush()
        applicant = Applicant(user_id=user.user_id, full_name="林一", phone="13800000000",
                              expected_position="后端工程师", work_years=5)
        db.session.add(applicant)
        db.session.flush()

        resume = Resume(
            applicant_id=applicant.applicant_id, filename="林一-后端工程师.pdf",
            file_url=str(ROOT / "uploads" / "demo-resume.pdf"), upload_date=now - timedelta(days=3),
            parsed_data={"status": "ready", "analysis_status": "completed",
                         "keywords": ["Python", "Go", "Redis", "Kafka", "Kubernetes"]},
        )
        older = Resume(
            applicant_id=applicant.applicant_id, filename="林一-2025 旧版.docx",
            file_url=str(ROOT / "uploads" / "demo-resume-old.docx"), upload_date=now - timedelta(days=40),
            parsed_data={"status": "ready", "analysis_status": "completed", "keywords": ["Python", "MySQL"]},
        )
        db.session.add_all([older, resume])
        db.session.flush()

        plan = InterviewPlan(
            user_id=user.user_id, resume_id=resume.resume_id, company_name="星河科技", position_name="高级后端工程师",
            job_description="负责交易链路核心服务的设计与开发；要求熟悉 Go / Python、Redis 与 Kafka，"
                            "有高并发系统性能优化与稳定性治理经验，能主导技术方案评审。",
            extra_requirements="二面为系统设计，重点考察限流降级与数据一致性。", level="P6",
            tech_tags=["Go", "Redis", "Kafka", "系统设计"], status="active", preparation_status="confirmed",
            last_used_at=now - timedelta(hours=2),
        )
        plan2 = InterviewPlan(
            user_id=user.user_id, resume_id=resume.resume_id, company_name="远山数据", position_name="数据平台工程师",
            job_description="建设实时数仓与数据服务平台，要求 Flink / Kafka 实战经验。", level="高级",
            tech_tags=["Flink", "Kafka", "Python"], status="active", preparation_status="needs_review",
        )
        plan3 = InterviewPlan(
            user_id=user.user_id, company_name="青石云", position_name="Go 开发工程师",
            job_description="云原生网关研发，熟悉 Kubernetes 与 Service Mesh。", level="中级",
            tech_tags=["Go", "Kubernetes"], status="active", preparation_status="none",
        )
        db.session.add_all([plan, plan2, plan3])
        db.session.flush()

        pack = PreparationPack(
            plan_id=plan.plan_id, version=2, status="confirmed",
            source_fingerprint=hashlib.sha256(b"demo").hexdigest(), confirmed_at=now - timedelta(days=1),
            intro_30="我是林一，5 年后端经验，主导过日均千万级订单的交易链路重构，擅长 Go 与 Redis 的高并发场景。",
            intro_60="我是林一，5 年后端经验。最近两年负责交易核心服务：把单体拆成 6 个领域服务，"
                     "通过本地缓存 + Redis 二级缓存把下单 P99 从 420ms 降到 120ms，并建立了全链路压测与限流体系。",
            intro_90="我是林一，5 年后端经验……（完整 90 秒版本：背景 → 两个代表项目 → 方法论 → 为什么选择星河科技）",
            highlights=["交易链路重构：P99 420ms → 120ms", "主导限流降级方案，大促零故障", "Kafka 消息积压治理"],
            project_followups=["二级缓存如何保证一致性？", "限流阈值是怎么定出来的？", "拆服务后分布式事务怎么处理？"],
            risk_points=["Kubernetes 只在使用层面，避免说成主导建设", "压测数据请以简历口径为准"],
            frequent_questions=["Redis 缓存击穿 / 穿透 / 雪崩的区别与方案", "Kafka 如何保证消息不丢", "如何设计一个秒杀系统"],
            star_stories=["S：大促前订单接口超时；T：两周内达标；A：缓存分层 + 热点隔离；R：P99 降 70%"],
            review_topics=["Go 调度模型 GMP", "MySQL 索引与锁", "分布式一致性：TCC 与本地消息表"],
            source_evidence=["简历：交易核心服务负责人（2023–至今）", "JD：熟悉 Redis 与 Kafka"],
        )
        db.session.add(pack)
        db.session.flush()

        knowledge = [
            ("Redis 缓存击穿与雪崩", "缓存击穿、穿透、雪崩分别是什么？怎么防？", "缓存",
             ["Redis"], "击穿：热点 key 过期瞬间大量请求打到 DB，用互斥锁或逻辑过期；穿透：查询不存在的数据，用布隆过滤器"
             "或缓存空值；雪崩：大量 key 同时过期，过期时间加随机抖动并做多级缓存。"),
            ("Kafka 消息不丢", "Kafka 如何保证消息不丢失？", "消息队列", ["Kafka"],
             "生产端 acks=all + 重试；Broker 端 replication.factor≥3、min.insync.replicas≥2；消费端处理成功后再提交位移。"),
            ("Go GMP 调度模型", "讲讲 Go 的 GMP 调度模型", "语言", ["Go"],
             "G 为协程，M 为系统线程，P 为调度上下文；P 持有本地运行队列，M 绑定 P 执行 G，空闲时从全局队列或其他 P 窃取任务。"),
            ("秒杀系统设计", "如何设计一个秒杀系统？", "系统设计", ["Redis", "Lua", "MQ"],
             "前端限流 + 网关令牌桶；库存预扣放在 Redis 用 Lua 保证原子；下单异步化走 MQ，最终一致落库。"),
        ]
        for title, question, category, tags, answer in knowledge:
            db.session.add(KnowledgeItem(
                user_id=user.user_id, title=title, question=question, category=category, tech_tags=tags,
                role_tags=["后端"], standard_answer=answer, is_enabled=True,
                content_hash=hashlib.sha256(f"{title}\n{question}".encode()).hexdigest(),
            ))

        mock = MockInterview(user_id=user.user_id, plan_id=plan.plan_id, status="ended", current_turn_number=2,
                             question_outline=["自我介绍", "缓存一致性"], ended_at=now - timedelta(hours=5))
        db.session.add(mock)
        db.session.flush()
        db.session.add_all([
            MockInterviewTurn(mock_interview_id=mock.mock_interview_id, turn_number=1, status="answered",
                              question="请用一分钟介绍你最有代表性的项目。",
                              answer="我负责交易链路重构，把下单 P99 从 420ms 降到 120ms……",
                              scores={"overall": 82, "structure": 85, "evidence": 80},
                              strengths=["数据量化清晰"], improvements=["补充个人决策点"],
                              reference_points=["背景", "你的角色", "量化结果"]),
            MockInterviewTurn(mock_interview_id=mock.mock_interview_id, turn_number=2, status="answered",
                              question="二级缓存的一致性你们是怎么保证的？",
                              answer="写库后删除 Redis，再通过消息广播失效本地缓存……",
                              scores={"overall": 76, "structure": 72, "evidence": 78},
                              strengths=["方案完整"], improvements=["说明延迟双删的取舍"],
                              reference_points=["更新顺序", "失效广播", "兜底过期"]),
        ])

        copilot = CopilotSession(user_id=user.user_id, plan_id=plan.plan_id, resume_id=resume.resume_id,
                                 preparation_pack_id=pack.pack_id, status="ended", current_turn_number=1,
                                 ended_at=now - timedelta(hours=1))
        db.session.add(copilot)
        db.session.flush()
        db.session.add(CopilotTurn(
            session_id=copilot.session_id, turn_number=1, status="completed",
            transcript="你们的限流阈值是怎么确定的？",
            answer_points=["压测找到容量拐点", "按拐点 70% 设置阈值", "大促前按流量预估动态调整"],
            reference_answer="我们先做全链路压测找到服务的容量拐点，再按拐点的 70% 设置令牌桶阈值……",
        ))

        db.session.add_all([
            Review(user_id=user.user_id, plan_id=plan.plan_id, source_type="mock", source_id=mock.mock_interview_id,
                   summary="模拟面试：项目表达扎实，缓存一致性细节需加强",
                   question_categories=["项目经历", "缓存", "系统设计"],
                   scores={"technical": 78, "expression": 84, "preparation": 81},
                   fact_risks=["「P99 降 70%」需与简历口径一致"],
                   expression_issues=["回答一致性问题时先讲结论再展开"],
                   weak_topics=["延迟双删的边界", "本地缓存失效广播"],
                   next_actions=["复习缓存一致性三种方案的取舍", "准备一个失败复盘案例"],
                   diagnostics=["技术深度达标，表达结构可再收敛"]),
            Review(user_id=user.user_id, plan_id=plan.plan_id, source_type="copilot", source_id=copilot.session_id,
                   summary="实时辅助：限流问题回答完整",
                   question_categories=["稳定性"], scores={"technical": 85, "expression": 80, "preparation": 88},
                   fact_risks=[], expression_issues=["数字口径前后统一"], weak_topics=["容量规划"],
                   next_actions=["整理压测方法论一页纸"], diagnostics=[]),
        ])
        db.session.commit()
    print(f"演示库已生成：{db_path}")
    print(f"演示账号：{DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
