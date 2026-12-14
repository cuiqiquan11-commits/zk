import base64
import os
import pathlib
import time
from collections import deque

from pathlib import Path
import re

from langchain.chat_models import init_chat_model

from atguigu.config.config import LLMConfig
from atguigu.import_process.base import NodeBase

from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger


class NodeMDImg(NodeBase):
    name = 'node_md_img'
    def process(self, state:ImportGraphState):
        md_content, md_path_obj = self.get_md_content(state)

        image_dir_obj = md_path_obj.parent / "images"
        # print(image_dir_obj)
        if not image_dir_obj.exists():
            logger.warning("md文件没有图片引用")
            return {
                "md_content":md_content
            }

        image_name_list = os.listdir(image_dir_obj)
        if not image_name_list:
            logger.warning("md文件没有图片引用")
            return {
                "md_content":md_content
            }

        image_with_context_list = self.get_image_with_content_list(image_dir_obj, image_name_list, md_content)

        image_with_summary_list = self.get_image_with_summary_list(image_with_context_list)

        logger.info(json_format(image_with_summary_list))

    def get_image_with_content_list(self, image_dir_obj, image_name_list, md_content):
        IMAGE_EXTENSION = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
        image_with_context_list = []
        for image_name in image_name_list:
            image_name_obj = Path(image_name)
            suffix = image_name_obj.suffix
            if suffix.lower() not in IMAGE_EXTENSION:
                logger.warning(f"{image_name}不是支持的图片格式")
                continue

            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_name) + r"\)")

            match = pattern.search(md_content)
            # print(match)
            if match is None:
                logger.warning(f"这张图片{image_name}没有被内容引用")
                continue

            start, end = match.span()
            pre_text = md_content[max(start - 200, 0):start]
            post_text = md_content[end:min(end + 200, len(md_content))]
            image_with_context_list.append({
                "image_name": image_name,
                "image_path": str(image_dir_obj / image_name),
                "pre_text": pre_text,
                "post_text": post_text,
            })
        return image_with_context_list

            # print(image_with_context_list)

    def get_md_content(self, state):
        md_path = state.get("md_path")
        if not md_path:
            logger.error("md的路径必须存在")
            raise Exception("md的路径必须存在")
        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            logger.error("md的文件必须存在")
            raise ValueError("md的文件必须存在")
        with open(md_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()
        return md_content, md_path_obj

    def get_image_with_summary_list(self,image_with_context_list):
        # 滑动门算法限流
        dq = deque(maxlen=30)

        llm = init_chat_model(
            model=LLMConfig.vl_model,
            model_provider="openai",
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_api_base,
            temperature=LLMConfig.llm_default_temperature
        )

        image_with_summary_list = []
        for image_with_context in image_with_context_list:
            current_time = time.time()
            while dq and current_time -dq[0] >60:
                dq.popleft()

            if len(dq) == dq.maxlen:
                need_wait_time = 60-(current_time-dq[0])
                if need_wait_time > 0:
                    time.sleep(need_wait_time)

                current_time = time.time()
                while dq and current_time -dq[0] >60:
                    dq.popleft()

            dq.append(current_time)

            with open(image_with_context.get("image_path"),"rb")as f:
                image_data = f.read()
                base64_data = base64.b64encode(image_data).decode("utf-8")

            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_data}"
                            },
                        },
                        {"type": "text", "text":
                            f"""这是一张图片，图片上文部分为"{image_with_context.get("pre_text")}"，
                                下文部分为"{image_with_context.get("post_text")}"，
                                请用中文简要总结这张图片的摘要,字数在50字以内。"""
                         },
                    ],
                },
            ]

            res = llm.invoke(input=messages)

            image_with_summary_list.append({
                "image_name":image_with_context.get("image_name"),
                "image_path":image_with_context.get("image_path"),
                "summary":res.content
            })
        return image_with_summary_list



if __name__ == '__main__':
    node = NodeMDImg()
    init_state = {
        "md_path":r"E:\OUTPUT\万用表RS-12的使用\万用表RS-12的使用.md"
    }
    result = node(init_state)
    logger.info(result)