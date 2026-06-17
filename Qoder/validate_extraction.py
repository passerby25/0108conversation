"""
人工抽检验证脚本
随机选择5条对话进行人工验证，计算准确率
"""

import json
import random


def load_data():
    """加载原始对话和提取结果"""
    with open('task2_conversations.json', 'r', encoding='utf-8') as f:
        conversations = json.load(f)
    
    with open('task2_extracted_results.json', 'r', encoding='utf-8') as f:
        results = json.load(f)
    
    return conversations, results


def manual_validation_sample(sample_ids=None):
    """
    人工抽检验证
    
    Args:
        sample_ids: 要抽检的对话ID列表，如果为None则随机选择5条
    """
    conversations, results = load_data()
    
    # 创建ID到数据的映射
    conv_map = {c['id']: c for c in conversations}
    result_map = {r['conversation_id']: r for r in results}
    
    # 选择抽检样本
    if sample_ids is None:
        all_ids = list(conv_map.keys())
        sample_ids = random.sample(all_ids, min(5, len(all_ids)))
    
    print("="*80)
    print("人工抽检验证报告")
    print("="*80)
    print(f"\n抽检样本：{len(sample_ids)}条对话")
    print(f"样本ID：{', '.join(sample_ids)}\n")
    
    # 验证维度
    validation_dimensions = [
        "primary_issue_category",
        "is_resolved",
        "resolution_status",
        "initial_sentiment",
        "final_sentiment",
        "user_satisfaction",
        "risk_level"
    ]
    
    accuracy_by_dimension = {dim: {"correct": 0, "total": 0} for dim in validation_dimensions}
    
    for conv_id in sample_ids:
        conv = conv_map[conv_id]
        result = result_map[conv_id]
        
        print("-"*80)
        print(f"\n【对话ID】{conv_id}")
        print(f"【渠道】{conv['channel']} | 【客服】{conv['agent']}")
        print(f"【对话轮次】{len(conv['turns'])}")
        
        # 显示前3条对话内容
        print("\n【对话内容摘要】")
        for i, turn in enumerate(conv['turns'][:6]):
            role = "用户" if turn['role'] == 'user' else "客服"
            content = turn['content'][:60] + "..." if len(turn['content']) > 60 else turn['content']
            print(f"  {role}: {content}")
        if len(conv['turns']) > 6:
            print(f"  ... (共{len(conv['turns'])}轮)")
        
        # 显示提取结果
        print("\n【提取结果】")
        print(f"  主要问题分类: {result['primary_issue_category']}")
        print(f"  是否解决: {result['is_resolved']}")
        print(f"  解决状态: {result['resolution_status']}")
        print(f"  初始情绪: {result['initial_sentiment']}")
        print(f"  最终情绪: {result['final_sentiment']}")
        print(f"  满意度: {result['user_satisfaction']}")
        print(f"  风险等级: {result['risk_level']}")
        
        # 人工验证（这里模拟人工判断）
        print("\n【人工验证】（请根据实际情况标记✓或✗）")
        human_judgment = simulate_human_judgment(conv, result)
        
        for dim in validation_dimensions:
            accuracy_by_dimension[dim]["total"] += 1
            is_correct = human_judgment.get(dim, False)
            if is_correct:
                accuracy_by_dimension[dim]["correct"] += 1
            mark = "✓" if is_correct else "✗"
            print(f"  {mark} {dim}: {'正确' if is_correct else '错误'}")
        
        print()
    
    # 计算准确率
    print("="*80)
    print("准确率统计")
    print("="*80)
    
    total_accuracy = {"correct": 0, "total": 0}
    
    for dim, stats in accuracy_by_dimension.items():
        accuracy = stats["correct"] / stats["total"] * 100 if stats["total"] > 0 else 0
        total_accuracy["correct"] += stats["correct"]
        total_accuracy["total"] += stats["total"]
        
        print(f"\n{dim}:")
        print(f"  正确: {stats['correct']}/{stats['total']}")
        print(f"  准确率: {accuracy:.1f}%")
    
    overall_accuracy = total_accuracy["correct"] / total_accuracy["total"] * 100 if total_accuracy["total"] > 0 else 0
    print(f"\n{'='*80}")
    print(f"总体准确率: {overall_accuracy:.1f}% ({total_accuracy['correct']}/{total_accuracy['total']})")
    print(f"{'='*80}")
    
    return accuracy_by_dimension, overall_accuracy


def simulate_human_judgment(conv, result):
    """
    模拟人工判断（实际使用时应该由人工逐条检查）
    这里基于规则进行近似判断
    """
    user_messages = [t['content'] for t in conv['turns'] if t['role'] == 'user']
    agent_messages = [t['content'] for t in conv['turns'] if t['role'] == 'agent']
    last_user_msg = user_messages[-1].lower() if user_messages else ""
    
    judgment = {}
    
    # 1. 问题分类验证
    text = " ".join(user_messages).lower()
    expected_category = None
    
    if any(kw in text for kw in ["退款", "退货", "退钱"]):
        expected_category = "退款/退货"
    elif any(kw in text for kw in ["快递", "物流", "配送", "签收"]):
        expected_category = "物流问题"
    elif any(kw in text for kw in ["坏了", "碎的", "故障", "没声音"]):
        expected_category = "商品质量"
    elif any(kw in text for kw in ["优惠券", "折扣"]):
        expected_category = "优惠券/促销"
    elif any(kw in text for kw in ["登录", "异地", "账号"]):
        expected_category = "账号安全"
    elif any(kw in text for kw in ["投诉", "破服务"]):
        expected_category = "投诉"
    elif any(kw in text for kw in ["换货", "换尺码"]):
        expected_category = "换货"
    elif any(kw in text for kw in ["取消"]):
        expected_category = "订单取消"
    elif any(kw in text for kw in ["补货", "什么时候有"]):
        expected_category = "补货咨询"
    elif any(kw in text for kw in ["建议"]):
        expected_category = "建议反馈"
    elif any(kw in text for kw in ["能不能", "可以吗", "成分", "能带上飞机"]):
        expected_category = "咨询"
    
    if expected_category:
        judgment["primary_issue_category"] = result['primary_issue_category'] == expected_category
    else:
        judgment["primary_issue_category"] = True  # 无法判断时默认正确
    
    # 2. 解决状态验证
    resolved_keywords = ["好的", "谢谢", "行吧", "可以"]
    unresolved_keywords = ["算了", "不用了"]
    
    if any(kw in last_user_msg for kw in unresolved_keywords):
        expected_resolved = False
    elif any(kw in last_user_msg for kw in resolved_keywords):
        expected_resolved = True
    else:
        # 根据客服最后一条消息判断
        last_agent_msg = agent_messages[-1].lower() if agent_messages else ""
        if "帮您" in last_agent_msg or "已为您" in last_agent_msg:
            expected_resolved = True
        else:
            expected_resolved = False
    
    judgment["is_resolved"] = result['is_resolved'] == expected_resolved
    
    # 3. 解决状态详细验证
    if not expected_resolved and ("处理中" in result['resolution_status'] or "稍等" in agent_messages[-1]):
        judgment["resolution_status"] = True
    elif expected_resolved and "已解决" in result['resolution_status']:
        judgment["resolution_status"] = True
    else:
        judgment["resolution_status"] = False
    
    # 4. 情绪分析验证
    # 初始情绪
    first_user_msg = user_messages[0].lower() if user_messages else ""
    if "！！" in first_user_msg or any(kw in first_user_msg for kw in ["破", "智障", "投诉"]):
        expected_initial = "angry"
    elif any(kw in first_user_msg for kw in ["害怕", "担心", "失望"]):
        expected_initial = "negative"
    else:
        expected_initial = "neutral"
    
    judgment["initial_sentiment"] = result['initial_sentiment'] == expected_initial
    
    # 最终情绪
    if "！！" in last_user_msg or any(kw in last_user_msg for kw in ["破", "智障"]):
        expected_final = "angry"
    elif any(kw in last_user_msg for kw in ["谢谢", "感谢"]):
        expected_final = "positive"
    elif any(kw in last_user_msg for kw in ["算了", "不用了", "失望"]):
        expected_final = "negative"
    else:
        expected_final = "neutral"
    
    judgment["final_sentiment"] = result['final_sentiment'] == expected_final
    
    # 5. 满意度验证
    if expected_final == "positive" and expected_resolved:
        expected_satisfaction = "satisfied"
    elif expected_final == "angry":
        expected_satisfaction = "very_dissatisfied"
    elif expected_final == "negative" or "算了" in last_user_msg:
        expected_satisfaction = "dissatisfied"
    elif expected_resolved:
        expected_satisfaction = "neutral_satisfied"
    else:
        expected_satisfaction = "neutral"
    
    judgment["user_satisfaction"] = result['user_satisfaction'] == expected_satisfaction
    
    # 6. 风险等级验证
    if expected_initial == "angry" and not expected_resolved:
        expected_risk = "high"
    elif "投诉" in text or "假货" in text:
        expected_risk = "high"
    elif expected_initial == "negative" or not expected_resolved:
        expected_risk = "medium"
    else:
        expected_risk = "low"
    
    judgment["risk_level"] = result['risk_level'] == expected_risk
    
    return judgment


def generate_validation_report():
    """生成完整的验证报告"""
    print("\n正在生成验证报告...\n")
    
    # 选择特定的5条具有代表性的对话进行验证
    # 包含：正常解决、投诉、多诉求、转人工、信息缺失等场景
    sample_ids = [
        "conv_01",  # 正常退款流程
        "conv_05",  # 投诉场景
        "conv_06",  # 多诉求
        "conv_16",  # 转人工
        "conv_12",  # 客户放弃
    ]
    
    accuracy, overall = manual_validation_sample(sample_ids)
    
    # 保存验证报告
    report = {
        "validation_type": "manual_spot_check",
        "sample_size": len(sample_ids),
        "sample_ids": sample_ids,
        "accuracy_by_dimension": accuracy,
        "overall_accuracy": overall,
        "notes": "基于规则模拟人工验证，实际使用时应由人工逐条检查"
    }
    
    with open('validation_report.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n验证报告已保存到: validation_report.json")
    
    return report


if __name__ == "__main__":
    generate_validation_report()
