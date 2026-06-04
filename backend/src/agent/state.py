from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypedDict

from langgraph.graph import add_messages
from typing_extensions import Annotated


import operator


class OverallState(TypedDict): # 总体状态
    messages: Annotated[list, add_messages] #消息列表
    plan: str #搜索计划
    plan_status: str #搜索计划状态
    plan_messages: Annotated[list, add_messages] #搜索计划消息
    search_query: Annotated[list, operator.add] #搜索查询列表
    web_search_result: Annotated[list, operator.add] #收集的网页列表
    sources_gathered: Annotated[list, operator.add] #收集的资料来源列表
    initial_search_query_count: int #初始搜索查询数量
    max_research_loops: int #最大循环次数
    research_loop_count: int #当前循环次数
    reasoning_model: str #推理模型名称


class ReflectionState(TypedDict): # 反思节点状态
    is_sufficient: bool # 当前研究是否足够
    knowledge_gap: str #知识差距描述
    follow_up_queries: Annotated[list, operator.add] #后续有哪些查询
    research_loop_count: int #当前循环次数
    number_of_ran_queries: int #已执行的查询数量
    max_research_loops: int #最大循环次数


class Query(TypedDict): #查询相关
    query: str
    rationale: str # 描述为什么选择该查询


class QueryGenerationState(TypedDict): # 查询生成节点状态
    search_query: list[Query]


class WebSearchState(TypedDict): # 网页搜索节点状态
    search_query: str
    id: str

class PlanState(TypedDict): # 搜索计划节点状态
    plan: str


@dataclass(kw_only=True)
class SearchStateOutput:
    running_summary: str = field(default=None)  # Final report
