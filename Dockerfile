# ============================================================
# 多图像融合系统 - Docker镜像
# 功能：Octave + Python Flask + MATLAB融合算法
# ============================================================

FROM ubuntu:22.04

# 避免交互式配置提示
ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Asia/Shanghai

# 工作目录
WORKDIR /app

# ============================================================
# 1. 安装系统依赖
# ============================================================
RUN apt-get update && apt-get install -y \
    # Octave及编译依赖
    octave \
    liboctave-dev \
    # 图像处理库
    libmagick++-dev \
    # Python环境
    python3 \
    python3-pip \
    python3-dev \
    # 常用工具
    curl \
    wget \
    ca-certificates \
    # 清理缓存
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# ============================================================
# 2. 安装Octave image包
# ============================================================
# 方法：下载并安装image包（避免forge网络问题）
RUN octave --eval "pkg install -forge image;" || \
    (wget -O /tmp/image.tar.gz https://octave.sourceforge.io/download.php?package=image-2.14.0.tar.gz && \
     octave --eval "pkg install /tmp/image.tar.gz;" && \
     rm -f /tmp/image.tar.gz)

# 验证image包安装
RUN octave --eval "pkg load image; disp('Octave image package loaded successfully');"

# ============================================================
# 3. 安装Python依赖
# ============================================================
COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir -r requirements.txt

# ============================================================
# 4. 复制应用代码
# ============================================================
# Octave配置
COPY .octaverc /root/.octaverc

# Octave融合算法
COPY image_fusion_octave.m /app/image_fusion_octave.m

# Flask后端
COPY app.py /app/app.py

# 前端HTML（可选）
COPY text2.html /app/templates/index.html

# ============================================================
# 5. 创建必要的目录
# ============================================================
RUN mkdir -p /app/uploads /app/output

# ============================================================
# 6. 环境变量配置
# ============================================================
ENV PYTHONUNBUFFERED=1
ENV UPLOAD_FOLDER=/app/uploads
ENV OUTPUT_FOLDER=/app/output
ENV OCTAVE_CMD=octave
ENV PORT=5000

# ============================================================
# 7. 暴露端口并启动服务
# ============================================================
EXPOSE 5000

# 使用gunicorn作为生产环境WSGI服务器
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "--timeout", "300", "app:app"]
