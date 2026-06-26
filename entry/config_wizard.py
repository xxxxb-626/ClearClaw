import os
import sys
from langchain_core.messages import HumanMessage

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
ENV_PATH = os.path.join(PROJECT_ROOT, ".env")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from core.provider import get_provider, COMPATTIBLE_BASE_URLS

def run_config_wizard():
    try:
        os.system('cls' if os.name == 'nt' else 'clear')
        print("\033[38;5;141m" + "="*60 + "\033[0m")
        print("\033[38;5;51m\033[1m   ✨  Welcome to ClearClaw Interactive Setup Wizard  ✨ \033[0m")
        print("\033[38;5;141m" + "="*60 + "\033[0m\n")

        while True:
            print(" 💡 欢迎使用配置向导。请根据提示选择大模型提供商 (AI Provider)：\n")
            print("   \033[38;5;51m[1]\033[0m DeepSeek")
            print("   \033[38;5;51m[2]\033[0m OpenAI")
            print("   \033[38;5;51m[3]\033[0m Aliyun DashScope")
            print("   \033[38;5;51m[4]\033[0m Tencent Hunyuan")
            print("   \033[38;5;51m[5]\033[0m Ollama")
            print(" \033[33m💡 提示：随时按下 Ctrl+C 或输入 'q' 均可退出向导。\033[0m\n")

            choice = input("\n ❯ 请输入对应序号 (默认 [1]): ").strip() or "1"

            provider_map = {"1": "deepseek", "2": "openai", "3": "aliyun", "4": "tencent", "5": "ollama"}
            provider = provider_map.get(choice, "deepseek")

            model_defaults = {
                "deepseek": "deepseek-v4-flash",
                "openai": "gpt-4o-mini",
                "aliyun": "qwen-turbo",
                "tencent": "hunyuan-standard",
                "ollama": "llama3"
            }
            default_model = model_defaults[provider]

            print(f"\n ✦ 已选定服务商: \033[32m\033[1m{provider}\033[0m")
            model_name = input(f" ❯ 请指定具体的模型型号 (直接回车默认: {default_model}): ").strip() or default_model
            if model_name.lower() == 'q': return
            if model_name.lower() == 'b':
                os.system('cls' if os.name == 'nt' else 'clear')
                continue

            break

        api_key = ""
        if provider != "ollama":
            api_key = input(" ❯ 请输入你的 API Key (密钥输入): ").strip()
            while not api_key:
                print("   \033[31m❌ 警告：非本地模型下 API Key 不能为空！\033[0m")
                api_key = input(" ❯ 请重新输入你的 API Key: ").strip()
                if api_key.lower() == 'q': return

        default_base = COMPATTIBLE_BASE_URLS.get(provider, "")
        if provider == "ollama":
            default_model = "http://localhost:11434"

        base_url = input(f" ❯ 请输入 Base URL (直接回车默认官方标准路径: {default_base if default_base else '原生接口'}): ").strip() or default_base
        if base_url.lower() == 'q': return

        env_content = f"""# ======================================================


    DEFAULT_PROVIDER={provider}
    DEFAULT_MODEL={model_name}
    OPENAI_API_KEY={api_key}
    """

        if base_url:
            env_content += f"OPENAI_API_BASE={base_url}\n"

        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write(env_content)

        print(f"\n \033[38;5;141m● 正在将配置固化进物理磁盘 `.env` 文件... 成功！\033[0m")
        print(f" \033[38;5;141m● 正在调集模型工厂发起全链路通信握手测试... \033[0m")
        print("   \033[33m⚙️  正在等待大模型发出心跳包回应...\033[0m", end="", flush=True)

        os.environ["OPENAI_API_KEY"] = api_key

        if base_url:
            os.environ["OPENAI_API_BASE"] = base_url
        else:
            os.environ.pop("OPENAI_API_BASE", None)

        try:
            llm = get_provider(provider_name=provider, model_name=model_name)
            response = llm.invoke([HumanMessage(content="ping")])
            if response.content:
                print("\r" + " " * 50 + "\r", end="")
                print("\n\033[32m\033[1m 🎉 链路握手成功！大模型成功回应神经信号。ClearClaw 连通性彻底通电！\033[0m")
                print("   现在你可以关闭本窗口，直接去终端拉起 \033[38;5;51mpython entry/main.py\033[0m 畅玩工作台了！\n")
        except Exception as e:
            print("\r" + " " * 50 + "\r", end="")
            print(f"\n\033[31m\033[1m ❌ 链路鉴权测试失败！\033[0m")
            print(f"   错误源审计反馈: {str(e)}")
            print("   提示：配置已被写入 .env，但请检查你的网络环境或 API Key 余额，修好后可重新运行本向导。\n")
    except KeyboardInterrupt:
        print("\n\n \033[38;5;141m✦ 向导被用户手动熔断，ClearClaw 安全退出。\033[0m\n")

if __name__ == "__main__":
    run_config_wizard()
