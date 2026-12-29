import json

from langchain.chat_models import init_chat_model


from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import HYDE_PROMPT
from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.bgem3_embedding import get_bgem3_embedding
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_tool import get_reqs, hybrid_search


class NodeSearchEmbeddingHyde(NodeBase):
    """
    节点功能：HyDE (Hypothetical Document Embedding)
    先让 LLM 生成假设性答案，再对答案进行向量检索，提高召回率。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_search_embedding_hyde"

    def process(self, state: QueryGraphState):

        rewritten_query = state.get("rewritten_query")
        item_names = state.get("item_names")

        llm = init_chat_model(
            model=LLMConfig.llm_default_model,
            model_provider="openai",
            base_url=LLMConfig.openai_api_base,
            api_key=LLMConfig.openai_api_key,
            temperature=LLMConfig.llm_default_temperature
        )

        messages = [
            {"role":"user","content":HYDE_PROMPT.format(rewritten_query=rewritten_query)}

        ]
        res = llm.invoke(input=messages)
        hyde_answer = res.content

        embeddings = get_bgem3_embedding([f"{rewritten_query}\n{hyde_answer}"])

        dense_data = embeddings.get("dense")[0]
        sparse_data = embeddings.get("sparse")[0]

        expr = f"item_name in {json.dumps(item_names)}"

        reqs = get_reqs(
            dense_data=[dense_data],
            sparse_data=[sparse_data],
            sparse_anns_field="sparse_vector",
            dense_anns_field="dense_vector",
            expr=expr,
        )

        res = hybrid_search(
            collection_name=MilvusConfig.chunks_collection,
            reqs=reqs,
            ranker=(0.7, 0.3),
            output_fields=["id", "title", "file_title", "content", "item_name"]

        )

        chunks = [
            {
                **item.get("entity"),
                "score": item.get("distance"),
                "source": "local"

            }
            for item in res[0]  # 第 1 条查询向量命中的所有文档（limit 条）
        ]
        return {
            "hyde_embedding_chunks": chunks,
        }


if __name__ == "__main__":
    init_state = {
        "rewritten_query": "关于RSPRORS-12数字万用表如何使用",
        "item_names": ["RSPRORS-12数字万用表"]
    }
    node_search_embedding_hyde = NodeSearchEmbeddingHyde()
    result = node_search_embedding_hyde(init_state)
    logger.info(json_format(result))