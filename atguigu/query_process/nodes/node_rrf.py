from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.json_format import json_format
from atguigu.tool.logger import logger

class NodeRrf(NodeBase):
    """
    节点功能：Reciprocal Rank Fusion
    将多路召回的结果（向量、HyDE、Web）进行加权融合排序。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_rrf"

    def process(self, state: QueryGraphState):

        embedding_chunks = state.get("embedding_chunks")
        hyde_embedding_chunks = state.get("hyde_embedding_chunks")

        weighted_chunks = [
            (embedding_chunks,1),
            (hyde_embedding_chunks,1),
        ]

        rrf_dict={}

        for chunks,weight in weighted_chunks:
            for idx,chunk in enumerate(chunks,start=1):
                id = chunk.get("id")
                score = weight / (60 + idx)

                if id in rrf_dict:
                    rrf_dict[id]["score"]= rrf_dict[id].get("score") + score

                else:

                    chunk["score"] = score
                    rrf_dict[id] = chunk

        # 从字典当中获取到所有的chunk，变成列表进行排序
        # print(rrf_dict.values(),type(rrf_dict.values()))

        # list.sort()  #在原列表身上进行排序
        # sorted() #返回排序的新列表，原列表不变

        rrf_chunks =sorted(rrf_dict.values(),key=lambda x:x["score"],reverse=True)[:10]
        return {
            "rrf_chunks":rrf_chunks
        }


if __name__ == '__main__':
    node = NodeRrf()
    init_state={
    "embedding_chunks": [
        {
            "title": "无标题",
            "file_title": "万用表RS-12的使用",
            "content": "无标题\n\n使用说明书\n\nRS-12\n\n编号: 123-1939\n\n数字万用表\n\n![图片为RS-12数字万用表的使用说明书封面及安全手册部分，含型号、编号、CE标志及安全警示，强调勿超量程使用。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/16f1ae918c8905b9e4fc1d0c08fe8a9b55c34d69f4c1191f790bf08571419299.jpg)\n\nCE",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890357,
            "score": 0.7961332201957703,
            "source": "local"
        },
        {
            "title": "无标题",
            "file_title": "万用表RS-12的使用",
            "content": "无标题\n\n![图片为RS PRO品牌数字万用表（型号RS-12）的使用说明书封面，含品牌标识、型号、编号及CE认证标志。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/a6c9fcfb41cfc997c0f88e35c06f34818e7b53d83d92fa3580257172c1c24ec7.jpg)\n\n使用说明书\n\nRS-12\n\n编号: 123-1939\n\n数字万用表",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890356,
            "score": 0.7954469919204712,
            "source": "local"
        },
        {
            "title": "## 控制与端口",
            "file_title": "万用表RS-12的使用",
            "content": "## 控制与端口\n\n1.LCD液晶显示\n\n2.功能选择转盘\n\n3.10A端口\n\n4.COM端口\n\n5.正极端口\n\n6.数据保持按键\n\n7.背光按键\n\n![该图为数字万用表结构图，标注了LCD显示、功能转盘、测试端口（COM、10A、正极）、数据保持与背光键，并说明了各符号含义及安全警示。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/d6946861c4592804bd8d7e75b58029565712d4dc58f855e374bf0fcf370c91dd.jpg)\n",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890364,
            "score": 0.7941051125526428,
            "source": "local"
        },
        {
            "title": "无标题",
            "file_title": "万用表RS-12的使用",
            "content": "无标题\n\nCE\n\n![图片展示了一款RS-12型数字万用表的外观及部分使用说明书，含显示屏、功能旋钮、接口标识和安全注意事项。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/17a896b47789994e2944e1590940a56fff9a93c68fed9b924cd572f4917cf087.jpg)",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890358,
            "score": 0.7897448539733887,
            "source": "local"
        },
        {
            "title": "## 安全标识",
            "file_title": "万用表RS-12的使用",
            "content": "## 安全标识\n\nCAUTION 表明此处可能出现危险电压，请避开以免导致仪表的损坏。\n\n![图片为电气安全标识，含“MAX”符号及警告/注意提示，强调操作需参照说明书，避免接触危险电压以防人身伤害或设备损坏。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/87ccf38edca64aa36a803d7091a6385340dace221ee3105f93037e3b4285d161.jpg)\n\n请勿连接到500VAC或VDC的电路上。",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890361,
            "score": 0.7824639081954956,
            "source": "local"
        },
        {
            "title": "## 安全标识",
            "file_title": "万用表RS-12的使用",
            "content": "## 安全标识\n\n![该图片为安全警示标识，三角形内含感叹号，表示注意危险，需参照说明书操作，避免触电或设备损坏。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/2ec4f0e7e8b05c73503dc25db1ad0e65b99a06b2dea8d8a9525a1865c75095e0.jpg)\n\n表明此操作须参照说明书进行。\n\nWARNING 表明此处可能出现危险电压，请避开以免导致死亡或严重伤害。\n\nCAUTION 表明此处可能出现危险电压，请避开以免导致仪表的损坏。",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890360,
            "score": 0.7780981063842773,
            "source": "local"
        },
        {
            "title": "## 操作指导",
            "file_title": "万用表RS-12的使用",
            "content": "## 操作指导\n",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890371,
            "score": 0.6574543118476868,
            "source": "local"
        },
        {
            "title": "## 电阻测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 电阻测量\n\n![图片展示数字万用表测量电阻的操作步骤及短路蜂鸣、二极管测试方法，强调断电安全操作与正确表笔连接。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/3dce15efe5689c2d8c904dfbbb653eef71ce00b270bd08d47e3b474af2fb68a8.jpg)",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890383,
            "score": 0.6057574152946472,
            "source": "local"
        },
        {
            "title": "## 电池安装",
            "file_title": "万用表RS-12的使用",
            "content": "## 电池安装\n\n警告: 为防触电, 打开电池后盖前后，请勿操作仪表并把表笔与电源断开。\n\n1. 把表笔与仪表断开。\n\n2. 用螺丝刀拧开电池后盖上的螺母。\n\n3. 正确安装电池，正负极应一致。\n\n4. 盖上电池后盖并拧紧螺丝钉。\n\n警告: 为防触电,在电池后盖安装和固定之前，请勿操作仪表。\n\n注意: 若仪表出现工作不正常，请检测保险丝和电池是否完好以及是否放在正确的位置。\n",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890370,
            "score": 0.6040636897087097,
            "source": "local"
        },
        {
            "title": "## 交流电压测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 交流电压测量\n\n注意：正打开或关闭电源时不要进行此项测量，瞬间的强大电压将损坏仪表。\n\n![图片展示数字万用表测量电压的接线图（红表笔接正极、黑表笔接负极），并附有直流/交流电压及直流电流测量的操作步骤与注意事项。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/84c37b209829d15820d5bbe76bbc98e1bf9eddc58bd9c983fc710cb2747d341b.jpg)\n\n1. 将功能转盘置于V AC的位置。\n\n2. 将黑色表笔插入负极COM端口，红色表笔插入正极V端口。",
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890377,
            "score": 0.599971354007721,
            "source": "local"
        }
    ],
    "hyde_embedding_chunks": [
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890377,
            "title": "## 交流电压测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 交流电压测量\n\n注意：正打开或关闭电源时不要进行此项测量，瞬间的强大电压将损坏仪表。\n\n![图片展示数字万用表测量电压的接线图（红表笔接正极、黑表笔接负极），并附有直流/交流电压及直流电流测量的操作步骤与注意事项。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/84c37b209829d15820d5bbe76bbc98e1bf9eddc58bd9c983fc710cb2747d341b.jpg)\n\n1. 将功能转盘置于V AC的位置。\n\n2. 将黑色表笔插入负极COM端口，红色表笔插入正极V端口。",
            "score": 0.857488214969635,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890383,
            "title": "## 电阻测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 电阻测量\n\n![图片展示数字万用表测量电阻的操作步骤及短路蜂鸣、二极管测试方法，强调断电安全操作与正确表笔连接。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/3dce15efe5689c2d8c904dfbbb653eef71ce00b270bd08d47e3b474af2fb68a8.jpg)",
            "score": 0.8510456681251526,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890379,
            "title": "## 直流电流测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 直流电流测量\n\n注意：在10A情况下测量时间不能超过30秒，否则将可能损坏仪表或表笔。\n\n![图片展示数字万用表测量电压的接线方式：黑表笔接COM，红表笔接V端口，表笔并联被测电路，显示屏读取交流/直流电压值。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/eb330b9b1b79716fc9feacd30808b4ed86c395ebaab24c29dec65d68060e10be.jpg)\n\n1. 将黑色表笔插入负极COM端口。",
            "score": 0.8467618823051453,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890382,
            "title": "## 电阻测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 电阻测量\n\n警告: 为防触电,测量前应断开电源，把所有电容放电，取出电池和拔掉电线。\n\n1. 将功能转盘置于最高电阻Ω位置\n\n2. 将黑色表笔插入负极COM端口，红色表笔插入正极Ω端口\n\n3. 把表笔接触被测电路或元件。测试时最好断开电路的一端，以使剩余的电路不会干扰被测电阻数值。\n\n4. 读取显示屏上读数，然后将功能转盘调至最低电阻Ω档位，通常大于实际电阻或预测电阻.读数由精确的小数点和数值表示。",
            "score": 0.8461606502532959,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890381,
            "title": "## 直流电流测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 直流电流测量\n\n![图片展示数字万用表测量电压的接线图：红黑表笔分别接负载两端，表盘显示“1.03”，下方电路含电压符号V与负载。](http://192.168.182.182:9000/zkproject/upload-images/20261221/万用表RS-12的使用/820246ff8d6f448489eb36a1297e028a8ca8ff17100aecb8aa38d685b069fc19.jpg)",
            "score": 0.6513751149177551,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890375,
            "title": "## 直流电压测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 直流电压测量\n\n注意：正打开或关闭电源时不要进行此项测量，瞬间的强大电压将损坏仪表。\n\n1. 将功能转盘置于V DC的位置。\n\n2. 将黑色表笔插入负极COM端口，红色表笔插入正极V端口。\n\n3. 将表笔尖端接触被测物,确保极性正确(红色连正极,黑色连负极)。\n\n4. 显示屏上读取电压值。显示屏显示了精确的小数点，数值。若极性颠倒，数值前将显示负号。\n",
            "score": 0.6508297920227051,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890378,
            "title": "## 交流电压测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 交流电压测量\n\n2. 将黑色表笔插入负极COM端口，红色表笔插入正极V端口。\n\n3. 将表笔尖端接触被测物。\n\n4. 显示屏上读取电压值。显示屏显示了精确的小数点，数值和(AC,V等)符号。\n\n在显示屏上读取电压数据。不断重调功能转盘至低交流电压档位获得高分辨率读数。读数由精确的小数点和数值表示。",
            "score": 0.6478496789932251,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890386,
            "title": "## 电池测试",
            "file_title": "万用表RS-12的使用",
            "content": "## 电池测试\n\n1. 将黑色表笔插入负极COM端口，红色表笔插入正极V 端口。\n\n2. 使用功能选择键，选择1.5V 或 9V 电池档位。\n\n3. 将红色表笔接触电池正极，将黑色表笔接触电池负极。\n\n4. 在显示屏上读取数值。\n\n<table><tr><td></td><td>良好</td><td>较弱</td><td>坏的</td></tr><tr><td>9V 电池:</td><td>&gt;8.2V</td><td>7.2 至 8.2V</td><td>&lt;7.2V</td></tr><tr><td>1.5V 电池:</td><td>&gt;1.35V</td><td>1.22 至 1.35V</td><td>&lt;1.22V</td></tr></table>\n",
            "score": 0.6420854926109314,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890370,
            "title": "## 电池安装",
            "file_title": "万用表RS-12的使用",
            "content": "## 电池安装\n\n警告: 为防触电, 打开电池后盖前后，请勿操作仪表并把表笔与电源断开。\n\n1. 把表笔与仪表断开。\n\n2. 用螺丝刀拧开电池后盖上的螺母。\n\n3. 正确安装电池，正负极应一致。\n\n4. 盖上电池后盖并拧紧螺丝钉。\n\n警告: 为防触电,在电池后盖安装和固定之前，请勿操作仪表。\n\n注意: 若仪表出现工作不正常，请检测保险丝和电池是否完好以及是否放在正确的位置。\n",
            "score": 0.6408638954162598,
            "source": "local"
        },
        {
            "item_name": "RSPRORS-12数字万用表",
            "id": 471287265927890380,
            "title": "## 直流电流测量",
            "file_title": "万用表RS-12的使用",
            "content": "## 直流电流测量\n\n1. 将黑色表笔插入负极COM端口。\n\n2. 测量直流200mA 以下的电流,将功能转盘置于最高DC mA档位，并将红色表笔插入mA端口。\n\n3. 测量直流10A时,将功能转盘置于10A档位，并将红色表笔(10A)端口。\n\n4. 断开被测电路的电源。在你想测量电流的位置打开电路绝缘层。\n\n5. 将黑色表笔接触被测电路的负极，红色表笔接触被测电路正极。\n\n6. 接通电源。\n\n7. 在显示屏上读取读数。进行mA DC测量时,不断重调功能转盘至低mA DC档位获得高分辨率读数.读数由精确的小数点和数值表示。",
            "score": 0.6393890976905823,
            "source": "local"
        }
    ]
    }

    result = node(init_state)
    logger.info(json_format(result))
