#!/usr/bin/env python3
"""
LLM服务封装模块 - 支持多种LLM服务
"""

import os
import json
import time
import requests
from typing import Dict, List, Optional, Any


class LLMService:
    """LLM服务封装类"""
    
    def __init__(self, settings: Dict):
        self.settings = settings
        self.service_type = settings.get('llmService', 'openai')
        self.api_key = settings.get('apiKey', '')
        self.model_name = settings.get('modelName', 'gpt-4o-mini')
        self.base_url = settings.get('baseUrl', '')
        self.max_retries = 3
        self.retry_delay = 5
        
    def _build_headers(self) -> Dict[str, str]:
        """构建请求头"""
        headers = {
            'Content-Type': 'application/json',
        }
        
        if self.service_type == 'openai':
            headers['Authorization'] = f'Bearer {self.api_key}'
        elif self.service_type == 'custom':
            if self.api_key:
                headers['Authorization'] = f'Bearer {self.api_key}'
        
        return headers
    
    def _build_url(self) -> str:
        """构建API URL"""
        if self.service_type == 'openai':
            return 'https://api.openai.com/v1/chat/completions'
        elif self.service_type == 'custom' and self.base_url:
            # 确保URL包含正确的端点
            base_url = self.base_url.rstrip('/')
            if not base_url.endswith('/chat/completions'):
                if base_url.endswith('/v1'):
                    base_url += '/chat/completions'
                else:
                    base_url += '/v1/chat/completions'
            return base_url
        else:
            raise ValueError("未配置有效的LLM服务")
    
    def _call_api(self, messages: List[Dict[str, str]]) -> Optional[str]:
        """调用LLM API"""
        url = self._build_url()
        headers = self._build_headers()
        
        payload = {
            'model': self.model_name,
            'messages': messages,
            'temperature': 0.1,
            'max_tokens': 4000,
            'response_format': {'type': 'json_object'}
        }
        
        print(f"LLM API调用配置:")
        print(f"  服务类型: {self.service_type}")
        print(f"  URL: {url}")
        print(f"  模型: {self.model_name}")
        print(f"  API密钥: {self.api_key[:10]}..." if self.api_key else "  API密钥: 未设置")
        
        for attempt in range(self.max_retries):
            try:
                print(f"LLM API请求 (尝试 {attempt+1}/{self.max_retries})...")
                response = requests.post(url, headers=headers, json=payload, timeout=120)
                
                print(f"LLM API响应状态码: {response.status_code}")
                print(f"LLM API响应头: {dict(response.headers)}")
                
                response.raise_for_status()
                
                result = response.json()
                print(f"LLM API响应内容: {result}")
                
                if 'choices' in result and len(result['choices']) > 0:
                    return result['choices'][0]['message']['content']
                else:
                    print(f"LLM API响应格式错误: 缺少choices字段")
                
            except requests.exceptions.RequestException as e:
                print(f"LLM API调用失败 ({attempt+1}/{self.max_retries}): {str(e)}")
                import traceback
                traceback.print_exc()
                
                if attempt < self.max_retries - 1:
                    delay = self.retry_delay * (attempt + 1)
                    print(f"等待 {delay} 秒后重试...")
                    time.sleep(delay)
                    continue
                else:
                    print(f"所有重试都失败，返回None")
                    return None
        
        return None
    
    def extract_entities(self, text: str) -> Dict[str, Any]:
        """
        从文本中提取实体
        返回格式:
        {
            "characters": [{"name": "...", "alias": "...", "gender": "...", "description": "..."}],
            "locations": [{"name": "...", "alias": "...", "type": "...", "description": "..."}],
            "sects": [{"name": "...", "location": "...", "description": "..."}],
            "cultivation_methods": [{"name": "...", "type": "...", "description": "..."}],
            "items": [{"name": "...", "type": "...", "description": "..."}],
            "events": [{"name": "...", "location": "...", "description": "..."}]
        }
        
        注意：如果LLM服务未配置或调用失败，会抛出异常
        """
        prompt = f"""
你是一位专业的仙侠小说数据分析专家。请仔细阅读以下小说章节内容，并提取其中的实体信息。

要求：
1. 识别并分类所有出现的实体
2. 每个实体提供尽可能详细的属性信息
3. 确保不遗漏重要实体
4. 严格按照JSON格式输出，不要任何markdown标记或额外解释
5. 每个实体都要有name字段，其他字段可选但推荐填写

实体分类及字段说明：
- characters: 人物角色
  - name: 姓名（必填）
  - alias: 别名/昵称
  - gender: 性别
  - age: 年龄（如果有提到）
  - personality: 性格特点
  - description: 简要描述
  
- locations: 地点场所
  - name: 名称（必填）
  - alias: 别名
  - type: 类型（城市、山脉、门派、洞穴等）
  - description: 简要描述
  
- sects: 门派势力
  - name: 名称（必填）
  - location: 地理位置
  - description: 简要描述
  
- cultivation_methods: 功法秘籍
  - name: 名称（必填）
  - type: 类型（攻击、防御、辅助等）
  - description: 简要描述
  
- items: 物品道具
  - name: 名称（必填）
  - type: 类型（武器、防具、丹药、材料等）
  - description: 简要描述
  
- events: 重要事件
  - name: 名称（必填）
  - location: 发生地点
  - participants: 参与者（角色名列表）
  - description: 简要描述

章节内容：
{text}

请只输出纯JSON格式：
"""
        
        messages = [
            {'role': 'system', 'content': '你是一位专业的小说数据分析师，擅长从文本中提取结构化信息。请严格输出JSON格式，不要任何markdown标记或额外解释。'},
            {'role': 'user', 'content': prompt.strip()}
        ]
        
        result = self._call_api(messages)
        
        if result:
            print(f"LLM原始响应: {repr(result)}")
            try:
                parsed = self._parse_json_fallback(result)
                print(f"解析结果: {parsed}")
                return parsed
            except Exception as e:
                print(f"JSON解析异常: {e}")
                import traceback
                traceback.print_exc()
                raise ValueError(f"LLM响应解析失败：无法解析JSON格式 - {str(e)}")
        
        raise ValueError("LLM API调用失败：服务不可用或返回空响应")
    
    def extract_relationships(self, text: str, entities: List[Dict]) -> List[Dict]:
        """
        从文本中提取实体关系
        返回格式:
        [
            {"source": "韩立", "target": "厉飞雨", "relation": "朋友"},
            ...
        ]
        
        注意：如果LLM服务调用失败，会抛出异常
        """
        entities_list = json.dumps(entities, ensure_ascii=False)
        
        prompt = f"""
你是一位专业的仙侠小说关系分析专家。请分析以下小说章节内容，识别实体之间的关系。

已知实体列表：
{entities_list}

章节内容：
{text}

请识别实体之间的关系类型：
- 师徒关系（如：A是B的师父）
- 朋友关系（如：A和B是朋友）
- 敌对关系（如：A和B是敌人）
- 同门关系（如：A和B同属一个门派）
- 血缘关系（如：A是B的亲人）
- 从属关系（如：A是B的下属）
- 合作关系（如：A和B合作完成某事）
- 竞争关系（如：A和B竞争某个目标）

请严格输出纯JSON数组格式，不要任何markdown标记或额外解释：
"""
        
        messages = [
            {'role': 'system', 'content': '你是一位专业的关系分析专家，擅长识别文本中实体之间的关系。请严格输出JSON格式，不要任何markdown标记或额外解释。'},
            {'role': 'user', 'content': prompt.strip()}
        ]
        
        result = self._call_api(messages)
        
        if result:
            print(f"LLM关系原始响应: {repr(result)}")
            try:
                # 为关系提取创建专用的解析方法
                parsed = self._parse_relationships_fallback(result)
                print(f"关系解析结果: {parsed}")
                return parsed
            except Exception as e:
                print(f"关系JSON解析异常: {e}")
                import traceback
                traceback.print_exc()
                raise ValueError(f"LLM响应解析失败：无法解析JSON格式 - {str(e)}")
        
        raise ValueError("LLM API调用失败：服务不可用或返回空响应")
    
    def _parse_relationships_fallback(self, text: str) -> List[Dict]:
        """解析关系提取的非标准JSON响应"""
        import re
        
        text = text.strip()
        original_text = text
        
        # 策略0：先尝试去除所有markdown代码块标记和think标签
        # 去除 <think>...</think> 标签
        text = re.sub(r'<think>[\s\S]*?</think>', '', text, flags=re.IGNORECASE)
        # 去除 ```json 和 ``` 标记
        text = re.sub(r'```[\s\S]*?\n', '', text)
        text = re.sub(r'```', '', text)
        
        # 策略1：查找第一个[到最后一个]之间的内容
        candidate = None
        try:
            start = text.find('[')
            end = text.rfind(']') + 1
            if start != -1 and end != -1:
                candidate = text[start:end]
                parsed = json.loads(candidate)
                if isinstance(parsed, list):
                    # 转换字段名 entity1/entity2 -> source/target
                    converted = []
                    for item in parsed:
                        if isinstance(item, dict):
                            conv_item = {}
                            conv_item['source'] = item.get('entity1') or item.get('source') or item.get('entityA')
                            conv_item['target'] = item.get('entity2') or item.get('target') or item.get('entityB')
                            conv_item['relation'] = item.get('relation') or item.get('relationship') or item.get('type') or ''
                            conv_item['strength'] = item.get('strength') or 50
                            conv_item['description'] = item.get('description') or ''
                            converted.append(conv_item)
                        else:
                            converted.append(item)
                    return converted
        except Exception as e:
            print(f"关系解析策略1失败: {e}")
        
        # 策略2：如果策略1失败，尝试更宽松的解析
        try:
            # 尝试直接解析整个文本
            parsed = json.loads(text)
            if isinstance(parsed, list):
                converted = []
                for item in parsed:
                    if isinstance(item, dict):
                        conv_item = {}
                        conv_item['source'] = item.get('entity1') or item.get('source') or item.get('entityA')
                        conv_item['target'] = item.get('entity2') or item.get('target') or item.get('entityB')
                        conv_item['relation'] = item.get('relation') or item.get('relationship') or item.get('type') or ''
                        conv_item['strength'] = item.get('strength') or 50
                        conv_item['description'] = item.get('description') or ''
                        converted.append(conv_item)
                    else:
                        converted.append(item)
                return converted
        except Exception as e:
            print(f"关系解析策略2失败: {e}")
        
        # 如果都失败，返回空数组
        print(f"所有关系JSON解析策略失败，原始文本前500字符: {original_text[:500]}")
        return []
    
    def _parse_json_fallback(self, text: str) -> Dict:
        """解析各种非标准JSON响应的增强备用方法"""
        import re
        
        # 清理文本
        text = text.strip()
        original_text = text
        
        # 策略0：先尝试去除所有markdown代码块标记和think标签
        # 去除 <think>...</think> 标签
        text = re.sub(r'<think>[\s\S]*?</think>', '', text, flags=re.IGNORECASE)
        # 去除 ```json 和 ``` 标记
        text = re.sub(r'```[\s\S]*?\n', '', text)
        text = re.sub(r'```', '', text)
        
        # 尝试直接解析
        try:
            return json.loads(text)
        except:
            pass
        
        # 策略1：查找第一个{到最后一个}之间的内容
        try:
            start = text.find('{')
            end = text.rfind('}') + 1
            if start != -1 and end != -1:
                candidate = text[start:end]
                return json.loads(candidate)
        except:
            pass
        
        # 策略2：尝试修复常见JSON错误
        try:
            start = text.find('{')
            end = text.rfind('}') + 1
            if start != -1 and end != -1:
                candidate = text[start:end]
                # 修复未闭合的引号
                candidate = re.sub(r':\s*([^\s,}\]]+?)(?=[,}\]])', r':"\1"', candidate)
                # 修复单引号为双引号
                candidate = candidate.replace("'", '"')
                return json.loads(candidate)
        except Exception as e:
            print(f"JSON解析策略2失败: {e}")
        
        # 如果所有策略都失败，尝试构建一个基础结构
        print(f"所有JSON解析策略失败，原始文本前500字符: {original_text[:500]}")
        return {
            "characters": [],
            "locations": [],
            "sects": [],
            "cultivation_methods": [],
            "items": [],
            "events": []
        }
    
    def is_configured(self) -> bool:
        """检查是否已配置LLM服务"""
        if not self.api_key:
            return False
        if self.service_type == 'custom' and not self.base_url:
            return False
        return True


class TokenCounter:
    """Token计数工具"""
    
    @staticmethod
    def count_tokens(text: str) -> int:
        """估算文本的token数量（粗略估算：1 token ≈ 4 字符）"""
        return len(text) // 4
    
    @staticmethod
    def split_by_tokens(text: str, max_tokens: int = 3000, overlap: int = 200) -> List[str]:
        """
        将文本按token限制切分
        :param text: 原始文本
        :param max_tokens: 每段最大token数
        :param overlap: 段落重叠字符数
        :return: 切分后的文本片段列表
        """
        max_chars = max_tokens * 4
        overlap_chars = overlap * 4
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = min(start + max_chars, len(text))
            
            if end < len(text):
                # 在句子边界处切分
                punctuation = ['。', '！', '？', '；', '，', '\n', ' ']
                for p in punctuation:
                    pos = text.rfind(p, start + max_chars // 2, end)
                    if pos != -1:
                        end = pos + 1
                        break
            
            chunk = text[start:end]
            chunks.append(chunk)
            
            if end >= len(text):
                break
            
            # 计算下一段的起始位置（保留重叠部分）
            start = end - overlap_chars
            if start < 0:
                start = 0
        
        return chunks
