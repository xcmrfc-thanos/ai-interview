from services.retrieval import bm25_rank, query_terms

DOCS = [
    ("redis", [("Redis 缓存击穿与雪崩", 3), ("缓存击穿、穿透、雪崩分别是什么？怎么防？", 3), ("热点 key 过期瞬间请求打到 DB", 1)]),
    ("kafka", [("Kafka 消息不丢", 3), ("Kafka 如何保证消息不丢失？", 3), ("生产端 acks=all 加重试", 1)]),
    ("seckill", [("秒杀系统设计", 3), ("如何设计一个秒杀系统？", 3), ("前端限流加网关令牌桶", 1)]),
    ("gmp", [("Go GMP 调度模型", 3), ("讲讲 Go 的 GMP 调度模型", 3), ("G 为协程，M 为系统线程", 1)]),
]


def top(question):
    ranked = bm25_rank(question, DOCS, top_k=1)
    return ranked[0][0] if ranked else None


def test_colloquial_chinese_questions_hit_the_right_item():
    # 原实现：整句中文是一个词，以下问题全部检索不到
    assert top("缓存击穿了你一般怎么处理") == "redis"
    assert top("消息队列怎么保证不丢消息") == "kafka"
    assert top("说说你会怎么设计秒杀") == "seckill"
    assert top("协程调度是怎么回事") == "gmp"


def test_question_without_topic_words_matches_nothing():
    # 只有功能词的问句不应把任何条目带进回答上下文
    assert bm25_rank("你一般怎么处理", DOCS) == []
    assert "怎么" not in query_terms("你一般怎么处理")
