#!/usr/bin/env python3
"""
文本预处理工具
"""

import re
import chardet


class TextProcessor:
    """文本处理器"""
    
    def __init__(self):
        pass
    
    @staticmethod
    def detect_encoding(filepath):
        """检测文件编码"""
        with open(filepath, 'rb') as f:
            raw_data = f.read(10000)
        
        result = chardet.detect(raw_data)
        return result['encoding'] or 'utf-8'
    
    @staticmethod
    def convert_to_utf8(input_path, output_path=None):
        """
        将文件转换为UTF-8编码
        :param input_path: 输入文件路径
        :param output_path: 输出文件路径，默认为覆盖原文件
        """
        if output_path is None:
            output_path = input_path
        
        # 检测编码
        encoding = TextProcessor.detect_encoding(input_path)
        
        # 读取文件
        with open(input_path, 'r', encoding=encoding, errors='ignore') as f:
            content = f.read()
        
        # 写入UTF-8
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return encoding
    
    @staticmethod
    def clean_text(text):
        """清洗文本"""
        # 去除多余空白
        text = re.sub(r'\s+', ' ', text)
        # 去除特殊字符
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        return text.strip()
    
    @staticmethod
    def split_chapters(text):
        """按章节分割文本"""
        # 支持多种章节格式
        patterns = [
            r'第[一二三四五六七八九十百千零]+章',
            r'第\d+章',
            r'Chapter\s*\d+',
            r'卷[一二三四五六七八九十]+'
        ]
        
        for pattern in patterns:
            chapters = re.split(pattern, text)
            if len(chapters) > 1:
                # 去除空章节
                chapters = [c.strip() for c in chapters if c.strip()]
                return chapters
        
        # 如果没有找到章节标记，按段落分割
        paragraphs = re.split(r'\n\n+', text)
        return [p.strip() for p in paragraphs if p.strip()]
    
    @staticmethod
    def count_tokens(text):
        """估算token数量"""
        return len(text) // 4
    
    @staticmethod
    def split_by_tokens(text, max_tokens=3000, overlap=200):
        """按token限制切分文本"""
        max_chars = max_tokens * 4
        overlap_chars = overlap * 4
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = min(start + max_chars, len(text))
            
            if end < len(text):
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
            
            start = end - overlap_chars
            if start < 0:
                start = 0
        
        return chunks
