import re

from langchain.chat_models import init_chat_model
from sympy.physics.units import temperature

from atguigu.config.config import LLMConfig
from atguigu.config.prompt import ANSWER_PROMPT
from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.logger import logger
from atguigu.tool.mongo_tool import save_chat_message, get_recent_messages
from atguigu.tool.task_utils import put_data


class NodeAnswerOutput(NodeBase):
    """
    节点功能: 答案生成
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_answer_output"

    def process(self, state: QueryGraphState):
        #整个答案输出节点就是if else 结构,判断有没有answer,如果有代表意图识别没有确认的名字
        #这个时候直接把答案推送到前端显示即可(把答案放到队列即可,sse整套逻辑已经完成)
        #如果没有答案,那么我们就地拿到rerank断崖检测后的chunks,还有其他资料交给大模型,让大模型
        #根据这些资料总结答案,总结的答案也得放入队列
        answer =state.get("answer",'')
        task_id = state.get("task_id",)
        reranked_docs = state.get("reranked_docs")
        history_list = state.get("history")
        item_names = state.get("item_names")
        rewritten_query = state.get("rewritten_query")
        session_id = state.get("session_id")
        if answer:
            put_data(task_id,"final",{"answer":answer})
        else:

            #1.准备大模型对象
            llm = init_chat_model(
                model=LLMConfig.llm_default_model,
                model_provider="openai",
                base_url=LLMConfig.openai_api_base,
                api_key=LLMConfig.openai_api_key,
                temperature =LLMConfig.llm_default_temperature
            )

            #整理提示词需要的上下文
            context = ""
            for idx,chunk in enumerate(reranked_docs,start=1):
                chunk_str = (f"[切片{idx}]\n"
                             f"标题: {chunk.get("title")}\n"
                             f"内容: {chunk.get("content")}\n"
                             f"url: {chunk.get('url')}\n"
                             f"来源: {chunk.get('source')}\n"
                             )
                context += chunk_str

            #3,整理历史记录

            history =""
            for item in history_list:
                item_str =f"{item.get("role")}:{item.get("text")}\n"
                history += item_str

            #4,整理确认的商品名字

            item_names_str = ",".join(item_names)

            #5,整理重写的问题

            question = rewritten_query

            #6,整理整个完整的提示词

            prompt = ANSWER_PROMPT.format(context=context,history=history,item_names=item_names_str,question=question)
            if len(prompt) >=12000:
                prompt = prompt[:12000]

            messages = [
                {"role":"user","content":prompt},
            ]

            #7,调用大模型生成答案,不能直接invoke,因为这样的话没有打字机效果

            res = llm.stream(input=messages)

            for item in res:
                #拿一点就放队列,sse就会在死循环自动循环遍历拿到这个数据推给前端
                put_data(task_id,"delta",{"delta":item.content})
                answer +=item.content

            #8,保存历史纪录

            if answer:
                message_id =save_chat_message(
                    session_id=session_id,
                    role="assistant",
                    text=answer,
                    rewritten_query=rewritten_query,
                    item_names=item_names,
                )

            #9,推送图片作为答案的最终消息

            seen = set()  # 用于去重，避免同一张图片重复出现
            md_img_pattern = re.compile(r'!\[.*?\]\((.*?)\)')
            for i, doc in enumerate(reranked_docs):
                # 检查 text 字段中的 Markdown 图片 (主要针对 Local Chunk)
                text = doc.get("content")
                matches = md_img_pattern.findall(text)
                for img_url in matches:
                    img_url = img_url.strip()
                    seen.add(img_url)
            images = list(seen)

            put_data(task_id,"final",{"image_urls":images})

        return {
            "message_id":message_id,
            "answer":answer,
            "history":get_recent_messages(session_id)
        }






















