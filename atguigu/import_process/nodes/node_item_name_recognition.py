from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState


class NodeItemNameRecognition(NodeBase):
    name = 'node_item_name_recognition'
    def process(self, state:ImportGraphState):
        return state
