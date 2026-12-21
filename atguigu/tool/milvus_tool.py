from pymilvus import MilvusClient, DataType

from atguigu.config.config import MilvusConfig

milvus_client = None
def get_milvus_client():
    global milvus_client
    if milvus_client is None:
        milvus_client = MilvusClient(
            uri=MilvusConfig.milvus_url,
        )
    return milvus_client

