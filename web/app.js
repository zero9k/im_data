// 《凡人修仙传》小说数据结构化工具 - 前端逻辑

// 全局状态
const state = {
    settings: {
        llmService: 'openai',
        apiKey: '',
        modelName: '',
        baseUrl: ''
    },
    file: null,
    processing: false,
    taskId: null,
    currentTab: 'entities',
    data: {
        entities: [],
        relationships: [],
        events: [],
        chapters: []
    },
    pagination: {
        page: 1,
        pageSize: 20,
        total: 0
    }
};

// API基础地址
const API_BASE = '/api';

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initSettings();
    initUpload();
    initProcess();
    initData();
    loadSettings();
});

// 导航初始化
function initNavigation() {
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const section = link.dataset.section;
            showSection(section);
            navLinks.forEach(l => l.classList.remove('active'));
            link.classList.add('active');
        });
    });
}

// 显示指定区域
function showSection(sectionId) {
    const sections = document.querySelectorAll('.panel');
    sections.forEach(section => {
        section.style.display = section.id === sectionId ? 'block' : 'none';
    });
}

// 设置初始化
function initSettings() {
    const saveBtn = document.getElementById('saveSettings');
    const resetBtn = document.getElementById('resetSettings');
    const serviceSelect = document.getElementById('llmService');
    const baseUrlGroup = document.getElementById('baseUrlGroup');

    serviceSelect.addEventListener('change', () => {
        const isCustom = serviceSelect.value === 'custom';
        baseUrlGroup.style.display = isCustom ? 'block' : 'none';
    });

    saveBtn.addEventListener('click', saveSettings);
    resetBtn.addEventListener('click', resetSettings);
}

// 保存设置
async function saveSettings() {
    const settings = {
        llmService: document.getElementById('llmService').value,
        apiKey: document.getElementById('apiKey').value,
        modelName: document.getElementById('modelName').value,
        baseUrl: document.getElementById('baseUrl').value
    };

    try {
        const response = await fetch(`${API_BASE}/settings`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(settings)
        });

        if (response.ok) {
            state.settings = settings;
            showToast('设置已保存', 'success');
        } else {
            throw new Error('保存失败');
        }
    } catch (error) {
        console.error('保存设置失败:', error);
        showToast('设置保存失败', 'error');
    }
}

// 重置设置
function resetSettings() {
    document.getElementById('llmService').value = 'openai';
    document.getElementById('apiKey').value = '';
    document.getElementById('modelName').value = '';
    document.getElementById('baseUrl').value = '';
    document.getElementById('baseUrlGroup').style.display = 'none';
}

// 加载设置
async function loadSettings() {
    try {
        const response = await fetch(`${API_BASE}/settings`);
        if (response.ok) {
            const settings = await response.json();
            state.settings = settings;
            document.getElementById('llmService').value = settings.llmService || 'openai';
            document.getElementById('apiKey').value = settings.apiKey || '';
            document.getElementById('modelName').value = settings.modelName || '';
            document.getElementById('baseUrl').value = settings.baseUrl || '';
            
            if (settings.llmService === 'custom') {
                document.getElementById('baseUrlGroup').style.display = 'block';
            }
        }
    } catch (error) {
        console.error('加载设置失败:', error);
    }
}

// 上传初始化
function initUpload() {
    const uploadZone = document.getElementById('uploadZone');
    const fileInput = document.getElementById('fileInput');
    const removeBtn = document.getElementById('removeFile');
    const fileInfo = document.getElementById('fileInfo');

    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('dragover');
    });

    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('dragover');
    });

    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFile(files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFile(e.target.files[0]);
        }
    });

    removeBtn.addEventListener('click', removeFile);
}

// 处理文件
function handleFile(file) {
    if (!file.name.endsWith('.txt')) {
        showToast('只支持.txt格式文件', 'error');
        return;
    }

    if (file.size > 50 * 1024 * 1024) {
        showToast('文件大小不能超过50MB', 'error');
        return;
    }

    state.file = file;
    document.getElementById('fileName').textContent = file.name;
    document.getElementById('fileMeta').textContent = formatFileSize(file.size);
    document.getElementById('fileInfo').classList.remove('hidden');
    document.getElementById('startProcess').disabled = false;
    
    addLog('info', `已选择文件: ${file.name}`);
}

// 移除文件
function removeFile() {
    state.file = null;
    document.getElementById('fileInput').value = '';
    document.getElementById('fileInfo').classList.add('hidden');
    document.getElementById('startProcess').disabled = true;
}

// 格式化文件大小
function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// 处理初始化
function initProcess() {
    const startBtn = document.getElementById('startProcess');
    const cancelBtn = document.getElementById('cancelProcess');
    const pauseBtn = document.getElementById('pauseProcess');
    const resumeBtn = document.getElementById('resumeProcess');
    const modeSelect = document.getElementById('processMode');

    startBtn.addEventListener('click', startProcess);
    cancelBtn.addEventListener('click', cancelProcess);
    pauseBtn.addEventListener('click', pauseProcess);
    resumeBtn.addEventListener('click', resumeProcess);
    modeSelect.addEventListener('change', updateModeHint);
    
    updateModeHint();
}

// 更新处理模式提示
function updateModeHint() {
    const mode = document.getElementById('processMode').value;
    const hint = document.getElementById('modeHint');
    
    const hints = {
        'basic': '<strong>基础模式</strong>：使用规则匹配提取实体，速度快，零成本，但可能遗漏部分实体。',
        'llm': '<strong>LLM模式</strong>：使用大语言模型进行深度分析，识别更准确全面，但处理时间较长且有API成本。',
        'hybrid': '<strong>混合模式</strong>：先使用规则提取基础实体，再用LLM补充完善，兼顾速度和质量。'
    };
    
    hint.innerHTML = hints[mode] || hints['basic'];
}

// 开始处理
async function startProcess() {
    if (!state.file) {
        showToast('请先选择文件', 'error');
        return;
    }

    const processMode = document.getElementById('processMode').value;
    
    state.processing = true;
    updateProcessStatus('processing', '处理中');
    document.getElementById('progressContainer').classList.remove('hidden');
    document.getElementById('startProcess').classList.add('hidden');
    document.getElementById('pauseProcess').classList.remove('hidden');
    document.getElementById('cancelProcess').classList.remove('hidden');
    document.getElementById('resumeProcess').classList.add('hidden');
    document.getElementById('logContainer').innerHTML = '';
    addLog('info', `开始上传文件... (处理模式: ${getModeLabel(processMode)})`);

    try {
        // 上传文件
        const formData = new FormData();
        formData.append('file', state.file);

        const uploadResponse = await fetch(`${API_BASE}/upload`, {
            method: 'POST',
            body: formData
        });

        if (!uploadResponse.ok) {
            throw new Error('文件上传失败');
        }

        const uploadResult = await uploadResponse.json();
        addLog('success', `文件上传成功: ${uploadResult.filename}`);

        // 开始处理
        addLog('info', '开始处理数据...');
        
        const processResponse = await fetch(`${API_BASE}/process`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                filename: uploadResult.filename,
                process_mode: processMode 
            })
        });

        if (!processResponse.ok) {
            throw new Error('处理启动失败');
        }

        const processResult = await processResponse.json();
        state.taskId = processResult.task_id;
        
        // 轮询处理状态
        pollProcessStatus();
    } catch (error) {
        console.error('处理失败:', error);
        addLog('error', `处理失败: ${error.message}`);
        stopProcessing(false);
    }
}

// 获取处理模式标签
function getModeLabel(mode) {
    const labels = {
        'basic': '基础模式',
        'llm': 'LLM模式',
        'hybrid': '混合模式'
    };
    return labels[mode] || mode;
}

// 暂停处理
async function pauseProcess() {
    if (!state.taskId) return;

    try {
        await fetch(`${API_BASE}/pause/${state.taskId}`, {
            method: 'POST'
        });
        addLog('warning', '处理已暂停');
        updateProcessStatus('paused', '已暂停');
        document.getElementById('pauseProcess').classList.add('hidden');
        document.getElementById('resumeProcess').classList.remove('hidden');
    } catch (error) {
        console.error('暂停失败:', error);
        showToast('暂停失败', 'error');
    }
}

// 恢复处理
async function resumeProcess() {
    if (!state.taskId) return;

    try {
        await fetch(`${API_BASE}/resume/${state.taskId}`, {
            method: 'POST'
        });
        addLog('info', '恢复处理');
        updateProcessStatus('processing', '处理中');
        document.getElementById('resumeProcess').classList.add('hidden');
        document.getElementById('pauseProcess').classList.remove('hidden');
    } catch (error) {
        console.error('恢复失败:', error);
        showToast('恢复失败', 'error');
    }
}

// 轮询处理状态
// 数据刷新间隔（毫秒）
const DATA_REFRESH_INTERVAL = 5000;
let lastDataRefreshTime = 0;
let lastChapter = 0;

async function pollProcessStatus() {
    if (!state.processing) return;

    try {
        const response = await fetch(`${API_BASE}/status/${state.taskId}`);
        const status = await response.json();

        updateProgress(status.progress, status.current_chapter, status.total_chapters);

        // 定期刷新数据（每5秒或每章刷新一次）
        const now = Date.now();
        const chapterChanged = (status.current_chapter || 0) !== lastChapter;
        
        if (chapterChanged || (now - lastDataRefreshTime > DATA_REFRESH_INTERVAL)) {
            await loadProcessedData();
            lastDataRefreshTime = now;
            lastChapter = status.current_chapter || 0;
        }

        if (status.status === 'completed') {
            addLog('success', '处理完成!');
            stopProcessing(true);
            await loadProcessedData();
        } else if (status.status === 'failed') {
            addLog('error', `处理失败: ${status.error || '未知错误'}`);
            stopProcessing(false);
        } else {
            setTimeout(pollProcessStatus, 1000);
        }
    } catch (error) {
        console.error('获取状态失败:', error);
        setTimeout(pollProcessStatus, 2000);
    }
}

// 更新处理状态
function updateProcessStatus(status, text) {
    const statusBadge = document.getElementById('processStatus');
    const statusText = document.getElementById('statusText');
    
    statusBadge.className = `status-badge status-${status}`;
    statusText.textContent = text;
}

// 更新进度 - 修复undefined问题
function updateProgress(progress, current, total) {
    const progressFill = document.getElementById('progressFill');
    const progressValue = document.getElementById('progressValue');
    const progressText = document.getElementById('progressText');

    // 添加默认值，防止 undefined
    const safeProgress = progress ?? 0;
    const safeCurrent = current ?? 0;
    const safeTotal = total ?? 0;

    progressFill.style.width = `${safeProgress}%`;
    progressValue.textContent = `${safeProgress}%`;
    progressText.textContent = safeTotal > 0 ? 
        `正在处理第 ${safeCurrent} 章，共 ${safeTotal} 章` : 
        '正在初始化...';
}

// 停止处理
function stopProcessing(success) {
    state.processing = false;
    state.taskId = null;
    
    updateProcessStatus(success ? 'success' : 'error', success ? '已完成' : '已停止');
    document.getElementById('progressContainer').classList.add('hidden');
    document.getElementById('startProcess').classList.remove('hidden');
    document.getElementById('startProcess').disabled = !state.file;
    document.getElementById('cancelProcess').classList.add('hidden');
    document.getElementById('pauseProcess').classList.add('hidden');
    document.getElementById('resumeProcess').classList.add('hidden');

    if (success) {
        document.getElementById('exportData').disabled = false;
    }
}

// 取消处理
async function cancelProcess() {
    if (!state.taskId) return;

    try {
        await fetch(`${API_BASE}/cancel/${state.taskId}`, {
            method: 'POST'
        });
        addLog('warning', '已取消处理');
        stopProcessing(false);
    } catch (error) {
        console.error('取消失败:', error);
    }
}

// 添加日志
function addLog(type, message) {
    const logContainer = document.getElementById('logContainer');
    const time = new Date().toLocaleTimeString('zh-CN');
    
    const logLine = document.createElement('div');
    logLine.className = 'log-line';
    logLine.innerHTML = `
        <span class="log-time">${time}</span>
        <span class="log-type log-${type}">${type.toUpperCase()}</span>
        <span class="log-content">${message}</span>
    `;
    
    logContainer.appendChild(logLine);
    logContainer.scrollTop = logContainer.scrollHeight;
}

// 数据初始化
function initData() {
    const tabs = document.querySelectorAll('.data-tab');
    const searchInput = document.getElementById('searchInput');
    const typeFilter = document.getElementById('typeFilter');
    const exportBtn = document.getElementById('exportData');
    const prevBtn = document.getElementById('prevPage');
    const nextBtn = document.getElementById('nextPage');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            state.currentTab = tab.dataset.tab;
            state.pagination.page = 1;
            renderData();
        });
    });

    searchInput.addEventListener('input', debounce(() => {
        state.pagination.page = 1;
        renderData();
    }, 300));

    typeFilter.addEventListener('change', () => {
        state.pagination.page = 1;
        renderData();
    });

    exportBtn.addEventListener('click', exportData);
    prevBtn.addEventListener('click', () => {
        if (state.pagination.page > 1) {
            state.pagination.page--;
            renderData();
        }
    });

    nextBtn.addEventListener('click', () => {
        const totalPages = Math.ceil(state.pagination.total / state.pagination.pageSize);
        if (state.pagination.page < totalPages) {
            state.pagination.page++;
            renderData();
        }
    });
}

// 加载处理后的数据
async function loadProcessedData() {
    try {
        const [entitiesRes, relationshipsRes, eventsRes, chaptersRes] = await Promise.all([
            fetch(`${API_BASE}/entities`),
            fetch(`${API_BASE}/relationships`),
            fetch(`${API_BASE}/events`),
            fetch(`${API_BASE}/chapters`)
        ]);

        if (entitiesRes.ok) {
            const entities = await entitiesRes.json();
            state.data.entities = entities;
        }

        if (relationshipsRes.ok) {
            const relationships = await relationshipsRes.json();
            state.data.relationships = relationships;
        }

        if (eventsRes.ok) {
            const events = await eventsRes.json();
            state.data.events = events;
        }

        if (chaptersRes.ok) {
            const chapters = await chaptersRes.json();
            state.data.chapters = chapters;
        }

        updateStats();
        renderData();
    } catch (error) {
        console.error('加载数据失败:', error);
    }
}

// 更新统计
function updateStats() {
    document.getElementById('totalEntities').textContent = state.data.entities.length;
    document.getElementById('totalRelationships').textContent = state.data.relationships.length;
    document.getElementById('totalEvents').textContent = state.data.events.length;
    document.getElementById('totalChapters').textContent = state.data.chapters.length;
}

// 渲染数据
function renderData() {
    const tableHead = document.getElementById('tableHead');
    const tableBody = document.getElementById('tableBody');
    const searchInput = document.getElementById('searchInput');
    const typeFilter = document.getElementById('typeFilter');
    const prevBtn = document.getElementById('prevPage');
    const nextBtn = document.getElementById('nextPage');
    const pageInfo = document.getElementById('pageInfo');

    let data = [];
    let headers = [];

    switch (state.currentTab) {
        case 'entities':
            headers = ['名称', '类型', '出现次数', '描述'];
            data = state.data.entities.filter(item => {
                const matchSearch = !searchInput.value || 
                    item.name.includes(searchInput.value) ||
                    (item.description && item.description.includes(searchInput.value));
                const matchType = !typeFilter.value || item.type === typeFilter.value;
                return matchSearch && matchType;
            });
            // 按出现次数排序（从多到少）
            data.sort((a, b) => (b.occurrence_count || 1) - (a.occurrence_count || 1));
            break;
        case 'relationships':
            headers = ['源实体', '目标实体', '关系类型', '强度', '描述'];
            data = state.data.relationships.filter(item => {
                const matchSearch = !searchInput.value || 
                    item.source.includes(searchInput.value) ||
                    item.target.includes(searchInput.value) ||
                    (item.description && item.description.includes(searchInput.value));
                const matchType = !typeFilter.value || item.type === typeFilter.value;
                return matchSearch && matchType;
            });
            // 按强度排序（从高到低）
            data.sort((a, b) => (b.strength || 50) - (a.strength || 50));
            break;
        case 'events':
            headers = ['事件名称', '描述', '相关角色', '相关地点'];
            data = state.data.events.filter(item => {
                const matchSearch = !searchInput.value || 
                    (item.name && item.name.includes(searchInput.value)) ||
                    (item.description && item.description.includes(searchInput.value));
                return matchSearch;
            });
            break;
    }

    state.pagination.total = data.length;
    const totalPages = Math.max(1, Math.ceil(data.length / state.pagination.pageSize));
    const start = (state.pagination.page - 1) * state.pagination.pageSize;
    const end = start + state.pagination.pageSize;
    const pageData = data.slice(start, end);

    // 渲染表头
    tableHead.innerHTML = `<tr>${headers.map(h => `<th>${h}</th>`).join('')}</tr>`;

    // 渲染表格内容
    if (pageData.length === 0) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="${headers.length}">
                    <div class="empty-state">
                        <div class="empty-state-icon">📭</div>
                        <p class="empty-state-text">暂无数据</p>
                        <p class="empty-state-hint">请先上传并处理小说文件</p>
                    </div>
                </td>
            </tr>
        `;
    } else {
        tableBody.innerHTML = pageData.map(item => {
            switch (state.currentTab) {
                case 'entities':
                    const count = item.occurrence_count || 1;
                    const genderAge = item.gender || item.age ? `(${item.gender || ''}${item.gender && item.age ? ', ' : ''}${item.age || ''})` : '';
                    return `
                        <tr>
                            <td><strong>${item.name}</strong>${item.alias ? ` <span class="tag tag-default">${item.alias}</span>` : ''}</td>
                            <td><span class="tag tag-${item.type}">${getTypeName(item.type)}</span></td>
                            <td><strong>${count}</strong></td>
                            <td>${item.description || '-'}${genderAge ? ` ${genderAge}` : ''}</td>
                        </tr>
                    `;
                case 'relationships':
                    const relationType = item.relation || item.type || '-';
                    const strength = item.strength || '-';
                    const strengthDisplay = typeof strength === 'number' ? `${strength}%` : strength;
                    return `
                        <tr>
                            <td><strong>${item.source || '-'}</strong></td>
                            <td><strong>${item.target || '-'}</strong></td>
                            <td>${relationType}</td>
                            <td>${strengthDisplay}</td>
                            <td>${item.description || '-'}</td>
                        </tr>
                    `;
                case 'events':
                    return `
                        <tr>
                            <td><strong>${item.name || '-'}</strong></td>
                            <td>${item.description || '-'}</td>
                            <td>${(item.related_characters || []).join(', ') || '-'}</td>
                            <td>${(item.related_locations || []).join(', ') || '-'}</td>
                        </tr>
                    `;
                default:
                    return '';
            }
        }).join('');
    }

    // 更新分页
    prevBtn.disabled = state.pagination.page <= 1;
    nextBtn.disabled = state.pagination.page >= totalPages;
    pageInfo.textContent = `第 ${state.pagination.page} 页 / 共 ${totalPages} 页`;
}

// 获取类型名称
function getTypeName(type) {
    const names = {
        character: '角色',
        location: '地点',
        sect: '门派',
        cultivation_method: '功法',
        item: '物品',
        event: '事件'
    };
    return names[type] || type;
}

// 导出数据
async function exportData() {
    try {
        window.location.href = `${API_BASE}/export`;
        showToast('数据导出中...', 'success');
    } catch (error) {
        console.error('导出失败:', error);
        showToast('导出失败', 'error');
    }
}

// 显示Toast
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    const icons = {
        success: '✅',
        error: '❌',
        info: 'ℹ️',
        warning: '⚠️'
    };

    toast.innerHTML = `
        <span class="toast-icon">${icons[type]}</span>
        <span class="toast-message">${message}</span>
    `;

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// 防抖函数
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}
