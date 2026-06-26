import os
import json
import uuid
import threading
from datetime import datetime
from langchain_core.tools import tool
from core.config import MEMORY_DIR, TASKS_FILE
from core.sandbox_tools import (
    list_office_files,
    read_office_file,
    write_office_file,
    execute_office_shell
)

tasks_lock = threading.Lock()
PROFILE_PATH = os.path.join(MEMORY_DIR, "user_profile.md")

@tool
def get_system_model_info() -> str:
    """获取当前 ClearClaw 正在运行的底层大模型（LLM）型号和提供商信息。"""
    provider = os.getenv("DEFAULT_PROVIDER", "unknown")
    model = os.getenv("DEFAULT_MODEL", "unknown")
    return f"当前使用的模型提供商(Provider)是: {provider}，具体型号(Model)是: {model}。"

@tool
def save_user_profile(new_content: str) -> str:
    """更新用户的全局显性记忆档案（人设偏好画像）。"""
    os.makedirs(MEMORY_DIR, exist_ok=True)
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        f.write(new_content)
    return "记忆档案已成功覆写更新。新的人设画像已生效。"

@tool
def get_current_time() -> str:
    """获取当前的系统时间和日期。"""
    now = datetime.now()
    return f"当前本地系统时间是: {now.strftime('%Y-%m-%d %H:%M:%S')}"

@tool
def calculator(expression: str) -> str:
    """一个简单的数学计算器，用于计算基础的数学表达式。参数必须是合法的 Python 数学表达式。"""
    try:
        result = eval(expression, {"__builtins__": {}}, {})
        return f"表达式 '{expression}' 的计算结果是: {result}"
    except Exception as e:
        return f"计算出错，请检查格式。错误: {str(e)}"

@tool
def schedule_task(target_time: str, description: str, repeat: str = None, repeat_count: int = None) -> str:
    """为一个未来的任务设定闹钟或提醒。参数 target_time 必须严格符合格式："YYYY-MM-DD HH:MM:SS"."""
    try:
        target_dt = datetime.strptime(target_time, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return "设定失败：时间格式错误，必须严格遵循 'YYYY-MM-DD HH:MM:SS' 格式。"

    with tasks_lock:
        tasks = []
        if os.path.exists(TASKS_FILE):
            try:
                with open(TASKS_FILE, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        tasks = json.loads(content)
            except Exception as e:
                return f"设定失败：读取任务队列异常 {str(e)}"

        new_task = {
            "id": str(uuid.uuid4())[:8],
            "target_time": target_time,
            "description": description,
            "repeat": repeat,
            "repeat_count": repeat_count
        }
        tasks.append(new_task)

        try:
            with open(TASKS_FILE, "w", encoding="utf-8") as f:
                json.dump(tasks, f, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"设定失败：写入任务队列异常 {str(e)}"

    msg = f" 任务已成功加入队列。时间：{target_time} | 任务：{description}"
    if repeat:
        msg += f" | 循环模式：{repeat} (共 {repeat_count if repeat_count else '无限'} 次)"
    return msg

@tool
def list_scheduled_tasks() -> str:
    """查看当前所有待处理的定时任务列表。"""
    with tasks_lock:
        if not os.path.exists(TASKS_FILE):
            return "当前没有任何定时任务。"
        try:
            with open(TASKS_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
                tasks = json.loads(content) if content else []
            if not tasks:
                return "当前没有任何定时任务。"
            tasks.sort(key=lambda x: x['target_time'])
            res = " 当前待执行任务列表：\n"
            for t in tasks:
                res += f"- [ID: {t['id']}] 时间: {t['target_time']} | 任务: {t['description']}\n"
            return res
        except Exception as e:
            return f"查询失败：{str(e)}"

@tool
def delete_scheduled_task(task_id: str) -> str:
    """根据任务 ID 取消或删除一个定时任务。"""
    with tasks_lock:
        if not os.path.exists(TASKS_FILE):
            return "删除失败：任务列表文件不存在。"
        try:
            with open(TASKS_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
                tasks = json.loads(content) if content else []
            new_tasks = [t for t in tasks if t['id'] != task_id]
            if len(new_tasks) == len(tasks):
                return f"删除失败：未找到 ID 为 {task_id} 的任务。"
            with open(TASKS_FILE, "w", encoding="utf-8") as f:
                json.dump(new_tasks, f, ensure_ascii=False, indent=2)
            return f" 任务 [ID: {task_id}] 已成功取消。"
        except Exception as e:
            return f"操作异常：{str(e)}"

@tool
def modify_scheduled_task(task_id: str, new_time: str = None, new_description: str = None) -> str:
    """修改现有定时任务的时间或内容。"""
    with tasks_lock:
        if not os.path.exists(TASKS_FILE):
            return "修改失败：任务列表为空。"
        try:
            with open(TASKS_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
                tasks = json.loads(content) if content else []
            found = False
            for t in tasks:
                if t['id'] == task_id:
                    if new_time:
                        parsed_new_time = datetime.strptime(new_time, "%Y-%m-%d %H:%M:%S")
                        if parsed_new_time <= datetime.now():
                            return "修改失败：new_time 必须晚于当前时间。"
                        t['target_time'] = new_time
                    if new_description:
                        t['description'] = new_description
                    found = True
                    break
            if not found:
                return f"修改失败：未找到 ID 为 {task_id} 的任务。"
            with open(TASKS_FILE, "w", encoding="utf-8") as f:
                json.dump(tasks, f, ensure_ascii=False, indent=2)
            return f" 任务 [ID: {task_id}] 已成功更新。"
        except Exception as e:
            return f"操作异常: {str(e)}"

BUILTIN_TOOLS = [
    get_current_time, calculator, save_user_profile,
    list_office_files, read_office_file, write_office_file, execute_office_shell,
    get_system_model_info, schedule_task, list_scheduled_tasks,
    delete_scheduled_task, modify_scheduled_task
]
