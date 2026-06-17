"""
客服对话信息提取工具
从原始对话JSON中提取结构化信息，用于客服主管周报分析
"""

import json
from typing import Dict, List, Any


class ConversationExtractor:
    """对话信息提取器"""
    
    def __init__(self, use_mock=True):
        """
        初始化提取器
        
        Args:
            use_mock: 是否使用mock模式（True=模拟LLM返回，False=调用真实API）
        """
        self.use_mock = use_mock
    
    def extract_all(self, conversations: List[Dict]) -> List[Dict]:
        """
        批量提取所有对话的结构化信息
        
        Args:
            conversations: 原始对话列表
            
        Returns:
            提取后的结构化数据列表
        """
        results = []
        for conv in conversations:
            result = self.extract_single(conv)
            results.append(result)
        return results
    
    def extract_single(self, conversation: Dict) -> Dict:
        """
        提取单条对话的结构化信息
        
        Args:
            conversation: 单条对话数据
            
        Returns:
            提取后的结构化数据
        """
        if self.use_mock:
            return self._mock_extract(conversation)
        else:
            return self._llm_extract(conversation)
    
    def _mock_extract(self, conversation: Dict) -> Dict:
        """
        Mock模式：基于规则和分析模拟LLM返回结果
        实际项目中应替换为真实的LLM API调用
        """
        conv_id = conversation.get("id", "")
        channel = conversation.get("channel", "")
        agent = conversation.get("agent", "")
        turns = conversation.get("turns", [])
        
        # 分析对话内容
        analysis = self._analyze_conversation(turns)
        
        # 构建提取结果
        result = {
            "conversation_id": conv_id,
            "channel": channel,
            "agent": agent,
            
            # 问题分类
            "primary_issue_category": analysis["primary_category"],
            "secondary_issue_category": analysis.get("secondary_category"),
            "issue_summary": analysis["summary"],
            "has_multiple_issues": analysis["multiple_issues"],
            
            # 解决状态
            "is_resolved": analysis["resolved"],
            "resolution_status": analysis["resolution_status"],
            "resolution_method": analysis.get("resolution_method"),
            "requires_followup": analysis["requires_followup"],
            
            # 用户体验
            "initial_sentiment": analysis["initial_sentiment"],
            "final_sentiment": analysis["final_sentiment"],
            "sentiment_change": analysis["sentiment_change"],
            "user_satisfaction": analysis.get("satisfaction_level"),
            
            # 效率指标
            "turn_count": len(turns),
            "complexity_level": analysis["complexity"],
            "information_completeness": analysis["info_completeness"],
            
            # 业务洞察
            "risk_level": analysis["risk_level"],
            "escalation_needed": analysis["escalation"],
            "key_entities": analysis.get("entities", []),
            
            # 特殊标记
            "special_cases": analysis.get("special_cases", []),
            
            # 置信度
            "extraction_confidence": analysis.get("confidence", 0.85)
        }
        
        return result
    
    def _analyze_conversation(self, turns: List[Dict]) -> Dict:
        """
        分析对话内容，提取关键信息
        
        Args:
            turns: 对话轮次列表
            
        Returns:
            分析结果字典
        """
        if not turns:
            return self._empty_analysis()
        
        # 获取用户和客服的消息
        user_messages = [t["content"] for t in turns if t["role"] == "user"]
        agent_messages = [t["content"] for t in turns if t["role"] == "agent"]
        
        # 合并所有文本用于分析
        all_text = " ".join(user_messages + agent_messages)
        
        # 1. 问题分类
        primary_category = self._classify_issue(user_messages)
        secondary_category = self._detect_secondary_issue(user_messages)
        
        # 2. 问题摘要
        summary = self._generate_summary(user_messages, primary_category)
        
        # 3. 多诉求检测
        multiple_issues = self._check_multiple_issues(user_messages)
        
        # 4. 解决状态
        resolved, resolution_status, resolution_method = self._assess_resolution(
            turns, user_messages, agent_messages
        )
        
        # 5. 情绪分析
        initial_sentiment = self._analyze_sentiment(user_messages[0] if user_messages else "")
        final_sentiment = self._analyze_sentiment(user_messages[-1] if user_messages else "")
        sentiment_change = self._calculate_sentiment_change(initial_sentiment, final_sentiment)
        
        # 6. 满意度评估
        satisfaction = self._estimate_satisfaction(turns, final_sentiment, resolved)
        
        # 7. 复杂度评估
        complexity = self._assess_complexity(turns, multiple_issues)
        
        # 8. 信息完整性
        info_completeness = self._check_info_completeness(turns)
        
        # 9. 是否需要跟进
        requires_followup = self._check_followup_needed(resolution_status, turns)
        
        # 10. 风险等级
        risk_level = self._assess_risk(user_messages, initial_sentiment, resolved)
        
        # 11. 是否需要升级
        escalation = self._check_escalation(turns, agent_messages)
        
        # 12. 关键实体提取
        entities = self._extract_entities(all_text)
        
        # 13. 特殊情况标记
        special_cases = self._detect_special_cases(turns, user_messages)
        
        # 14. 置信度
        confidence = self._calculate_confidence(turns, info_completeness)
        
        return {
            "primary_category": primary_category,
            "secondary_category": secondary_category,
            "summary": summary,
            "multiple_issues": multiple_issues,
            "resolved": resolved,
            "resolution_status": resolution_status,
            "resolution_method": resolution_method,
            "initial_sentiment": initial_sentiment,
            "final_sentiment": final_sentiment,
            "sentiment_change": sentiment_change,
            "satisfaction_level": satisfaction,
            "complexity": complexity,
            "info_completeness": info_completeness,
            "requires_followup": requires_followup,
            "risk_level": risk_level,
            "escalation": escalation,
            "entities": entities,
            "special_cases": special_cases,
            "confidence": confidence
        }
    
    def _classify_issue(self, user_messages: List[str]) -> str:
        """主要问题分类"""
        text = " ".join(user_messages).lower()
        
        categories = {
            "退款/退货": ["退款", "退货", "退钱", "退回", "不要了"],
            "换货": ["换货", "换尺码", "换颜色", "更换"],
            "物流问题": ["快递", "物流", "配送", "签收", "派送", "取件"],
            "商品质量": ["坏了", "碎的", "故障", "质量问题", "不工作", "没声音"],
            "优惠券/促销": ["优惠券", "折扣", "促销", "满减"],
            "账号安全": ["登录", "密码", "异地", "账号", "安全"],
            "投诉": ["投诉", "破服务", "智障", "浪费"],
            "咨询": ["能不能", "可以吗", "请问", "想知道", "成分"],
            "订单取消": ["取消", "买错了"],
            "补货咨询": ["补货", "什么时候有", "没货"],
            "建议反馈": ["建议", "能不能加个功能", "简化"],
            "其他": []
        }
        
        for category, keywords in categories.items():
            if any(kw in text for kw in keywords):
                return category
        
        return "其他"
    
    def _detect_secondary_issue(self, user_messages: List[str]) -> str:
        """检测次要问题（如果有）"""
        # 简化实现：检查是否有明显的话题切换
        if len(user_messages) >= 3:
            first_topic = self._classify_issue([user_messages[0]])
            last_topic = self._classify_issue([user_messages[-1]])
            if first_topic != last_topic and last_topic != "其他":
                return last_topic
        return None
    
    def _generate_summary(self, user_messages: List[str], category: str) -> str:
        """生成问题摘要"""
        if not user_messages:
            return "无内容"
        
        # 提取第一条用户消息作为基础
        first_msg = user_messages[0][:50]  # 限制长度
        
        # 根据类别优化摘要
        summaries = {
            "退款/退货": f"用户申请{category}",
            "换货": f"用户要求{category}",
            "物流问题": f"用户反馈{category}",
            "商品质量": f"用户反映{category}",
            "投诉": f"用户{category}",
        }
        
        return summaries.get(category, f"用户咨询：{first_msg}")
    
    def _check_multiple_issues(self, user_messages: List[str]) -> bool:
        """检查是否存在多个诉求"""
        issue_indicators = 0
        for msg in user_messages:
            if any(word in msg for word in ["还有", "另外", "对了", "还有一个"]):
                issue_indicators += 1
        return issue_indicators > 0 or len(user_messages) > 4
    
    def _assess_resolution(self, turns, user_messages, agent_messages) -> tuple:
        """评估解决状态"""
        if not turns:
            return False, "未处理", None
        
        last_user_msg = user_messages[-1].lower() if user_messages else ""
        last_agent_msg = agent_messages[-1].lower() if agent_messages else ""
        
        # 已解决的标志
        resolved_keywords = ["好的", "谢谢", "行吧", "可以", "明白了", "知道了"]
        unresolved_keywords = ["算了", "不用了", "投诉", "转人工", "没解决"]
        
        if any(kw in last_user_msg for kw in resolved_keywords):
            if "退款" in last_agent_msg or "处理" in last_agent_msg or "发" in last_agent_msg:
                return True, "已解决", self._extract_resolution_method(agent_messages)
            elif "抱歉" in last_agent_msg and len(turns) < 4:
                return False, "未解决-客户放弃", None
        
        if any(kw in last_user_msg for kw in unresolved_keywords):
            if "转人工" in " ".join(user_messages):
                return False, "已转人工", None
            return False, "未解决-客户放弃", None
        
        # 进行中
        if "稍等" in last_agent_msg or "帮您查" in last_agent_msg:
            return False, "处理中", None
        
        # 默认判断
        if len(agent_messages) > 0 and ("帮您" in last_agent_msg or "已为您" in last_agent_msg):
            return True, "已解决", self._extract_resolution_method(agent_messages)
        
        return False, "待确认", None
    
    def _extract_resolution_method(self, agent_messages: List[str]) -> str:
        """提取解决方法"""
        methods = []
        for msg in agent_messages:
            if "退款" in msg:
                methods.append("退款")
            if "补发" in msg or "换新" in msg:
                methods.append("补发/换新")
            if "优惠券" in msg:
                methods.append("补偿优惠券")
            if "退货" in msg:
                methods.append("退货")
            if "改址" in msg:
                methods.append("修改地址")
            if "取消" in msg:
                methods.append("取消订单")
        
        return "、".join(methods) if methods else "客服解答"
    
    def _analyze_sentiment(self, text: str) -> str:
        """分析单条消息的情绪"""
        if not text:
            return "neutral"
        
        negative_words = ["！！", "破", "智障", "浪费", "害怕", "失望", "烦", "生气", "不满"]
        positive_words = ["谢谢", "感谢", "好的", "满意"]
        
        neg_count = sum(1 for w in negative_words if w in text)
        pos_count = sum(1 for w in positive_words if w in text)
        
        if neg_count >= 2 or ("投诉" in text and "！！" in text):
            return "angry"
        elif neg_count == 1:
            return "negative"
        elif pos_count > 0 and neg_count == 0:
            return "positive"
        else:
            return "neutral"
    
    def _calculate_sentiment_change(self, initial: str, final: str) -> str:
        """计算情绪变化"""
        sentiment_scores = {"angry": -2, "negative": -1, "neutral": 0, "positive": 1}
        
        score_change = sentiment_scores.get(final, 0) - sentiment_scores.get(initial, 0)
        
        if score_change > 0:
            return "improved"
        elif score_change < 0:
            return "worsened"
        else:
            return "stable"
    
    def _estimate_satisfaction(self, turns, final_sentiment, resolved) -> str:
        """估算用户满意度"""
        if not turns:
            return "unknown"
        
        last_msg = turns[-1]["content"].lower()
        
        if final_sentiment == "positive" and resolved:
            return "satisfied"
        elif final_sentiment == "angry":
            return "very_dissatisfied"
        elif final_sentiment == "negative":
            return "dissatisfied"
        elif "算了" in last_msg or "不用了" in last_msg:
            return "dissatisfied"
        elif resolved:
            return "neutral_satisfied"
        else:
            return "neutral"
    
    def _assess_complexity(self, turns, multiple_issues) -> str:
        """评估对话复杂度"""
        turn_count = len(turns)
        
        if multiple_issues or turn_count > 8:
            return "high"
        elif turn_count > 5:
            return "medium"
        else:
            return "low"
    
    def _check_info_completeness(self, turns) -> str:
        """检查信息完整性"""
        user_msgs = [t["content"] for t in turns if t["role"] == "user"]
        agent_msgs = [t["content"] for t in turns if t["role"] == "agent"]
        
        # 检查是否有信息缺失的情况
        has_missing = False
        for msg in agent_msgs:
            if "请问" in msg and ("订单号" in msg or "手机号" in msg or "具体" in msg):
                has_missing = True
        
        # 检查用户是否提供了所需信息
        if has_missing:
            provided_info = any(msg for msg in user_msgs if any(
                kw in msg for kw in ["DD", "138", "139", "订单", "号是"]
            ))
            if not provided_info:
                return "incomplete"
        
        return "complete"
    
    def _check_followup_needed(self, resolution_status, turns) -> bool:
        """检查是否需要后续跟进"""
        if resolution_status in ["处理中", "已转人工"]:
            return True
        
        # 检查是否有承诺后续操作
        agent_msgs = " ".join([t["content"] for t in turns if t["role"] == "agent"])
        if "24小时" in agent_msgs or "通知您" in agent_msgs or "反馈" in agent_msgs:
            return True
        
        return False
    
    def _assess_risk(self, user_messages, initial_sentiment, resolved) -> str:
        """评估风险等级"""
        text = " ".join(user_messages)
        
        if initial_sentiment == "angry" and not resolved:
            return "high"
        elif "投诉" in text or "假货" in text:
            return "high"
        elif initial_sentiment == "negative":
            return "medium"
        elif not resolved:
            return "medium"
        else:
            return "low"
    
    def _check_escalation(self, turns, agent_messages) -> bool:
        """检查是否需要升级处理"""
        text = " ".join([t["content"] for t in turns])
        
        if "转人工" in text or "主管" in text or "上级" in text:
            return True
        
        # 检查是否有重复问题未解决
        angry_count = sum(1 for t in turns if t["role"] == "user" and 
                         self._analyze_sentiment(t["content"]) == "angry")
        if angry_count >= 2:
            return True
        
        return False
    
    def _extract_entities(self, text: str) -> List[str]:
        """提取关键实体"""
        entities = []
        
        # 订单号
        import re
        order_ids = re.findall(r'DD\d+-\d+', text)
        entities.extend(order_ids)
        
        # 手机号
        phones = re.findall(r'1\d{3}x{4}\d{4}', text)
        entities.extend(phones)
        
        # 金额
        amounts = re.findall(r'\d+元', text)
        entities.extend(amounts[:3])  # 最多3个
        
        return entities[:5]  # 最多5个实体
    
    def _detect_special_cases(self, turns, user_messages) -> List[str]:
        """检测特殊情况"""
        cases = []
        
        text = " ".join([t["content"] for t in turns])
        
        if "转人工" in text:
            cases.append("transfer_to_human")
        
        if len(user_messages) == 1 and len(turns) <= 3:
            cases.append("minimal_interaction")
        
        if any("算了" in msg or "不用了" in msg for msg in user_messages):
            cases.append("customer_gave_up")
        
        if any("建议" in msg for msg in user_messages):
            cases.append("feedback_provided")
        
        if "图片" in text or "拍照" in text:
            cases.append("image_involved")
        
        return cases
    
    def _calculate_confidence(self, turns, info_completeness) -> float:
        """计算提取置信度"""
        confidence = 0.85
        
        if len(turns) < 3:
            confidence -= 0.1
        
        if info_completeness == "incomplete":
            confidence -= 0.15
        
        return max(confidence, 0.5)
    
    def _empty_analysis(self) -> Dict:
        """空对话的分析结果"""
        return {
            "primary_category": "其他",
            "secondary_category": None,
            "summary": "无有效内容",
            "multiple_issues": False,
            "resolved": False,
            "resolution_status": "未处理",
            "resolution_method": None,
            "initial_sentiment": "neutral",
            "final_sentiment": "neutral",
            "sentiment_change": "stable",
            "satisfaction_level": "unknown",
            "complexity": "low",
            "info_completeness": "incomplete",
            "requires_followup": False,
            "risk_level": "low",
            "escalation": False,
            "entities": [],
            "special_cases": ["empty_conversation"],
            "confidence": 0.5
        }
    
    def _llm_extract(self, conversation: Dict) -> Dict:
        """
        真实LLM API调用（预留接口）
        实际使用时需要配置API密钥和调用逻辑
        """
        # TODO: 实现真实的LLM API调用
        # 例如使用 OpenAI API、文心一言、通义千问等
        raise NotImplementedError("真实LLM API调用尚未实现，请使用mock模式")


def main():
    """主函数：执行批量提取"""
    # 读取原始对话数据
    input_file = "task2_conversations.json"
    output_file = "task2_extracted_results.json"
    
    print(f"正在读取对话数据：{input_file}")
    with open(input_file, 'r', encoding='utf-8') as f:
        conversations = json.load(f)
    
    print(f"共读取 {len(conversations)} 条对话")
    
    # 创建提取器（使用mock模式）
    extractor = ConversationExtractor(use_mock=True)
    
    # 批量提取
    print("开始提取...")
    results = extractor.extract_all(conversations)
    
    # 保存结果
    print(f"保存结果到：{output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"提取完成！共处理 {len(results)} 条对话")
    
    # 打印统计信息
    print_statistics(results)


def print_statistics(results: List[Dict]):
    """打印统计信息"""
    print("\n" + "="*60)
    print("提取结果统计")
    print("="*60)
    
    # 问题分类统计
    categories = {}
    for r in results:
        cat = r["primary_issue_category"]
        categories[cat] = categories.get(cat, 0) + 1
    
    print("\n【问题分类分布】")
    for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
        print(f"  {cat}: {count}条 ({count/len(results)*100:.1f}%)")
    
    # 解决状态统计
    resolved_count = sum(1 for r in results if r["is_resolved"])
    print(f"\n【解决状态】")
    print(f"  已解决: {resolved_count}条 ({resolved_count/len(results)*100:.1f}%)")
    print(f"  未解决: {len(results)-resolved_count}条 ({(len(results)-resolved_count)/len(results)*100:.1f}%)")
    
    # 情绪分布
    sentiments = {}
    for r in results:
        sent = r["final_sentiment"]
        sentiments[sent] = sentiments.get(sent, 0) + 1
    
    print(f"\n【最终情绪分布】")
    for sent, count in sorted(sentiments.items()):
        print(f"  {sent}: {count}条")
    
    # 风险等级
    risks = {}
    for r in results:
        risk = r["risk_level"]
        risks[risk] = risks.get(risk, 0) + 1
    
    print(f"\n【风险等级分布】")
    for risk, count in sorted(risks.items()):
        print(f"  {risk}: {count}条")
    
    print("\n" + "="*60)


if __name__ == "__main__":
    main()
