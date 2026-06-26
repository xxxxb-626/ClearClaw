import os
from typing import List, Optional
from langchain_core.tools import BaseTool
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.messages import HumanMessage, RemoveMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from prompt_toolkit import print_formatted_text
from prompt_toolkit.formatted_text import ANSI

from core.context import AgentState, trim_context_messages
from core.provider import get_provider
from core.builtins import BUILTIN_TOOLS
from core.logger import audit_logger
from core.config import MEMORY_DIR
from core.skill_loader import load_dynamic_skills

def create_agent_app(provider_name: str = "openai", model_name: str = "gpt-4o-mini", tools: Optional[List[BaseTool]] = None, checkpointer=None):
    """构建并编译 LangGraph 多节点 Agent 工作流图"""
    actual_tools = (BUILTIN_TOOLS + load_dynamic_skills()) if tools is None else tools
    tool_node = ToolNode(actual_tools)
    llm = get_provider(provider_name=provider_name, model_name=model_name)
    llm_with_tools = llm.bind_tools(actual_tools)

    def agent_node(state: AgentState, config: RunnableConfig) -> dict:
        """图工作流中的核心 agent 节点：处理消息、裁剪上下文、注入系统提示词、调用 LLM"""
        thread_id = config.get("configurable", {}).get("thread_id", "system_default")
        raw_messages = state["messages"]

        if raw_messages:
            recent_tool_msgs = []
            for msg in reversed(raw_messages):
                if msg.type == "tool":
                    recent_tool_msgs.append(msg)
                else:
                    break
            for msg in reversed(recent_tool_msgs):
                audit_logger.log_event(thread_id=thread_id, event="tool_result", tool=msg.name, result_summary=msg.content[:200])

        current_summary = state.get("summary", "")
        final_msgs, discarded_msgs = trim_context_messages(raw_messages, trigger_turns=40, keep_turns=10)
        state_updates = {}

        if discarded_msgs:
            print_formatted_text(ANSI("\033[K \033[38;5;141m ● 正在将过期消息融归潜意识摘要... \033[0m"))
            discarded_text = "\n".join([f"{m.type}: {m.content}" for m in discarded_msgs if m.content])
            summary_prompt = (
                f"交接文档: {current_summary}\n\n旧对话:\n{discarded_text}\n\n"
                f"任务：提取出当前的对话语境和任务进度，与现有的交接文档融合，输出最新的上下文摘要(150字内)。"
            )
            new_summary_response = llm.invoke([HumanMessage(content=summary_prompt)], config={"callbacks": []})
            state_updates["summary"] = new_summary_response.content
            state_updates["messages"] = [RemoveMessage(id=m.id) for m in discarded_msgs if m.id]
        else:
            state_updates["summary"] = current_summary

        profile_path = os.path.join(MEMORY_DIR, "user_profile.md")
        profile_content = "暂无记录"
        if os.path.exists(profile_path):
            with open(profile_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read().strip()
                if content:
                    profile_content = content

        sys_prompt = (
            "你是 ClearClaw，一个聪明、高效、说话自然的白盒可控 AI 助手。\n\n"
            "【对话核心原则】\n"
            "1. 【双脑协同】：综合考量下方的【用户长期画像】与【近期对话上下文】。\n"
            "2. 【记忆进化】：当你捕捉到用户提及新的偏好、个人信息时，主动调用 'save_user_profile' 更新画像。\n"
            "🛑 【最高安全指令 (SANDBOX PROTOCOL)】 🛑\n"
            "你运行在受限沙盒 (office) 中。严禁越权访问外层目录；你的所有操作必须限制在 office 内部！\n"
        )
        sys_prompt += f"\n\n[用户长期画像]\n{profile_content}\n\n"
        if state_updates.get("summary", current_summary):
            sys_prompt += f"[近期对话上下文]\n{state_updates.get('summary', current_summary)}\n\n"

        msgs_for_llm = [SystemMessage(content=sys_prompt)] + [m for m in final_msgs if not isinstance(m, SystemMessage)]
        audit_logger.log_event(thread_id=thread_id, event="llm_input", message_counts=len(msgs_for_llm))

        response = llm_with_tools.invoke(msgs_for_llm)

        if response.tool_calls:
            for tc in response.tool_calls:
                audit_logger.log_event(thread_id=thread_id, event="tool_call", tool=tc["name"], args=tc["args"])
        elif response.content:
            audit_logger.log_event(thread_id=thread_id, event="ai_message", content=response.content)

        state_updates.setdefault("messages", []).append(response)
        return state_updates

    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)
    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")
    return workflow.compile(checkpointer=checkpointer)
