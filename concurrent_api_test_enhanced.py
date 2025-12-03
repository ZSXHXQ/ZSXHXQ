#!/usr/bin/env python3
"""
高并发POST接口测试脚本 - 增强版
支持动态参数生成和接口间数据传递
"""

import asyncio
import aiohttp
import time
import json
import uuid
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from statistics import mean, median
import argparse
import copy


@dataclass
class APIConfig:
    """API配置"""
    name: str
    url: str
    headers: Dict[str, str] = field(default_factory=dict)
    body: Dict = field(default_factory=dict)
    extract_fields: List[str] = field(default_factory=list)  # 需要从响应中提取的字段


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
    """高并发API测试器 - 增强版"""
    
    def __init__(self, api_configs: List[APIConfig], concurrency: int = 10, 
                 total_requests: int = 100, timeout: int = 30, 
                 chain_mode: bool = False):
        """
        初始化测试器
        
        Args:
            api_configs: API配置列表
            concurrency: 并发数
            total_requests: 总请求数（链式模式下为总链条数）
            timeout: 请求超时时间（秒）
            chain_mode: 是否为链式模式（接口间有依赖关系）
        """
        self.api_configs = api_configs
        self.concurrency = concurrency
        self.total_requests = total_requests
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.chain_mode = chain_mode
        self.results = {config.name: TestResult(api_name=config.name) 
                       for config in api_configs}
    
    def generate_request_id(self) -> str:
        """生成唯一的request_id"""
        return str(uuid.uuid4())
    
    def replace_dynamic_values(self, data: Any, replacements: Dict[str, Any]) -> Any:
        """
        递归替换数据中的动态值
        
        Args:
            data: 要处理的数据（可以是dict、list或其他类型）
            replacements: 替换映射 {占位符: 实际值}
        """
        if isinstance(data, dict):
            return {k: self.replace_dynamic_values(v, replacements) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.replace_dynamic_values(item, replacements) for item in data]
        elif isinstance(data, str):
            # 替换字符串中的占位符
            result = data
            for placeholder, value in replacements.items():
                result = result.replace(f"{{{{{placeholder}}}}}", str(value))
            return result
        else:
            return data
    
    def extract_fields_from_response(self, response_data: Dict, 
                                     field_paths: List[str]) -> Dict[str, Any]:
        """
        从响应中提取字段
        
        Args:
            response_data: 响应数据
            field_paths: 字段路径列表，支持点号分隔的嵌套路径
        
        Returns:
            提取的字段字典
        """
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
                    extracted[field_path] = value
            except Exception:
                pass
        
        return extracted
    
    async def send_request(self, session: aiohttp.ClientSession, 
                          api_config: APIConfig,
                          dynamic_values: Optional[Dict[str, Any]] = None) -> Tuple[bool, float, int, str, Dict]:
        """
        发送单个请求
        
        Args:
            session: aiohttp会话
            api_config: API配置
            dynamic_values: 动态值字典
        
        Returns:
            (是否成功, 响应时间, 状态码, 错误信息, 响应数据)
        """
        # 准备请求体，替换动态值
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
                
                # 尝试解析JSON响应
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
        """链式请求工作协程 - 按顺序调用多个API"""
        while True:
            try:
                _ = await queue.get()
                
                # 生成本次请求链的request_id
                request_id = self.generate_request_id()
                dynamic_values = {"request_id": request_id}
                
                # 按顺序执行每个API
                for api_config in self.api_configs:
                    success, response_time, status_code, error_msg, response_data = await self.send_request(
                        session, api_config, dynamic_values
                    )
                    
                    # 记录结果
                    result = self.results[api_config.name]
                    result.total_requests += 1
                    result.response_times.append(response_time)
                    
                    if success:
                        result.success_count += 1
                        
                        # 提取需要传递给下一个接口的字段
                        if api_config.extract_fields and response_data:
                            extracted = self.extract_fields_from_response(
                                response_data, api_config.extract_fields
                            )
                            dynamic_values.update(extracted)
                    else:
                        result.fail_count += 1
                        if error_msg:
                            result.error_messages.append(error_msg)
                        # 如果某个接口失败，终止本次链条
                        break
                    
                    result.status_codes[status_code] = result.status_codes.get(status_code, 0) + 1
                
                queue.task_done()
                
            except asyncio.CancelledError:
                break
    
    async def worker(self, session: aiohttp.ClientSession, 
                    api_config: APIConfig, queue: asyncio.Queue):
        """普通工作协程 - 独立并发测试"""
        while True:
            try:
                _ = await queue.get()
                
                # 生成本次请求的request_id
                request_id = self.generate_request_id()
                dynamic_values = {"request_id": request_id}
                
                success, response_time, status_code, error_msg, _ = await self.send_request(
                    session, api_config, dynamic_values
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
                
                result.status_codes[status_code] = result.status_codes.get(status_code, 0) + 1
                
                queue.task_done()
                
            except asyncio.CancelledError:
                break
    
    async def test_chain_mode(self):
        """链式模式测试 - 接口间有依赖关系"""
        print(f"\n=== 链式测试模式 ===")
        print(f"接口调用顺序: {' -> '.join([config.name for config in self.api_configs])}")
        print(f"并发数: {self.concurrency}, 总链条数: {self.total_requests}\n")
        
        # 创建任务队列
        queue = asyncio.Queue()
        for _ in range(self.total_requests):
            queue.put_nowait(None)
        
        # 创建会话和工作协程
        async with aiohttp.ClientSession() as session:
            workers = [
                asyncio.create_task(self.chain_request_worker(session, queue))
                for _ in range(self.concurrency)
            ]
            
            await queue.join()
            
            for w in workers:
                w.cancel()
            
            await asyncio.gather(*workers, return_exceptions=True)
    
    async def test_parallel_mode(self):
        """并行模式测试 - 接口独立并发"""
        print(f"\n=== 并行测试模式 ===")
        print(f"并发数: {self.concurrency}, 每个接口请求数: {self.total_requests}\n")
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            
            for api_config in self.api_configs:
                print(f"准备测试: [{api_config.name}] {api_config.url}")
                
                # 为每个API创建队列和工作协程
                queue = asyncio.Queue()
                for _ in range(self.total_requests):
                    queue.put_nowait(None)
                
                workers = [
                    asyncio.create_task(self.worker(session, api_config, queue))
                    for _ in range(self.concurrency)
                ]
                
                # 添加到任务列表
                tasks.append((queue, workers))
            
            # 等待所有队列完成
            for queue, workers in tasks:
                await queue.join()
                for w in workers:
                    w.cancel()
                await asyncio.gather(*workers, return_exceptions=True)
    
    async def run_tests(self):
        """运行测试"""
        start_time = time.time()
        print("=" * 80)
        print(f"开始高并发测试 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
        if self.chain_mode:
            await self.test_chain_mode()
        else:
            await self.test_parallel_mode()
        
        total_time = time.time() - start_time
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
            
            if result.error_messages:
                print(f"\n错误信息 (前5条):")
                for i, error in enumerate(result.error_messages[:5], 1):
                    print(f"  {i}. {error}")
        
        print("\n" + "=" * 80)
        print("测试完成!")
        print("=" * 80)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='高并发POST接口测试工具 - 增强版')
    parser.add_argument('-c', '--concurrency', type=int, default=10,
                       help='并发数 (默认: 10)')
    parser.add_argument('-n', '--requests', type=int, default=100,
                       help='总请求数 (默认: 100)')
    parser.add_argument('-t', '--timeout', type=int, default=30,
                       help='请求超时时间/秒 (默认: 30)')
    parser.add_argument('--config', type=str,
                       help='配置文件路径 (JSON格式)')
    parser.add_argument('--chain', action='store_true',
                       help='启用链式模式（接口间有依赖关系）')
    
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
                    body=api.get('body', {}),
                    extract_fields=api.get('extract_fields', [])
                )
                for api in config_data['apis']
            ]
            
            # 如果配置文件中指定了模式
            if 'chain_mode' in config_data:
                args.chain = config_data['chain_mode']
    else:
        # 默认配置示例
        api_configs = [
            APIConfig(
                name="PDF转换接口",
                url="https://api-pdf-pc.zhhainiao.com/pdfweb/convert",
                headers={"Content-Type": "application/json"},
                body={
                    "common": {
                        "app_id": "3",
                        "channel": "3088",
                        "is_tourist": False,
                        "request_id": "{{request_id}}",
                        "token": "2cfc953349694b998e89ae6682543ad3ba52bd18",
                        "uid": "1447500395748134912"
                    },
                    "convert_type": 2,
                    "file_length": 2866996,
                    "file_type": "pdf",
                    "filename": "退款.pdf",
                    "is_scanned_pdf": True,
                    "md5": "be66dcf0785d6c714e989852436e22b7",
                    "pages": 4,
                    "target_file_type": "docx"
                },
                extract_fields=["data.convert_req_id", "convert_req_id"]
            ),
            APIConfig(
                name="查询进度接口",
                url="https://api-pdf-pc.zhhainiao.com/pdfweb/query_progress",
                headers={"Content-Type": "application/json"},
                body={
                    "common": {
                        "app_id": "3",
                        "channel": "3088",
                        "is_tourist": False,
                        "request_id": "{{request_id}}",
                        "token": "2cfc9b2c88c404f2c475649ffa1354f97949b617",
                        "uid": "1447500395748134912"
                    },
                    "convert_req_id": "{{convert_req_id}}"
                }
            )
        ]
        
        print("\n⚠️  使用默认配置（链式模式）")
        print("   通过 --config 参数指定配置文件\n")
        args.chain = True  # 默认使用链式模式
    
    # 创建测试器并运行
    tester = ConcurrentAPITester(
        api_configs=api_configs,
        concurrency=args.concurrency,
        total_requests=args.requests,
        timeout=args.timeout,
        chain_mode=args.chain
    )
    
    # 运行测试
    asyncio.run(tester.run_tests())


if __name__ == "__main__":
    main()
