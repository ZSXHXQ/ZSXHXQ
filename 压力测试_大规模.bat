@echo off
chcp 65001 > nul
echo ========================================
echo      压力测试 (大规模)
echo ========================================
echo 配置: 并发100, 总请求2000
echo 警告: 这将对服务器产生较大压力！
echo.

python concurrent_api_test_visual.py -c 100 -n 2000 -t 120

echo.
echo 测试完成！按任意键退出...
pause > nul
