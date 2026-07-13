---
title: 多图像融合系统
emoji: 🔬
colorFrom: blue
colorTo: purple
sdk: docker
pinned: false
license: mit
---

# 多图像融合系统

基于 Octave 的多聚焦图像融合算法，提供 REST API 供其他网页调用。

## API 用法

### POST /api/fuse

上传多张待融合图像：

```python
import requests

files = [
    ("images", ("img1.jpg", open("img1.jpg", "rb"), "image/jpeg")),
    ("images", ("img2.jpg", open("img2.jpg", "rb"), "image/jpeg")),
]
response = requests.post(url, files=files)
result = response.json()
print(result)
```

响应包含融合结果链接和评价指标：

```json
{
  "success": true,
  "task_id": "uuid",
  "metrics": {
    "SSIM": 0.923,
    "MI": 3.457,
    "QABF": 0.789,
    "QM": 0.876,
    "QCB": 0.912
  },
  "output_files": {
    "fused_result": "/api/result/xxx/fused_result.png"
  }
}
```

## 算法特性

- 背景优化（边缘保持滤波EPF）
- 多特征聚焦度量融合（MML + 空间频率 + 梯度幅度）
- 引导滤波决策图优化
- 焦点边界智能处理
- 清晰区域保护机制
- 5项定量评价指标
