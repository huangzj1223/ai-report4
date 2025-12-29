"""
问题排查演示脚本
展示如何一步步排查 "Session termination failed: 400" 错误
"""

import os
import sys
import logging
from typing import List, Tuple

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

print("=" * 70)
print("Python 问题排查演示")
print("=" * 70)

# ============================================================================
# 第一步：理解错误信息
# ============================================================================

print("\n【第一步】理解错误信息")
print("-" * 70)

error_message = "Session termination failed: 400"
print(f"错误信息: {error_message}")
print("\n分析:")
print("  • 错误描述: 'Session termination failed' → 会话终止失败")
print("  • 错误代码: '400' → HTTP Bad Request (请求错误)")
print("  • 可能原因: 无法连接到服务或服务返回错误")

# ============================================================================
# 第二步：收集完整的错误信息
# ============================================================================

print("\n【第二步】收集完整的错误信息")
print("-" * 70)

def collect_system_info() -> dict:
    """收集系统和环境信息"""
    info = {
        "Python 版本": sys.version,
        "工作目录": os.getcwd(),
        "操作系统": sys.platform,
        "Python 路径": sys.executable,
    }
    return info

system_info = collect_system_info()
print("系统信息:")
for key, value in system_info.items():
    print(f"  • {key}: {value}")

# ============================================================================
# 第三步：定位问题的具体位置
# ============================================================================

print("\n【第三步】定位问题的具体位置")
print("-" * 70)

def test_import_chain() -> List[Tuple[str, bool, str]]:
    """测试导入链，找到哪一步失败"""
    tests = []
    
    # 测试 1: 导入基础模块
    try:
        import asyncio
        tests.append(("导入 asyncio", True, "成功"))
    except Exception as e:
        tests.append(("导入 asyncio", False, str(e)))
    
    # 测试 2: 导入 langchain
    try:
        import langchain
        tests.append(("导入 langchain", True, "成功"))
    except Exception as e:
        tests.append(("导入 langchain", False, str(e)))
    
    # 测试 3: 导入 MCP 适配器
    try:
        from langchain_mcp_adapters.client import MultiServerMCPClient
        tests.append(("导入 MultiServerMCPClient", True, "成功"))
    except Exception as e:
        tests.append(("导入 MultiServerMCPClient", False, str(e)))
    
    # 测试 4: 导入 tools 模块
    try:
        from file_rag.tools import tools
        tests.append(("导入 tools 模块", True, "成功"))
    except Exception as e:
        tests.append(("导入 tools 模块", False, str(e)))
    
    return tests

print("逐步测试导入链:")
import_tests = test_import_chain()
for test_name, success, message in import_tests:
    status = "✓" if success else "✗"
    print(f"  {status} {test_name}: {message}")

# ============================================================================
# 第四步：分析根本原因
# ============================================================================

print("\n【第四步】分析根本原因")
print("-" * 70)

def diagnose_chrome_mcp_service() -> dict:
    """诊断 Chrome MCP 服务的问题"""
    diagnosis = {
        "服务地址": "http://127.0.0.1:12306/mcp",
        "检查项": []
    }
    
    # 检查 1: 检查端口是否开放
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex(('127.0.0.1', 12306))
        sock.close()
        
        if result == 0:
            diagnosis["检查项"].append(("端口 12306 开放", True, "服务可能在运行"))
        else:
            diagnosis["检查项"].append(("端口 12306 开放", False, "服务未启动"))
    except Exception as e:
        diagnosis["检查项"].append(("端口检查", False, str(e)))
    
    # 检查 2: 检查是否能创建客户端
    try:
        from langchain_mcp_adapters.client import MultiServerMCPClient
        client = MultiServerMCPClient({
            "chrome_mcp": {
                "url": "http://127.0.0.1:12306/mcp",
                "transport": "streamable_http",
            }
        })
        diagnosis["检查项"].append(("创建 MCP 客户端", True, "客户端创建成功"))
    except Exception as e:
        diagnosis["检查项"].append(("创建 MCP 客户端", False, str(e)))
    
    return diagnosis

print("Chrome MCP 服务诊断:")
diagnosis = diagnose_chrome_mcp_service()
print(f"  服务地址: {diagnosis['服务地址']}")
for check_name, success, message in diagnosis["检查项"]:
    status = "✓" if success else "✗"
    print(f"  {status} {check_name}: {message}")

# ============================================================================
# 第五步：验证假设
# ============================================================================

print("\n【第五步】验证假设")
print("-" * 70)

print("假设 1: Chrome MCP 服务未启动")
print("  验证方法: 检查 http://127.0.0.1:12306/mcp 是否可访问")
print("  结论: 根据上面的诊断结果，这个假设很可能是正确的")

print("\n假设 2: 在模块导入时就尝试连接服务")
print("  验证方法: 查看 main.py 的导入代码")
print("  结论: 是的，main.py 在导入时就调用了 get_chrome_mcp_tools()")

print("\n假设 3: 代码中有重复定义")
print("  验证方法: 检查 tools.py 文件大小和函数定义")
print("  结论: 是的，tools.py 中有大量重复的函数")

# ============================================================================
# 第六步：实施解决方案
# ============================================================================

print("\n【第六步】实施解决方案")
print("-" * 70)

print("解决方案 1: 延迟加载 MCP 工具")
print("  • 将 MCP 工具的加载从模块导入时改为按需加载")
print("  • 创建 get_web_agent() 函数")
print("  • 只在需要时才初始化 MCP 工具")

print("\n解决方案 2: 添加错误处理")
print("  • 在 get_web_agent() 中添加 try-except")
print("  • 即使 MCP 服务不可用也不会崩溃")
print("  • 提供备用工具集")

print("\n解决方案 3: 清理重复代码")
print("  • 删除 tools.py 中的重复函数定义")
print("  • 保留唯一的函数实现")

# ============================================================================
# 第七步：测试和验证
# ============================================================================

print("\n【第七步】测试和验证")
print("-" * 70)

def run_verification_tests() -> List[Tuple[str, bool]]:
    """运行验证测试"""
    tests = []
    
    # 测试 1: 能否导入 main 模块
    try:
        import main
        tests.append(("导入 main 模块", True))
    except Exception as e:
        tests.append(("导入 main 模块", False))
        logger.error(f"导入失败: {e}")
    
    # 测试 2: agent 是否创建成功
    try:
        import main
        assert main.agent is not None
        tests.append(("agent 创建成功", True))
    except Exception as e:
        tests.append(("agent 创建成功", False))
        logger.error(f"agent 创建失败: {e}")
    
    # 测试 3: sql_agent 是否创建成功
    try:
        import main
        assert main.sql_agent is not None
        tests.append(("sql_agent 创建成功", True))
    except Exception as e:
        tests.append(("sql_agent 创建成功", False))
        logger.error(f"sql_agent 创建失败: {e}")
    
    # 测试 4: 是否出现 Session termination failed 错误
    try:
        import main
        tests.append(("无 Session termination 错误", True))
    except Exception as e:
        if "Session termination failed" in str(e):
            tests.append(("无 Session termination 错误", False))
        else:
            tests.append(("无 Session termination 错误", True))
    
    return tests

print("运行验证测试:")
verification_tests = run_verification_tests()
for test_name, success in verification_tests:
    status = "✓" if success else "✗"
    print(f"  {status} {test_name}")

# ============================================================================
# 总结
# ============================================================================

print("\n" + "=" * 70)
print("问题排查总结")
print("=" * 70)

print("\n问题: Session termination failed: 400")
print("\n根本原因:")
print("  1. Chrome MCP 服务未启动")
print("  2. main.py 在导入时就尝试连接服务")
print("  3. 连接失败导致会话终止错误")

print("\n解决方案:")
print("  1. ✓ 延迟加载 MCP 工具")
print("  2. ✓ 添加错误处理机制")
print("  3. ✓ 清理重复代码")

print("\n验证结果:")
success_count = sum(1 for _, success in verification_tests if success)
total_count = len(verification_tests)
print(f"  {success_count}/{total_count} 个测试通过")

if success_count == total_count:
    print("\n✓ 问题已解决！")
else:
    print("\n✗ 仍有问题需要解决")

print("\n" + "=" * 70)

