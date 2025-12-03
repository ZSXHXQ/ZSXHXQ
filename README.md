# 高并发POST接口测试工具

这是一个基于Python asyncio和aiohttp的高并发API测试脚本，支持同时测试多个POST接口。

## 功能特性

✅ **高并发测试** - 使用异步IO实现真正的高并发
✅ **双接口支持** - 同时测试2个或多个POST接口
✅ **详细统计** - 提供响应时间、QPS、成功率等详细数据
✅ **灵活配置** - 支持JSON配置文件或命令行参数
✅ **错误追踪** - 记录失败请求和错误信息
✅ **状态码分析** - 统计HTTP状态码分布

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### 方式1: 使用配置文件（推荐）

1. 编辑 `config.json` 文件，配置你的API信息：

```json
{
  "apis": [
    {
      "name": "测试接口1",
      "url": "http://your-api.com/endpoint1",
      "headers": {
        "Content-Type": "application/json",
        "Authorization": "Bearer your-token"
      },
      "body": {
        "key": "value"
      }
    },
    {
      "name": "测试接口2",
      "url": "http://your-api.com/endpoint2",
      "headers": {
        "Content-Type": "application/json"
      },
      "body": {
        "key": "value"
      }
    }
  ]
}
```

2. 运行测试：

```bash
# 基础使用
python concurrent_api_test.py --config config.json

# 自定义并发数和请求数
python concurrent_api_test.py --config config.json -c 50 -n 1000

# 设置超时时间
python concurrent_api_test.py --config config.json -t 60
```

### 方式2: 直接修改脚本

编辑 `concurrent_api_test.py` 文件中的 `main()` 函数，修改默认的 `api_configs`：

```python
api_configs = [
    APIConfig(
        name="我的接口1",
        url="http://your-api.com/endpoint1",
        headers={"Content-Type": "application/json"},
        body={"test": "data"}
    ),
    APIConfig(
        name="我的接口2",
        url="http://your-api.com/endpoint2",
        headers={"Content-Type": "application/json"},
        body={"test": "data"}
    )
]
```

然后运行：

```bash
python concurrent_api_test.py -c 20 -n 500
```

## 命令行参数

| 参数 | 简写 | 说明 | 默认值 |
|------|------|------|--------|
| --config | - | 配置文件路径 | 无 |
| --concurrency | -c | 并发数 | 10 |
| --requests | -n | 每个API的总请求数 | 100 |
| --timeout | -t | 请求超时时间(秒) | 30 |

## 使用示例

### 示例1: 低并发测试
```bash
python concurrent_api_test.py --config config.json -c 5 -n 50
```

### 示例2: 中等并发测试
```bash
python concurrent_api_test.py --config config.json -c 50 -n 500
```

### 示例3: 高并发压测
```bash
python concurrent_api_test.py --config config.json -c 200 -n 5000
```

### 示例4: 超长时间压测
```bash
python concurrent_api_test.py --config config.json -c 100 -n 10000 -t 120
```

## 输出结果示例

```
================================================================================
开始高并发测试 - 2024-12-02 14:57:30
================================================================================

开始测试 [测试接口1]: http://localhost:8000/api/endpoint1
并发数: 50, 总请求数: 1000

开始测试 [测试接口2]: http://localhost:8000/api/endpoint2
并发数: 50, 总请求数: 1000

================================================================================
测试结果汇总
================================================================================
总耗时: 10.52 秒

────────────────────────────────────────────────────────────────────────────────
API: 测试接口1
────────────────────────────────────────────────────────────────────────────────
总请求数:   1000
成功数:     998 (99.8%)
失败数:     2 (0.2%)

响应时间统计:
  平均:     25.63 ms
  中位数:   23.45 ms
  最小:     15.23 ms
  最大:     156.78 ms

QPS (每秒请求数): 95.06

状态码分布:
  200: 998 次
  0: 2 次

────────────────────────────────────────────────────────────────────────────────
API: 测试接口2
────────────────────────────────────────────────────────────────────────────────
总请求数:   1000
成功数:     1000 (100.0%)
失败数:     0 (0.0%)

响应时间统计:
  平均:     22.15 ms
  中位数:   21.08 ms
  最小:     12.34 ms
  最大:     89.45 ms

QPS (每秒请求数): 95.06

状态码分布:
  200: 1000 次

================================================================================
测试完成!
================================================================================
```

## 注意事项

⚠️ **重要提示**：

1. 请确保你有权限对目标API进行压力测试
2. 高并发测试可能会对服务器造成较大压力，请谨慎使用
3. 建议先从低并发开始测试，逐步增加
4. 注意配置合理的超时时间，避免大量请求堆积
5. 测试生产环境前，请先在测试环境验证

## 常见问题

**Q: 如何测试需要认证的接口？**
A: 在配置文件的 `headers` 中添加认证信息，如 `"Authorization": "Bearer your-token"`

**Q: 如何测试不同的请求体？**
A: 修改配置文件中每个API的 `body` 字段

**Q: 可以测试超过2个接口吗？**
A: 可以，只需在配置文件的 `apis` 数组中添加更多接口配置

**Q: 如何保存测试结果？**
A: 可以使用输出重定向：`python concurrent_api_test.py --config config.json > results.txt`

## 许可证

MIT License
