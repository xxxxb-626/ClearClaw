import os
from dotenv import load_dotenv

load_dotenv()

# 通过当前文件位置，层层推导算出项目根目录
CORE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CORE_DIR)

# 核心安全工程：定义 Workspace 主路径（支持环境变量劫持，便于测试）
WORKSPACE_DIR = os.getenv('CLEARCLAW_WORKSPACE', os.path.join(PROJECT_ROOT, "workspace"))

# 细分物理功能区间
DB_PATH = os.path.join(WORKSPACE_DIR, "state.sqlite3")
MEMORY_DIR = os.path.join(WORKSPACE_DIR, "memory")
PERSONAS_DIR = os.path.join(WORKSPACE_DIR, "personas")
SCRIPTS_DIR = os.path.join(WORKSPACE_DIR, "scripts")
OFFICE_DIR = os.path.join(WORKSPACE_DIR, "office")
SKILLS_DIR = os.path.join(OFFICE_DIR, "skills")
TASKS_FILE = os.path.join(WORKSPACE_DIR, "tasks.json")

# 强制初始化：如果文件夹不存在，系统启动时会自动全量创建
for d in [WORKSPACE_DIR, MEMORY_DIR, PERSONAS_DIR, SCRIPTS_DIR, OFFICE_DIR, SKILLS_DIR]:
    os.makedirs(d, exist_ok=True)

print(f"🔧 [Config] Workspace 路径已就绪: {WORKSPACE_DIR}")
