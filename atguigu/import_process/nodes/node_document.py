from pathlib import Path
import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger


class NodeDocument(NodeBase):
    name = "node_document"

    def process(self, state: ImportGraphState) :
        #第一大步： 获取整理完的md内容及文件标题，并把内容进行换行符统一
        file_title, md_content = self.get_md_content(state)

        #第二大步：对md内容进行粗切，按标题去切分区块，主要是代码围栏的判断，不在代码围栏再去判断标题
        section_list = self.get_section_list(file_title, md_content)

        #第三大步：对粗切完的区块进行细切，长切短合（注意切分的内容：标题，表格，长度）
        final_chunk_list = self.get_final_chunk_list(file_title, section_list)

        #我们现在需要把切好的chunk，先保存起来，下一个节点在单元测试使用的时候可以获取到
        #我们可以存储到json文件当中
        # with open(r"E:\OUTPUT\万用表RS-12的使用\split_chunks.json", "w", encoding="utf-8") as f:
        #     # json.dump(final_chunk_list, f, ensure_ascii=False, indent=4)
        #     f.write(json_format(final_chunk_list))
        return {
            "chunks": final_chunk_list
        }

    def get_md_content(self, state: ImportGraphState):
        md_path = state.get("md_path")
        file_title = state.get("file_title")

        if not md_path:
            logger.error("md_path不能为空")
            raise Exception("md_path不能为空")

        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            logger.error("md_path文件不存在")
            raise Exception("md_path文件不存在")

        if not file_title:
            logger.error("文件标题不能为空")
            raise Exception("文件标题不能为空")

        with open(md_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()

        if not md_content:
            logger.error("文件内容不能为空")
            raise Exception("文件内容不能为空")

        md_content = md_content.replace("\r\n", "\n").replace("\r", "\n")
        return file_title, md_content

    def get_section_list(self, file_title: str, md_content: str):
        split_line_list = md_content.split("\n")
        is_in_block = False
        marker = None
        title_pattern = r"^\s*#{1,6}\s+.+"
        code_pattern = r"^(`{3,}|~{3,})"
        start_index = 0

        temp_section_list = []
        for idx, split_line in enumerate(split_line_list):
            split_line = split_line.strip()
            match = re.match(code_pattern, split_line)
            if match:
                if not is_in_block:
                    is_in_block = True
                    marker = match.group(1)
                else:
                    if marker == match.group(1):
                        is_in_block = False
                        marker = None
            if not is_in_block and re.match(title_pattern, split_line):
                temp_list = split_line_list[start_index:idx]
                temp_section_list.append(temp_list)
                start_index = idx

        temp_section_list.append(split_line_list[start_index:])

        section_list = []
        for temp_section in temp_section_list:
            content = "\n".join(temp_section)
            title = temp_section[0] if content.startswith("#") else "无标题"
            section_list.append(
                {
                    "title": title,
                    "content": content,
                    "file_title": file_title,
                }
            )
        return section_list

    def get_final_chunk_list(self, file_title: str, section_list):
        spliter = RecursiveCharacterTextSplitter(
            separators=["\n\n", "\n", "。", "！", "？", "；", "!", "?", ";", " "],
            chunk_size=300,
            chunk_overlap=50,
        )

        final_chunk_list = []

        for section in section_list:
            title = section["title"]
            content = section["content"]
            real_content = (
                content[len(title) + 2 :] if content.startswith("#") else content
            )

            if len(real_content) <= 300:
                final_chunk_list.append({**section, "part": 0})
                continue
            if "<table" in real_content:
                final_chunk_list.append({**section, "part": 0})
                continue
            for idx,split_chunk_text in enumerate(spliter.split_text(real_content),start = 1):
                final_chunk_list.append({
                    "title":title,
                    "content": title + "\n\n" + split_chunk_text,
                    "file_title": file_title,
                    "part": idx,
                })
        return final_chunk_list


if __name__ == "__main__":
    node = NodeDocument()
    init_state = {
        "md_path": r"E:\OUTPUT\万用表RS-12的使用\万用表RS-12的使用_new.md",
        "file_title": "万用表RS-12的使用",
    }
    result = node(init_state)
    logger.info(json_format(result))
