# atguigu\web\service\import_service
import shutil
import time
from datetime import datetime
import uuid
from pathlib import Path

import fastapi
# from fastapi import Path as fpath
import uvicorn
from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from starlette.middleware.cors import CORSMiddleware
from atguigu.import_process.main_graph import MainGraphRunner
from atguigu.config.config import MinioConfig

from atguigu.tool.logger import logger
from atguigu.tool.minio_utils_tool import get_minio_client

from atguigu.tool.task_utils import update_task_status, TASK_STATUS_PROCESSING, TASK_STATUS_COMPLETED, \
    TASK_STATUS_FAILED, get_task_info, add_running_task, add_done_task, add_node_duration

# 1. 创建应用
app = FastAPI(
    title="掌柜智库-导入API",
    description="此文档是掌柜智库导入流程的API接口说明"
)

# 2. 跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许的源
    allow_credentials=True,  # 允许携带cookie
    allow_methods=["*"],  # 允许的请求方法
    allow_headers=["*"],  # 允许的请求头
)

def run_main_graph(task_id,local_dir,local_file_path):
    init_state = {
        "local_file_path": local_file_path,
        "local_dir": local_dir,
        "task_id":task_id
    }

    try:
        #修改全局状态为正在处理
        update_task_status(task_id,TASK_STATUS_PROCESSING)
        result = MainGraphRunner.create_and_run(init_state)
        # 修改全局状态为处理完成
        update_task_status(task_id,TASK_STATUS_COMPLETED)
    except:
        # 修改全局状态为处理失败
        update_task_status(task_id,TASK_STATUS_FAILED)
        raise


@app.post("/upload")
def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    task_id = str(uuid.uuid4())
    add_running_task(task_id,"upload_file") #修改上传文件的虚拟节点正在执行状态
    start_time = time.time()

    #暂存到本地
    #先准备好上传目录
    upload_dir_path = rf"E:\output\{datetime.now().strftime('%Y%m%d')}"
    upload_dir_path_obj = Path(upload_dir_path)
    if not upload_dir_path_obj.exists():
        upload_dir_path_obj.mkdir(parents=True,exist_ok=True)

    #准备上传文件
    with open(upload_dir_path_obj / file.filename, "wb") as f:
        shutil.copyfileobj(file.file, f,1024*1024)


    #转储到minio
    minio_client = get_minio_client()
    minio_client.fput_object(
        bucket_name=MinioConfig.minio_bucket_name,
        object_name=f"upload_file/{datetime.now().strftime('%Y%m%d')}/{file.filename}",
        file_path=str(upload_dir_path_obj / file.filename),
    )

    add_done_task(task_id, "upload_file")  # 修改上传文件的虚拟节点上传完成状态
    end_time = time.time()
    add_node_duration(task_id,"upload_file",end_time-start_time)



    background_tasks.add_task(run_main_graph,task_id,upload_dir_path,str(upload_dir_path_obj / file.filename)) #后台任务去执行main_graph

    return {"task_id": task_id}




# 书写前端轮询接口
@app.get("/status/{taskId}")
def get_status(
    taskId: str = fastapi.Path(...,description="任务id")
):
    return get_task_info(taskId)



# 1、sse + 流式响应
# 三个案例，和导入模块的对接没关系
# 1-1  前端发普通请求 后端立即返回响应，告诉后端开始造数据
# 1-2  后端启动后台任务造数据  q_dict
# 1-3  前端一接收到上面普通请求的响应数据就立马订阅sse,发请求建立长链接
# 1-4  后端就得写sse的处理接口，返回流式响应（生成器对象，media_type="text/event-stream"）
# 1-5  书写生成器函数，在函数当中获取队列，从队列拿数据 yield f"data: {msg}\n\n"
# 如果有自定义事件 yield f"event: 事件类型名\n"   yield f"data: {msg}\n\n"
# 队列可以写同步也可以写异步
# 普通请求可以发get也可以发post

# 2、对接导入模块的前端页面
# 2-1、上传文件返回task_id,书写上传文件的业务（1、暂存2、转储）
# 2-2、在上传文件接口当中启动后台任务，后台任务当中调用main_graph,需要的参数  task_id,local_dir,local_file_path
# 2-3、串讲task_utils  状态分类：全局状态、节点状态  每个状态都有设置和读取工具函数
# 2-4、在合适的位置修改全局状态和节点状态
# 2-5、书写前端轮询接口，返回所有的状态数据给前端



# 7. 启动项目
if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8000)