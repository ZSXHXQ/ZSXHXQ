# 高并发POST接口测试工具 - 增强版

## 🎯 新增功能

✅ **动态request_id生成** - 每次请求自动生成唯一的UUID
✅ **接口链式调用** - 支持从第一个接口提取数据传递给第二个接口
✅ **灵活的数据提取** - 支持从响应中提取任意嵌套字段
✅ **两种测试模式** - 链式模式（有依赖）和并行模式（独立）

## 📦 文件说明

- `concurrent_api_test_enhanced.py` - 增强版测试脚本
- `config_enhanced.json` - 增强版配置文件（支持链式模式）
- `config.json` - 基础配置文件（普通模式）

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 链式模式（推荐用于你的场景）

链式模式下，会按顺序调用接口：
1. 调用PDF转换接口，动态生成request_id
2. 从响应中提取convert_req_id
3. 使用相同的request_id和提取的convert_req_id调用查询进度接口

```bash
# 基础链式测试（并发10，100条完整链路）
python concurrent_api_test_enhanced.py --config config_enhanced.json --chain

# 高并发链式测试（并发50，1000条完整链路）
python concurrent_api_test_enhanced.py --config config_enhanced.json --chain -c 50 -n 1000
```

### 3. 并行模式

如果两个接口没有依赖关系，可以独立并发测试：

```bash
# 并行测试（每个接口各发100个请求）
python concurrent_api_test_enhanced.py --config config_enhanced.json

# 不使用--chain参数即为并行模式
python concurrent_api_test_enhanced.py --config config.json -c 20 -n 500
```

## 📝 配置文件说明

### config_enhanced.json

```json
{
  "chain_mode": true,  // 是否启用链式模式
  "apis": [
    {
      "name": "PDF转换接口",
      "url": "https://api-pdf-pc.zhhainiao.com/pdfweb/convert",
      "headers": {...},
      "body": {
        "common": {
          "request_id": "{{request_id}}"  // 使用{{变量名}}作为占位符
        },
        ...
      },
      "extract_fields": [
        "data.convert_req_id",  // 从响应的data.convert_req_id提取
        "convert_req_id"        // 或从响应的convert_req_id提取（备选）
      ]
    },
    {
      "name": "查询进度接口",
      "url": "https://api-pdf-pc.zhhainiao.com/pdfweb/query_progress",
      "headers": {...},
      "body": {
        "common": {
          "request_id": "{{request_id}}"  // 自动替换为同一个request_id
        },
        "convert_req_id": "{{convert_req_id}}"  // 自动替换为提取的值
      }
    }
  ]
}
```

### 关键配置项

| 配置项 | 说明 | 示例 |
|--------|------|------|
| `chain_mode` | 是否启用链式模式 | `true` / `false` |
| `{{变量名}}` | 动态变量占位符 | `{{request_id}}`, `{{convert_req_id}}` |
| `extract_fields` | 从响应中提取的字段路径 | `["data.id", "result.code"]` |

## 💡 工作原理

### 链式模式执行流程

```
每个并发工作线程:
┌─────────────────────────────────────────────────────────┐
│ 1. 生成唯一的request_id (UUID)                          │
│    例如: "a1b2c3d4-e5f6-7890-abcd-ef1234567890"        │
├─────────────────────────────────────────────────────────┤
│ 2. 调用第一个接口 (PDF转换)                            │
│    - 替换body中的 {{request_id}}                       │
│    - 发送POST请求                                       │
│    - 解析响应: {"data": {"convert_req_id": "14845"}}  │
│    - 提取: convert_req_id = "14845"                    │
├─────────────────────────────────────────────────────────┤
│ 3. 调用第二个接口 (查询进度)                           │
│    - 使用相同的 request_id                             │
│    - 替换body中的 {{convert_req_id}} 为 "14845"       │
│    - 发送POST请求                                       │
└─────────────────────────────────────────────────────────┘
```

### 动态变量替换

脚本会自动查找并替换body中的 `{{变量名}}` 占位符：

- `{{request_id}}` - 自动生成的UUID
- `{{convert_req_id}}` - 从第一个接口响应中提取
- 支持任意自定义变量

### 数据提取路径

`extract_fields` 支持点号分隔的嵌套路径：

```json
响应: {
  "code": 0,
  "data": {
    "convert_req_id": "14845",
    "user": {
      "id": "123"
    }
  }
}

提取配置:
"extract_fields": [
  "data.convert_req_id",  // 提取 "14845"
  "data.user.id"          // 提取 "123"
]
```

## 🎯 使用示例

### 示例1: 轻量级链式测试

```bash
python concurrent_api_test_enhanced.py --config config_enhanced.json --chain -c 5 -n 20
```

- 5个并发
- 20条完整链路（20次转换 + 20次查询）

### 示例2: 中等压力链式测试

```bash
python concurrent_api_test_enhanced.py --config config_enhanced.json --chain -c 30 -n 500
```

- 30个并发
- 500条完整链路（500次转换 + 500次查询）

### 示例3: 高压力链式测试

```bash
python concurrent_api_test_enhanced.py --config config_enhanced.json --chain -c 100 -n 2000 -t 60
```

- 100个并发
- 2000条完整链路（2000次转换 + 2000次查询）
- 超时时间60秒

### 示例4: 并行独立测试（如果接口无依赖）

```bash
python concurrent_api_test_enhanced.py --config config.json -c 50 -n 1000
```

- 两个接口同时进行独立测试
- 每个接口各发1000个请求

## 📊 测试结果示例

```
================================================================================
开始高并发测试 - 2024-12-02 15:02:30
================================================================================

=== 链式测试模式 ===
接口调用顺序: PDF转换接口 -> 查询进度接口
并发数: 20, 总链条数: 100

================================================================================
测试结果汇总
================================================================================
总耗时: 25.63 秒

────────────────────────────────────────────────────────────────────────────────
API: PDF转换接口
────────────────────────────────────────────────────────────────────────────────
总请求数:   100
成功数:     98 (98.0%)
失败数:     2 (2.0%)

响应时间统计:
  平均:     245.67 ms
  中位数:   238.12 ms
  最小:     156.89 ms
  最大:     567.34 ms

QPS (每秒请求数): 3.90

状态码分布:
  200: 98 次
  0: 2 次

────────────────────────────────────────────────────────────────────────────────
API: 查询进度接口
────────────────────────────────────────────────────────────────────────────────
总请求数:   98
成功数:     98 (100.0%)
失败数:     0 (0.0%)

响应时间统计:
  平均:     123.45 ms
  中位数:   118.90 ms
  最小:     89.23 ms
  最大:     234.56 ms

QPS (每秒请求数): 3.82

状态码分布:
  200: 98 次

================================================================================
测试完成!
================================================================================
```

## ⚙️ 高级配置

### 自定义提取多个字段

```json
{
  "name": "复杂接口",
  "url": "http://api.example.com/complex",
  "body": {
    "user_id": "{{user_id}}",
    "task_id": "{{task_id}}",
    "session": "{{session_token}}"
  },
  "extract_fields": [
    "data.user_id",
    "data.task.id", 
    "session.token"
  ]
}
```

### 修改动态变量生成逻辑

如果需要自定义request_id格式，可以修改脚本中的 `generate_request_id` 方法：

```python
def generate_request_id(self) -> str:
    """生成唯一的request_id"""
    # 方式1: UUID (默认)
    return str(uuid.uuid4())
    
    # 方式2: 时间戳
    # return str(int(time.time() * 1000))
    
    # 方式3: 自定义格式
    # return f"REQ_{int(time.time())}_{uuid.uuid4().hex[:8]}"
```

## 🔧 常见问题

**Q: 如何知道第一个接口响应中的字段路径？**

A: 先单独调用一次接口查看响应结构，然后在 `extract_fields` 中配置路径。例如响应是 `{"data": {"id": "123"}}`，路径就是 `"data.id"`

**Q: 如果第一个接口失败了怎么办？**

A: 链式模式下，如果第一个接口失败，会终止本次链条，不会调用后续接口

**Q: 可以支持3个或更多接口的链式调用吗？**

A: 可以！只需在配置文件的 `apis` 数组中按顺序添加更多接口配置

**Q: 并行模式和链式模式有什么区别？**

A: 
- **并行模式**: 每个接口独立并发测试，互不影响
- **链式模式**: 按顺序调用接口，后面的接口依赖前面接口的响应数据

## 📌 注意事项

1. ⚠️ 链式模式下，总请求数是指完整链条数，实际请求数 = 链条数 × 接口数
2. ⚠️ 确保第一个接口的响应中包含需要提取的字段
3. ⚠️ 高并发可能对服务器造成压力，建议逐步增加并发数
4. ⚠️ 链式模式的QPS是每个接口的独立QPS，不是整体链路QPS

## 许可证

MIT License
