# -*- coding: utf-8 -*-
"""
掌柜智库（zk1211）RAGAS 自动化评估程序

执行步骤：
- step1_load_qa_dataset: 读取 eval/qa.csv 黄金问题集
- step2_run_rag_pipeline: 调用 QueryMainGraphRunner.create_and_run() 执行 RAG 并提取 reranked_docs 与答案
- step3_build_ragas_models: 封装项目现有的 LLM 与 BGE-M3 Embedding 供 RAGAS 使用
- step4_run_ragas_evaluate: 计算 Faithfulness / Answer Relevancy / Context Precision / Context Recall / Answer Correctness
- step5_save_eval_result: 按指定 9 列格式以 UTF-8 BOM 编码输出到 eval/qa_result.csv
"""

from __future__ import annotations

import csv
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
from langchain.chat_models import init_chat_model
from langchain_core.embeddings import Embeddings
from ragas import EvaluationDataset, SingleTurnSample, evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    AnswerCorrectness,
    Faithfulness,
    LLMContextPrecisionWithReference,
    LLMContextRecall,
    ResponseRelevancy,
)
from ragas.run_config import RunConfig

# 将项目根目录加入 sys.path，确保从任意工作目录运行都能正常导入 atguigu
EVAL_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = EVAL_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from atguigu.config.config import LLMConfig
from atguigu.query_process.main_graph import QueryMainGraphRunner
from atguigu.tool import task_utils
from atguigu.tool.logger import logger
from atguigu.tool.mongo_tool import clear_history

from atguigu.tool.bgem3_embedding import get_bgem3_embedding


class BGEM3EmbeddingsAdapter(Embeddings):
    """
    将项目中的 BGE-M3 向量化工具封装为 LangChain Embeddings 接口，供 RAGAS 评估使用。
    """

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        对多条文本进行批量向量化，返回稠密向量列表。
        """
        if not texts:
            return []
        result = get_bgem3_embedding(texts)
        return result["dense"]

    def embed_query(self, text: str) -> List[float]:
        """
        对单条查询文本进行向量化，返回单个稠密向量。
        """
        result = get_bgem3_embedding([text])
        return result["dense"][0]


def cleanup_task_state(task_id: str) -> None:
    """
    清理 task_utils 中的内存队列和任务追踪字典，避免批量评估产生内存堆积。
    """
    task_utils.q_dict.pop(task_id, None)
    task_utils._tasks_running_list.pop(task_id, None)
    task_utils._tasks_done_list.pop(task_id, None)
    task_utils._tasks_duration.pop(task_id, None)
    task_utils._tasks_status.pop(task_id, None)


def get_metric_value(row: pd.Series, candidate_cols: List[str]) -> Any:
    """
    按候选列名列表提取指标值，兼容不同版本 RAGAS 的输出列名差异。
    """
    for col in candidate_cols:
        if col in row.index:
            return row[col]
    return None


def step1_load_qa_dataset(qa_csv_path: Path) -> List[Dict[str, str]]:
    """
    步骤 1：从 eval/qa.csv 读取测试问题集。
    同时兼容列头为 (question, ground_truth) 或 (问题, 参考答案)。
    """
    if not qa_csv_path.exists():
        raise FileNotFoundError(f"未找到测试问题集文件: {qa_csv_path}")

    qa_list: List[Dict[str, str]] = []
    with qa_csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            # 去除列头与字段首尾空白
            clean_row = {
                (k.strip() if k else ""): (v.strip() if v else "")
                for k, v in row.items()
            }
            question = clean_row.get("question") or clean_row.get("问题", "")
            ground_truth = clean_row.get("ground_truth") or clean_row.get("参考答案", "")

            if not question:
                logger.warning(f"第 {idx} 行问题为空，已跳过")
                continue

            qa_list.append(
                {
                    "question": question,
                    "ground_truth": ground_truth,
                }
            )

    logger.info(f"[Step 1] 成功读取 {len(qa_list)} 条问答数据: {qa_csv_path}")
    return qa_list


def step2_run_rag_pipeline(qa_list: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """
    步骤 2：逐条调用 QueryMainGraphRunner.create_and_run() 运行 RAG 问答流程，
    从返回的 state['reranked_docs'] 提取检索上下文，并收集最终生成的答案。
    """
    rag_records: List[Dict[str, Any]] = []

    for idx, item in enumerate(qa_list, start=1):
        question = item["question"]
        ground_truth = item["ground_truth"]

        # 为每条测试问题分配独立的 session_id 与 task_id，避免历史会话互相干扰
        session_id = f"ragas_eval_{idx}_{uuid.uuid4().hex[:8]}"
        task_id = f"ragas_task_{idx}_{uuid.uuid4().hex[:8]}"
        task_utils.get_q(task_id)

        logger.info(f"[Step 2] ({idx}/{len(qa_list)}) 开始执行 RAG 流程: {question}")
        try:
            init_state = {
                "session_id": session_id,
                "original_query": question,
                "task_id": task_id,
            }
            state = QueryMainGraphRunner.create_and_run(init_state)

            # 从 state 中的 reranked_docs 获取最终送入大模型的上下文切片文本
            reranked_docs = state.get("reranked_docs") or []
            contexts = [
                (doc.get("content") or "").strip()
                for doc in reranked_docs
                if (doc.get("content") or "").strip()
            ]
            answer = (state.get("answer") or "").strip()

            rag_records.append(
                {
                    "question": question,
                    "contexts": contexts,
                    "answer": answer,
                    "ground_truth": ground_truth,
                }
            )
            logger.info(
                f"[Step 2] ({idx}/{len(qa_list)}) 完成 | 上下文条数={len(contexts)} | 答案长度={len(answer)}"
            )
        finally:
            # 清理本次评估产生的临时 MongoDB 会话与内存队列
            cleanup_task_state(task_id)
            try:
                clear_history(session_id)
            except Exception as e:
                logger.warning(f"清理测试会话 {session_id} 失败: {e}")

    return rag_records


def step3_build_ragas_models() -> Tuple[LangchainLLMWrapper, LangchainEmbeddingsWrapper]:
    """
    步骤 3：初始化 RAGAS 评估所需的 LLM 和 Embedding 包装器。
    - LLM 复用 node_answer_output.py 中 process 方法的 init_chat_model 初始化方式
    - Embedding 复用项目本地 BGE-M3 向量化工具
    """
    # 与 atguigu/query_process/nodes/node_answer_output.py 中 process() 保持一致的 LLM 初始化方式
    llm = init_chat_model(
        model=LLMConfig.llm_default_model,
        model_provider="openai",
        base_url=LLMConfig.openai_api_base,
        api_key=LLMConfig.openai_api_key,
        temperature=LLMConfig.llm_default_temperature,
    )
    ragas_llm = LangchainLLMWrapper(llm)

    # 封装本地 BGE-M3 向量工具给 RAGAS
    ragas_embeddings = LangchainEmbeddingsWrapper(BGEM3EmbeddingsAdapter())

    logger.info("[Step 3] RAGAS 评估用 LLM 与 BGE-M3 Embedding 初始化完成")
    return ragas_llm, ragas_embeddings


def step4_run_ragas_evaluate(
    rag_records: List[Dict[str, Any]],
    ragas_llm: LangchainLLMWrapper,
    ragas_embeddings: LangchainEmbeddingsWrapper,
) -> pd.DataFrame:
    """
    步骤 4：构建 RAGAS EvaluationDataset 并计算 5 个评估指标：
    Faithfulness、Answer Relevancy、Context Precision、Context Recall、Answer Correctness。
    """
    samples = [
        SingleTurnSample(
            user_input=rec["question"],
            retrieved_contexts=rec["contexts"],
            response=rec["answer"],
            reference=rec["ground_truth"],
        )
        for rec in rag_records
    ]
    eval_dataset = EvaluationDataset(samples=samples)

    # 配置 5 大评估指标（strictness=1 用于兼容阿里云百炼/DeepSeek 等不支持 n>1 的接口）
    metrics = [
        Faithfulness(llm=ragas_llm),
        ResponseRelevancy(
            llm=ragas_llm,
            embeddings=ragas_embeddings,
            strictness=1,
        ),
        LLMContextPrecisionWithReference(llm=ragas_llm),
        LLMContextRecall(llm=ragas_llm),
        AnswerCorrectness(
            llm=ragas_llm,
            embeddings=ragas_embeddings,
        ),
    ]

    # 控制并发与超时，降低国内大模型 API 限流或超时风险
    run_config = RunConfig(
        timeout=180,
        max_retries=3,
        max_wait=60,
        max_workers=2,
    )

    logger.info(f"[Step 4] 开始执行 RAGAS 5 项指标评估（共 {len(samples)} 条样本）...")
    eval_result = evaluate(
        dataset=eval_dataset,
        metrics=metrics,
        llm=ragas_llm,
        embeddings=ragas_embeddings,
        run_config=run_config,
        raise_exceptions=False,
    )

    score_df = eval_result.to_pandas()
    logger.info("[Step 4] RAGAS 评估完成")
    return score_df


def step5_save_eval_result(
    rag_records: List[Dict[str, Any]],
    score_df: pd.DataFrame,
    output_csv_path: Path,
) -> pd.DataFrame:
    """
    步骤 5：将评估结果整理为指定的 9 列格式，以 UTF-8 BOM 编码保存到 eval/qa_result.csv，
    并在控制台输出各指标平均分。
    """
    output_rows: List[Dict[str, Any]] = []

    for idx, rec in enumerate(rag_records):
        score_row = score_df.iloc[idx]
        # 多条上下文切片用分隔线拼接，便于在 Excel 中直观查看
        context_text = "\n\n---\n\n".join(rec["contexts"])

        output_rows.append(
            {
                "question": rec["question"],
                "context": context_text,
                "answer": rec["answer"],
                "ground_truth": rec["ground_truth"],
                "faithfulness": get_metric_value(score_row, ["faithfulness"]),
                "answer_relevancy": get_metric_value(
                    score_row, ["answer_relevancy", "response_relevancy"]
                ),
                "context_precision": get_metric_value(
                    score_row,
                    ["llm_context_precision_with_reference", "context_precision"],
                ),
                "context_recall": get_metric_value(
                    score_row, ["context_recall", "llm_context_recall"]
                ),
                "answer_correctness": get_metric_value(
                    score_row, ["answer_correctness"]
                ),
            }
        )

    columns = [
        "question",
        "context",
        "answer",
        "ground_truth",
        "faithfulness",
        "answer_relevancy",
        "context_precision",
        "context_recall",
        "answer_correctness",
    ]
    result_df = pd.DataFrame(output_rows, columns=columns)

    output_csv_path.parent.mkdir(parents=True, exist_ok=True)
    # 使用 utf-8-sig（即 UTF-8 BOM）保存，确保 Excel 直接打开中文不乱码
    result_df.to_csv(output_csv_path, index=False, encoding="utf-8-sig")

    logger.info(f"[Step 5] 评估结果已保存至: {output_csv_path}")

    # 打印 5 项指标平均分汇总
    metric_cols = [
        "faithfulness",
        "answer_relevancy",
        "context_precision",
        "context_recall",
        "answer_correctness",
    ]
    print("\n================ RAGAS 评估平均分汇总 ================")
    for col in metric_cols:
        valid_scores = pd.to_numeric(result_df[col], errors="coerce").dropna()
        avg_val = f"{valid_scores.mean():.4f}" if not valid_scores.empty else "N/A"
        print(f"  {col:<22}: {avg_val}")
    print("======================================================\n")

    return result_df


def main() -> None:
    """
    主入口函数：按 step1 -> step5 顺序串联执行完整 RAGAS 评估流程。
    """
    qa_csv_path = EVAL_DIR / "qa.csv"
    output_csv_path = EVAL_DIR / "qa_result.csv"

    # 步骤 1：加载测试问题集
    qa_list = step1_load_qa_dataset(qa_csv_path)
    if not qa_list:
        logger.error("qa.csv 中没有有效问答数据，评估终止")
        return

    # 步骤 2：执行 RAG 流程获取上下文与回答
    rag_records = step2_run_rag_pipeline(qa_list)

    # 步骤 3：构建 RAGAS 评估用 LLM 和 Embedding
    ragas_llm, ragas_embeddings = step3_build_ragas_models()

    # 步骤 4：执行 RAGAS 5 项指标评估
    score_df = step4_run_ragas_evaluate(rag_records, ragas_llm, ragas_embeddings)

    # 步骤 5：输出 UTF-8 BOM 格式的 qa_result.csv
    step5_save_eval_result(rag_records, score_df, output_csv_path)


if __name__ == "__main__":
    main()
