import time
from abc import ABC,abstractmethod

from atguigu.tool.logger import logger
from atguigu.tool.task_utils import add_running_task, add_done_task, add_node_duration


class NodeBase(ABC):
    name = "node_base"
    def __init__(self):
        if self.name == "node_base": #代表节点没有配置名字
            logger.error(f"{self.__class__.__name__}类没有配置名称，必须配置")
            raise Exception(f"{self.__class__.__name__}类没有配置名称，必须配置")

    def __call__(self, state):
        task_id = state.get("task_id")
        try:
            start_time = time.time()
            logger.info(f"节点{self.name}开始执行")
            add_running_task(task_id,self.name) #更新节点状态为正在运行（所有节点）
            result = self.process(state)
            add_done_task(task_id,self.name) #更新节点状态为执行结束（所有节点）
            logger.info(f"节点{self.name}执行结束")
            end_time = time.time()
            add_node_duration(task_id,self.name,end_time-start_time)  #更新节点运行的时间
            return result
        except Exception as e:
            logger.error(e)
            raise e

    @abstractmethod
    def process(self, state):
        pass




