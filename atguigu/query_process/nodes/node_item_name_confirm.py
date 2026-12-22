import json

from langchain.chat_models import init_chat_model


from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import ITEM_NAME_EXTRACT_SYSTEM_PROMPT, ITEM_NAME_EXTRACT_TEMPLATE
from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.bgem3_embedding import get_bgem3_embedding
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_tool import get_reqs, hybrid_search
from atguigu.tool.mongo_tool import save_chat_message, get_recent_messages, update_item_names


class NodeItemNameConfirm(NodeBase):
    """
    节点功能：确认用户问题中的核心商品名称。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_item_name_confirm"

    def process(self, state: QueryGraphState):
        # 1、拿到用户的原始问题和用户相关会话的最近10条历史记录
        session_id = state.get("session_id")
        original_query = state.get("original_query")
        if not session_id :
            logger.error("session_id 不能为空")
            raise Exception("session_id 不能为空")

        if not original_query :
            logger.error("original_query不能为空")
            raise Exception("original_query不能为空")

        history_list = get_recent_messages(session_id)

        message_id = save_chat_message(session_id, "user",original_query)

        # 2、把历史记录和问题全部变成字符串交给大模型去识别商品名字，可能是多个
        history_context = ""
        for history in history_list :
            role = history.get("role")
            text = history.get("text")
            history_str = f"{role}:{text}\n"
            history_context += history_str

        print(history_context)

        llm = init_chat_model(
            model=LLMConfig.llm_default_model,
            model_provider="openai",
            base_url = LLMConfig.openai_api_base,
            api_key = LLMConfig.openai_api_key,
            temperature=LLMConfig.llm_default_temperature
        )

        messages = [
            {"role":"system","content":ITEM_NAME_EXTRACT_SYSTEM_PROMPT},
            {"role":"user","content":ITEM_NAME_EXTRACT_TEMPLATE.format(history_text=history_context,original_query=original_query)},

        ]
        res =llm.invoke(input=messages)

        res_dict = json.loads(res.content)
        item_names =res_dict.get("item_names",[])
        rewritten_query=res_dict.get("rewritten_query",original_query)


        # 3、拿模型识别的商品名，向量化从milvus的item_name表当中检索相似度高的商品名

        final_item_names = []
        answer = "请重新提问"

        if item_names:
            embeddings = get_bgem3_embedding(item_names)
            search_item_name_list = []
            for idx,item_name in enumerate(item_names):
                dense_data = embeddings.get("dense")[idx]
                sparse_data = embeddings.get("sparse")[idx]

                reqs = get_reqs(
                    dense_data=[dense_data],
                    sparse_data=[sparse_data],
                    dense_anns_field="dense_vector",
                    sparse_anns_field="sparse_vector",
                )

                res = hybrid_search(
                    collection_name=MilvusConfig.item_name_collection,
                    reqs=reqs,
                    output_fields=["file_title","item_name"],
                    ranker=(0.8,0.2)
                )

                print(json_format(res))

                if res:
                    for item in res[0]:
                        search_item_name_list.append({
                            "score":item.get("distance"),
                            "search_item_name":item.get("entity").get("item_name"),
                            "origin_item_name":item_name
                        })
            print(json_format(search_item_name_list))

        # 4、名称对齐 设置分数阈值，
        # 超过0.85代表就是确认的名字，
        # 0.85到0.6代表是可能的名字需要用户再次确认，
        # 0.6以下噪声不管需要用户重新提问
        # 根据分组的商品名来决定确认的商品名列表和答案

        confirm_item_names =[item.get("search_item_name")for item in search_item_name_list
                             if item.get("score")>=0.75]

        option_item_names = [item.get("search_item_name")for item in search_item_name_list
                             if item.get("score") <0.75 and item.get("score") >=0.6]

        if confirm_item_names:
            final_item_names = confirm_item_names
            answer=""

        elif option_item_names:
            final_item_names = []
            answer = f"请确认您问的哪个商品{",".join(option_item_names)}"

        else:
            final_item_names = []
            answer = "请重新提问"


        # 5、善后处理：处理历史记录 该保存保存，该修改修改

        if answer:
            message_id = save_chat_message(session_id, "assistant",answer)

        history_list = get_recent_messages(session_id)

        ids = [item.get("_id") for item in history_list]
        if ids:
            update_item_names(ids,item_names=final_item_names,rewritten_query=rewritten_query)


        return {
            "message_id":message_id,
            "answer":answer,
            "item_names":final_item_names,
            "rewritten_query":rewritten_query,
            "history_list":get_recent_messages(session_id)
        }


if __name__ == '__main__':
    session_id = "test_001"
    # save_chat_message(session_id, "user", "咨询下万用表。")
    # save_chat_message(session_id, "assistant", "您好。请问是哪个型号")
    # save_chat_message(session_id, "user", "rs-12")
    # save_chat_message(session_id, "assistant", "具体有什么问题呢？")

    init_state={
        "session_id": "test_001",
        "original_query":"咋用"
    }
    node_item_name_confirm = NodeItemNameConfirm()
    result = node_item_name_confirm(init_state)
    logger.info(json_format(result))