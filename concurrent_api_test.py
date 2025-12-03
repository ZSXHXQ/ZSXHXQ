#!/usr/bin/env python3
"""
高并发POST接口测试脚本
支持同时测试2个POST接口，提供详细的性能统计
"""

import asyncio
import aiohttp
import time
import json
from datetime import datetime
from typing import Dict, List, Tuple
from dataclasses import dataclass, field
from statistics import mean, median
import argparse


@dataclass
class APIConfig:
    """API配置"""
    name: str
    url: str
    headers: Dict[str, str] = field(default_factory=dict)
    body: Dict = field(default_factory=dict)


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
    """高并发API测试器"""
    
    def __init__(self, api_configs: List[APIConfig], concurrency: int = 10, 
                 total_requests: int = 100, timeout: int = 30):
        """
        初始化测试器
        
        Args:
            api_configs: API配置列表
            concurrency: 并发数
            total_requests: 每个API的总请求数
            timeout: 请求超时时间（秒）
        """
        self.api_configs = api_configs
        self.concurrency = concurrency
        self.total_requests = total_requests
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.results = {config.name: TestResult(api_name=config.name) 
                       for config in api_configs}
    
    async def send_request(self, session: aiohttp.ClientSession, 
                          api_config: APIConfig) -> Tuple[bool, float, int, str]:
        """
        发送单个请求
        
        Returns:
            (是否成功, 响应时间, 状态码, 错误信息)
        """
        start_time = time.time()
        try:
            async with session.post(
                api_config.url,
                headers=api_config.headers,
                json=api_config.body,
                timeout=self.timeout
            ) as response:
                await response.text()  # 读取响应内容
                response_time = time.time() - start_time
                return True, response_time, response.status, ""
        except asyncio.TimeoutError:
            response_time = time.time() - start_time
            return False, response_time, 0, "请求超时"
        except Exception as e:
            response_time = time.time() - start_time
            return False, response_time, 0, str(e)
    
    async def worker(self, session: aiohttp.ClientSession, 
                    api_config: APIConfig, queue: asyncio.Queue):
        """工作协程"""
        while True:
            try:
                # 从队列获取任务
                _ = await queue.get()
                
                # 发送请求
                success, response_time, status_code, error_msg = await self.send_request(
                    session, api_config
                )
                
                # 记录结果
                result = self.results[api_config.name]
                result.total_requests += 1
                result.response_times.append(response_time)
                
                if success:
                    result.success_count += 1
                else:
                    result.fail_count += 1
                    if error_msg:
                        result.error_messages.append(error_msg)
                
                # 记录状态码
                result.status_codes[status_code] = result.status_codes.get(status_code, 0) + 1
                
                # 标记任务完成
                queue.task_done()
                
            except asyncio.CancelledError:
                break
    
    async def test_api(self, api_config: APIConfig):
        """测试单个API"""
        print(f"\n开始测试 [{api_config.name}]: {api_config.url}")
        print(f"并发数: {self.concurrency}, 总请求数: {self.total_requests}")
        
        # 创建任务队列
        queue = asyncio.Queue()
        for _ in range(self.total_requests):
            queue.put_nowait(None)
        
        # 创建会话和工作协程
        async with aiohttp.ClientSession() as session:
            workers = [
                asyncio.create_task(self.worker(session, api_config, queue))
                for _ in range(self.concurrency)
            ]
            
            # 等待所有任务完成
            await queue.join()
            
            # 取消工作协程
            for w in workers:
                w.cancel()
            
            await asyncio.gather(*workers, return_exceptions=True)
    
    async def run_tests(self):
        """运行所有测试"""
        start_time = time.time()
        print("=" * 80)
        print(f"开始高并发测试 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
        # 并发测试所有API
        tasks = [self.test_api(config) for config in self.api_configs]
        await asyncio.gather(*tasks)
        
        total_time = time.time() - start_time
        
        # 打印结果
        self.print_results(total_time)
    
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
            print(f"成功数:     {result.success_count} ({result.success_count/result.total_requests*100:.1f}%)")
            print(f"失败数:     {result.fail_count} ({result.fail_count/result.total_requests*100:.1f}%)")
            
            if result.response_times:
                print(f"\n响应时间统计:")
                print(f"  平均:     {mean(result.response_times)*1000:.2f} ms")
                print(f"  中位数:   {median(result.response_times)*1000:.2f} ms")
                print(f"  最小:     {min(result.response_times)*1000:.2f} ms")
                print(f"  最大:     {max(result.response_times)*1000:.2f} ms")
                
                # 计算QPS
                qps = result.total_requests / total_time
                print(f"\nQPS (每秒请求数): {qps:.2f}")
            
            if result.status_codes:
                print(f"\n状态码分布:")
                for status_code, count in sorted(result.status_codes.items()):
                    print(f"  {status_code}: {count} 次")
            
            if result.error_messages:
                print(f"\n错误信息 (前5条):")
                for i, error in enumerate(result.error_messages[:5], 1):
                    print(f"  {i}. {error}")
        
        print("\n" + "=" * 80)
        print("测试完成!")
        print("=" * 80)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='高并发POST接口测试工具')
    parser.add_argument('-c', '--concurrency', type=int, default=10,
                       help='并发数 (默认: 10)')
    parser.add_argument('-n', '--requests', type=int, default=100,
                       help='每个API的总请求数 (默认: 100)')
    parser.add_argument('-t', '--timeout', type=int, default=30,
                       help='请求超时时间/秒 (默认: 30)')
    parser.add_argument('--config', type=str,
                       help='配置文件路径 (JSON格式)')
    
    args = parser.parse_args()
    
    # 从配置文件加载或使用默认配置
    if args.config:
        with open(args.config, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
            api_configs = [
                APIConfig(
                    name=api['name'],
                    url=api['url'],
                    headers=api.get('headers', {}),
                    body=api.get('body', {})
                )
                for api in config_data['apis']
            ]
    else:
        # 默认配置示例
        api_configs = [
            APIConfig(
                name="API-1",
                url="http://localhost:8000/api/test1",
                headers={"Content-Type": "application/json"},
                body={"test": "data1", "timestamp": int(time.time())}
            ),
            APIConfig(
                name="API-2",
                url="http://localhost:8000/api/test2",
                headers={"Content-Type": "application/json"},
                body={"test": "data2", "timestamp": int(time.time())}
            )
        ]
        
        print("\n⚠️  使用默认配置，请通过 --config 参数指定配置文件")
        print("   或直接修改脚本中的 api_configs 配置\n")
    
    # 创建测试器并运行
    tester = ConcurrentAPITester(
        api_configs=api_configs,
        concurrency=args.concurrency,
        total_requests=args.requests,
        timeout=args.timeout
    )
    
    # 运行测试
    asyncio.run(tester.run_tests())


if __name__ == "__main__":
    main()
