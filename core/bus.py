import asyncio

# 异步消息总线
# 全局高并发异步队列，用于收拢控制台用户输入和后台心跳闹钟事件
task_queue = asyncio.Queue()

async def emit_task(content: str):
    """向全局总线派发任务"""
    await task_queue.put(content)
