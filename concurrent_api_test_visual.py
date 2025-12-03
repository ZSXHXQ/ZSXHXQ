#!/usr/bin/env python3
"""
高并发POST接口测试脚本 - 可视化报告版
支持动态参数生成、接口间数据传递和HTML可视化报告
"""

import asyncio
import aiohttp
import time
import json
import uuid
import os
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from statistics import mean, median
from pathlib import Path
import argparse
import copy


@dataclass
class APIConfig:
    """API配置"""
    name: str
    url: str
    headers: Dict[str, str] = field(default_factory=dict)
    body: Dict = field(default_factory=dict)
    extract_fields: List[str] = field(default_factory=list)


@dataclass
class TestResult:
    """测试结果"""
    api_name: str
    total_requests: int = 0
    success_count: int = 0
    fail_count: int = 0
    response_times: List[float] = field(default_factory=list)
    error_messages: List[str] = field(default_factory=list)
    status_codes: Dict[int, int] = field(default_factory=dict)


class ConcurrentAPITester:
    """高并发API测试器 - 可视化版"""
    
    def __init__(self, api_configs: List[APIConfig], concurrency: int = 10, 
                 total_requests: int = 100, timeout: int = 30, 
                 chain_mode: bool = False):
        self.api_configs = api_configs
        self.concurrency = concurrency
        self.total_requests = total_requests
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.chain_mode = chain_mode
        self.results = {config.name: TestResult(api_name=config.name) 
                       for config in api_configs}
        self.start_time = None
        self.end_time = None
    
    def generate_request_id(self) -> str:
        """生成唯一的request_id"""
        return str(uuid.uuid4())
    
    def replace_dynamic_values(self, data: Any, replacements: Dict[str, Any]) -> Any:
        """递归替换数据中的动态值"""
        if isinstance(data, dict):
            return {k: self.replace_dynamic_values(v, replacements) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.replace_dynamic_values(item, replacements) for item in data]
        elif isinstance(data, str):
            result = data
            for placeholder, value in replacements.items():
                result = result.replace(f"{{{{{placeholder}}}}}", str(value))
            return result
        else:
            return data
    
    def extract_fields_from_response(self, response_data: Dict, 
                                     field_paths: List[str]) -> Dict[str, Any]:
        """从响应中提取字段"""
        extracted = {}
        for field_path in field_paths:
            keys = field_path.split('.')
            value = response_data
            
            try:
                for key in keys:
                    if isinstance(value, dict):
                        value = value.get(key)
                    else:
                        value = None
                        break
                
                if value is not None:
                    extracted[field_path.split('.')[-1]] = value
            except Exception:
                pass
        
        return extracted
    
    async def send_request(self, session: aiohttp.ClientSession, 
                          api_config: APIConfig,
                          dynamic_values: Optional[Dict[str, Any]] = None) -> Tuple[bool, float, int, str, Dict]:
        """发送单个请求"""
        body = copy.deepcopy(api_config.body)
        if dynamic_values:
            body = self.replace_dynamic_values(body, dynamic_values)
        
        start_time = time.time()
        try:
            async with session.post(
                api_config.url,
                headers=api_config.headers,
                json=body,
                timeout=self.timeout
            ) as response:
                response_text = await response.text()
                response_time = time.time() - start_time
                
                try:
                    response_data = json.loads(response_text)
                except json.JSONDecodeError:
                    response_data = {}
                
                return True, response_time, response.status, "", response_data
        except asyncio.TimeoutError:
            response_time = time.time() - start_time
            return False, response_time, 0, "请求超时", {}
        except Exception as e:
            response_time = time.time() - start_time
            return False, response_time, 0, str(e), {}
    
    async def chain_request_worker(self, session: aiohttp.ClientSession, queue: asyncio.Queue):
        """链式请求工作协程"""
        while True:
            try:
                _ = await queue.get()
                
                request_id = self.generate_request_id()
                dynamic_values = {"request_id": request_id}
                
                for api_config in self.api_configs:
                    success, response_time, status_code, error_msg, response_data = await self.send_request(
                        session, api_config, dynamic_values
                    )
                    
                    result = self.results[api_config.name]
                    result.total_requests += 1
                    result.response_times.append(response_time)
                    
                    if success:
                        result.success_count += 1
                        if api_config.extract_fields and response_data:
                            extracted = self.extract_fields_from_response(
                                response_data, api_config.extract_fields
                            )
                            dynamic_values.update(extracted)
                    else:
                        result.fail_count += 1
                        if error_msg:
                            result.error_messages.append(error_msg)
                        break
                    
                    result.status_codes[status_code] = result.status_codes.get(status_code, 0) + 1
                
                queue.task_done()
                
            except asyncio.CancelledError:
                break
    
    async def test_chain_mode(self):
        """链式模式测试"""
        print(f"\n=== 链式测试模式 ===")
        print(f"接口调用顺序: {' -> '.join([config.name for config in self.api_configs])}")
        print(f"并发数: {self.concurrency}, 总链条数: {self.total_requests}\n")
        
        queue = asyncio.Queue()
        for _ in range(self.total_requests):
            queue.put_nowait(None)
        
        async with aiohttp.ClientSession() as session:
            workers = [
                asyncio.create_task(self.chain_request_worker(session, queue))
                for _ in range(self.concurrency)
            ]
            
            await queue.join()
            
            for w in workers:
                w.cancel()
            
            await asyncio.gather(*workers, return_exceptions=True)
    
    async def run_tests(self):
        """运行测试"""
        self.start_time = time.time()
        print("=" * 80)
        print(f"开始高并发测试 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
        await self.test_chain_mode()
        
        self.end_time = time.time()
        total_time = self.end_time - self.start_time
        
        self.print_results(total_time)
        self.generate_html_report(total_time)
    
    def print_results(self, total_time: float):
        """打印测试结果"""
        print("\n" + "=" * 80)
        print("测试结果汇总")
        print("=" * 80)
        print(f"总耗时: {total_time:.2f} 秒\n")
        
        for api_name, result in self.results.items():
            print(f"\n{'─' * 80}")
            print(f"API: {api_name}")
            print(f"{'─' * 80}")
            print(f"总请求数:   {result.total_requests}")
            print(f"成功数:     {result.success_count} ({result.success_count/result.total_requests*100 if result.total_requests > 0 else 0:.1f}%)")
            print(f"失败数:     {result.fail_count} ({result.fail_count/result.total_requests*100 if result.total_requests > 0 else 0:.1f}%)")
            
            if result.response_times:
                print(f"\n响应时间统计:")
                print(f"  平均:     {mean(result.response_times)*1000:.2f} ms")
                print(f"  中位数:   {median(result.response_times)*1000:.2f} ms")
                print(f"  最小:     {min(result.response_times)*1000:.2f} ms")
                print(f"  最大:     {max(result.response_times)*1000:.2f} ms")
                
                if total_time > 0:
                    qps = result.total_requests / total_time
                    print(f"\nQPS (每秒请求数): {qps:.2f}")
            
            if result.status_codes:
                print(f"\n状态码分布:")
                for status_code, count in sorted(result.status_codes.items()):
                    print(f"  {status_code}: {count} 次")
        
        print("\n" + "=" * 80)
        print("测试完成!")
        print("=" * 80)
    
    def generate_html_report(self, total_time: float):
        """生成HTML可视化报告"""
        now = datetime.now()
        date_str = now.strftime('%Y-%m-%d')
        time_str = now.strftime('%H%M%S')
        
        # 创建报告目录结构: reports/2025-12-02/
        report_dir = Path('reports') / date_str
        report_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成文件名: test_report_152258.html
        filename = f"test_report_{time_str}.html"
        filepath = report_dir / filename
        
        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>API并发测试报告</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@3.9.1/dist/chart.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            min-height: 100vh;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }}
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
        }}
        .header .subtitle {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            padding: 30px;
            background: #f8f9fa;
        }}
        .summary-card {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            text-align: center;
            transition: transform 0.3s;
        }}
        .summary-card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 5px 20px rgba(0,0,0,0.15);
        }}
        .summary-card .value {{
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
            margin: 10px 0;
        }}
        .summary-card .label {{
            color: #666;
            font-size: 0.9em;
        }}
        .api-section {{
            margin: 30px;
            padding: 30px;
            background: white;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.05);
        }}
        .api-section h2 {{
            color: #333;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #667eea;
            font-size: 1.8em;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }}
        .stat-item {{
            padding: 15px;
            background: #f8f9fa;
            border-radius: 8px;
            border-left: 4px solid #667eea;
        }}
        .stat-item .stat-label {{
            color: #666;
            font-size: 0.9em;
            margin-bottom: 5px;
        }}
        .stat-item .stat-value {{
            color: #333;
            font-size: 1.4em;
            font-weight: bold;
        }}
        .chart-container {{
            margin: 30px 0;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
        }}
        .chart-wrapper {{
            position: relative;
            height: 300px;
        }}
        .success {{ color: #28a745; }}
        .danger {{ color: #dc3545; }}
        .warning {{ color: #ffc107; }}
        .info {{ color: #17a2b8; }}
        .footer {{
            text-align: center;
            padding: 20px;
            background: #f8f9fa;
            color: #666;
            font-size: 0.9em;
        }}
        .badge {{
            display: inline-block;
            padding: 5px 15px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: bold;
            margin: 5px;
        }}
        .badge-success {{ background: #d4edda; color: #155724; }}
        .badge-danger {{ background: #f8d7da; color: #721c24; }}
        .badge-info {{ background: #d1ecf1; color: #0c5460; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 API并发测试报告</h1>
            <div class="subtitle">测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
            <div class="subtitle">测试模式: {'链式调用模式' if self.chain_mode else '并行测试模式'}</div>
        </div>
        
        <div class="summary">
            <div class="summary-card">
                <div class="label">总耗时</div>
                <div class="value">{total_time:.2f}s</div>
            </div>
            <div class="summary-card">
                <div class="label">并发数</div>
                <div class="value">{self.concurrency}</div>
            </div>
            <div class="summary-card">
                <div class="label">{'总链条数' if self.chain_mode else '总请求数'}</div>
                <div class="value">{self.total_requests}</div>
            </div>
            <div class="summary-card">
                <div class="label">接口数量</div>
                <div class="value">{len(self.api_configs)}</div>
            </div>
        </div>
"""
        
        # 为每个API生成详细报告
        for api_name, result in self.results.items():
            api_config = next((c for c in self.api_configs if c.name == api_name), None)
            success_rate = result.success_count / result.total_requests * 100 if result.total_requests > 0 else 0
            avg_time = mean(result.response_times) * 1000 if result.response_times else 0
            median_time = median(result.response_times) * 1000 if result.response_times else 0
            min_time = min(result.response_times) * 1000 if result.response_times else 0
            max_time = max(result.response_times) * 1000 if result.response_times else 0
            qps = result.total_requests / total_time if total_time > 0 else 0
            
            status_badges = ""
            for status_code, count in sorted(result.status_codes.items()):
                badge_class = "badge-success" if status_code == 200 else "badge-danger" if status_code >= 400 else "badge-info"
                status_badges += f'<span class="badge {badge_class}">HTTP {status_code}: {count}次</span>'
            
            html_content += f"""
        <div class="api-section">
            <h2>{api_name}</h2>
            <p style="color: #666; margin-bottom: 20px;"><strong>URL:</strong> {api_config.url if api_config else 'N/A'}</p>
            
            <div class="stats-grid">
                <div class="stat-item">
                    <div class="stat-label">总请求数</div>
                    <div class="stat-value">{result.total_requests}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label">成功数</div>
                    <div class="stat-value success">{result.success_count} ({success_rate:.1f}%)</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label">失败数</div>
                    <div class="stat-value danger">{result.fail_count}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label">QPS (请求/秒)</div>
                    <div class="stat-value info">{qps:.2f}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label">平均响应时间</div>
                    <div class="stat-value">{avg_time:.2f} ms</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label">中位数响应时间</div>
                    <div class="stat-value">{median_time:.2f} ms</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label">最小响应时间</div>
                    <div class="stat-value">{min_time:.2f} ms</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label">最大响应时间</div>
                    <div class="stat-value">{max_time:.2f} ms</div>
                </div>
            </div>
            
            <div style="margin: 20px 0;">
                <strong>状态码分布:</strong><br>
                {status_badges}
            </div>
            
            <div class="chart-container">
                <h3 style="margin-bottom: 15px;">响应时间分布</h3>
                <div class="chart-wrapper">
                    <canvas id="chart_{api_name.replace(' ', '_')}"></canvas>
                </div>
            </div>
        </div>
"""
        
        html_content += """
        <div class="footer">
            <p>📊 由高并发API测试工具自动生成</p>
            <p>Powered by Python + aiohttp + Chart.js</p>
        </div>
    </div>
    
    <script>
"""
        
        # 为每个API生成图表
        for api_name, result in self.results.items():
            if result.response_times:
                # 计算响应时间分布（分段统计）
                bins = [0, 100, 200, 500, 1000, 2000, 5000, float('inf')]
                bin_labels = ['0-100ms', '100-200ms', '200-500ms', '500ms-1s', '1-2s', '2-5s', '5s+']
                bin_counts = [0] * len(bin_labels)
                
                for rt in result.response_times:
                    rt_ms = rt * 1000
                    for i, (low, high) in enumerate(zip(bins[:-1], bins[1:])):
                        if low <= rt_ms < high:
                            bin_counts[i] += 1
                            break
                
                chart_id = f"chart_{api_name.replace(' ', '_')}"
                html_content += f"""
        new Chart(document.getElementById('{chart_id}'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(bin_labels)},
                datasets: [{{
                    label: '请求数量',
                    data: {json.dumps(bin_counts)},
                    backgroundColor: 'rgba(102, 126, 234, 0.6)',
                    borderColor: 'rgba(102, 126, 234, 1)',
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    legend: {{
                        display: false
                    }}
                }},
                scales: {{
                    y: {{
                        beginAtZero: true,
                        ticks: {{
                            precision: 0
                        }}
                    }}
                }}
            }}
        }});
"""
        
        html_content += """
    </script>
</body>
</html>
"""
        
        # 写入HTML文件
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # 打印成功信息
        abs_path = filepath.absolute()
        try:
            print(f"\n✅ HTML可视化报告已生成:")
            print(f"   📁 保存位置: {abs_path}")
            print(f"   📅 日期文件夹: reports/{date_str}/")
        except UnicodeEncodeError:
            print(f"\n[OK] HTML可视化报告已生成:")
            print(f"   保存位置: {abs_path}")
            print(f"   日期文件夹: reports/{date_str}/")
        
        # 自动在浏览器中打开报告
        try:
            import webbrowser
            webbrowser.open(str(abs_path))
            print(f"   🌐 正在浏览器中打开报告...")
        except Exception:
            pass
        
        return abs_path


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='高并发POST接口测试工具 - 可视化版')
    parser.add_argument('-c', '--concurrency', type=int, default=50,
                       help='并发数 (默认: 50)')
    parser.add_argument('-n', '--requests', type=int, default=500,
                       help='总请求数 (默认: 500)')
    parser.add_argument('-t', '--timeout', type=int, default=60,
                       help='请求超时时间/秒 (默认: 60)')
    parser.add_argument('--config', type=str, default='config_enhanced.json',
                       help='配置文件路径 (默认: config_enhanced.json)')
    
    args = parser.parse_args()
    
    # 加载配置文件
    try:
        with open(args.config, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
            api_configs = [
                APIConfig(
                    name=api['name'],
                    url=api['url'],
                    headers=api.get('headers', {}),
                    body=api.get('body', {}),
                    extract_fields=api.get('extract_fields', [])
                )
                for api in config_data['apis']
            ]
    except FileNotFoundError:
        print(f"❌ 配置文件未找到: {args.config}")
        print("💡 请确保配置文件存在，或使用 --config 参数指定其他配置文件")
        return
    
    tester = ConcurrentAPITester(
        api_configs=api_configs,
        concurrency=args.concurrency,
        total_requests=args.requests,
        timeout=args.timeout,
        chain_mode=True
    )
    
    asyncio.run(tester.run_tests())


if __name__ == "__main__":
    main()
