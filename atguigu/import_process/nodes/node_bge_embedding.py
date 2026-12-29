import json

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.bgem3_embedding import get_bgem3_embedding
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger


class NodeBgeEmbedding(NodeBase):
    name = 'node_bge_embedding'
    def process(self, state:ImportGraphState):
        chunks = state.get("chunks")
        if not chunks:
            logger.error("chunks不能为空")
            raise Exception("chunks不能为空")

        for i in range(0,len(chunks),3):
            chunk_k_list =chunks[i:i+3]

            chunk_k_str_list = [f"{item.get("item_name")}\n{item.get("content")}"for item in chunk_k_list]

            embeddings = get_bgem3_embedding(chunk_k_str_list)
            for idx,chunk in enumerate(chunk_k_list):
                chunk["dense_vector"]=embeddings.get("dense")[idx]
                chunk["sparse_vector"]=embeddings.get("sparse")[idx]

        # with open(r"E:\OUTPUT\万用表RS-12的使用\embedding_chunks.json","w", encoding="utf-8") as f:
        #     json.dump(chunks, f, ensure_ascii=False, indent=4)
        return {
            "chunks": chunks,
        }


if __name__ == '__main__':
    node = NodeBgeEmbedding()
    with open(r"E:\OUTPUT\万用表RS-12的使用\item_name_chunks.json","r", encoding="utf-8") as f:
        chunks = json.load(f)

    init_state={
        "chunks":chunks,
    }
    result = node(init_state)
    logger.info(json_format(result))