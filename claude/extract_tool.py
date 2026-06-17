#!/usr/bin/env python3
"""
客服对话信息提取工具
支持两种模式：
  1. llm 模式：调用 OpenAI API 进行智能提取（需要配置环境变量 OPENAI_API_KEY）
  2. mock 模式：基于规则的启发式提取（无需 API，用于快速验证和演示）

用法：
  python extract_tool.py --mode llm   --input task2_conversations.json --output extraction_results.json
  python extract_tool.py --mode mock  --input task2_conversations.json --output extraction_results.json
"""

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Schema 常量
# ---------------------------------------------------------------------------
VALID_EMOTIONS = {"愤怒", "焦虑", "不满", "困惑", "中性", "满意", "失望", "担忧"}
VALID_CATEGORIES = {
    "退款退货", "物流查询", "账号安全", "商品咨询", "优惠券",
    "换货", "投诉建议", "订单取消", "功能建议", "其他"
}
VALID_SATISFACTIONS = {"满意", "基本满意", "中性", "不满意", "非常不满意", "未知"}
VALID_RESOLVED = {"已解决", "部分解决", "未解决", "进行中", "未知"}


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def extract_order_numbers(text: str) -> List[str]:
    """提取订单号（DDYYYYMMDD-NNNN 格式）"""
    pattern = r"DD\d{8}-\d{4}"
    return list(set(re.findall(pattern, text)))


def extract_phone_numbers(text: str) -> List[str]:
    """提取手机号（1xx xxxx xxxx 格式，含掩码）"""
    # 匹配 138xxxx5521 或 138****5521 或 1385521 等变体
    patterns = [
        r"1\d{2}[xX\*]{4}\d{4}",
        r"1\d{10}",
    ]
    results = []
    for p in patterns:
        results.extend(re.findall(p, text))
    return list(set(results))


def extract_products(text: str) -> List[str]:
    """基于关键词启发式提取商品"""
    product_keywords = {
        "蓝牙耳机": ["蓝牙耳机"],
        "手机壳": ["手机壳"],
        "充电宝": ["充电宝"],
        "手机": ["手机"],
        "扫地机器人": ["扫地机器人"],
        "面膜": ["面膜"],
        "衣服": ["衣服", "服装", "T恤", "衬衫"],
        "包": ["双肩包", "真皮双肩包", "黑色的真皮双肩包"],
        "杯子": ["杯子", "蓝色杯子"],
        "碗": ["碗"],
    }
    found = []
    for product, keywords in product_keywords.items():
        for kw in keywords:
            if kw in text:
                found.append(product)
                break
    return list(set(found))


def detect_emotion(text: str) -> tuple:
    """
    基于关键词的情绪检测。
    返回 (primary_emotion, intensity, evidence)
    """
    text_lower = text.lower()

    # 愤怒
    anger_keywords = ["破服务", "投诉", "智障", "浪费", "搞快点", "等了半天", "什么破", "太差了", "骂"]
    # 焦虑
    anxiety_keywords = ["害怕", "好怕", "还没到", "等了", "急", "担心", "怎么办"]
    # 不满
    dissatisfaction_keywords = ["不满", "太复杂", "说了半天", "没信心", "失望", "怎么不", "没人理", "答非所问"]
    # 困惑
    confusion_keywords = ["不知道", "怎么用", "格式不对", "不懂", "怎么回事"]
    # 满意/感谢
    praise_keywords = ["谢谢", "感谢", "好的", "行", "可以"]

    anger_score = sum(1 for kw in anger_keywords if kw in text)
    anxiety_score = sum(1 for kw in anxiety_keywords if kw in text)
    dissatisfaction_score = sum(1 for kw in dissatisfaction_keywords if kw in text)
    confusion_score = sum(1 for kw in confusion_keywords if kw in text)
    praise_score = sum(1 for kw in praise_keywords if kw in text)

    scores = {
        "愤怒": anger_score * 3,
        "焦虑": anxiety_score * 2,
        "不满": dissatisfaction_score * 2,
        "困惑": confusion_score * 2,
        "满意": praise_score,
    }

    max_emotion = max(scores, key=scores.get)
    max_score = scores[max_emotion]

    if max_score == 0:
        return "中性", 1, "对话中未出现明显情绪词汇"

    intensity = min(5, max(2, max_score))

    # 找证据
    evidence_keywords = []
    if max_emotion == "愤怒":
        evidence_keywords = anger_keywords
    elif max_emotion == "焦虑":
        evidence_keywords = anxiety_keywords
    elif max_emotion == "不满":
        evidence_keywords = dissatisfaction_keywords
    elif max_emotion == "困惑":
        evidence_keywords = confusion_keywords

    evidence = ""
    for kw in evidence_keywords:
        if kw in text:
            # 提取包含关键词的句子片段
            idx = text.find(kw)
            start = max(0, idx - 15)
            end = min(len(text), idx + len(kw) + 15)
            evidence = text[start:end].strip()
            break

    if not evidence:
        evidence = f"对话中出现{max_emotion}相关表达"

    return max_emotion, intensity, evidence


def detect_intents(text: str) -> List[Dict[str, str]]:
    """
    基于规则检测用户意图。
    返回 intents 列表，每个包含 category 和基本描述。
    """
    intents = []
    user_text = text

    # 退款退货
    if any(kw in user_text for kw in ["退款", "退货"]):
        intents.append({"category": "退款退货", "intent": "申请或查询退款/退货"})

    # 物流查询
    if any(kw in user_text for kw in ["快递", "物流", "签收", "派送", "配送", "取件"]):
        intents.append({"category": "物流查询", "intent": "查询快递状态或解决配送问题"})

    # 账号安全
    if any(kw in user_text for kw in ["账号", "登录", "密码", "异地登录", "被锁"]):
        intents.append({"category": "账号安全", "intent": "账号安全问题咨询或处理"})

    # 换货
    if "换" in user_text and any(kw in user_text for kw in ["尺码", "货", "换货"]):
        intents.append({"category": "换货", "intent": "申请换货或换尺码"})

    # 优惠券
    if "优惠券" in user_text or "满" in user_text and "可用" in user_text:
        intents.append({"category": "优惠券", "intent": "优惠券使用问题咨询"})

    # 商品咨询
    if any(kw in user_text for kw in ["有没有", "哪个好", "成分", "规格", "能带上", "补货", "颜色"]):
        if not any(i["category"] == "退款退货" for i in intents):
            intents.append({"category": "商品咨询", "intent": "咨询商品信息"})

    # 订单取消
    if "取消" in user_text and ("订单" in user_text or "发货" in user_text or "下单" in user_text):
        intents.append({"category": "订单取消", "intent": "取消未发货订单"})

    # 功能建议
    if any(kw in user_text for kw in ["建议", "能不能加", "能不能搞", "加个功能"]):
        intents.append({"category": "功能建议", "intent": "提出产品功能改进建议"})

    # 投诉建议（如果上面没匹配到，且有投诉相关词汇）
    if any(kw in user_text for kw in ["投诉", "太复杂", "说了半天", "品控", "破服务", "智障"]):
        if not intents:
            intents.append({"category": "投诉建议", "intent": "投诉服务或产品质量问题"})

    # 如果没有匹配到任何意图，标记为"其他"
    if not intents:
        intents.append({"category": "其他", "intent": "无明确业务诉求或闲聊"})

    return intents


def detect_satisfaction(text: str, has_complaint: bool) -> str:
    """基于对话末尾和整体语气判断满意度"""
    # 强烈负面结尾
    if any(kw in text[-100:] for kw in ["算了", "不用了", "在别处买了", "太失望了"]):
        return "非常不满意"
    # 负面但接受了方案
    if any(kw in text[-100:] for kw in ["好吧", "行吧", "先退了再说"]):
        if has_complaint:
            return "基本满意"
        return "中性"
    # 正面结尾
    if any(kw in text[-100:] for kw in ["谢谢", "感谢", "好的", "可以"]):
        if has_complaint:
            return "基本满意"
        return "满意"
    # 进行中
    if any(kw in text[-100:] for kw in ["再等等", "到时候", "到时候告诉我"]):
        return "中性"
    return "未知"


def detect_flags(text: str) -> Dict[str, bool]:
    """检测各种对话特征标记"""
    return {
        "has_complaint": any(kw in text for kw in ["投诉", "破服务", "智障", "太差了", "太复杂", "品控", "说了半天", "没信心", "失望", "搞快点"]),
        "has_praise": any(kw in text for kw in ["谢谢", "感谢", "很好", "不错"]),
        "has_suggestion": any(kw in text for kw in ["建议", "能不能加", "加个功能", "能不能搞"]),
        "transferred_to_human": "转人工" in text or "转接" in text,
        "topic_switched": len(detect_intents(text)) > 1,
        "information_missing": any(kw in text for kw in ["不记得", "不知道", "忘了"]),
        "user_churned": any(kw in text[-100:] for kw in ["算了 不用了", "在别处买了", "不看了", "算了"]),
    }


# ---------------------------------------------------------------------------
# Mock 提取器
# ---------------------------------------------------------------------------
def mock_extract(conversation: Dict[str, Any]) -> Dict[str, Any]:
    """
    基于规则的启发式提取器。
    结合对话内容和业务知识生成结构化提取结果。
    """
    conv_id = conversation.get("id", "")
    channel = conversation.get("channel", "在线")
    agent = conversation.get("agent", "")
    turns = conversation.get("turns", [])

    # 拼接完整对话文本
    full_text = " ".join([t.get("content", "") for t in turns])
    user_text = " ".join([t.get("content", "") for t in turns if t.get("role") == "user"])
    agent_text = " ".join([t.get("content", "") for t in turns if t.get("role") == "agent"])

    # 基础信息
    turn_count = len(turns)

    # 情绪检测
    emotion, intensity, evidence = detect_emotion(full_text)

    # 意图检测
    raw_intents = detect_intents(user_text)

    # 特征标记
    flags = detect_flags(full_text)

    # 实体提取
    orders = extract_order_numbers(full_text)
    phones = extract_phone_numbers(full_text)
    products = extract_products(full_text)

    # 满意度
    satisfaction = detect_satisfaction(full_text, flags["has_complaint"])

    # 构建 intents（添加 resolved 和 resolution）
    intents = []
    for ri in raw_intents:
        cat = ri["category"]
        resolved = "未知"
        resolution = ""

        # 基于 agent 回复判断解决状态
        if "已帮您" in agent_text or "已发起" in agent_text or "已提交" in agent_text or "已取消" in agent_text:
            resolved = "已解决"
        elif "预计" in agent_text and ("到账" in agent_text or "送达" in agent_text or "补货" in agent_text):
            if "已" in agent_text:
                resolved = "已解决"
            else:
                resolved = "进行中"
        elif "24小时" in agent_text or "稍后" in agent_text or "等待" in agent_text:
            resolved = "进行中"
        elif "可以" in agent_text and any(kw in agent_text for kw in ["退货", "退款", "换货", "取消"]):
            resolved = "已解决"
        elif cat == "其他":
            resolved = "未知"

        # 解决方式
        if "退款" in agent_text and "申请" in agent_text:
            resolution = "已发起退款申请"
        elif "补发" in agent_text:
            resolution = "已安排补发"
        elif "换新" in agent_text:
            resolution = "已安排换新"
        elif "退货地址" in agent_text:
            resolution = "已提供退货地址"
        elif "改址" in agent_text:
            resolution = "已提交改址申请"
        elif "取消" in agent_text and "已" in agent_text:
            resolution = "已取消订单"
        elif "联系快递" in agent_text or "联系快递公司" in agent_text:
            resolution = "已联系快递公司核实，24小时内回复"
        elif "短信通知" in agent_text:
            resolution = "已安排到货短信通知"
        elif "记录" in agent_text and "反馈" in agent_text:
            resolution = "已记录反馈给相关部门"
        elif "转接" in agent_text:
            resolution = "已转接人工客服继续处理"
        elif cat == "其他":
            resolution = "无明确业务诉求"

        if not resolution:
            resolution = "客服已回应用户诉求"

        intents.append({
            "intent": ri["intent"],
            "category": cat,
            "resolved": resolved,
            "resolution": resolution
        })

    # 摘要生成
    summary_parts = []
    if intents:
        main_cat = intents[0]["category"]
        if main_cat == "退款退货":
            summary_parts.append("用户申请退款")
        elif main_cat == "物流查询":
            summary_parts.append("用户查询快递状态")
        elif main_cat == "账号安全":
            summary_parts.append("用户反馈账号安全问题")
        elif main_cat == "商品咨询":
            summary_parts.append("用户咨询商品信息")
        elif main_cat == "投诉建议":
            summary_parts.append("用户投诉服务或产品问题")
        elif main_cat == "换货":
            summary_parts.append("用户申请换货")
        elif main_cat == "订单取消":
            summary_parts.append("用户取消订单")
        elif main_cat == "功能建议":
            summary_parts.append("用户提出功能建议")
        else:
            summary_parts.append("用户咨询")

    if flags["user_churned"]:
        summary_parts.append("，用户最终放弃/流失")
    elif any(i["resolved"] == "已解决" for i in intents):
        summary_parts.append("，已处理")
    elif any(i["resolved"] == "进行中" for i in intents):
        summary_parts.append("，处理中")

    brief_summary = "".join(summary_parts)[:50]

    # 跟进判断
    follow_up_needed = any(i["resolved"] == "进行中" for i in intents) or flags["user_churned"]
    follow_up_reason = ""
    if follow_up_needed:
        if any(i["resolved"] == "进行中" for i in intents):
            follow_up_reason = "有事项正在处理中，需等待后续结果"
        elif flags["user_churned"]:
            follow_up_reason = "用户已流失，需分析原因并考虑挽回"

    return {
        "conversation_id": conv_id,
        "channel": channel,
        "agent_name": agent,
        "turn_count": turn_count,
        "brief_summary": brief_summary,
        "user_primary_emotion": emotion,
        "emotion_intensity": intensity,
        "emotion_evidence": evidence,
        "user_satisfaction": satisfaction,
        "intents": intents,
        "has_complaint": flags["has_complaint"],
        "has_praise": flags["has_praise"],
        "has_suggestion": flags["has_suggestion"],
        "mentioned_products": products,
        "mentioned_order_numbers": orders,
        "mentioned_phone_numbers": phones,
        "transferred_to_human": flags["transferred_to_human"],
        "topic_switched": flags["topic_switched"],
        "information_missing": flags["information_missing"],
        "user_churned": flags["user_churned"],
        "follow_up_needed": follow_up_needed,
        "follow_up_reason": follow_up_reason
    }


# ---------------------------------------------------------------------------
# LLM 提取器
# ---------------------------------------------------------------------------
def llm_extract(conversation: Dict[str, Any]) -> Dict[str, Any]:
    """
    调用 OpenAI API 进行智能提取。
    需要环境变量 OPENAI_API_KEY 已设置。
    """
    try:
        from openai import OpenAI
    except ImportError:
        print("错误：未安装 openai 包，请先执行 pip install openai")
        sys.exit(1)

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("错误：环境变量 OPENAI_API_KEY 未设置")
        sys.exit(1)

    client = OpenAI(api_key=api_key)

    # 构造对话文本
    turns_text = "\n".join(
        f"{'用户' if t['role'] == 'user' else '客服'}：{t['content']}"
        for t in conversation.get("turns", [])
    )

    system_prompt = f"""你是一位专业的客服对话分析专家。你的任务是从客服对话中提取结构化信息，输出严格符合以下 JSON Schema 的结果。

## 输出字段定义

- conversation_id: 对话ID（从输入中直接复制）
- channel: 渠道（"在线"或"电话"）
- agent_name: 客服姓名
- turn_count: 对话轮数（用户+客服的总发言次数）
- brief_summary: 30字以内的一句话摘要，概括对话核心内容
- user_primary_emotion: 用户主导情绪，必须从以下选择：愤怒、焦虑、不满、困惑、中性、满意、失望、担忧
- emotion_intensity: 情绪强度，1-5的整数
- emotion_evidence: 情绪判断依据，引用原文中的关键句
- user_satisfaction: 用户最终满意度，从以下选择：满意、基本满意、中性、不满意、非常不满意、未知
- intents: 数组，每个元素包含：
  - intent: 具体意图描述（15字以内）
  - category: 业务类别，从以下选择：退款退货、物流查询、账号安全、商品咨询、优惠券、换货、投诉建议、订单取消、功能建议、其他
  - resolved: 解决状态，从以下选择：已解决、部分解决、未解决、进行中、未知
  - resolution: 解决方式或当前进展（30字以内）
- has_complaint: 是否包含投诉/抱怨
- has_praise: 是否包含表扬/感谢
- has_suggestion: 是否包含改进建议
- mentioned_products: 提及的商品名称列表
- mentioned_order_numbers: 提及的订单号列表（格式DDYYYYMMDD-NNNN）
- mentioned_phone_numbers: 提及的手机号列表
- transferred_to_human: 是否发生转人工
- topic_switched: 是否话题切换（用户在对话中换了不同的问题）
- information_missing: 用户是否无法提供关键信息（如不记得订单号）
- user_churned: 用户是否放弃/流失（如"算了""在别处买了"）
- follow_up_needed: 是否需要后续跟进
- follow_up_reason: 跟进原因

## 重要规则
1. 用户可能同时有多个诉求（多意图），intents 用数组表示
2. 情绪是"过程"指标，满意度是"结果"指标，两者可能不同
3. 对话末尾的语气最能反映满意度和用户是否流失
4. 只输出纯 JSON，不要包含任何 markdown 代码块标记或其他文字"""

    user_prompt = f"""请分析以下客服对话，输出结构化提取结果：

对话ID：{conversation.get('id')}
渠道：{conversation.get('channel')}
客服：{conversation.get('agent')}

{turns_text}"""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0,
            response_format={"type": "json_object"}
        )

        result_text = response.choices[0].message.content
        result = json.loads(result_text)

        # 填充缺失的固定字段
        result.setdefault("conversation_id", conversation.get("id"))
        result.setdefault("channel", conversation.get("channel"))
        result.setdefault("agent_name", conversation.get("agent"))
        result.setdefault("turn_count", len(conversation.get("turns", [])))

        return result

    except Exception as e:
        print(f"LLM 提取失败（对话 {conversation.get('id')}）: {e}")
        # 失败时回退到 mock
        print(f"  回退到 mock 模式...")
        return mock_extract(conversation)


# ---------------------------------------------------------------------------
# 主函数
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="客服对话信息提取工具")
    parser.add_argument("--mode", choices=["llm", "mock"], default="mock",
                        help="提取模式：llm=调用LLM API，mock=基于规则的启发式提取")
    parser.add_argument("--input", default="task2_conversations.json",
                        help="输入对话文件路径")
    parser.add_argument("--output", default="extraction_results.json",
                        help="输出结果文件路径")
    args = parser.parse_args()

    # 读取输入
    try:
        with open(args.input, "r", encoding="utf-8") as f:
            conversations = json.load(f)
    except FileNotFoundError:
        print(f"错误：输入文件不存在: {args.input}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"错误：输入文件 JSON 格式错误: {e}")
        sys.exit(1)

    print(f"共读取 {len(conversations)} 条对话，使用 {args.mode.upper()} 模式提取...")

    # 选择提取器
    extractor = llm_extract if args.mode == "llm" else mock_extract

    # 批量提取
    results = []
    for idx, conv in enumerate(conversations, start=1):
        conv_id = conv.get("id", f"unknown_{idx}")
        print(f"  [{idx}/{len(conversations)}] 提取 {conv_id} ...", end=" ")
        result = extractor(conv)
        results.append(result)
        print("OK")

    # 写入输出
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n提取完成，结果已保存至: {args.output}")
    print(f"共处理 {len(results)} 条对话")


if __name__ == "__main__":
    main()
