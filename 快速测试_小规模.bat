@echo off
chcp 65001 > nul
echo ========================================
echo      快速测试 (小规模)
echo ========================================
echo 配置: 并发10, 总请求50
echo.

python concurrent_api_test_visual.py -c 10 -n 50

echo.
echo 测试完成！按任意键退出...
pause > nul
