import json

from langchain.chat_models import init_chat_model
from pymilvus import DataType

from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import ITEM_NAME_SYSTEM_PROMPT, ITEM_NAME_USER_PROMPT_TEMPLATE
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.bgem3_embedding import get_bgem3_embedding
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_tool import get_milvus_client


class NodeItemNameRecognition(NodeBase):
    name = 'node_item_name_recognition'
    def process(self, state:ImportGraphState):
        chunks, file_title = self.get_chunks(state)
        chunk_k_str = self.get_chunks_k_str(chunks, file_title)

        item_name = self.get_item_name(chunk_k_str, file_title)

        collection_name, milvus_client = self.create_milvus_collection()

        self.embedding_and_insert(collection_name, file_title, item_name, milvus_client)

        for chunk in chunks:
            chunk["item_name"] = item_name

        # with open(r"E:\OUTPUT\万用表RS-12的使用\item_name_chunks.json", "w", encoding="utf-8") as f:
        #     json.dump(chunks, f, ensure_ascii=False, indent=4)

        return {
            "chunks": chunks,
        }

    def embedding_and_insert(self, collection_name, file_title, item_name, milvus_client):
        # 以下逻辑必须在 if 外面，每次都会执行
        embeddings = get_bgem3_embedding([item_name])
        milvus_client.load_collection(collection_name=collection_name)
        file_title = file_title.replace("\\", "\\\\").replace("'", "\\'").replace('"', '\\"')
        filter_expr = f"file_title == '{file_title}'"
        milvus_client.delete(
            collection_name=collection_name,
            filter=filter_expr,
        )
        data = {
            "item_name": item_name,
            "file_title": file_title,
            "dense_vector": embeddings.get("dense")[0],
            "sparse_vector": embeddings.get("sparse")[0],
        }
        milvus_client.insert(
            collection_name=collection_name,
            data=data,
        )

    def create_milvus_collection(self):
        milvus_client = get_milvus_client()
        collection_name = MilvusConfig.item_name_collection
        if not milvus_client.has_collection(collection_name=collection_name):
            schema = milvus_client.create_schema(
                auto_id=True,
            )
            schema.add_field(
                field_name="id",
                datatype=DataType.INT64,
                is_primary=True,
            ).add_field(
                field_name="item_name",
                datatype=DataType.VARCHAR,
                max_length=500,
            ).add_field(
                field_name="file_title",
                datatype=DataType.VARCHAR,
                max_length=500,
            ).add_field(
                field_name="dense_vector",
                datatype=DataType.FLOAT_VECTOR,
                dim=1024,
            ).add_field(
                field_name="sparse_vector",
                datatype=DataType.SPARSE_FLOAT_VECTOR,
            )

            index_params = milvus_client.prepare_index_params()
            index_params.add_index(
                index_name="dense_vector_index",
                index_type="IVF_FLAT",
                field_name="dense_vector",
                metric_type="COSINE",
                params={
                    "nlist": 128,
                    "nprobe": 10,
                },
            )
            index_params.add_index(
                index_name="sparse_vector_index",
                index_type="SPARSE_INVERTED_INDEX",
                field_name="sparse_vector",
                metric_type="IP",
            )

            milvus_client.create_collection(
                collection_name=collection_name,
                schema=schema,
                index_params=index_params,
            )
        return collection_name, milvus_client

    def get_item_name(self, chunk_k_str, file_title):
        llm = init_chat_model(
            model=LLMConfig.item_model,
            model_provider="openai",
            base_url=LLMConfig.openai_api_base,
            api_key=LLMConfig.openai_api_key,
            temperature=LLMConfig.llm_default_temperature
        )
        messages = [
            {"role": "system", "content": ITEM_NAME_SYSTEM_PROMPT},
            {"role": "user",
             "content": ITEM_NAME_USER_PROMPT_TEMPLATE.format(file_title=file_title, context=chunk_k_str),
             }]
        res = llm.invoke(input=messages)
        item_name = res.content.replace("\n", "").replace("\t", "").replace(" ", "")
        if not item_name:
            item_name = file_title
        return item_name

    def get_chunks_k_str(self, chunks, file_title):

        chunk_k_list = chunks[:10]
        chunk_k_str = "\n"
        MAX_LEN = 10000
        for idx, chunk in enumerate(chunk_k_list, start=1):
            title = chunk.get("title")
            content = chunk.get("content")
            chunk_str = f"[切片{idx}]\n文件名:{file_title}\n标题:{title}\n内容:{content}\n"
            chunk_k_str += chunk_str

            if len(chunk_k_str) >= MAX_LEN:
                chunk_k_str = chunk_k_str[:MAX_LEN]
                break
        return chunk_k_str

    def get_chunks(self, state):
        chunks = state.get("chunks")
        file_title = state.get("file_title")
        if not file_title:
            logger.error("文件名不能空")
            raise Exception("文件名不能空")
        if not chunks:
            logger.error("chunks不能为空")
            raise Exception("chunks不能空")
        return chunks, file_title


if __name__ == '__main__':
    node = NodeItemNameRecognition()
    with open(r"E:\OUTPUT\万用表RS-12的使用\split_chunks.json","r",encoding="utf-8") as f:
        chunks = json.load(f)

    init_state={
        "chunks":chunks,
        "file_title":"万用表RS-12的使用"
    }

    result = node(init_state)
    logger.info(json_format(result))