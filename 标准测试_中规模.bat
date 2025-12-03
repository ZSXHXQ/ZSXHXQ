@echo off
chcp 65001 > nul
echo ========================================
echo      标准测试 (中等规模)
echo ========================================
echo 配置: 并发50, 总请求500
echo.

python concurrent_api_test_visual.py -c 50 -n 500

echo.
echo 测试完成！按任意键退出...
pause > nul
