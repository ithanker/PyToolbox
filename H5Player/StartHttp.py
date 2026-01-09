import os
import sys
import threading
import webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

def get_local_ip():
    """获取本机局域网IP地址"""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = socket.gethostbyname(socket.gethostname())
    finally:
        s.close()
    return ip

def run_server(port=8000):
    """启动HTTP文件服务器"""
    # 获取当前脚本所在目录作为共享目录
    share_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(share_dir)
    
    server_address = ('', port)
    httpd = ThreadingHTTPServer(server_address, SimpleHTTPRequestHandler)
    
    local_ip = get_local_ip()
    
    # 创建友好的控制台界面
    print("\n" + "=" * 60)
    print(f"🚀 HTTP文件服务器已启动".center(60))
    print("=" * 60)
    print(f"📂 共享目录: {share_dir}")
    print(f"🖥️ 本机访问: http://localhost:{port}")
    print(f"🌐 局域网访问: http://{local_ip}:{port}")
    print("=" * 60)
    print(f"⏹️ 停止服务: 关闭此窗口或按 Ctrl+C")
    print("=" * 60 + "\n")
    
    # 自动打开浏览器
    webbrowser.open(f"http://{local_ip}:{port}?url=")
    
    # 在后台启动服务器
    server_thread = threading.Thread(target=httpd.serve_forever)
    server_thread.daemon = True
    server_thread.start()
    
    # 保持窗口打开
    try:
        input("按回车键停止服务并关闭窗口...")
    except KeyboardInterrupt:
        pass
    finally:
        print("\n🛑 正在停止服务...")
        httpd.shutdown()
        print("✅ 服务已停止")
        # 添加延时让用户看到提示信息
        import time
        time.sleep(2)

if __name__ == '__main__':
    # 设置默认端口
    port = 8000
    
    # 检查端口是否被占用
    def is_port_available(port):
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(('localhost', port)) != 0
    
    # 如果默认端口被占用，尝试其他端口
    if not is_port_available(port):
        for alt_port in range(8001, 8020):
            if is_port_available(alt_port):
                port = alt_port
                break
    
    run_server(port)