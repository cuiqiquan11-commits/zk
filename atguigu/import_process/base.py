from abc import ABC, abstractmethod

from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger

class NodeBase(ABC):

    name:str = "node_base"

    def __init__(self):

        if self.name=="node_base":
            raise ValueError(f"子类{self.__class__.__name__}")

    def __call__(self,state:ImportGraphState):
        try:
            logger.info(f"---{self.name}开始---")
            result=self.process(state)
            logger.info(f"---{self.name}完成了---")
            return result

        except Exception as e:
            logger.error(f"{self.name}执行失败:{e}")
            raise

    @abstractmethod
    def process(selfself,state:ImportGraphState):
        pass