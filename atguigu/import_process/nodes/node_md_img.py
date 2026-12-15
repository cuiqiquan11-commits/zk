# atguigu/import_process/nodes/node_md_img.py
import base64
import os
import re
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from langchain.chat_models import init_chat_model
from minio.deleteobjects import DeleteObject

from atguigu.config.config import LLMConfig, MinioConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger
from atguigu.tool.minio_utils_tool import get_minio_client


class NodeMDImg(NodeBase):
    """
    MarkDown图片处理节点：多模态图片理解
    """

    name = "node_md_img"

    def process(self, state: ImportGraphState):
        # 第一大步：获取md内容
        md_content, md_path_obj = self.get_md_content(state)

        # 获取到本地图片，之后才能根据本地图片的名字，通过正则从内容当中找到图片链接的位置
        image_dir_obj = md_path_obj.parent / "images"
        # print(str(image_dir_obj))
        if not image_dir_obj.exists():
            logger.warning("md文件没有图片引用")
            return {"md_content": md_content}

        image_name_list = os.listdir(
            image_dir_obj
        )  # 列出一个目录当中所有的文件名字，包括目录。存入列表
        if not image_name_list:
            logger.warning("md文件没有图片引用")
            return {"md_content": md_content}

        # 第二大步：获取图片上下文暂存
        image_with_context_list = self.get_image_with_content_list(
            image_dir_obj, image_name_list, md_content
        )

        # 第三大步：获取图片摘要暂存
        image_with_summary_list = self.get_image_with_summary_list(
            image_with_context_list
        )

        # 第四大步： 上传图片到minio 记得要幂等删除
        image_with_summary_url_list = self.upload_image(
            image_with_summary_list, md_path_obj
        )
        # 第五大步： 替换原本内容的图片，得到最新内容保存到新的md文件
        md_content, new_md_path = self.replace_md_content(
            image_with_summary_url_list, md_content, md_path_obj
        )
        return {
            "md_content": md_content,
            "md_path": new_md_path,
        }

    def replace_md_content(self, image_with_summary_url_list, md_content, md_path_obj):
        for image_with_summary_url in image_with_summary_url_list:
            pattern = re.compile(
                r"!\[.*?\]\(.*?"
                + re.escape(image_with_summary_url["image_name"])
                + r"\)"
            )

            md_content = pattern.sub(
                lambda _: (
                    f"![{image_with_summary_url.get('summary')}]({image_with_summary_url['url']})"
                ),
                md_content,
            )
        new_md_path = f"{md_path_obj.parent / md_path_obj.stem}_new.md"
        with open(new_md_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        return md_content, new_md_path

    def upload_image(self, image_with_summary_list, md_path_obj):
        upload_dir = f"{MinioConfig.minio_img_dir}/{datetime.now().strftime('%Y%m%d')}/{md_path_obj.stem}"
        bucket_name = MinioConfig.minio_bucket_name
        minio_client = get_minio_client()
        old_image_generator = minio_client.list_objects(
            bucket_name=bucket_name,
            prefix=upload_dir,  # 拿目录的路径作为前缀,不带桶和文件
            recursive=True,  # 递归
        )
        delete_object_list = [
            DeleteObject(old_image.object_name) for old_image in old_image_generator
        ]
        errors = minio_client.remove_objects(
            bucket_name=bucket_name,
            delete_object_list=delete_object_list,
        )
        for error in errors:
            logger.warning("删除图片有误", error)
        image_with_summary_url_list = []
        for image_with_summary in image_with_summary_list:
            minio_client.fput_object(
                bucket_name=bucket_name,
                object_name=upload_dir + "/" + image_with_summary.get("image_name"),
                file_path=image_with_summary.get("image_path"),
            )

            url = f"http://{MinioConfig.minio_endpoint}/{bucket_name}/{upload_dir}/{image_with_summary.get('image_name')}"

            image_with_summary_url_list.append({**image_with_summary, "url": url})
        return image_with_summary_url_list

    def get_image_with_summary_list(self, image_with_context_list):
        # 定义双端队列
        dq = deque(maxlen=30)  # 长度一般是官方限流最大值的80%
        # 初始化大模型对象
        llm = init_chat_model(
            model=LLMConfig.vl_model,
            model_provider="openai",
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_api_base,
            temperature=LLMConfig.llm_default_temperature,
        )

        image_with_summary_list = []
        for image_with_context in image_with_context_list:
            current_time = time.time()
            # 本身我们拿到每张图片的字典，就可以拿出上下文及根据图片的路径获取到图片内容，交给大模型就可以生成图片的摘要
            # 但是视觉模型在调用的时候有限流，所以我们还得先去做限流然后才能调用大模型
            # 这里我们采用一个滑动门（令牌桶）的算法来做限流****************
            # 1、我们要定义一个队列（双端队列）队列的长度就是限流的最大值
            # 2、队列里面我们存储的是每张图片要调用大模型的时间
            # 3、每张图片时间存入队列，必须要待够1分钟
            # 4、当队列满了，图片再去存时间就无法存储，只能等待，我们就判断第一张图片时间有没有到1分钟
            # 5、判断第一张时间够1分钟，那么就把第一张时间踢出去，然后添加最后一张图片调用大模型的时间

            # 先盲清一下,有超过1分钟的就清除，没有就不清,只是为了优化让效率高一些
            while dq and current_time - dq[0] > 60:
                dq.popleft()

            if len(dq) == dq.maxlen:
                # 满了就得等，等就得算等的时间
                need_wait_time = 60 - (current_time - dq[0])
                if need_wait_time > 0:
                    time.sleep(need_wait_time)

                current_time = time.time()  # 必须重新拿到当前时间
                while dq and current_time - dq[0] > 60:
                    dq.popleft()

            dq.append(current_time)

            # 调用大模型
            # 视觉大模型需要把图片的内容或者图片的一个网络路径传递给url
            # 图片的内容必须做编码，base64编码，编码后就可以生成一个类似url的地址，把地址赋值给url

            with open(image_with_context.get("image_path"), "rb") as f:
                image_data = f.read()
                base64_data = base64.b64encode(image_data).decode("utf-8")

            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_data}"
                            },
                        },
                        {
                            "type": "text",
                            "text": f"""这是一张图片，图片上文部分为"{image_with_context.get("pre_text")}"，
                            下文部分为"{image_with_context.get("post_text")}"，
                            请用中文简要总结这张图片的摘要,字数在50字以内。""",
                        },
                    ],
                },
            ]

            res = llm.invoke(input=messages)

            image_with_summary_list.append(
                {
                    "image_name": image_with_context.get("image_name"),
                    "image_path": image_with_context.get("image_path"),
                    "summary": res.content,
                }
            )

        return image_with_summary_list

    def get_image_with_content_list(
        self, image_dir_obj, image_name_list: list[str] | list[bytes], md_content: Path
    ):
        # 到此为止代表images文件夹当中有东西
        # 遍历图片名字列表，一个一个去判断1、是不是图片，如果不是就continue 如果是就去内容当中找位置
        IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
        image_with_context_list = []
        for image_name in image_name_list:
            image_name_obj = Path(
                image_name
            )  # path对象只有图片名字，没有前面的images文件夹
            suffix = image_name_obj.suffix
            if suffix.lower() not in IMAGE_EXTENSIONS:
                # 不是图片
                logger.warning(f"{image_name}不是支持的图片格式")
                continue

            # 如果是内容当中的图片格式，那么就去内容当中查找图片的位置
            # re.escape(image_name)作用为了保证名字不受转义的影响（该转义转义，不该转义不转）
            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_name) + r"\)")

            # 正则有两种用法：
            # 1、直接使用正则表达式作为参数，用法通过re.方法（正则表达式）
            # re_exp = r"!\[.*?\]\(.*?" + re.escape(image_name) + r"\)"
            # re.search(re_exp, md_content)
            # re.match(re_exp, md_content)

            # 2、先把正则表达式编译成正则对象，后期使用正则方法 正则对象.方法名（不用传正则表达式）
            # pattern.search(md_content)
            # 同样的正则，后面要用到很多次，此时选择第二种，如果只用到一次，那么此时二者都行

            match = pattern.search(
                md_content
            )  # 从内容当中找符合正则的内容，找到第一个就返回，返回一个对象，找不到返回None
            # print(match)
            if match is None:
                logger.warning(f"这张图片{image_name}没有被内容引用")
                continue

            # 获取图片的位置
            start, end = match.span()
            # 获取这张图片的上文和下文
            pre_text = md_content[max(start - 200, 0) : start]
            post_text = md_content[end : min(end + 200, len(md_content))]
            # 把上下文和图片路径暂存到一个列表当中，下一步再去遍历这个列表去走后面功能
            # 把当前图片的上下文和路径一起封装成字典，放到列表
            image_with_context_list.append(
                {
                    "image_name": image_name,
                    "image_path": str(image_dir_obj / image_name),
                    "pre_text": pre_text,
                    "post_text": post_text,
                }
            )
        return image_with_context_list

    def get_md_content(self, state: ImportGraphState) -> tuple[str, Path]:
        # 对文件进行防御性判断并拿到文件内容
        md_path = state.get("md_path")
        if not md_path:
            logger.error("md的路径必须存在")
            raise ValueError("md的路径必须存在")

        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            logger.error("md的文件必须存在")
            raise ValueError("md的文件必须存在")

        with open(md_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()
        return md_content, md_path_obj


if __name__ == "__main__":
    node = NodeMDImg()
    init_state = {"md_path": r"E:\OUTPUT\万用表RS-12的使用\万用表RS-12的使用.md"}
    result = node(init_state)
    logger.info(result)
