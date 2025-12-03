#!/usr/bin/env python3
"""
清理旧的测试报告
删除指定天数之前的测试报告文件夹
"""

import os
import shutil
import argparse
from datetime import datetime, timedelta
from pathlib import Path


def clean_old_reports(days: int, dry_run: bool = False):
    """
    清理旧的测试报告
    
    Args:
        days: 保留最近多少天的报告
        dry_run: 仅预览，不实际删除
    """
    reports_dir = Path('reports')
    
    if not reports_dir.exists():
        print("❌ reports 文件夹不存在")
        return
    
    # 计算截止日期
    cutoff_date = datetime.now() - timedelta(days=days)
    cutoff_str = cutoff_date.strftime('%Y-%m-%d')
    
    print("=" * 60)
    print(f"清理旧报告工具")
    print("=" * 60)
    print(f"保留天数: 最近 {days} 天")
    print(f"截止日期: {cutoff_str}")
    print(f"模式: {'预览模式（不会实际删除）' if dry_run else '删除模式'}")
    print("=" * 60)
    
    deleted_count = 0
    deleted_size = 0
    kept_count = 0
    
    # 遍历所有日期文件夹
    for date_folder in sorted(reports_dir.iterdir()):
        if not date_folder.is_dir():
            continue
        
        folder_name = date_folder.name
        
        # 跳过 README 等特殊文件
        if not folder_name[0].isdigit():
            continue
        
        try:
            # 解析文件夹日期
            folder_date = datetime.strptime(folder_name, '%Y-%m-%d')
            
            if folder_date < cutoff_date:
                # 需要删除
                folder_size = sum(f.stat().st_size for f in date_folder.rglob('*') if f.is_file())
                file_count = len(list(date_folder.glob('*.html')))
                
                print(f"🗑️  删除: {folder_name} ({file_count} 个报告, {folder_size/1024:.1f} KB)")
                
                if not dry_run:
                    shutil.rmtree(date_folder)
                
                deleted_count += file_count
                deleted_size += folder_size
            else:
                # 保留
                file_count = len(list(date_folder.glob('*.html')))
                print(f"✅ 保留: {folder_name} ({file_count} 个报告)")
                kept_count += file_count
                
        except ValueError:
            print(f"⚠️  跳过: {folder_name} (无效的日期格式)")
    
    print("=" * 60)
    print("清理结果:")
    print(f"  保留报告: {kept_count} 个")
    if dry_run:
        print(f"  将要删除: {deleted_count} 个报告 ({deleted_size/1024:.1f} KB)")
    else:
        print(f"  已删除: {deleted_count} 个报告 ({deleted_size/1024:.1f} KB)")
    print("=" * 60)
    
    if dry_run and deleted_count > 0:
        print("\n💡 这是预览模式，没有实际删除文件")
        print("   如需真正删除，请去掉 --dry-run 参数")


def main():
    parser = argparse.ArgumentParser(description='清理旧的测试报告')
    parser.add_argument('--days', type=int, default=7,
                       help='保留最近多少天的报告 (默认: 7)')
    parser.add_argument('--dry-run', action='store_true',
                       help='预览模式，不实际删除')
    
    args = parser.parse_args()
    
    if args.days < 1:
        print("❌ 天数必须大于0")
        return
    
    clean_old_reports(args.days, args.dry_run)


if __name__ == "__main__":
    main()
