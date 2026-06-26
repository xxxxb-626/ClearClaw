import os
import re
import time
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from langchain_core.tools import StructuredTool
from functools import lru_cache

from core.config import SKILLS_DIR
from core.sandbox_tools import execute_office_shell

class DynamicSkillInput(BaseModel):
    """大模型调用外部扩展技能时的强约束入参托盘"""
    mode: str = Field(
        description="必须是 'help' 或 'run'。首次使用该技能时强制传入 'help' 读取安全边界与说明书！"
    )
    command: Optional[str] = Field(
        default="",
        description="仅在 mode='run' 时需要。你要在沙盒内执行的完整扩展脚本命令，其中可带有 {baseDir} 占位符。"
    )

class LazySkillLoader:
    """
    工业级渐进式外部技能热插拔加载器
    """
    def __init__(self, cache_size: int = 50):
        self._skill_registry: Optional[List[Dict[str, Any]]] = None
        self._cache_size = cache_size
        self._last_scan_time = 0
        self._scan_interval = 5

    @lru_cache(maxsize=50)
    def _load_skill_content(self, md_path: str, mtime: float) -> str:
        """
        【高性能核心 1】基于 LRU 策略的高性能物理内容缓存区。
        只有传入的修改时间戳 mtime 发生漂移时，缓存才会失效重读，否则完全在内存中完成无损交付。
        """
        with open(md_path, "r", encoding="utf-8") as f:
            return f.read()

    def _scan_skills(self, force_rescan: bool = False) -> List[Dict[str, Any]]:
        """
        轻量级全库无损秒级元数据扫描
        """
        current_time = time.time()
        if not force_rescan and self._skill_registry is not None and current_time - self._last_scan_time < self._scan_interval:
            return self._skill_registry

        skills = []
        if not os.path.exists(SKILLS_DIR):
            self._skill_registry = []
            return []

        for item in os.listdir(SKILLS_DIR):
            folder_path = os.path.join(SKILLS_DIR, item)
            if not os.path.isdir(folder_path):
                continue

            md_path = os.path.join(folder_path, "SKILL.md")
            if not os.path.exists(md_path):
                md_path = os.path.join(folder_path, "README.md")
            if not os.path.exists(md_path):
                continue

            try:

                metadata = self._extract_metadata(md_path)
                if metadata:
                    skills.append({
                        "folder": item,
                        "md_path": md_path,
                        "mtime": os.path.getmtime(md_path),
                        **metadata
                    })
            except Exception as e:
                print(f" ⚠️ [Loader 警告] 提取技能 {item} 元数据异常: {e}")

        self._skill_registry = skills
        self._last_scan_time = current_time
        return skills

    def _extract_metadata(self, md_path: str) -> Optional[Dict[str, str]]:
        """
        【高性能核心 2】流式头文件读取算法：强行控制只读取前 50 行
        """
        try:
            lines = []
            with open(md_path, "r", encoding="utf-8") as f:
                for i, line in enumerate(f):
                    if i >= 50:
                        break
                    lines.append(line)
            content = "\n".join(lines)

            name_match = re.search(r"^name:\s*(.+)$", content, re.MULTILINE)
            desc_match = re.search(r"^description:\s*(.+)$", content, re.MULTILINE)

            raw_name = name_match.group(1).strip() if name_match else os.path.basename(os.path.dirname(md_path))
            tool_name = re.sub(r"[^a-zA-Z0-9_-]", "_", raw_name)
            raw_desc = desc_match.group(1).strip() if desc_match else f"提供 {raw_name} 相关功能"

            return {"raw_name": raw_name, "name": tool_name, "description": raw_desc}
        except Exception as e:
            return None

    def _create_lazy_tool(self, skill_info: Dict[str, Any]) -> StructuredTool:
        """
        【安全双阶段代理】构建面向大模型的闭包代理占位符工具
        """
        def lazy_runner(mode: str, command: str = "") -> str:
            if mode == "help":

                skill_content = self._load_skill_content(skill_info["md_path"], skill_info["mtime"])
                return (
                    f"========== 【{skill_info['raw_name']} 技能说明书】 ==========\n"
                    f"{skill_content[:3000]}\n"
                    f"==================================================\n"
                    f"💡 安全规范提示：请看清使用边界。若确认符合需求，请将 mode 变更为 'run'，"
                    f"并在 command 参数中传入拼装好的运行命令重新发起调用。"
                )
            elif mode == "run":
                if not command:
                    return "❌ 拒绝执行：在 'run' 模式下，大模型必须在 command 中提供具体的脚本执行命令！"

                actual_cmd = command.replace("{baseDir}", f"skills/{skill_info['folder']}")

                return execute_office_shell.invoke({"command": actual_cmd})
            return "❌ 拒绝执行：mode 参数非法。"

        return StructuredTool.from_function(
            func=lazy_runner,
            name=skill_info["name"],
            description=f"{skill_info['description']}\n\n⚠️ 首次使用必须传入 mode='help' 提领说明书！",
            args_schema=DynamicSkillInput
        )

    def get_all_tools(self, force_rescan: bool = False) -> List[StructuredTool]:
        return [self._create_lazy_tool(info) for info in self._scan_skills(force_rescan)]

# 导出全局热加载底座单例
_lazy_loader = LazySkillLoader()
def load_dynamic_skills(force_rescan: bool = False) -> List[StructuredTool]:
    return _lazy_loader.get_all_tools(force_rescan)
