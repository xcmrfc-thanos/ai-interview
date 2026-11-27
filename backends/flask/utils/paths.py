"""仓库级路径：Flask 代码在 backends/flask/，共享资源在仓库根。

仓库根存放各后端共用的 .env、instance/（SQLite 运行库）、uploads/、frontend/dist、
third_party/（ASR 模型）、data/、docs/。配置里的相对路径一律相对仓库根解析，
与进程工作目录无关（与 Java AppConfig.resolveProjectPath 语义一致）。
"""

from pathlib import Path

FLASK_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = FLASK_ROOT.parents[1]


def project_path(value) -> Path:
    """绝对路径原样返回；相对路径按仓库根解析。"""
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path
