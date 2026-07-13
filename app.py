#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多图像融合系统 - Flask后端服务
功能：接收上传的多张图像，调用Octave执行融合算法，返回结果和评价指标
"""

import os
import json
import uuid
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from werkzeug.utils import secure_filename
from flask import Flask, request, jsonify, send_file, render_template_string
from flask_cors import CORS

# Flask应用配置
app = Flask(__name__)
CORS(app)

# 配置参数
UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', './uploads')
OUTPUT_FOLDER = os.environ.get('OUTPUT_FOLDER', './output')
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB最大上传限制
OCTAVE_CMD = os.environ.get('OCTAVE_CMD', 'octave')

app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 确保目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# 允许的图片格式
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp', 'tif', 'tiff'}


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def run_octave_fusion(image_paths, output_dir):
    """
    调用Octave执行图像融合算法
    
    参数:
        image_paths: 图像文件路径列表
        output_dir: 输出目录
    
    返回:
        (success: bool, metrics: dict, message: str)
    """
    if not image_paths or len(image_paths) < 2:
        return False, None, "请提供至少2张图像进行融合"
    
    # 构建Octave命令
    # 创建Octave脚本调用融合函数
    script_path = os.path.join(output_dir, 'run_fusion.m')
    
    # 构建图像路径的cell数组字符串（Octave格式）
    paths_str = "{"
    for i, p in enumerate(image_paths):
        # 使用正斜杠避免Windows路径问题
        p_unix = p.replace('\\', '/')
        paths_str += f"'{p_unix}'"
        if i < len(image_paths) - 1:
            paths_str += ", "
    paths_str += "}"
    
    output_dir_unix = output_dir.replace('\\', '/')
    
    # 写入Octave脚本
    script_content = f"""% 自动生成的Octave融合脚本
pkg load image;
addpath('{os.path.dirname(os.path.abspath(__file__)).replace(chr(92),chr(47))}');
image_paths = {paths_str};
output_dir = '{output_dir_unix}';
try
    image_fusion_octave(image_paths, output_dir);
    fprintf('OCTAVE_FUSION_SUCCESS\\n');
catch ME
    fprintf('OCTAVE_FUSION_ERROR: %s\\n', ME.message);
    exit(1);
end
"""
    
    with open(script_path, 'w', encoding='utf-8') as f:
        f.write(script_content)
    
    # 执行Octave命令
    cmd = [OCTAVE_CMD, '--no-gui', '--eval', f"run('{script_path.replace(chr(92),chr(47))}')"]
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,  # 5分钟超时
            cwd=os.path.dirname(os.path.abspath(__file__))
        )
        
        print(f"Octave stdout: {result.stdout}")
        print(f"Octave stderr: {result.stderr}")
        print(f"Octave return code: {result.returncode}")
        
        if result.returncode != 0:
            error_msg = result.stderr if result.stderr else result.stdout
            return False, None, f"Octave执行失败: {error_msg}"
        
        # 检查是否成功
        if 'OCTAVE_FUSION_SUCCESS' not in result.stdout:
            return False, None, "Octave融合未完成"
        
        # 读取评价指标
        metrics_path = os.path.join(output_dir, 'metrics.json')
        metrics = {}
        if os.path.exists(metrics_path):
            with open(metrics_path, 'r', encoding='utf-8') as f:
                content = f.read()
                # 简单的JSON解析（Octave生成的格式可能不完全标准）
                try:
                    metrics = json.loads(content)
                except json.JSONDecodeError:
                    # 手动解析简单的key-value格式
                    for line in content.strip().split('\n'):
                        line = line.strip().strip(',').strip('{').strip('}')
                        if ':' in line:
                            parts = line.split(':', 1)
                            key = parts[0].strip().strip('"').strip("'")
                            val = parts[1].strip().strip('"').strip("'")
                            try:
                                metrics[key] = float(val)
                            except ValueError:
                                metrics[key] = val
        
        return True, metrics, "融合成功"
        
    except subprocess.TimeoutExpired:
        return False, None, "Octave执行超时（超过5分钟）"
    except FileNotFoundError:
        return False, None, f"Octave命令未找到: {OCTAVE_CMD}"
    except Exception as e:
        return False, None, f"执行异常: {str(e)}"


@app.route('/')
def index():
    """首页 - 返回简单的API文档"""
    return render_template_string('''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>多图像融合系统 API</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 900px;
            margin: 40px auto;
            padding: 20px;
            background: #0f172a;
            color: #e2e8f0;
        }
        h1 { color: #38bdf8; border-bottom: 2px solid #38bdf8; padding-bottom: 10px; }
        h2 { color: #7dd3fc; margin-top: 30px; }
        .endpoint {
            background: #1e293b;
            border-radius: 8px;
            padding: 20px;
            margin: 15px 0;
            border-left: 4px solid #38bdf8;
        }
        .method { color: #4ade80; font-weight: bold; font-family: monospace; }
        .url { color: #f472b6; font-family: monospace; }
        pre {
            background: #0f172a;
            padding: 15px;
            border-radius: 6px;
            overflow-x: auto;
            border: 1px solid #334155;
        }
        code { color: #fbbf24; }
        .status { display: inline-block; padding: 4px 10px; border-radius: 4px; font-size: 12px; }
        .status.ok { background: #166534; color: #86efac; }
    </style>
</head>
<body>
    <h1>多图像融合系统 API v1.0</h1>
    <p>基于Octave的MATLAB多图像融合算法后端服务</p>
    
    <h2>API 端点</h2>
    
    <div class="endpoint">
        <span class="method">POST</span> <span class="url">/api/fuse</span>
        <span class="status ok">可用</span>
        <p>上传多张图像进行融合处理</p>
        <h3>请求参数 (multipart/form-data):</h3>
        <ul>
            <li><code>images</code>: 图像文件（可多选，至少2张）</li>
        </ul>
        <h3>响应示例:</h3>
        <pre>{
  "success": true,
  "task_id": "uuid-string",
  "metrics": {
    "SSIM": 0.9234,
    "MI": 3.4567,
    "QABF": 0.7890,
    "QM": 0.8765,
    "QCB": 0.9123
  },
  "output_files": {
    "fused_result": "/output/uuid/fused_result.png",
    "metrics_chart": "/output/uuid/metrics_chart.png",
    "source_images": "/output/uuid/source_images.png"
  },
  "message": "融合成功"
}</pre>
    </div>
    
    <div class="endpoint">
        <span class="method">GET</span> <span class="url">/api/result/&lt;task_id&gt;/&lt;filename&gt;</span>
        <span class="status ok">可用</span>
        <p>获取融合结果图像文件</p>
    </div>
    
    <div class="endpoint">
        <span class="method">GET</span> <span class="url">/api/health</span>
        <span class="status ok">可用</span>
        <p>健康检查接口</p>
    </div>
    
    <h2>支持的图像格式</h2>
    <p>PNG, JPG, JPEG, BMP, TIF, TIFF</p>
    
    <h2>算法特性</h2>
    <ul>
        <li>背景优化（边缘保持滤波EPF）</li>
        <li>多特征聚焦度量融合（MML + 空间频率 + 梯度幅度）</li>
        <li>引导滤波决策图优化</li>
        <li>焦点边界智能处理</li>
        <li>清晰区域保护机制</li>
        <li>5项定量评价指标（SSIM, MI, QAB/F, QM, QCB）</li>
    </ul>
</body>
</html>
''')


@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    # 检查Octave是否可用
    octave_available = False
    octave_version = "unknown"
    try:
        result = subprocess.run([OCTAVE_CMD, '--version'], capture_output=True, text=True, timeout=5)
        octave_available = result.returncode == 0
        if octave_available:
            octave_version = result.stdout.strip().split('\n')[0] if result.stdout else "unknown"
    except Exception:
        pass
    
    return jsonify({
        'status': 'healthy',
        'octave_available': octave_available,
        'octave_version': octave_version,
        'timestamp': datetime.now().isoformat()
    })


@app.route('/api/fuse', methods=['POST'])
def fuse_images():
    """
    图像融合接口
    
    接收多张上传的图像，调用Octave进行融合处理
    
    请求:
        POST /api/fuse
        Content-Type: multipart/form-data
        参数: images[] (文件数组)
    
    响应:
        JSON: 包含融合结果和评价指标
    """
    task_id = str(uuid.uuid4())
    task_upload_dir = os.path.join(UPLOAD_FOLDER, task_id)
    task_output_dir = os.path.join(OUTPUT_FOLDER, task_id)
    
    os.makedirs(task_upload_dir, exist_ok=True)
    os.makedirs(task_output_dir, exist_ok=True)
    
    try:
        # 检查是否有文件上传
        if 'images' not in request.files:
            return jsonify({
                'success': False,
                'message': '未找到上传的图像文件，请使用 "images" 字段上传'
            }), 400
        
        files = request.files.getlist('images')
        
        # 过滤有效文件
        valid_files = []
        for f in files:
            if f and f.filename and allowed_file(f.filename):
                valid_files.append(f)
        
        if len(valid_files) < 2:
            # 清理目录
            shutil.rmtree(task_upload_dir, ignore_errors=True)
            shutil.rmtree(task_output_dir, ignore_errors=True)
            return jsonify({
                'success': False,
                'message': f'请上传至少2张有效图像（当前: {len(valid_files)}张）'
            }), 400
        
        if len(valid_files) > 10:
            valid_files = valid_files[:10]
        
        # 保存上传的文件
        saved_paths = []
        for i, file in enumerate(valid_files):
            filename = secure_filename(file.filename)
            # 重命名以避免冲突
            name, ext = os.path.splitext(filename)
            new_filename = f"img_{i+1:03d}{ext}"
            filepath = os.path.join(task_upload_dir, new_filename)
            file.save(filepath)
            saved_paths.append(filepath)
            print(f"已保存: {filepath}")
        
        # 调用Octave执行融合
        success, metrics, message = run_octave_fusion(saved_paths, task_output_dir)
        
        if not success:
            # 清理目录
            shutil.rmtree(task_upload_dir, ignore_errors=True)
            shutil.rmtree(task_output_dir, ignore_errors=True)
            return jsonify({
                'success': False,
                'message': message
            }), 500
        
        # 构建输出文件列表
        output_files = {}
        fused_result_path = os.path.join(task_output_dir, 'fused_result.png')
        if os.path.exists(fused_result_path):
            output_files['fused_result'] = f"/api/result/{task_id}/fused_result.png"
        
        metrics_chart_path = os.path.join(task_output_dir, 'metrics_chart.png')
        if os.path.exists(metrics_chart_path):
            output_files['metrics_chart'] = f"/api/result/{task_id}/metrics_chart.png"
        
        source_images_path = os.path.join(task_output_dir, 'source_images.png')
        if os.path.exists(source_images_path):
            output_files['source_images'] = f"/api/result/{task_id}/source_images.png"
        
        fused_display_path = os.path.join(task_output_dir, 'fused_display.png')
        if os.path.exists(fused_display_path):
            output_files['fused_display'] = f"/api/result/{task_id}/fused_display.png"
        
        return jsonify({
            'success': True,
            'task_id': task_id,
            'metrics': metrics,
            'output_files': output_files,
            'image_count': len(saved_paths),
            'message': message
        })
        
    except Exception as e:
        # 清理目录
        shutil.rmtree(task_upload_dir, ignore_errors=True)
        shutil.rmtree(task_output_dir, ignore_errors=True)
        return jsonify({
            'success': False,
            'message': f'服务器错误: {str(e)}'
        }), 500


@app.route('/api/result/<task_id>/<path:filename>', methods=['GET'])
def get_result_file(task_id, filename):
    """
    获取结果文件
    
    参数:
        task_id: 任务ID
        filename: 文件名
    """
    # 安全检查：防止目录遍历
    safe_task_id = secure_filename(task_id)
    safe_filename = secure_filename(filename)
    
    file_path = os.path.join(OUTPUT_FOLDER, safe_task_id, safe_filename)
    
    if not os.path.exists(file_path):
        return jsonify({
            'success': False,
            'message': '文件不存在'
        }), 404
    
    # 确定MIME类型
    ext = os.path.splitext(filename)[1].lower()
    mimetypes = {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.bmp': 'image/bmp',
        '.tif': 'image/tiff',
        '.tiff': 'image/tiff',
        '.json': 'application/json'
    }
    mimetype = mimetypes.get(ext, 'application/octet-stream')
    
    return send_file(file_path, mimetype=mimetype)


@app.route('/api/tasks/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    """删除任务及其相关文件"""
    safe_task_id = secure_filename(task_id)
    
    task_upload_dir = os.path.join(UPLOAD_FOLDER, safe_task_id)
    task_output_dir = os.path.join(OUTPUT_FOLDER, safe_task_id)
    
    deleted = False
    if os.path.exists(task_upload_dir):
        shutil.rmtree(task_upload_dir, ignore_errors=True)
        deleted = True
    if os.path.exists(task_output_dir):
        shutil.rmtree(task_output_dir, ignore_errors=True)
        deleted = True
    
    if deleted:
        return jsonify({'success': True, 'message': '任务已删除'})
    else:
        return jsonify({'success': False, 'message': '任务不存在'}), 404


@app.errorhandler(413)
def too_large(e):
    """处理文件过大错误"""
    return jsonify({
        'success': False,
        'message': '上传文件过大，单个请求限制50MB'
    }), 413


@app.errorhandler(500)
def server_error(e):
    """处理服务器错误"""
    return jsonify({
        'success': False,
        'message': f'服务器内部错误: {str(e)}'
    }), 500


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    
    print(f"=" * 50)
    print(f"多图像融合系统 - Flask服务启动")
    print(f"监听端口: {port}")
    print(f"调试模式: {debug}")
    print(f"上传目录: {os.path.abspath(UPLOAD_FOLDER)}")
    print(f"输出目录: {os.path.abspath(OUTPUT_FOLDER)}")
    print(f"Octave命令: {OCTAVE_CMD}")
    print(f"=" * 50)
    
    app.run(host='0.0.0.0', port=port, debug=debug)
