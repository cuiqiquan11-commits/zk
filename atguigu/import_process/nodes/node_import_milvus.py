from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState


class NodeImportMilvus(NodeBase):
    name = 'node_import_milvus'
    def process(self, state:ImportGraphState):
        return state