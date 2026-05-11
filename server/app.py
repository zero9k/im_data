#!/usr/bin/env python3
"""
凡人修仙传小说数据结构化系统 - Flask后端
支持三种处理模式：基础模式、LLM模式、混合模式
支持断点续传功能
"""

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import json
import uuid
import threading
import time
from datetime import datetime

app = Flask(__name__)
CORS(app)

# 配置
UPLOAD_FOLDER = 'data/uploads'
PROCESSED_FOLDER = 'data/processed'
CONFIG_FILE = 'config/settings.json'
CHECKPOINT_FOLDER = 'data/checkpoints'

# 确保目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)
os.makedirs('config', exist_ok=True)
os.makedirs(CHECKPOINT_FOLDER, exist_ok=True)

# 全局状态
processing_tasks = {}


class ProcessingTask:
    """处理任务 - 支持断点续传"""
    def __init__(self, task_id, filename, process_mode='basic'):
        self.task_id = task_id
        self.filename = filename
        self.process_mode = process_mode  # basic, llm, hybrid
        self.status = 'pending'
        self.progress = 0
        self.current_chapter = 0
        self.total_chapters = 0
        self.current_chunk = 0
        self.total_chunks = 0
        self.error = None
        self.logs = []
        self.thread = None
        self.cancelled = False
        self.paused = False
        self.resume_event = threading.Event()
        self.resume_event.set()
        
        # 用于断点续传
        self.last_processed_chapter = 0
        self.checkpoint_interval = 5  # 每处理5章保存一次检查点
        
        # 实时保存提取的数据
        self.entities = []
        self.relationships = []
        self.events = []
        
    def add_log(self, level, message):
        """添加日志"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.logs.append({
            'time': timestamp,
            'level': level,
            'message': message
        })
    
    def cancel(self):
        """取消任务"""
        self.cancelled = True
        self.resume_event.set()  # 唤醒等待中的线程
        self.status = 'cancelled'
    
    def pause(self):
        """暂停任务"""
        self.paused = True
        self.resume_event.clear()
        self.status = 'paused'
    
    def resume(self):
        """恢复任务"""
        self.paused = False
        self.resume_event.set()
        self.status = 'processing'
    
    def complete(self):
        """完成任务"""
        self.status = 'completed'
        self.progress = 100
    
    def fail(self, error):
        """任务失败"""
        self.status = 'failed'
        self.error = error
    
    def wait_if_paused(self):
        """如果任务暂停则等待"""
        self.resume_event.wait()


def save_checkpoint(task, chapter_data):
    """保存检查点"""
    checkpoint_file = os.path.join(CHECKPOINT_FOLDER, f'{task.task_id}_checkpoint.json')
    checkpoint = {
        'task_id': task.task_id,
        'filename': task.filename,
        'process_mode': task.process_mode,
        'last_processed_chapter': task.last_processed_chapter,
        'timestamp': datetime.now().isoformat(),
        'chapter_data': chapter_data
    }
    
    with open(checkpoint_file, 'w', encoding='utf-8') as f:
        json.dump(checkpoint, f, ensure_ascii=False, indent=2)


def load_checkpoint(task_id):
    """加载检查点"""
    checkpoint_file = os.path.join(CHECKPOINT_FOLDER, f'{task_id}_checkpoint.json')
    if os.path.exists(checkpoint_file):
        with open(checkpoint_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def delete_checkpoint(task_id):
    """删除检查点"""
    checkpoint_file = os.path.join(CHECKPOINT_FOLDER, f'{task_id}_checkpoint.json')
    if os.path.exists(checkpoint_file):
        os.remove(checkpoint_file)


def update_task_data(task, new_entities, new_relationships, new_events):
    """
    实时更新任务中的数据（去重 + 出现次数累计）
    """
    # 1. 更新实体（累计出现次数）
    entity_index = {(e.get('type', ''), e.get('name', '')): idx for idx, e in enumerate(task.entities)}
    
    for entity in new_entities:
        entity_type = entity.get('type', '')
        entity_name = entity.get('name', '')
        key = (entity_type, entity_name)
        
        if entity_name:
            if key in entity_index:
                # 实体已存在，累计出现次数
                existing_idx = entity_index[key]
                existing_entity = task.entities[existing_idx]
                
                # 增加出现次数
                existing_entity['occurrence_count'] = existing_entity.get('occurrence_count', 1) + 1
                
                # 添加章节列表（去重）
                chapters_list = existing_entity.get('chapters', [existing_entity.get('chapter')])
                current_chapter = entity.get('chapter')
                if current_chapter and current_chapter not in chapters_list:
                    chapters_list.append(current_chapter)
                existing_entity['chapters'] = sorted(list(set(chapters_list)))
                
                # 合并描述信息（保留更长的描述）
                if entity.get('description') and (
                    not existing_entity.get('description') or 
                    len(entity.get('description')) > len(existing_entity.get('description'))
                ):
                    existing_entity['description'] = entity.get('description')
                
                # 合并其他属性
                for attr in ['alias', 'gender', 'age', 'personality', 'type', 'location']:
                    if entity.get(attr) and not existing_entity.get(attr):
                        existing_entity[attr] = entity.get(attr)
                
            else:
                # 新实体，初始化
                entity_with_counts = entity.copy()
                entity_with_counts['occurrence_count'] = 1
                if entity.get('chapter'):
                    entity_with_counts['chapters'] = [entity.get('chapter')]
                entity_with_counts['first_seen_chapter'] = entity.get('chapter')
                entity_index[key] = len(task.entities)
                task.entities.append(entity_with_counts)
    
    # 2. 更新关系（去重 + 强度增强）
    relationship_index = {
        (r.get('source', ''), r.get('target', ''), r.get('relation', '')): idx 
        for idx, r in enumerate(task.relationships)
    }
    
    for rel in new_relationships:
        source = rel.get('source', '')
        target = rel.get('target', '')
        relation = rel.get('relation', '')
        key = (source, target, relation)
        
        if source and target and relation:
            if key in relationship_index:
                # 关系已存在，增加强度
                existing_idx = relationship_index[key]
                existing_rel = task.relationships[existing_idx]
                existing_rel['strength'] = min(100, existing_rel.get('strength', 50) + 10)
                
                # 添加章节列表
                chapters_list = existing_rel.get('chapters', [existing_rel.get('chapter')])
                current_chapter = rel.get('chapter')
                if current_chapter and current_chapter not in chapters_list:
                    chapters_list.append(current_chapter)
                existing_rel['chapters'] = sorted(list(set(chapters_list)))
                
            else:
                # 新关系
                rel_with_meta = rel.copy()
                if rel.get('chapter'):
                    rel_with_meta['chapters'] = [rel.get('chapter')]
                relationship_index[key] = len(task.relationships)
                task.relationships.append(rel_with_meta)
    
    # 3. 更新事件（去重）
    event_index = {(e.get('name', ''), e.get('chapter')): idx for idx, e in enumerate(task.events)}
    for event in new_events:
        event_name = event.get('name', '')
        chapter = event.get('chapter')
        key = (event_name, chapter)
        if event_name and key not in event_index:
            event_index[key] = len(task.events)
            task.events.append(event)


def process_chapter_with_llm(llm_service, chapter_content, chapter_num):
    """使用LLM处理单章内容"""
    from utils.llm.llm_service import TokenCounter
    
    entities = []
    relationships = []
    events = []
    
    # 将章节内容按token限制切分
    chunks = TokenCounter.split_by_tokens(chapter_content, max_tokens=3000, overlap=200)
    
    for chunk_idx, chunk in enumerate(chunks):
        # 提取实体
        llm_result = llm_service.extract_entities(chunk)
        
        # 调试信息
        print(f"章节 {chapter_num}, chunk {chunk_idx}, LLM返回: {llm_result}")
        
        # 转换格式并添加来源信息
        if 'characters' in llm_result and llm_result['characters']:
            for item in llm_result['characters']:
                entities.append({
                    'name': item['name'] if isinstance(item, dict) else item,
                    'type': 'character',
                    'description': item.get('description', '') if isinstance(item, dict) else '',
                    'chapter': chapter_num,
                    'source': 'llm'
                })
        
        if 'locations' in llm_result and llm_result['locations']:
            for item in llm_result['locations']:
                entities.append({
                    'name': item['name'] if isinstance(item, dict) else item,
                    'type': 'location',
                    'description': item.get('description', '') if isinstance(item, dict) else '',
                    'chapter': chapter_num,
                    'source': 'llm'
                })
        
        if 'sects' in llm_result and llm_result['sects']:
            for item in llm_result['sects']:
                entities.append({
                    'name': item['name'] if isinstance(item, dict) else item,
                    'type': 'sect',
                    'description': item.get('description', '') if isinstance(item, dict) else '',
                    'chapter': chapter_num,
                    'source': 'llm'
                })
        
        if 'cultivation_methods' in llm_result and llm_result['cultivation_methods']:
            for item in llm_result['cultivation_methods']:
                entities.append({
                    'name': item['name'] if isinstance(item, dict) else item,
                    'type': 'cultivation_method',
                    'description': item.get('description', '') if isinstance(item, dict) else '',
                    'chapter': chapter_num,
                    'source': 'llm'
                })
        
        if 'items' in llm_result and llm_result['items']:
            for item in llm_result['items']:
                entities.append({
                    'name': item['name'] if isinstance(item, dict) else item,
                    'type': 'item',
                    'description': item.get('description', '') if isinstance(item, dict) else '',
                    'chapter': chapter_num,
                    'source': 'llm'
                })
        
        if 'events' in llm_result and llm_result['events']:
            for item in llm_result['events']:
                events.append({
                    'name': item['name'] if isinstance(item, dict) else item,
                    'description': item.get('description', '') if isinstance(item, dict) else '',
                    'chapter': chapter_num,
                    'source': 'llm'
                })
        
        # 提取关系
        if entities:
            chunk_relationships = llm_service.extract_relationships(chunk, entities)
            for rel in chunk_relationships:
                relationships.append({
                    'source': rel.get('source', ''),
                    'target': rel.get('target', ''),
                    'relation': rel.get('relation', ''),
                    'chapter': chapter_num,
                    'data_source': 'llm'
                })
        
        # 添加处理延迟，避免API调用过于频繁
        time.sleep(1)
    
    # 调试信息
    print(f"章节 {chapter_num} 完成, 提取到 {len(entities)} 实体, {len(relationships)} 关系, {len(events)} 事件")
    return entities, relationships, events


def process_novel_file(task):
    """
    处理小说文件的后台线程
    支持三种模式：basic（基础模式）、llm（LLM模式）、hybrid（混合模式）
    """
    try:
        task.add_log('info', f'开始处理文件: {task.filename}')
        task.add_log('info', f'处理模式: {task.process_mode}')
        task.status = 'processing'
        
        filepath = os.path.join(UPLOAD_FOLDER, task.filename)
        
        # 读取文件
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        task.add_log('info', f'文件读取成功，大小: {len(content)} 字符')
        
        # 分割章节
        import re
        chapters = re.split(r'第[一二三四五六七八九十百千零]+章', content)
        
        if len(chapters) > 1:
            chapters = chapters[1:]  # 去除第一个空章节
        
        task.total_chapters = len(chapters)
        task.add_log('info', f'共发现 {task.total_chapters} 个章节')
        
        # 加载设置
        settings = load_settings()
        
        # 初始化处理器
        all_entities = []
        all_relationships = []
        all_events = []
        
        # 检查是否有检查点可以恢复 - 先检查本任务，没有则用最新的
        checkpoint = load_checkpoint(task.task_id)
        if not checkpoint and task.last_processed_chapter > 0:
            # 查找最新的检查点
            checkpoint_files = [f for f in os.listdir(CHECKPOINT_FOLDER) if f.endswith('_checkpoint.json')]
            if checkpoint_files:
                latest_checkpoint_file = max(checkpoint_files, 
                                           key=lambda x: os.path.getmtime(os.path.join(CHECKPOINT_FOLDER, x)))
                checkpoint_path = os.path.join(CHECKPOINT_FOLDER, latest_checkpoint_file)
                with open(checkpoint_path, 'r', encoding='utf-8') as f:
                    checkpoint = json.load(f)
        
        start_chapter = 0
        
        if checkpoint and task.last_processed_chapter > 0:
            start_chapter = task.last_processed_chapter
            task.add_log('info', f'从第 {start_chapter + 1} 章恢复处理')
            
            # 加载已处理的数据
            if 'chapter_data' in checkpoint:
                for chapter_info in checkpoint['chapter_data']:
                    entities = chapter_info.get('entities', [])
                    relationships = chapter_info.get('relationships', [])
                    events = chapter_info.get('events', [])
                    
                    all_entities.extend(entities)
                    all_relationships.extend(relationships)
                    all_events.extend(events)
                    
                    # 更新任务对象中的数据
                    update_task_data(task, entities, relationships, events)
        llm_service = None
        if task.process_mode in ['llm', 'hybrid']:
            from utils.llm.llm_service import LLMService
            llm_service = LLMService(settings)
            
            if not llm_service.is_configured():
                task.add_log('error', 'LLM服务未配置，请先在设置中配置API密钥')
                task.fail('LLM服务未配置')
                return
        
        # 基础模式初始化
        entity_extractor = None
        relation_extractor = None
        if task.process_mode in ['basic', 'hybrid']:
            from utils.data_extraction.entity_extractor import EntityExtractor
            from utils.data_extraction.relation_extractor import RelationExtractor
            entity_extractor = EntityExtractor()
            relation_extractor = RelationExtractor()
        
        # 用于保存检查点的章节数据
        chapter_data_cache = []
        
        # 处理每一章
        for i in range(start_chapter, len(chapters)):
            if task.cancelled:
                task.add_log('warning', '处理已取消')
                save_checkpoint(task, chapter_data_cache)
                return
            
            # 检查是否暂停
            task.wait_if_paused()
            
            if task.cancelled:
                task.add_log('warning', '处理已取消')
                save_checkpoint(task, chapter_data_cache)
                return
            
            chapter_content = chapters[i]
            chapter_num = i + 1
            
            task.current_chapter = chapter_num
            task.progress = int((chapter_num) / len(chapters) * 100)
            task.add_log('info', f'正在处理第 {chapter_num} 章 ({task.progress}%)')
            
            entities = []
            relationships = []
            events = []
            
            try:
                if task.process_mode == 'basic':
                    # 基础模式：仅使用规则匹配
                    entities = entity_extractor.extract_entities(chapter_content)
                    events = entity_extractor.extract_events(chapter_content)
                    relationships = relation_extractor.extract_relationships(chapter_content, entities)
                    
                elif task.process_mode == 'llm':
                    # LLM模式：仅使用LLM
                    entities, relationships, events = process_chapter_with_llm(llm_service, chapter_content, chapter_num)
                    
                elif task.process_mode == 'hybrid':
                    # 混合模式：先使用规则提取，再用LLM补充
                    basic_entities = entity_extractor.extract_entities(chapter_content)
                    basic_events = entity_extractor.extract_events(chapter_content)
                    basic_relationships = relation_extractor.extract_relationships(chapter_content, basic_entities)
                    
                    # 使用LLM补充
                    llm_entities, llm_relationships, llm_events = process_chapter_with_llm(llm_service, chapter_content, chapter_num)
                    
                    # 合并结果（去重）
                    entities = basic_entities + llm_entities
                    relationships = basic_relationships + llm_relationships
                    events = basic_events + llm_events
                    
            except ValueError as e:
                # LLM相关错误（API调用失败等），停止任务
                error_msg = f'LLM处理失败: {str(e)}'
                task.add_log('error', f'处理第 {chapter_num} 章时LLM错误: {error_msg}')
                save_checkpoint(task, chapter_data_cache)
                task.fail(error_msg)
                return
            except Exception as e:
                # 其他未知错误，停止任务
                error_msg = f'处理错误: {str(e)}'
                task.add_log('error', f'处理第 {chapter_num} 章时发生未知错误: {error_msg}')
                save_checkpoint(task, chapter_data_cache)
                task.fail(error_msg)
                return
            
            all_entities.extend(entities)
            all_events.extend(events)
            all_relationships.extend(relationships)
            
            # 实时更新任务中的数据（去重）
            update_task_data(task, entities, relationships, events)
            
            # 保存章节数据用于检查点
            chapter_data_cache.append({
                'chapter': chapter_num,
                'entities': entities,
                'relationships': relationships,
                'events': events
            })
            
            # 更新最后处理的章节
            task.last_processed_chapter = i
            
            # 定期保存检查点
            if (chapter_num % task.checkpoint_interval == 0) or (chapter_num == len(chapters)):
                save_checkpoint(task, chapter_data_cache)
                task.add_log('info', f'已保存检查点（第 {chapter_num} 章）')
        
        # 合并实体（累计出现次数）
        entity_index = {}
        merged_entities = []
        for entity in all_entities:
            entity_type = entity.get('type', '')
            entity_name = entity.get('name', '')
            key = (entity_type, entity_name)
            
            if entity_name:
                if key in entity_index:
                    existing_idx = entity_index[key]
                    existing_entity = merged_entities[existing_idx]
                    
                    # 增加出现次数
                    existing_entity['occurrence_count'] = existing_entity.get('occurrence_count', 1) + 1
                    
                    # 添加章节列表（去重）
                    chapters_list = existing_entity.get('chapters', [existing_entity.get('chapter')])
                    current_chapter = entity.get('chapter')
                    if current_chapter and current_chapter not in chapters_list:
                        chapters_list.append(current_chapter)
                    existing_entity['chapters'] = sorted(list(set(chapters_list)))
                    
                    # 合并描述信息
                    if entity.get('description') and (
                        not existing_entity.get('description') or 
                        len(entity.get('description')) > len(existing_entity.get('description'))
                    ):
                        existing_entity['description'] = entity.get('description')
                    
                    # 合并其他属性
                    for attr in ['alias', 'gender', 'age', 'personality', 'type', 'location']:
                        if entity.get(attr) and not existing_entity.get(attr):
                            existing_entity[attr] = entity.get(attr)
                else:
                    entity_with_counts = entity.copy()
                    entity_with_counts['occurrence_count'] = 1
                    if entity.get('chapter'):
                        entity_with_counts['chapters'] = [entity.get('chapter')]
                    entity_with_counts['first_seen_chapter'] = entity.get('chapter')
                    entity_index[key] = len(merged_entities)
                    merged_entities.append(entity_with_counts)
        
        # 合并关系（累计强度）
        relationship_index = {}
        merged_relationships = []
        for rel in all_relationships:
            source = rel.get('source', '')
            target = rel.get('target', '')
            relation = rel.get('relation', '')
            key = (source, target, relation)
            
            if source and target and relation:
                if key in relationship_index:
                    existing_idx = relationship_index[key]
                    existing_rel = merged_relationships[existing_idx]
                    existing_rel['strength'] = min(100, existing_rel.get('strength', 50) + 10)
                    
                    chapters_list = existing_rel.get('chapters', [existing_rel.get('chapter')])
                    current_chapter = rel.get('chapter')
                    if current_chapter and current_chapter not in chapters_list:
                        chapters_list.append(current_chapter)
                    existing_rel['chapters'] = sorted(list(set(chapters_list)))
                else:
                    rel_with_meta = rel.copy()
                    if rel.get('chapter'):
                        rel_with_meta['chapters'] = [rel.get('chapter')]
                    rel_with_meta['strength'] = rel_with_meta.get('strength', 50)
                    relationship_index[key] = len(merged_relationships)
                    merged_relationships.append(rel_with_meta)
        
        # 保存结果
        result = {
            'entities': merged_entities,
            'relationships': merged_relationships,
            'events': all_events,
            'chapters': [{'chapter': i+1, 'entities_count': sum(1 for e in all_entities if e.get('chapter') == i+1)} 
                         for i in range(len(chapters))],
            'process_mode': task.process_mode,
            'total_chapters': len(chapters),
            'processed_at': datetime.now().isoformat()
        }
        
        result_file = os.path.join(PROCESSED_FOLDER, f'{task.task_id}_result.json')
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        # 删除检查点（任务完成）
        delete_checkpoint(task.task_id)
        
        task.add_log('success', f'处理完成! 共提取 {len(unique_entities)} 个实体, {len(unique_relationships)} 个关系')
        task.complete()
        
    except Exception as e:
        task.add_log('error', f'处理失败: {str(e)}')
        save_checkpoint(task, [])
        task.fail(str(e))


@app.route('/')
def index():
    """首页"""
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return send_file(os.path.join(root_dir, 'web', 'index.html'))


@app.route('/<path:filename>')
def static_files(filename):
    """静态文件服务"""
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    web_dir = os.path.join(root_dir, 'web')
    return send_file(os.path.join(web_dir, filename))


@app.route('/api/settings', methods=['GET'])
def get_settings():
    """获取设置"""
    return jsonify(load_settings())


@app.route('/api/settings', methods=['POST'])
def save_settings():
    """保存设置"""
    settings = request.json
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    return jsonify({'success': True, 'message': '设置已保存'})


def load_settings():
    """加载设置"""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        'llmService': 'openai',
        'apiKey': '',
        'modelName': 'gpt-4o-mini',
        'baseUrl': ''
    }


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """上传文件 - 自动检测编码并转换为UTF-8"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '没有文件'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'success': False, 'error': '没有选择文件'}), 400
    
    if not file.filename.endswith('.txt'):
        return jsonify({'success': False, 'error': '只支持.txt格式'}), 400
    
    # 检查是否已存在同名文件
    original_filename = file.filename
    for existing_file in os.listdir(UPLOAD_FOLDER):
        if existing_file.endswith(f'_{original_filename}'):
            # 文件已存在，直接返回
            filepath = os.path.join(UPLOAD_FOLDER, existing_file)
            return jsonify({
                'success': True,
                'filename': existing_file,
                'size': os.path.getsize(filepath),
                'upload_time': datetime.fromtimestamp(os.path.getctime(filepath)).isoformat(),
                'original_encoding': 'UTF-8',
                'message': f'使用已存在的文件: {original_filename}',
                'reused': True
            })
    
    # 保存文件（临时）
    filename = f'{uuid.uuid4().hex}_{file.filename}'
    temp_path = os.path.join(UPLOAD_FOLDER, f'temp_{filename}')
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(temp_path)
    
    # 自动检测编码并转换为UTF-8
    detected_encoding = detect_and_convert_encoding(temp_path, filepath)
    
    # 删除临时文件
    if os.path.exists(temp_path):
        os.remove(temp_path)
    
    return jsonify({
        'success': True,
        'filename': filename,
        'size': os.path.getsize(filepath),
        'upload_time': datetime.now().isoformat(),
        'original_encoding': detected_encoding,
        'message': f'文件已自动转换为UTF-8编码（原编码: {detected_encoding}）',
        'reused': False
    })


@app.route('/api/uploaded-files', methods=['GET'])
def get_uploaded_files():
    """获取已上传的文件列表"""
    files = []
    for filename in os.listdir(UPLOAD_FOLDER):
        if filename.endswith('.txt'):
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            # 从文件名中提取原始文件名（去掉UUID前缀）
            original_name = '_'.join(filename.split('_')[1:]) if '_' in filename else filename
            files.append({
                'filename': filename,
                'original_name': original_name,
                'size': os.path.getsize(filepath),
                'upload_time': datetime.fromtimestamp(os.path.getctime(filepath)).isoformat()
            })
    return jsonify({'files': sorted(files, key=lambda x: x['upload_time'], reverse=True)})


def detect_and_convert_encoding(input_path, output_path):
    """
    检测文件编码并转换为UTF-8
    :param input_path: 输入文件路径
    :param output_path: 输出文件路径
    :return: 检测到的原始编码
    """
    import chardet
    
    # 读取文件头部检测编码
    with open(input_path, 'rb') as f:
        raw_data = f.read(10000)
    
    result = chardet.detect(raw_data)
    detected_encoding = result['encoding'] or 'utf-8'
    
    # 如果已经是UTF-8，直接复制
    if detected_encoding.lower() in ['utf-8', 'utf-8-sig']:
        import shutil
        shutil.copy(input_path, output_path)
        return detected_encoding
    
    # 尝试用检测到的编码读取
    try:
        with open(input_path, 'r', encoding=detected_encoding) as f:
            content = f.read()
    except (UnicodeDecodeError, LookupError):
        # 如果失败，尝试其他常见编码
        fallback_encodings = ['gbk', 'gb2312', 'gb18030', 'big5']
        for encoding in fallback_encodings:
            try:
                with open(input_path, 'r', encoding=encoding) as f:
                    content = f.read()
                detected_encoding = encoding
                break
            except:
                continue
        else:
            # 所有编码都失败，使用ignore模式
            with open(input_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            detected_encoding = 'unknown (force utf-8)'
    
    # 写入UTF-8
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return detected_encoding


@app.route('/api/process', methods=['POST'])
def start_process():
    """开始处理"""
    data = request.json
    filename = data.get('filename')
    process_mode = data.get('process_mode', 'basic')
    
    if not filename:
        return jsonify({'success': False, 'error': '没有指定文件名'}), 400
    
    if process_mode not in ['basic', 'llm', 'hybrid']:
        return jsonify({'success': False, 'error': '无效的处理模式'}), 400
    
    # 创建任务
    task_id = uuid.uuid4().hex
    task = ProcessingTask(task_id, filename, process_mode)
    
    # 检查是否有检查点 - 先尝试匹配task_id，如果没有则找最新的
    checkpoint = load_checkpoint(task_id)
    if not checkpoint:
        # 查找最新的检查点
        checkpoint_files = [f for f in os.listdir(CHECKPOINT_FOLDER) if f.endswith('_checkpoint.json')]
        if checkpoint_files:
            latest_checkpoint_file = max(checkpoint_files, 
                                       key=lambda x: os.path.getmtime(os.path.join(CHECKPOINT_FOLDER, x)))
            checkpoint_path = os.path.join(CHECKPOINT_FOLDER, latest_checkpoint_file)
            with open(checkpoint_path, 'r', encoding='utf-8') as f:
                checkpoint = json.load(f)
    
    if checkpoint:
        task.last_processed_chapter = checkpoint.get('last_processed_chapter', 0)
        task.add_log('info', f'检测到检查点（第{task.last_processed_chapter}章），将从第 {task.last_processed_chapter + 1} 章恢复')
    
    processing_tasks[task_id] = task
    
    # 启动处理线程
    task.thread = threading.Thread(target=process_novel_file, args=(task,))
    task.thread.start()
    
    return jsonify({
        'success': True,
        'task_id': task_id,
        'process_mode': process_mode
    })


@app.route('/api/status/<task_id>', methods=['GET'])
def get_status(task_id):
    """获取处理状态"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    
    return jsonify({
        'status': task.status,
        'progress': task.progress,
        'current_chapter': task.current_chapter,
        'total_chapters': task.total_chapters,
        'error': task.error,
        'process_mode': task.process_mode,
        'last_processed_chapter': task.last_processed_chapter
    })


@app.route('/api/logs/<task_id>', methods=['GET'])
def get_logs(task_id):
    """获取处理日志"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    
    return jsonify({
        'logs': task.logs
    })


@app.route('/api/cancel/<task_id>', methods=['POST'])
def cancel_task(task_id):
    """取消任务"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    task.cancel()
    
    return jsonify({'success': True})


@app.route('/api/pause/<task_id>', methods=['POST'])
def pause_task(task_id):
    """暂停任务"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    task.pause()
    
    return jsonify({'success': True})


@app.route('/api/resume/<task_id>', methods=['POST'])
def resume_task(task_id):
    """恢复任务"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    task.resume()
    
    return jsonify({'success': True})


def get_latest_data():
    """获取最新数据（优先从正在进行的任务获取，其次从已完成结果获取）"""
    # 优先从正在进行的任务获取
    active_tasks = [task for task in processing_tasks.values() 
                   if task.status in ['processing', 'paused']]
    if active_tasks:
        # 返回最新的任务的数据
        latest_task = active_tasks[-1]
        # 生成实时章节数据
        chapters = []
        if latest_task.total_chapters > 0:
            for i in range(latest_task.total_chapters):
                chapter_num = i + 1
                entities_count = sum(1 for e in latest_task.entities if e.get('chapter') == chapter_num)
                chapters.append({
                    'chapter': chapter_num,
                    'entities_count': entities_count,
                    'processed': chapter_num <= latest_task.current_chapter
                })
        return {
            'entities': latest_task.entities,
            'relationships': latest_task.relationships,
            'events': latest_task.events,
            'chapters': chapters,
            'is_partial': True,
            'total_chapters': latest_task.total_chapters,
            'current_chapter': latest_task.current_chapter
        }
    
    # 没有活动任务，从已完成结果获取
    result_files = [f for f in os.listdir(PROCESSED_FOLDER) if f.endswith('_result.json')]
    if not result_files:
        return {'entities': [], 'relationships': [], 'events': [], 'chapters': [], 'is_partial': False}
    
    latest_file = os.path.join(PROCESSED_FOLDER, max(result_files, 
                                                        key=lambda x: os.path.getctime(os.path.join(PROCESSED_FOLDER, x))))
    
    with open(latest_file, 'r', encoding='utf-8') as f:
        result = json.load(f)
    
    result['is_partial'] = False
    return result


@app.route('/api/entities', methods=['GET'])
def get_entities():
    """获取实体数据"""
    data = get_latest_data()
    return jsonify(data.get('entities', []))


@app.route('/api/relationships', methods=['GET'])
def get_relationships():
    """获取关系数据"""
    data = get_latest_data()
    return jsonify(data.get('relationships', []))


@app.route('/api/events', methods=['GET'])
def get_events():
    """获取事件数据"""
    data = get_latest_data()
    return jsonify(data.get('events', []))


@app.route('/api/chapters', methods=['GET'])
def get_chapters():
    """获取章节数据"""
    data = get_latest_data()
    return jsonify(data.get('chapters', []))


@app.route('/api/export', methods=['GET'])
def export_data():
    """导出数据（优先导出处理中的数据，其次导出已完成的数据）"""
    # 优先从活动任务获取数据
    active_tasks = [task for task in processing_tasks.values() 
                   if task.status in ['processing', 'paused', 'completed']]
    
    if active_tasks:
        # 导出最新的任务数据
        latest_task = active_tasks[-1]
        # 生成实时章节数据
        chapters = []
        if latest_task.total_chapters > 0:
            for i in range(latest_task.total_chapters):
                chapter_num = i + 1
                entities_count = sum(1 for e in latest_task.entities if e.get('chapter') == chapter_num)
                chapters.append({
                    'chapter': chapter_num,
                    'entities_count': entities_count,
                    'processed': chapter_num <= latest_task.current_chapter
                })
        
        # 构建导出数据
        export_result = {
            'entities': latest_task.entities,
            'relationships': latest_task.relationships,
            'events': latest_task.events,
            'chapters': chapters,
            'process_mode': latest_task.process_mode,
            'total_chapters': latest_task.total_chapters,
            'processed_chapters': latest_task.current_chapter,
            'exported_at': datetime.now().isoformat(),
            'status': latest_task.status,
            'is_partial': latest_task.status in ['processing', 'paused']
        }
        
        # 保存到临时文件
        import tempfile
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8')
        json.dump(export_result, temp_file, ensure_ascii=False, indent=2)
        temp_file.close()
        
        return send_file(temp_file.name, 
                         mimetype='application/json',
                         as_attachment=True,
                         download_name='novel_data_processing.json')
    
    # 没有活动任务，从已完成文件获取
    result_files = [f for f in os.listdir(PROCESSED_FOLDER) if f.endswith('_result.json')]
    
    if not result_files:
        return jsonify({'error': '没有可导出的数据'}), 404
    
    latest_file = os.path.join(PROCESSED_FOLDER, max(result_files,
                                                        key=lambda x: os.path.getctime(os.path.join(PROCESSED_FOLDER, x))))
    
    return send_file(latest_file, 
                     mimetype='application/json',
                     as_attachment=True,
                     download_name='novel_data.json')


@app.route('/api/tasks', methods=['GET'])
def list_tasks():
    """获取所有任务列表"""
    tasks = []
    for task_id, task in processing_tasks.items():
        tasks.append({
            'task_id': task_id,
            'filename': task.filename,
            'status': task.status,
            'progress': task.progress,
            'process_mode': task.process_mode,
            'current_chapter': task.current_chapter,
            'total_chapters': task.total_chapters
        })
    return jsonify(tasks)


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """获取统计数据（支持处理中任务）"""
    data = get_latest_data()
    
    # 统计实体类型
    entity_types = {}
    for entity in data.get('entities', []):
        entity_type = entity.get('type', 'unknown')
        entity_types[entity_type] = entity_types.get(entity_type, 0) + 1
    
    return jsonify({
        'totalEntities': len(data.get('entities', [])),
        'totalRelationships': len(data.get('relationships', [])),
        'totalEvents': len(data.get('events', [])),
        'totalChapters': len(data.get('chapters', [])),
        'entityTypes': entity_types,
        'isPartial': data.get('is_partial', False)
    })


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=5000, help='服务端口')
    args = parser.parse_args()
    
    print('=' * 50)
    print('《凡人修仙传》小说数据结构化工具')
    print('=' * 50)
    print(f'Web界面: http://localhost:{args.port}')
    print('处理模式: 基础模式 / LLM模式 / 混合模式')
    print('按 Ctrl+C 退出')
    print('=' * 50)
    app.run(debug=True, host='0.0.0.0', port=args.port)