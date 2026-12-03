class AppError(Exception):
    """业务异常，统一由全局异常处理器转换为 {code,msg,data}。"""

    def __init__(self, code: int = 500, msg: str = "服务内部异常"):
        self.code = code
        self.msg = msg
        super().__init__(msg)


class LLMError(Exception):
    """大模型调用失败。"""


class LLMStreamError(LLMError):
    """流式大模型调用失败。"""


class RAGError(Exception):
    """RAG 检索或向量库操作失败。"""
