import socket

import pytest

from utils import security_policy as sp


def fake_resolver(mapping):
    def resolve(host, port, proto=0):
        if host not in mapping:
            raise socket.gaierror("unknown")
        return [(socket.AF_INET, socket.SOCK_STREAM, proto, "", (mapping[host], port))]
    return resolve


@pytest.mark.parametrize("url,ok", [
    ("https://api.siliconflow.cn/v1", True),
    ("http://api.siliconflow.cn/v1", False),       # 非 https
    ("https://internal.corp/v1", False),           # 解析到内网
    ("https://metadata.local/latest", False),      # 云元数据地址
    ("https://user:pw@api.siliconflow.cn/v1", False),
    ("ftp://api.siliconflow.cn", False),
    ("https://nope.invalid/v1", False),            # 无法解析
    ("", True),                                    # 留空 = 不修改
])
def test_validate_base_url(monkeypatch, url, ok):
    monkeypatch.delenv("LLM_ALLOW_PRIVATE_BASE_URL", raising=False)
    resolver = fake_resolver({"api.siliconflow.cn": "47.96.1.2", "internal.corp": "10.0.0.5",
                              "metadata.local": "169.254.169.254"})
    assert (sp.validate_base_url(url, resolver=resolver) is None) is ok


def test_local_model_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("LLM_ALLOW_PRIVATE_BASE_URL", "1")
    assert sp.validate_base_url("http://127.0.0.1:11434/v1") is None


@pytest.mark.parametrize("secret,bad", [
    ("replace-with-a-long-random-value", True), ("short", True), ("", False), ("a" * 32, False),
])
def test_secret_key_problem(secret, bad):
    assert (sp.secret_key_problem(secret) is not None) is bad
