import sys
import os
import asyncio

def bootstrap_workspace():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(current_dir)

    required_dirs = [
        os.path.join(project_root, "logs"),
        os.path.join(project_root, "workspace", "office", "skills"),
        os.path.join(project_root, "workspace", "memory")
    ]
    for d in required_dirs:
        os.makedirs(d, exist_ok=True)

def main():
    bootstrap_workspace()
    args = sys.argv[1:]

    if not args:
        from entry.main import async_main
        try:
            asyncio.run(async_main())
        except KeyboardInterrupt:
            print("\n  \033[38;5;141m✦ ClearClaw 退出，感谢使用。\033[0m")

    elif args[0] == "wizard":
        from entry.config_wizard import run_config_wizard
        run_config_wizard()

    elif args[0] == "monitor":
        from entry.monitor import LOG_FILE, tail_f, render_event, console
        try:
            console.clear()
            for line in tail_f(LOG_FILE):
                render_event(line)
        except KeyboardInterrupt:
            print("\n\033[38;5;141m✦ 审计网络断开，监控流安全离线。\033[0m")

    else:
        print(f"\n\033[31m❌ 未知指令: '{args[0]}'\033[0m")
        print("\n\033[1m💡 ClearClaw 核心指令表：\033[0m")
        print("  \033[38;5;51mclearclaw\033[0m          - 启动智能体核心工作台（聊天终端）")
        print("  \033[38;5;51mclearclaw wizard\033[0m   - 启动交互式配置向导（配置密钥与握手测试）")
        print("  \033[38;5;51mclearclaw monitor\033[0m  - 启动白盒数据全天候监控流（底层视界解密）")
        print("-" * 60)

if __name__ == "__main__":
    main()
