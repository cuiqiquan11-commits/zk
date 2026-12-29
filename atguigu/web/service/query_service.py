import json
import uuid

from fastapi import FastAPI, Path, Body, BackgroundTasks
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import StreamingResponse

from atguigu.query_process.main_graph import QueryMainGraphRunner
from atguigu.tool.mongo_tool import clear_history, get_recent_messages
from atguigu.tool.task_utils import get_q, update_task_status, TASK_STATUS_PROCESSING, put_data, get_task_info, \
    TASK_STATUS_COMPLETED, TASK_STATUS_FAILED, get_data

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]  # 允许跨域请求的头信息
)


#todo 1完成检查接口

@app.get("/health")
def health():
    return {"status": "ok"}

#todo2 完成清空历史记录接口

@app.delete("/history/{session_id}")
def delete_history(
    session_id: str=Path(...,description="会话id")
):
    clear_history(session_id)
    return {"status": "ok"}

#3 完成获取历史记录的接口并处理ObjectId类型

@app.get("/history/{session_id}")

def get_history(
        session_id :str =Path(...,description="会话id")
):
    history_list= get_recent_messages(session_id)

    #如果直接返回,历史记录的数据当中_id是ObjectId类型,不允许遍历去序列化,所以手动变字符串
    history_list = [
        {
            **item,
            "_id":str(item.get("_id")),
        }
        for item in history_list
    ]

    return {
        "items": sorted(history_list,key=lambda x:x.get("ts"))
    }

#4 查询接口,

class BodyParams(BaseModel):
    # 网页端口可以看到要query,session_id
    query: str = Field(...,description="用户问题")
    session_id : str = Field(...,description="会话id")


#后台任务

def run_main_graph(session_id,original_query,task_id):
    init_state = {
        "session_id":session_id,
        "original_query":original_query,
        "task_id":task_id,
    }
    #跑main_graph之前就为修改状态数据并进行保存
    try:
        update_task_status(task_id,TASK_STATUS_PROCESSING)
        put_data(task_id,"progress",get_task_info(task_id))
        QueryMainGraphRunner.create_and_run(init_state)

        #修改全局状态已完成
        update_task_status(task_id,TASK_STATUS_COMPLETED)
        put_data(task_id,"progress",get_task_info(task_id))
    except Exception as e:
        #修改全局状态为错误
        update_task_status(task_id,TASK_STATUS_FAILED)
        put_data(task_id,"error",{"error":str(e)})
        raise


@app.post("/query")
def query(
    background_tasks: BackgroundTasks,
    body : BodyParams = Body(...,description="请求体参数")):
    query = body.query
    session_id = body.session_id
    task_id = str(uuid.uuid4())

    get_q(task_id)
    #第二步:后台任务执行main_graph就会有实时状态数据,然后把状态数据存起来
    background_tasks.add_task(run_main_graph,session_id=session_id,original_query=query,task_id=task_id)

    return{"task_id": task_id}
#生成器当中获取数据推送
def generate_data(task_id):
    while True:
        data = get_data(task_id)
        yield f"event: {data.get('event')}\n"
        yield f"data: {json.dumps(data.get('data'))}\n\n"

@app.get("/stream/{task_id}")
def stream(
        task_id:str = Path(...,description="任务id")
):
    return StreamingResponse(generate_data(task_id), media_type="text/event-stream")


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)