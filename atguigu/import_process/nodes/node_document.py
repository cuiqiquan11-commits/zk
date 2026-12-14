from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState


class NodeDocument(NodeBase):
    name = 'node_document'
    def process(self, state:ImportGraphState):
        return state