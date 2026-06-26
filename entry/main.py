import os
import sys
import time
import asyncio
import random
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from prompt_toolkit import PromptSession, print_formatted_text
from prompt_toolkit.patch_stdout import patch_stdout
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.styles import Style
from prompt_toolkit.application import get_app

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from core.agent import create_agent_app
from core.config import DB_PATH
from core.bus import task_queue
from core.heartbeat import pacemaker_loop

def print_banner():
    """清屏并输出 ClearClaw 的 ASCII 艺术欢迎横幅"""
    os.system('cls' if os.name == 'nt' else 'clear')
    print("\033[38;5;51m\033[1m")
    print(" ██████╗██╗     ███████╗ █████╗ ██████╗  ██████╗██╗      █████╗ ██╗    ██╗")
    print("██╔════╝██║     ██╔════╝██╔══██╗██╔══██╗██╔════╝██║     ██╔══██╗██║    ██║")
    print("██║     ██║     █████╗  ███████║██████╔╝██║     ██║     ███████║██║ █╗ ██║")
    print("██║     ██║     ██╔══╝  ██╔══██║██╔══██╗██║     ██║     ██╔══██║██║███╗██║")
    print("╚██████╗███████╗███████╗██║  ██║██║  ██║╚██████╗███████╗██║  ██║╚███╔███╔╝")
    print(" ╚═════╝╚══════╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚══════╝╚═╝  ╚═╝ ╚══╝╚══╝\033[0m")
    print("\n\033[37m\033[1m 👾 Welcome to the \033[38;5;141m\033[1mClearClaw (透明之爪) 工作台\033[0m\033[37m\033[1m !  \033[0m")
    print(" \033[38;5;250m✦\033[0m \033[38;5;51mWhite-Box, Safe and Reliable Enterprise Agent Workspace.\033[0m")
    print("\033[38;5;141m ✦ \033[0m\033[38;5;250m\033[38;5;141m\033[1mClearClaw\033[0m 已唤醒。新开右侧终端运行 `python entry/monitor.py` 解锁白盒视界。\033[0m\n")

def cprint(text="", end="\n"):
    """彩色打印辅助函数：将 ANSI 控制码字符串渲染为带样式的终端输出"""
    print_formatted_text(ANSI(str(text)), end=end)

async def async_main():
    """主异步入口：初始化 Agent、启动 input/worker/heartbeat 三协程并发生态"""
    print_banner()


    current_provider = os.getenv("DEFAULT_PROVIDER", "deepseek")
    current_model = os.getenv("DEFAULT_MODEL", "deepseek-reasoner")

    async with AsyncSqliteSaver.from_conn_string(DB_PATH) as memory:
        app = create_agent_app(provider_name=current_provider, model_name=current_model, checkpointer=memory)
        config = {"configurable": {"thread_id": "local_geek_master"}}

        class SpinnerState:
            """终端 Spinner 动画的状态容器"""
            current_words = []
            is_spinning = False
            start_time = 0
            frames = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
            is_tool_calling = False; tool_msg = ""

        spinner = SpinnerState()

        def get_bottom_toolbar():
            """prompt_toolkit 底部工具栏回调：实时渲染 spinner 动画"""
            if not spinner.is_spinning:
                return ANSI("")
            elapsed = time.time() - spinner.start_time
            display_msg = spinner.tool_msg if spinner.is_tool_calling else f"👾 {spinner.current_words[int(elapsed) % len(spinner.current_words)]}"
            frame = spinner.frames[int(elapsed * 12) % len(spinner.frames)]
            return ANSI(f"  \033[38;5;51m{frame}\033[0m \033[38;5;250m{display_msg}\033[0m \033[38;5;141m[{elapsed:.1f}s]\033[0m")

        async def agent_worker():
            """后台 Worker 协程：从 task_queue 消费用户输入，逐一送入 Agent 图执行"""
            while True:
                user_input = await task_queue.get()
                if user_input.lower() in ["/exit", "/quit"]:
                    task_queue.task_done(); break

                spinner.current_words = ["Thinking...", "Working...", "Syncing matrix..."]; random.shuffle(spinner.current_words)
                spinner.start_time = time.time()
                spinner.is_spinning, spinner.is_tool_calling = True, False

                try:
                    async for event in app.astream({"messages": [HumanMessage(content=user_input)]}, config=config, stream_mode="updates"):
                        for node_name, node_data in event.items():
                            if node_name == "agent":
                                last_msg = node_data["messages"][-1]
                                if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
                                    for tc in last_msg.tool_calls:
                                        spinner.is_tool_calling = True; spinner.tool_msg = f"唤醒隔离工具: {tc['name']}..."
                                        cprint(f"  ● \033[38;5;51m🛡️ 沙盒调用阻断监测: \033[0m{tc['name']}()")
                                elif last_msg.content:
                                    spinner.is_spinning = False
                                    lines = last_msg.content.strip().split('\n')
                                    if lines:
                                        formatted_out = f"  \033[38;5;141m❯\033[0m \033[38;5;250m{lines[0]}"
                                        for line in lines[1:]: formatted_out += f"\n    {line}"
                                        cprint(formatted_out + "\033[0m")
                            elif node_name != "agent": spinner.is_tool_calling = False
                except Exception as e:
                    spinner.is_spinning = False
                    cprint(f"  \033[31m[ ⚠️ 大脑图机运转异常 : {e} ]\033[0m")
                spinner.is_spinning = False; cprint(); task_queue.task_done()

        async def user_input_loop():
            """前台输入协程：使用 prompt_toolkit 构建带 spinner 实时反馈的交互式终端"""
            session = PromptSession(bottom_toolbar=get_bottom_toolbar,
                                    style=Style.from_dict({'bottom-toolbar': 'bg:default fg:default noreverse'}),
                                    erase_when_done=True, reserve_space_for_menu=0)
            async def redraw_timer():
                """定时重绘协程：每 80ms 强制刷新界面以驱动 spinner 动画"""
                while True:
                    if spinner.is_spinning:
                        try: get_app().invalidate()
                        except Exception: pass
                    await asyncio.sleep(0.08)
            redraw_task = asyncio.create_task(redraw_timer())

            while True:
                try:
                    user_input = await session.prompt_async(ANSI("  \033[38;5;51m❯\033[0m "), placeholder=ANSI("\033[3m\033[38;5;242minput...\033[0m"))
                    user_input = user_input.strip()
                    if not user_input: continue
                    cprint(f"\033[48;2;38;38;38m\033[38;5;255m  ❯ {user_input}    \033[0m\n")
                    await task_queue.put(user_input)
                    if user_input.lower() in ["/exit", "/quit"]:
                        cprint("  \033[38;5;141m✦ 记忆已固化，ClearClaw 安全休眠。\033[0m"); break
                except (KeyboardInterrupt, EOFError):
                    cprint("\n  \033[38;5;141m✦ 强制熔断，ClearClaw 休眠。\033[0m"); await task_queue.put("/exit"); break
            redraw_task.cancel()

        with patch_stdout():
            worker = asyncio.create_task(agent_worker())
            heartbeat_worker = asyncio.create_task(pacemaker_loop(task_queue=task_queue, check_interval=2))
            await user_input_loop()
            await task_queue.join()
            worker.cancel(); heartbeat_worker.cancel()

if __name__ == "__main__":
    asyncio.run(async_main())
