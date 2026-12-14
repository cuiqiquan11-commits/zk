from pathlib import Path


from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger


class NodeEntry(NodeBase):
    name = "node_entry"
    def process(self, state:ImportGraphState):
        local_file_path=state.get("local_file_path")
        if not local_file_path:
            logger.error("文件路径必须存在")
            raise ValueError("文件路径必须存在")
        local_file_path_obj = Path(local_file_path)
        if not local_file_path_obj.exists():
            logger.error("文件必须存在")
            raise ValueError("文件必须存在")

        suffix=local_file_path_obj.suffix#后的后缀
        file_title =local_file_path_obj.stem#不带后缀
        if suffix.lower()==".pdf":
            return {
                "pdf_path": local_file_path,
                "is_pdf_read_enabled":True,
                "file_title": file_title
            }
        elif suffix.lower()==".md":
            return {
                "md_path": local_file_path,
                "is_md_read_enabled":True,
                "file_title": file_title
            }
        else:
            logger.error("文件类型不支持")
            raise ValueError("文件类型不支持")

if __name__ == "__main__":
    node=NodeEntry()
    init_state = {
        "local_file_path":"E:\学习软件\LANG\WJ\万用表RS-12的使用.pdf",
    }
    result = node(init_state)
    logger.info(result)