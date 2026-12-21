import shutil
import time
import zipfile
from pathlib import Path

from atguigu.config.config import MineruConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger


class NodePDFToMD(NodeBase):
    name = "node_pdf_to_md"

    def process(self, state: ImportGraphState):
        # todo 第一大步：从初始化状态获取数据进行防御性判断
        local_dir_obj, pdf_path, pdf_path_obj = self.check_pdf_pth(state)
        # todo 第二大步：上传pdf文件到mineru获取batch_id
        batch_id = self.upload_pdf(pdf_path, pdf_path_obj)
        # print(batch_id)
        # todo 第三大步：根据batch_id请求获取md的压缩包url
        url = self.get_md_zip_url(batch_id)
        # todo 第四大步：下载压缩包保存、解压、改名，读取内容
        md_content, new_md_path_obj = self.handle_zip_to_md(
            local_dir_obj, pdf_path_obj, url
        )

        return {"md_path": str(new_md_path_obj), "md_content": md_content}

    def handle_zip_to_md(self, local_dir_obj, pdf_path_obj, url):
        # todo 第四大步：下载压缩包保存、解压、改名，读取内容
        import requests

        res = requests.get(url)
        if res.status_code != 200:
            logger.error("下载md压缩包失败")
        content = res.content
        zip_file_path_obj = local_dir_obj / f"{pdf_path_obj.stem}.zip"
        with open(zip_file_path_obj, "wb") as f:
            f.write(content)
        # todo 解压压缩包到本地
        unzip_file_dir_obj = local_dir_obj / f"{pdf_path_obj.stem}"
        if unzip_file_dir_obj.exists():
            shutil.rmtree(unzip_file_dir_obj)
        unzip_file_dir_obj.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_file_path_obj) as zip_file:
            zip_file.extractall(unzip_file_dir_obj)
        # todo 修改压缩包当中的full.md名字
        old_md_path_obj = unzip_file_dir_obj / "full.md"
        new_md_path_obj = old_md_path_obj.with_name(f"{pdf_path_obj.stem}.md")
        old_md_path_obj.rename(new_md_path_obj)
        with open(new_md_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()
        return md_content, new_md_path_obj

    def get_md_zip_url(self, batch_id):
        # todo 第三大步：根据batch_id请求获取md的压缩包url
        import requests

        token = MineruConfig.mineru_token
        batch_id = batch_id
        url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        total_time = 120
        current_time = 0
        while True:
            start_time = time.time()
            try:
                res = requests.get(url, headers=header)
                if res.status_code != 200:
                    logger.error("获取压缩包url请求失败")
                    raise Exception("获取压缩包url请求失败")

                result = res.json()
                if result["code"] != 0:
                    logger.error("获取压缩包url请求成功,但是后取数据失败")
                    raise Exception("获取压缩包url请求成功,但是后取数据失败")

                data = result.get("data").get("extract_result")[0]

                if data.get("state") != "done":
                    logger.error("获取数据成功,但是没拿到最终结果")
                    raise Exception("获取数据成功,但是没拿到最终结果")

                url = data.get("full_zip_url")
                print(url)
                break
            except Exception:
                time.sleep(2)
                end_time = time.time()
                current_time += end_time - start_time
                if current_time > total_time:
                    raise Exception("请求超时")
                continue
        return url

    def upload_pdf(self, pdf_path, pdf_path_obj):
        # todo 第二大步：上传pdf文件到mineru获取batch_id
        import requests

        token = MineruConfig.mineru_token
        url = "https://mineru.net/api/v4/file-urls/batch"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        data = {
            "files": [{"name": f"{pdf_path_obj.name}", "data_id": "abcd"}],
            "model_version": "vlm",
        }
        file_path = [pdf_path]
        response = requests.post(url, headers=header, json=data)
        if response.status_code != 200:
            logger.error(f"上传文件请求失败{response.status_code}")
            raise Exception(f"上传文件请求失败{response.status_code}")
        result = response.json()
        if result["code"] != 0:
            logger.error("上传文件请求成功,但获取数据失败")
            raise Exception("上传文件请求成功,但获取数据失败")
        batch_id = result["data"]["batch_id"]
        urls = result["data"]["file_urls"]
        for i in range(len(urls)):
            with open(file_path[i], "rb") as f:
                res_upload = requests.put(urls[i], data=f)
                if res_upload.status_code == 200:
                    logger.info(f"{urls[i]}文件上传成功")
                else:
                    logger.warning(f"{urls[i]}文件上传失败")
        return batch_id

    def check_pdf_pth(self, state:ImportGraphState):
        pdf_path = state.get("pdf_path")
        local_dir = state.get("local_dir")
        # return md_path,md_content
        # todo 第一大步：从初始化状态获取数据进行防御性判断
        # todo 第二大步：上传pdf文件到mineru获取batch_id
        # todo 第三大步：根据batch_id请求获取md的压缩包url
        # todo 第四大步：下载压缩包保存、解压、改名，读取内容
        if not pdf_path:
            logger.error("pdf路径必须存在")
            raise ValueError("pdf路径必须存在")
        pdf_path_obj = Path(pdf_path)
        if not pdf_path_obj.exists():
            logger.error("pdf文件必须存在")
            raise ValueError("pdf文件必须存在")

        if not local_dir:
            logger.error("输出的目录路径必须存在")
            raise ValueError("输出的目录路径必须存在")


        local_dir_obj = Path(local_dir)
        if not local_dir_obj.exists():
            local_dir_obj.mkdir(parents=True, exist_ok=True)
        return local_dir_obj, pdf_path, pdf_path_obj


if __name__ == "__main__":
    node = NodePDFToMD()
    init_state = {
        "pdf_path": r"E:\OUTPUT\万用表RS-12的使用.pdf",
        "local_dir": r"E:\OUTPUT",
    }
    result = node(init_state)
    logger.info(result)
