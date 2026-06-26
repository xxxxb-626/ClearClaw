import time, os, json, sys
from rich.console import Console
from rich.theme import Theme
from rich.panel import Panel
from rich.text import Text
from rich.align import Align
from rich import box
from datetime import datetime

cyber_theme = Theme({
    "llm_input": "dim white",
    "tool_call": "bold yellow",
    "tool_result": "bold green",
    "ai_message": "bold bright_magenta",
    "timestamp": "dim white"
})
console = Console(theme=cyber_theme)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_FILE = os.path.join(PROJECT_ROOT, "logs", "local_geek_master.jsonl")

def print_header():
    """输出监控面板的 ASCII 头部横幅"""
    content = Text(justify="center")
    content.append("\n  Live White-Box Stream  \n\n", style="bold white italic")
    content.append("  ▄█▄▄█▄  \n ▀██████▀ \n ██▄██▄██ \n  ▀    ▀  \n\n", style="color(141)")
    content.append("   ClearClaw 底层发生了什么？   \n", style="dim white italic")
    console.print(Align.center(Panel(Align.center(content), title="[bold color(141)] ClearClaw Monitor [/bold color(141)]", border_style="color(141)", box=box.ROUNDED, width=42)))
    console.print()

def tail_f(filepath):
    """模拟 tail -f 的生成器：持续监听日志文件并以生成器逐行产出"""
    if not os.path.exists(filepath):
        console.print(f"[color(141)]⏳ 等待主程序发送首条神经信号生成审计日志...[/color(141)]")
        while not os.path.exists(filepath): time.sleep(0.5)

    with open(filepath, 'r', encoding='utf-8') as f:
        f.seek(0, 2)
        print_header()
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.1); continue
            yield line

def render_event(line: str):
    """将一行 JSONL 日志解析并渲染为 Rich 面板或彩色行输出"""
    try:
        data = json.loads(line.strip())
        event, ts_str = data.get("event"), data.get("ts", "")
        ts = datetime.fromisoformat(ts_str.replace('Z', '+00:00')).astimezone().strftime("%H:%M:%S") if 'T' in ts_str else ""
        prefix = f"[timestamp][ {ts} ][/timestamp] "

        if event == "llm_input":
            console.print(f"{prefix}[llm_input]🧠 派发 {data.get('message_count', 0)} 个回合 Token 投喂给模型...[/llm_input]")
        elif event == "tool_call":
            args_str = json.dumps(data.get("args", {}), ensure_ascii=False, indent=2)
            console.print(Panel(f"[bold white] ● 激活工具: [/bold white][bold yellow]{data.get('tool')}()[/bold yellow]\n[bold white] 参数负载: [/bold white]\n{args_str}", title=f"✦ 大脑意图决断 [ {ts} ]", border_style="bold yellow", width=65))
        elif event == "tool_result":
            res = data.get("result_summry", "")
            display_res = res[:300] + "\n...[超长内容已被 ClearClaw 安全截断]..." if len(res) > 300 else res
            console.print(Panel(f"[bold white] ● 物理回传: [/bold white][bold green]{data.get('tool')}[/bold green]\n{display_res}", title=f"✦ 外部沙盒回传 [ {ts} ]", border_style="green", width=65))
        elif event == "ai_message":
            console.print(f"{prefix}[ai_message]🤖 模型输出文字：{data.get('content', '')[:60]}...[/ai_message]")
    except Exception: pass

if __name__ == "__main__":
    try:
        console.clear()
        for line in tail_f(LOG_FILE): render_event(line)
    except KeyboardInterrupt:
        console.print("\n[color(141)]✦ 监控流安全离线。[/color(141)]")
