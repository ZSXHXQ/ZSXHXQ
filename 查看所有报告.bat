@echo off
chcp 65001 > nul
echo ========================================
echo      查看所有测试报告
echo ========================================
echo.

if not exist "reports" (
    echo ❌ reports 文件夹不存在
    echo    还没有生成过测试报告
    pause
    exit /b
)

echo 📁 reports 文件夹结构:
echo.
tree /F reports
echo.
echo ========================================
echo 提示: 双击任意 .html 文件即可查看报告
echo ========================================
pause
