import json

from pymilvus import MilvusClient, DataType

from atguigu.config.config import MilvusConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_tool import get_milvus_client


class NodeImportMilvus(NodeBase):
    name = 'node_import_milvus'
    def process(self, state:ImportGraphState):
        chunks = state.get("chunks")
        file_title = state.get("file_title")

        if not chunks:
            logger.error("chunks不呢个为空")
            raise Exception("chunks不能为空")

        if not file_title:
            logger.error("文件名不能为空")
            raise Exception("文件名不能为空")


        milvus_client = get_milvus_client()
        collection_name = MilvusConfig.chunks_collection
        if not milvus_client.has_collection(collection_name=collection_name):
            schema = milvus_client.create_schema(
                auto_id=True,
            )

            schema.add_field(
                field_name="id",
                datatype=DataType.INT64,
                is_primary=True,
            ).add_field(
                field_name="title",
                datatype=DataType.VARCHAR,
                MAX_length=500,
            ).add_field(
                field_name="file_title",
                datatype=DataType.VARCHAR,
                max_length=500,
            ).add_field(
                field_name="content",
                datatype=DataType.VARCHAR,
                max_length=5000,
            ).add_field(
                field_name="part",
                datatype=DataType.INT64,
            ).add_field(
                field_name="item_name",
                datatype=DataType.VARCHAR,
                max_length=500,
            ).add_field(
                field_name="dense_vector",
                datatype=DataType.FLOAT_VECTOR,
                dim =1024
            ).add_field(
                field_name="sparse_vector",
                datatype=DataType.SPARSE_FLOAT_VECTOR,
            )


            index_params =milvus_client.prepare_index_params()
            index_params.add_index(
                index_name="dense_vector_index",
                index_type="IVF_FLAT",
                filed_name = "dense_vector",
                metric_type ="COSINE",
                params ={
                    "nlist":128,
                    "nprobe":10,
                }
            )

            index_params.add_index(
                index_name="sparse_vector_index",
                index_type="SPARSE_INVERTED_INDEX",
                filed_name = "sparse_vector",
                metric_type ="IP",
            )

            milvus_client.create_collection(
                collection_name=collection_name,
                schema=schema,
                index_params=index_params,

            )

        milvus_client.load_collection(collection_name=collection_name)
        file_title = file_title.replace("\\", "\\\\").replace("\' ", "\\' ").replace('\"','\\"')
        filter = f"file_title == '{file_title}'"
        milvus_client.delete(
            collection_name=collection_name,
            filter=filter,
        )

        result =milvus_client.insert(
            collection_name=collection_name,
            data=chunks,
        )

        ids = result.get("ids")
        if not ids:
            for idx,chunk in enumerate(chunks):
                chunk["id"] = ids[idx]

        return {
            "chunks": chunks,
        }








if __name__ == '__main__':
    node = NodeImportMilvus()
    with open(r"E:\OUTPUT\万用表RS-12的使用\embedding_chunks.json","r", encoding="utf-8") as f:
        chunks = json.load(f)

    init_state= {
        "chunks": chunks,
        "file_title":"万用表RS-12的使用"
    }

    result =node(init_state)
    logger.info(json_format(result))