from typing import List

from pymilvus.model.hybrid import BGEM3EmbeddingFunction

from atguigu.config.config import BGEM3Config

bgem3_model = None
def get_bgem3_model():
    global bgem3_model
    if bgem3_model is None:

        bgem3_model = BGEM3EmbeddingFunction(
            model_name=BGEM3Config.bge_m3_path,
            device= BGEM3Config.bge_device,
            use_fp16=BGEM3Config.bge_fp16,
        )
    return bgem3_model


def get_bgem3_embedding(text_list:List[str]):
    model = get_bgem3_model()
    result = model.encode_documents(text_list)
    # print(result,type(result))
    # print(result.get("dense"),type(result.get("dense")))
    # print(result.get("dense")[0],type(result.get("dense")[0]))
    # print(result.get("dense")[0][0],type(result.get("dense")[0][0]))

    # dense =[item.tolist() for item in result.get("dense")]
    # print(dense[0][0],type(dense[0][0]))

    #稀疏向量

    # print(result.get("sparse"),type(result.get("sparse")))
    sparse = result.get('sparse')
    '''__dict__查看对象里面是什么'''
    # print(sparse.__dict__)
    # for item in sparse:
    #     print(item.__dict__)

    return{
        "dense":[item.tolist() for item in result.get("dense")],
        "sparse":[dict(zip(item.indices.tolist(),item.data.tolist()))for item in result.get("sparse")]
    }



if __name__ == '__main__':
    result = get_bgem3_embedding(["我爱杨幂","我爱健身"])
    print(result)