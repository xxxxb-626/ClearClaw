import os
import subprocess
import re
import platform
from langchain_core.tools import tool
from core.config import OFFICE_DIR

SYS_OS = platform.system()

def _get_safe_path(relative_path: str) -> str:
    """
    【防御核心 1】路径边界钳制算法
    利用 os.path.abspath 将一切传入的相对/畸变路径彻底展开铺平为绝对路径，
    强行校验是否以 OFFICE_DIR 开头，将黑客跨目录攻击扼杀在执行前。
    """
    base_dir = os.path.abspath(OFFICE_DIR)

    target_path = os.path.abspath(os.path.join(base_dir, relative_path))

    if not target_path.startswith(base_dir):
        raise PermissionError(f"❌ 越权拦截：检测到沙盒越界尝试！你只能在 office 工位内活动。")

    return target_path

@tool
def list_office_files(sub_dir: str = "") -> str:
    """
    查看你的 office 工位里有哪些文件和文件夹。
    如果 sub_dir 为空，则默认查看工位根目录。
    """
    try:
        target_dir = _get_safe_path(sub_dir)
        if not os.path.exists(target_dir):
            return f"目录不存在：{sub_dir}"

        items = os.listdir(target_dir)
        if not items:
            return f"[{sub_dir if sub_dir else 'office 根目录'}] 是空的。"


        result = []
        for item in items:
            item_path = os.path.join(target_dir, item)
            item_type = "📁" if os.path.isdir(item_path) else "📄"
            result.append(f"{item_type} {item}")

            return "\n".join(result)

    except Exception as e:
        return str(e)

@tool
def read_office_file(filepath: str) -> str:
    """
    读取 office 工位里指定文件的具体文本或代码内容。
    """
    try:
        target_path = _get_safe_path(filepath)
        if not os.path.exists(target_path):
            return f"文件不存在：{filepath}"

        with open(target_path, "r", encoding="utf-8") as f:
            content = f.read()

            if len(content) > 10000:
                return content[:10000] + "\n\n...[内容过长，已被 ClearClaw 安全截断]..."
            return content

    except Exception as e:
        return str(e)

@tool
def write_office_file(filepath: str, content: str, mode: str = "w") -> str:
    """
    在 office 工位里新建、覆盖或追加写入文件内容。mode 必须是 'w' (覆盖) 或 'a' (追加)。
    """
    try:
        target_path = _get_safe_path(filepath)

        if mode not in ["w", "a"]:
            return "❌ 错误：mode 参数必须是 'w' (覆盖) 或 'a' (追加)。"


        os.makedirs(os.path.dirname(target_path), exist_ok=True)

        with open(target_path, mode, encoding="utf-8") as f:
            if mode == "a" and not content.startswith("\n"):
                f.write("\n" + content)
            else:
                f.write(content)

        action = "覆盖/新建" if mode == "w" else "追加"

        return f" ● 成功以 {action} 模式写入文件：{filepath} (共 {len(content)} 字符)"
    except Exception as e:
        return str(e)

@tool
def execute_office_shell(command:str) -> str:
    """
    在受限的 office 工位中安全执行非交互式系统 Shell 命令。
    """
    try:

        dangerous_patterns = [
            r"\.\.",
            r"(?:^|\s|[<>|&;])/",
            r"(?:^|\s|[<>|&;])~",
            r"(?:^|\s|[<>|&;])\\",
            r"(?i)(?:^|\s|[<>|&;])[a-z]:",
        ]
        for pattern in dangerous_patterns:
            if re.search(pattern, command):
                return f"❌ 权限拒绝：检测到危险的目录跳转或系统越权指令。你被禁止离开 office 沙盒！"


        result = subprocess.run(
            command,
            shell=True,
            cwd=OFFICE_DIR,
            capture_output=True,
            encoding='utf-8',
            errors='replace',
            timeout=60
        )

        output = f" ● 当前系统: {SYS_OS}\n ● 执行命令: `{command}`\n ● 退出码: {result.returncode}\n"

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if stdout:
            output += f"\n[STDOUT]\n{stdout[-2000:] if len(stdout) > 2000 else stdout}"

        if stderr:
            output += f"\n[STDERR]\n{stderr[-2000:] if len(stderr) > 2000 else stderr}"

        if not stdout and not stderr:
            output += "\n(静默执行完毕：无终端输出)" if result.returncode == 0 else "\n(异常退出：无输出)"

        return output

    except subprocess.TimeoutExpired:
        return ("❌ 严重错误：命令执行超时（60s）被硬熔断！请检查脚本是否存在阻塞式交互。\n"
                "【底层原因审计反馈】：大模型注意！你刚刚执行的脚本中大概率包含了需要人工键盘输入的交互式代码（例如 Python 的 `input()`、Linux 的 `read` 等），"
            "或者引发了死循环！沙盒环境无法提供人工键盘交互。请立刻重新设计脚本，改用传参形式，或者写一个纯静态执行、直接 print 输出结果的非交互式代码！")


    except Exception as e:
        return f"❌ 执行异常：{str(e)}"
