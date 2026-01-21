"""
回答质量检查器
评估AI回答的质量
"""

import re
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import jieba
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class QualityScore:
    """质量评分"""
    overall: float
    components: Dict[str, float]
    feedback: str

class QualityChecker:
    """回答质量检查器"""
    
    def __init__(self):
        """初始化质量检查器"""
        # 加载中文分词字典
        try:
            jieba.initialize()
        except:
            pass
        
        # 初始化TF-IDF向量化器
        self.vectorizer = TfidfVectorizer(tokenizer=self._tokenize_chinese)
        
        # 低质量回答的关键词
        self.low_quality_indicators = [
            "我不知道", "我不清楚", "我不确定", "无法回答",
            "抱歉", "对不起", "不好意思", "这个问题",
            "暂时", "目前", "可能", "也许", "大概",
            "相关", "方面", "领域", "请参考",
            "由于", "因此", "所以", "但是",
            "需要", "提供", "更多", "信息",
            "可以", "尝试", "搜索", "查询",
        ]
        
        # 高质量回答的特征
        self.high_quality_indicators = [
            "具体", "详细", "准确", "明确",
            "首先", "其次", "然后", "最后",
            "例如", "比如", "举例", "示范",
            "步骤", "方法", "技巧", "建议",
            "原因", "结果", "影响", "意义",
        ]
        
        # 统计信息
        self.stats = {
            "total_checks": 0,
            "avg_quality_score": 0.0,
            "low_quality_count": 0,
            "high_quality_count": 0,
        }
    
    def _tokenize_chinese(self, text: str) -> List[str]:
        """中文分词"""
        if not text or not isinstance(text, str):
            return []
        
        # 使用jieba分词
        try:
            return list(jieba.cut(text))
        except:
            # 回退方案：按字符分割
            return list(text)
    
    async def evaluate(self, question: str, answer: str) -> QualityScore:
        """
        评估回答质量
        
        Args:
            question: 问题文本
            answer: 回答文本
        
        Returns:
            质量评分
        """
        self.stats["total_checks"] += 1
        
        # 计算各个维度的分数
        components = {}
        
        # 1. 相关性分数
        components["relevance"] = self._calculate_relevance(question, answer)
        
        # 2. 完整性分数
        components["completeness"] = self._calculate_completeness(answer)
        
        # 3. 清晰度分数
        components["clarity"] = self._calculate_clarity(answer)
        
        # 4. 信息量分数
        components["informativeness"] = self._calculate_informativeness(answer)
        
        # 5. 置信度分数
        components["confidence"] = self._calculate_confidence(answer)
        
        # 计算总体分数（加权平均）
        weights = {
            "relevance": 0.3,
            "completeness": 0.2,
            "clarity": 0.2,
            "informativeness": 0.2,
            "confidence": 0.1,
        }
        
        overall_score = sum(components[dim] * weights[dim] for dim in components)
        
        # 生成反馈
        feedback = self._generate_feedback(overall_score, components)
        
        # 更新统计
        self.stats["avg_quality_score"] = (
            self.stats["avg_quality_score"] * 0.9 + overall_score * 0.1
        )
        
        if overall_score < 0.5:
            self.stats["low_quality_count"] += 1
        elif overall_score > 0.8:
            self.stats["high_quality_count"] += 1
        
        logger.debug(
            f"质量评估: 问题='{question[:50]}...', "
            f"分数={overall_score:.2f}, "
            f"相关性={components['relevance']:.2f}"
        )
        
        return QualityScore(
            overall=overall_score,
            components=components,
            feedback=feedback
        )
    
    def _calculate_relevance(self, question: str, answer: str) -> float:
        """计算相关性分数"""
        if not question or not answer:
            return 0.0
        
        try:
            # 使用TF-IDF计算余弦相似度
            texts = [question, answer]
            
            # 训练向量化器并转换文本
            tfidf_matrix = self.vectorizer.fit_transform(texts)
            
            # 计算余弦相似度
            similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            
            return float(similarity)
            
        except Exception as e:
            logger.debug(f"TF-IDF相关性计算失败: {e}")
            
            # 回退方案：关键词匹配
            question_words = set(self._tokenize_chinese(question.lower()))
            answer_words = set(self._tokenize_chinese(answer.lower()))
            
            if not question_words:
                return 0.5  # 如果问题为空，返回中等分数
            
            # 计算重叠比例
            overlap = len(question_words & answer_words)
            relevance = min(overlap / len(question_words), 1.0)
            
            return relevance
    
    def _calculate_completeness(self, answer: str) -> float:
        """计算完整性分数"""
        if not answer:
            return 0.0
        
        # 基于长度的分数
        length_score = min(len(answer) / 100, 1.0)  # 100字符为完整
        
        # 基于结构的分数
        structure_indicators = 0
        
        # 检查是否有段落结构
        if "\n\n" in answer or "。" in answer:
            structure_indicators += 1
        
        # 检查是否有列表或编号
        if re.search(r'[1-9]\.|•|·|▪', answer):
            structure_indicators += 1
        
        # 检查是否有连接词
        if any(connector in answer for connector in ["首先", "其次", "然后", "最后", "另外", "此外"]):
            structure_indicators += 1
        
        structure_score = structure_indicators / 3
        
        # 综合分数
        completeness = 0.6 * length_score + 0.4 * structure_score
        
        return completeness
    
    def _calculate_clarity(self, answer: str) -> float:
        """计算清晰度分数"""
        if not answer:
            return 0.0
        
        # 检查模糊词汇
        vague_words = ["可能", "也许", "大概", "似乎", "好像", "或许"]
        vague_count = sum(1 for word in vague_words if word in answer)
        
        # 检查否定词
        negative_words = ["不", "没有", "无", "非", "未"]
        negative_count = sum(1 for word in negative_words if word in answer)
        
        # 检查句子长度（过长的句子可能不清晰）
        sentences = re.split(r'[。！？；]', answer)
        avg_sentence_length = sum(len(s) for s in sentences) / max(len(sentences), 1)
        
        # 计算分数
        vague_penalty = max(0, 1.0 - vague_count * 0.1)
        negative_penalty = max(0, 1.0 - negative_count * 0.05)
        length_penalty = 1.0 if avg_sentence_length < 50 else 0.8
        
        clarity = vague_penalty * negative_penalty * length_penalty
        
        return clarity
    
    def _calculate_informativeness(self, answer: str) -> float:
        """计算信息量分数"""
        if not answer:
            return 0.0
        
        # 计算名词密度（信息载体）
        words = self._tokenize_chinese(answer)
        
        # 简单的名词识别（基于常见后缀）
        noun_suffixes = ["性", "度", "力", "学", "家", "者", "员", "师"]
        noun_count = sum(1 for word in words if any(word.endswith(suffix) for suffix in noun_suffixes))
        
        # 计算数字和事实
        number_count = len(re.findall(r'\d+', answer))
        fact_indicators = len(re.findall(r'是|为|有|包括|包含', answer))
        
        # 计算信息密度
        if len(words) > 0:
            info_density = (noun_count + number_count + fact_indicators) / len(words)
        else:
            info_density = 0
        
        # 转换为分数
        informativeness = min(info_density * 10, 1.0)
        
        return informativeness
    
    def _calculate_confidence(self, answer: str) -> float:
        """计算置信度分数"""
        if not answer:
            return 0.0
        
        # 检查低置信度词汇
        low_confidence_count = sum(1 for indicator in self.low_quality_indicators 
                                  if indicator in answer)
        
        # 检查高置信度词汇
        high_confidence_count = sum(1 for indicator in self.high_quality_indicators 
                                   if indicator in answer)
        
        # 计算分数
        if low_confidence_count + high_confidence_count > 0:
            confidence = high_confidence_count / (low_confidence_count + high_confidence_count + 1)
        else:
            confidence = 0.7  # 默认中等置信度
        
        # 检查是否有明确结论
        if "。" in answer and "总之" not in answer and "综上所述" not in answer:
            # 有完整的句子但没有总结性词汇，可能是直接回答
            confidence = min(confidence + 0.1, 1.0)
        
        return confidence
    
    def _generate_feedback(self, overall_score: float, components: Dict[str, float]) -> str:
        """生成反馈信息"""
        if overall_score >= 0.8:
            return "回答质量很高，信息完整且相关"
        elif overall_score >= 0.6:
            return "回答质量良好，但某些方面可以改进"
        elif overall_score >= 0.4:
            return "回答质量一般，建议提供更详细的信息"
        else:
            # 找出最需要改进的方面
            worst_component = min(components.items(), key=lambda x: x[1])
            component_name = {
                "relevance": "相关性",
                "completeness": "完整性",
                "clarity": "清晰度",
                "informativeness": "信息量",
                "confidence": "置信度",
            }.get(worst_component[0], worst_component[0])
            
            return f"回答质量较低，建议改进{component_name}"
    
    async def compare_answers(self, answers: List[Tuple[str, str]]) -> Dict[str, Any]:
        """
        比较多个回答的质量
        
        Args:
            answers: [(answer_id, answer_text), ...]
        
        Returns:
            比较结果
        """
        results = {}
        
        for answer_id, answer_text in answers:
            # 使用虚拟问题进行评估（因为没有具体问题）
            score = await self.evaluate("评估问题", answer_text)
            
            results[answer_id] = {
                "text": answer_text,
                "score": score.overall,
                "components": score.components,
                "feedback": score.feedback
            }
        
        # 排序（从高到低）
        sorted_results = sorted(results.items(), key=lambda x: x[1]["score"], reverse=True)
        
        return {
            "results": dict(sorted_results),
            "best_answer": sorted_results[0][0] if sorted_results else None,
            "best_score": sorted_results[0][1]["score"] if sorted_results else 0.0,
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算质量分布
        if stats["total_checks"] > 0:
            stats["low_quality_ratio"] = stats["low_quality_count"] / stats["total_checks"]
            stats["high_quality_ratio"] = stats["high_quality_count"] / stats["total_checks"]
            stats["medium_quality_ratio"] = 1.0 - stats["low_quality_ratio"] - stats["high_quality_ratio"]
        else:
            stats["low_quality_ratio"] = 0.0
            stats["high_quality_ratio"] = 0.0
            stats["medium_quality_ratio"] = 0.0
        
        return stats
    
    def reset_statistics(self):
        """重置统计信息"""
        self.stats = {
            "total_checks": 0,
            "avg_quality_score": 0.0,
            "low_quality_count": 0,
            "high_quality_count": 0,
        }