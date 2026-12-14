from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState


class NodeBgeEmbedding(NodeBase):
    name = 'node_bge_embedding'
    def process(self, state:ImportGraphState):
        return state