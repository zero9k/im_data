#!/usr/bin/env python3
"""
实体提取器 - 使用规则匹配提取小说实体
"""

import re


class EntityExtractor:
    """实体提取器"""
    
    def __init__(self):
        # 常见仙侠小说角色名字模式
        self.character_patterns = [
            r'([\u4e00-\u9fa5]{2,4})(?:道|君|仙|圣|魔|鬼|妖|神|尊|皇|帝|王|公子|小姐|真人|老祖|大师|先生|兄|弟|姐|妹)\b',
            r'(?:韩|李|王|张|刘|陈|杨|赵|黄|周|吴|徐|孙|马|朱|胡|郭|何|林|罗|高|郑|梁|谢|宋|唐|许|邓|冯|韩)([\u4e00-\u9fa5]{1,3})\b',
            r'(?:\u4e00|\u4e8c|\u4e09|\u56db|\u4e94|\u516d|\u4e03|\u516b|\u4e5d|\u5341)(?:师兄|师姐|师弟|师妹|长老|堂主|舵主)\b',
            r'(?:玄|青|紫|白|黑|金|银|玉|雪|月|风|云|雷|火|水|土|山|海)([\u4e00-\u9fa5]{1,2})\b'
        ]
        
        # 地点模式
        self.location_patterns = [
            r'([\u4e00-\u9fa5]{2,6})(?:城|镇|村|庄|山|岭|峰|谷|洞|府|宫|殿|阁|楼|台|寺|庙|观|派|宗|门|教|帮|盟)\b',
            r'(?:东|南|西|北|中|上|下|前|后)([\u4e00-\u9fa5]{1,4})\b',
            r'(?:十万|百万|千万)(?:大山|荒原|沙漠|海域|森林)\b',
            r'(?:灵|玄|青|紫|黑|白)([\u4e00-\u9fa5]{1,3})(?:界|域|境|地)\b'
        ]
        
        # 门派模式
        self.sect_patterns = [
            r'([\u4e00-\u9fa5]{2,6})(?:宗|派|门|教|帮|盟|宫|殿|谷|山)\b',
            r'(?:正道|魔道|妖道|鬼道)([\u4e00-\u9fa5]{2,4})\b',
            r'(?:上古|远古|太古)([\u4e00-\u9fa5]{2,4})(?:宗|派|世家)\b'
        ]
        
        # 功法模式
        self.cultivation_patterns = [
            r'([\u4e00-\u9fa5]{2,8})(?:功|法|诀|经|典|录|篇|章|术)\b',
            r'(?:修炼|修行|功法|心法|武技|神通|秘术|绝学)([\u4e00-\u9fa5]{2,6})\b',
            r'(?:天|地|玄|黄)([\u4e00-\u9fa5]{2,4})(?:功|诀)\b'
        ]
        
        # 物品模式
        self.item_patterns = [
            r'([\u4e00-\u9fa5]{2,6})(?:丹|药|符|器|剑|刀|枪|棍|鞭|弓|杖|印|鼎|炉|珠|玉|石|草|花|果|酒|茶)\b',
            r'(?:上古|远古)([\u4e00-\u9fa5]{2,4})(?:神器|法宝|仙器|魔器)\b',
            r'(?:青|紫|黑|白|金|银)([\u4e00-\u9fa5]{1,3})(?:丹|药|剑|玉)\b'
        ]
        
        # 事件模式
        self.event_patterns = [
            r'(?:参加|进入|离开|到达|返回|出发|前往|遇见|结识|拜师|学艺|修炼|突破|进阶|渡劫|飞升|陨落|死亡|重生)\b',
            r'(?:大战|决斗|比试|切磋|挑战|追杀|逃亡|躲藏|寻找|探索|发现|获得|失去|抢夺|交换)\b',
            r'(?:开启|关闭|封印|解除|破坏|修复|创造|毁灭|拯救|背叛|阴谋|结盟|合作|背叛)\b'
        ]
    
    def extract_entities(self, text):
        """提取所有实体"""
        entities = []
        
        # 提取角色
        characters = self._extract_patterns(text, self.character_patterns)
        for name in characters:
            entities.append({
                'name': name,
                'type': 'character',
                'description': '',
                'source': 'pattern'
            })
        
        # 提取地点
        locations = self._extract_patterns(text, self.location_patterns)
        for name in locations:
            entities.append({
                'name': name,
                'type': 'location',
                'description': '',
                'source': 'pattern'
            })
        
        # 提取门派
        sects = self._extract_patterns(text, self.sect_patterns)
        for name in sects:
            entities.append({
                'name': name,
                'type': 'sect',
                'description': '',
                'source': 'pattern'
            })
        
        # 提取功法
        methods = self._extract_patterns(text, self.cultivation_patterns)
        for name in methods:
            entities.append({
                'name': name,
                'type': 'cultivation_method',
                'description': '',
                'source': 'pattern'
            })
        
        # 提取物品
        items = self._extract_patterns(text, self.item_patterns)
        for name in items:
            entities.append({
                'name': name,
                'type': 'item',
                'description': '',
                'source': 'pattern'
            })
        
        return entities
    
    def extract_events(self, text):
        """提取事件"""
        events = []
        for pattern in self.event_patterns:
            matches = re.findall(pattern, text)
            for event in matches:
                events.append({
                    'name': event,
                    'description': '',
                    'source': 'pattern'
                })
        return events
    
    def _extract_patterns(self, text, patterns):
        """使用模式列表提取实体"""
        results = set()
        for pattern in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                if match and len(match) >= 2:
                    results.add(match)
        return list(results)
