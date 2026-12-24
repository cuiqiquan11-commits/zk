from pymilvus import MilvusClient, DataType, AnnSearchRequest, WeightedRanker
from pymilvus.client.types import MetricType

from atguigu.config.config import MilvusConfig

milvus_client = None
def get_milvus_client():
    global milvus_client
    if milvus_client is None:
        milvus_client = MilvusClient(
            uri=MilvusConfig.milvus_url,
        )
    return milvus_client


#封装混合检索的工具
#1,封装函数返回请求对象列表

def get_reqs(
        dense_data,
        sparse_data,
        dense_anns_field,
        sparse_anns_field,
        limit=10,
        dense_params=None,
        sparse_params=None,
        expr=None,#过滤条件
):
    if dense_params is None:
        dense_params = {
            "metric_type": "COSINE"
        }
    if sparse_params is None:
        sparse_params = {
            "metric_type": "IP"
        }
    dense_req =AnnSearchRequest(
        data=dense_data,
        anns_field=dense_anns_field,
        limit=limit,
        param=dense_params,
        expr=expr,
    )
    sparse_req =AnnSearchRequest(
        data=sparse_data,
        anns_field=sparse_anns_field,
        limit=limit,
        param=sparse_params,
        expr=expr,
    )
    return [dense_req, sparse_req]



#2,封装函数实现混合检索

def hybrid_search(collection_name,reqs,limit=10,output_fields=None,ranker=(0.5,0.5)):
    weighted_ranker = WeightedRanker(*ranker)
    milvus_client = get_milvus_client()
    res = milvus_client.hybrid_search(
        collection_name=collection_name,
        reqs=reqs,
        limit=10,
        output_fields=output_fields,
        ranker=weighted_ranker,
        )
    return res