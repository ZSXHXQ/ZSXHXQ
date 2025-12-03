@echo off
chcp 65001 > nul
echo ========================================
echo      高并发API测试工具
echo ========================================
echo.
echo 正在启动测试...
echo 配置: 并发50, 总请求500
echo.

python concurrent_api_test_visual.py

echo.
echo ========================================
echo 测试完成！按任意键退出...
echo ========================================
pause > nul
