import os
import json
import threading
import queue
import atexit
from datetime import datetime, timezone

class JSONEventLogger:
    """异步、线程安全的 JSONL 事件日志器（单例模式）"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls, log_dir: str = "logs"):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._init_logger(log_dir)
        return cls._instance

    def _init_logger(self, log_dir: str):
        self.log_dir = log_dir
        os.makedirs(self.log_dir, exist_ok=True)


        self.log_queue = queue.Queue()


        self._worker_thread = threading.Thread(target=self._write_loop, daemon=True)
        self._worker_thread.start()


        atexit.register(self.shutdown)

    def _write_loop(self):
        while True:
            log_item = self.log_queue.get()

            if log_item is None:
                self.log_queue.task_done()
                break

            try:
                thread_id = log_item.get("thread_id", "system")

                safe_id = "".join(c for c in thread_id if c.isalnum() or c in ('-', '_')) or "default"
                file_path = os.path.join(self.log_dir, f"{safe_id}.jsonl")


                with open(file_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps(log_item, ensure_ascii=False) + "\n")
            except Exception as e:
                print(f"[Logger Error] 异步写物理审计日志失败: {e}")
            finally:
                self.log_queue.task_done()

    def log_event(self, thread_id: str, event: str, **kwargs):
        """前台接口：投放一条事件日志到队列中，不阻塞调用方（fire-and-forget）"""

        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        log_item = {
            "ts": now_utc,
            "thread_id": thread_id,
            "event": event,
            **kwargs
        }
        self.log_queue.put(log_item)

    def shutdown(self):
        """触发优雅停机：通知后台线程退出并等待队列全部写完"""
        self.log_queue.put(None)
        self.log_queue.join()

audit_logger = JSONEventLogger()
