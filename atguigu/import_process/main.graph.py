

from langgraph.graph import StateGraph,END

from atguigu.import_process.nodes.node_bge_embedding import NodeBgeEmbedding
from atguigu.import_process.nodes.node_document import NodeDocument
from atguigu.import_process.nodes.node_entry import NodeEntry
from atguigu.import_process.nodes.node_import_milvus import NodeImportMilvus
from atguigu.import_process.nodes.node_item_name_recognition import NodeItemNameRecognition
from atguigu.import_process.nodes.node_md_img import NodeMDImg

from atguigu.import_process.nodes.node_pdf_to_md import NodePDFToMD
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger


class MainGraphRunner:
    def __init__(self):
        self.builder = StateGraph(state_schema=ImportGraphState)
        self.add_nodes()
        self.add_edges()
        self.graph = None

    def add_nodes(self):

        self.builder.add_node(NodeEntry.name,NodeEntry())
        self.builder.add_node(NodePDFToMD.name,NodePDFToMD())
        self.builder.add_node(NodeMDImg.name,NodeMDImg())
        self.builder.add_node(NodeDocument.name,NodeDocument())
        self.builder.add_node(NodeItemNameRecognition.name,NodeItemNameRecognition())
        self.builder.add_node(NodeBgeEmbedding.name,NodeBgeEmbedding())
        self.builder.add_node(NodeImportMilvus.name,NodeImportMilvus())

    def add_edges(self):
        self.builder.set_entry_point(NodeEntry.name)
        self.builder.add_conditional_edges(NodeEntry.name,self.after_entry_router)
        self.builder.add_edge(NodePDFToMD.name,NodeMDImg.name)
        self.builder.add_edge(NodeMDImg.name,NodeDocument.name)

        self.builder.add_edge(NodeDocument.name,NodeItemNameRecognition.name)
        self.builder.add_edge(NodeItemNameRecognition.name,NodeBgeEmbedding.name)
        self.builder.add_edge(NodeBgeEmbedding.name,NodeImportMilvus.name)



    def after_entry_router(self,state:ImportGraphState):
        is_pdf_read_enabled=state.get("is_pdf_read_enabled")
        is_md_read_enabled=state.get("is_md_read_enabled")
        if is_pdf_read_enabled:
            return NodePDFToMD.name
        elif is_md_read_enabled:
            return NodeMDImg.name
        else:
            return END

    def run(self,state):
        if self.graph is None:
            self.graph = self.builder.compile()
        return self.graph.invoke(state)

    @classmethod
    def create_and_run(cls,state):
        return cls().run(state)
if __name__ == '__main__':
    init_state = {
        "local_file_path" :r"E:\学习软件\LANG\WJ\万用表RS-12的使用.pdf",
        "local_dir": r"E:\OUTPUT",
    }
    result =MainGraphRunner.create_and_run(init_state)
    logger.info(result)
