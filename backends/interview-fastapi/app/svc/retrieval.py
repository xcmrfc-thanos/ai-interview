"""轻量中文检索：中文按相邻两字切分 + 英文 / 数字整词，BM25 打分（spec §5.3「关键词检索 + 轻量 BM25」）。

原实现按标点切词，一整句中文就是一个词，「缓存击穿了你一般怎么处理」这类口语问题几乎永远召回不到。
两字切分对中文是成熟的无词典方案；语料是个人规模（几十到几千条），内存里现算 BM25 在毫秒内完成，
不需要外部索引或向量库。与 Flask services/retrieval.py、Java copilot/Bm25Retriever 同一分词与参数。
"""

import math
import re
from collections import Counter

_TOKEN = re.compile(r"[一-鿿]+|[a-z0-9][a-z0-9_.+#-]*")
# 问句里的功能词二元组：不携带主题信息，只会把无关条目带进来
STOP_GRAMS = {
    "怎么", "什么", "如何", "为什", "么样", "一下", "一般", "你会", "说说", "讲讲", "谈谈", "你们",
    "我们", "你的", "我的", "的是", "是什", "么处", "怎样", "哪些", "有没", "没有", "可以", "能否",
    "介绍", "请问", "一个", "这个", "那个", "时候", "如果", "的话", "处理", "问题", "觉得", "回事",
}
K1, B = 1.2, 0.75


def tokenize(text):
    tokens = []
    for run in _TOKEN.findall(str(text or "").lower()):
        if "一" <= run[0] <= "鿿":
            tokens.extend(run[i:i + 2] for i in range(len(run) - 1)) if len(run) > 1 else tokens.append(run)
        else:
            tokens.append(run)
    return tokens


def query_terms(text):
    return [t for t in dict.fromkeys(tokenize(text)) if t not in STOP_GRAMS]


def bm25_rank(query, documents, top_k=5, min_score=0.0):
    """documents: [(doc_id, [(字段文本, 权重), ...])]；返回 [(doc_id, score)] 按得分降序。"""
    terms = query_terms(query)
    if not terms or not documents:
        return []
    bags, lengths = [], []
    for doc_id, fields in documents:
        bag = Counter()
        for text, weight in fields:
            for token in tokenize(text):
                bag[token] += weight
        bags.append((doc_id, bag))
        lengths.append(sum(bag.values()))
    avg_len = (sum(lengths) / len(lengths)) or 1.0
    n = len(bags)
    df = Counter(t for _, bag in bags for t in set(bag) if t in terms)
    scored = []
    for (doc_id, bag), length in zip(bags, lengths):
        score = 0.0
        for term in terms:
            tf = bag.get(term, 0)
            if not tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / avg_len))
        if score > min_score:
            scored.append((doc_id, score))
    scored.sort(key=lambda pair: (-pair[1], str(pair[0])))
    return scored[:top_k]
