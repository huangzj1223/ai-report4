"""
集成工作流快速启动脚本

提供简单的命令行界面，快速测试文件到测试用例的转换功能。
"""
import asyncio
import sys
import os
import base64
import argparse
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from langchain_core.messages import HumanMessage
from integrated_workflow import generate_test_cases_from_file_integrated

class QuickStart:
    """快速启动类"""
    
    def __init__(self):
        self.supported_extensions = {'.txt', '.pdf', '.md', '.jpg', '.jpeg', '.png', '.gif', '.bmp'}
    
    def check_file(self, filepath: str) -> bool:
        """检查文件是否存在和格式是否支持"""
        path = Path(filepath)
        
        if not path.exists():
            print(f"❌ 错误: 文件不存在: {filepath}")
            return False
        
        if not path.is_file():
            print(f"❌ 错误: 不是有效的文件: {filepath}")
            return False
        
        if path.suffix.lower() not in self.supported_extensions:
            print(f"❌ 错误: 不支持的文件格式: {path.suffix}")
            print(f"支持的格式: {', '.join(self.supported_extensions)}")
            return False
        
        return True
    
    def read_file_content(self, filepath: str) -> bytes:
        """读取文件内容"""
        try:
            with open(filepath, 'rb') as f:
                return f.read()
        except Exception as e:
            print(f"❌ 读取文件失败: {e}")
            return None
    
    def get_mime_type(self, filepath: str) -> str:
        """获取文件的MIME类型"""
        ext = Path(filepath).suffix.lower()
        mime_types = {
            '.pdf': 'application/pdf',
            '.txt': 'text/plain',
            '.md': 'text/markdown',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.gif': 'image/gif',
            '.bmp': 'image/bmp'
        }
        return mime_types.get(ext, 'application/octet-stream')
    
    def create_messages(self, filepath: str, user_text: str = ""):
        """创建处理消息"""
        file_content = self.read_file_content(filepath)
        if file_content is None:
            return None
        
        mime_type = self.get_mime_type(filepath)
        encoded_content = base64.b64encode(file_content).decode()
        
        content_parts = []
        if user_text:
            content_parts.append({"type": "text", "text": user_text})
        
        content_parts.append({
            "type": "file",
            "mime_type": mime_type,
            "data": encoded_content,
            "metadata": {"filename": Path(filepath).name}
        })
        
        return [HumanMessage(content=content_parts)]
    
    def print_result(self, result: dict, filepath: str):
        """打印处理结果"""
        print("\n" + "="*60)
        print("📊 处理结果")
        print("="*60)
        
        if result.get("success"):
            print(f"✅ 处理成功!")
            print(f"📁 输入文件: {filepath}")
            print(f"📄 文件类型: {result.get('file_type', 'unknown')}")
            print(f"📋 需求分析功能点: {len(result.get('requirement_analysis', {}).get('features', []))}")
            print(f"🧪 生成测试用例数: {len(result.get('test_cases_json', []))}")
            print(f"💾 输出文件: {result.get('output_file', 'none')}")
            
            # 打印处理时间
            processing_time = result.get('processing_time', {})
            if processing_time:
                print(f"\n⏱️ 处理时间:")
                for step, time_taken in processing_time.items():
                    print(f"   - {step}: {time_taken:.2f}秒")
            
            # 显示测试用例示例
            test_cases = result.get('test_cases_json', [])
            if test_cases:
                print(f"\n📝 测试用例预览 (前3个):")
                for i, case in enumerate(test_cases[:3], 1):
                    print(f"   {i}. {case.get('用例标题', 'N/A')}")
                    print(f"      优先级: {case.get('优先级', 'N/A')}")
        else:
            print(f"❌ 处理失败!")
            print(f"错误信息: {result.get('error_message', 'unknown error')}")
    
    async def process_file(self, filepath: str, user_text: str = ""):
        """处理单个文件"""
        print(f"🚀 开始处理文件: {filepath}")
        
        # 检查文件
        if not self.check_file(filepath):
            return False
        
        # 创建消息
        messages = self.create_messages(filepath, user_text)
        if messages is None:
            return False
        
        try:
            # 处理文件
            result = await generate_test_cases_from_file_integrated(messages)
            
            # 打印结果
            self.print_result(result, filepath)
            
            return result.get("success", False)
            
        except Exception as e:
            print(f"❌ 处理过程中出现异常: {e}")
            return False
    
    async def process_directory(self, dirpath: str, user_text: str = ""):
        """处理目录中的所有支持文件"""
        print(f"📁 开始处理目录: {dirpath}")
        
        path = Path(dirpath)
        if not path.exists() or not path.is_dir():
            print(f"❌ 错误: 目录不存在: {dirpath}")
            return
        
        # 查找支持的文件
        files = []
        for ext in self.supported_extensions:
            files.extend(path.glob(f"*{ext}"))
        
        if not files:
            print(f"📂 目录中没有找到支持的文件")
            return
        
        print(f"📋 找到 {len(files)} 个支持的文件")
        
        # 处理每个文件
        success_count = 0
        for file_path in files:
            print(f"\n{'='*40}")
            success = await self.process_file(str(file_path), user_text)
            if success:
                success_count += 1
        
        print(f"\n📊 目录处理完成: {success_count}/{len(files)} 个文件成功处理")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="文件到测试用例快速转换工具")
    parser.add_argument("path", help="要处理的文件或目录路径")
    parser.add_argument("-t", "--text", default="", help="额外的处理说明文本")
    parser.add_argument("-d", "--directory", action="store_true", help="处理整个目录")
    
    args = parser.parse_args()
    
    quick_start = QuickStart()
    
    async def run():
        if args.directory:
            await quick_start.process_directory(args.path, args.text)
        else:
            await quick_start.process_file(args.path, args.text)
    
    # 运行异步函数
    asyncio.run(run())

if __name__ == "__main__":
    main()
