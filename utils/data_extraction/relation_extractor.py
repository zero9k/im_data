#!/usr/bin/env python3
"""
关系提取器 - 使用规则匹配提取实体关系
"""

import re


class RelationExtractor:
    """关系提取器"""
    
    def __init__(self):
        # 关系模式
        self.relation_patterns = [
            # 师徒关系
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:拜|认)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:为师|为师尊|为师父)', '师徒'),
            (r'([\u4e00-\u9fa5]{2,4})(?:是|乃)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:之徒|的徒弟|的弟子)', '师徒'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:收|收徒)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:为徒|为弟子)', '师徒'),
            
            # 朋友关系
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和|跟)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:是朋友|结为好友|成为知己)', '朋友'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:交好|相交莫逆|称兄道弟)', '朋友'),
            
            # 敌对关系
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和|跟)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:为敌|敌对|势不两立)', '敌对'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:追杀|追杀|仇视)([\u4e00-\u9fa5]{2,4})', '敌对'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:开战|宣战|反目)', '敌对'),
            
            # 同门关系
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:同门|同派|同宗)', '同门'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:师出同门|同出一门)', '同门'),
            
            # 血缘关系
            (r'([\u4e00-\u9fa5]{2,4})(?:是|乃)([\u4e00-\u9fa5]{2,4})(?:之子|之女|之父|之母|之兄|之弟|之姐|之妹)', '血缘'),
            (r'([\u4e00-\u9fa5]{2,4})(?:与|和)([\u4e00-\u9fa5]{2,4})(?:是兄弟|是姐妹|是兄妹|是姐弟)', '血缘'),
            
            # 从属关系
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:是|乃)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:手下|下属|仆人|侍卫)', '从属'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:统领|统帅|领导)([\u4e00-\u9fa5]{2,4})', '从属'),
            
            # 合作关系
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:合作|联手|结盟)', '合作'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:共同|一起|联手)', '合作'),
            
            # 竞争关系
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:与|和)([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:竞争|争夺|比试)', '竞争'),
            (r'([\u4e00-\u9fa5]{2,4})[\u4e00-\u9fa5]{0,4}(?:挑战|对决)([\u4e00-\u9fa5]{2,4})', '竞争')
        ]
    
    def extract_relationships(self, text, entities):
        """提取实体之间的关系"""
        relationships = []
        entity_names = [e.get('name', '') for e in entities if e.get('name')]
        
        for pattern, relation_type in self.relation_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                if len(match) >= 2 and match[0] and match[1]:
                    source, target = match[0], match[1]
                    # 验证是否为已知实体
                    if source in entity_names and target in entity_names:
                        relationships.append({
                            'source': source,
                            'target': target,
                            'relation': relation_type,
                            'source': 'pattern'
                        })
        
        return relationships
