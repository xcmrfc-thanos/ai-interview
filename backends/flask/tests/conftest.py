"""测试进程环境基线：与开发者本地 .env 的部署开关解耦。

conftest 先于测试模块导入 app；load_project_env 用 setdefault 加载 .env，
不会覆盖这里显式设置的变量，因此测试期望（SPA 关闭、legacy 路由 302 鉴权）
在任何机器的本地 .env 配置下都保持一致。
"""
import os

# SPA 托管是部署选择（同源托管 frontend/dist）；开启会让页面 GET 被 index.html 接管，
# 掩盖 legacy 路由的 302 鉴权行为。测试统一按"未启用"基线断言。
os.environ["SPA_ENABLED"] = "0"

# 测试一律使用临时库：部分契约测试直接 import app（默认连仓库根 instance/ai_interview_local.db），
# 不重定向就会把测试账号写进真实运行库。必须在任何测试模块 import app 之前设置。
import tempfile

_TEST_DB_DIR = tempfile.mkdtemp(prefix="ai-interview-tests-")
os.environ["AI_INTERVIEW_DATABASE_URL"] = f"sqlite:///{_TEST_DB_DIR}/test.db"

import pytest


@pytest.fixture(autouse=True)
def _reset_abuse_guard():
    """限流 / 配额计数在进程内存：每个测试前后清空，避免用例之间互相影响。"""
    from utils.abuse_guard import guard

    guard.clear()
    yield
    guard.clear()
