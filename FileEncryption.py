# 内置标准库（按功能相关性排序，移除冗余）
import os
import sys
import re
import secrets
import threading
import platform
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

# 第三方依赖库（已预先安装，按库归属分组）
from tkinterdnd2 import DND_FILES, TkinterDnD
from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.exceptions import InvalidKey, InvalidTag

# ========== 核心配置 ==========
TITLE_TXT = "单文件加密工具"
MOREN_MIMA = "12345678"
ENCRYPT_SUFFIX = ".enc"
SALT_SIZE = 16
IV_SIZE = 16
KEY_SIZE = 32
ITERATIONS = 100000
CHUNK_SIZE = 512 * 1024 * 1024  # 512MB分块

# ========== 工具函数 ==========
def derive_key(password: str, salt: bytes) -> bytes:
    """从用户密码派生AES密钥（PBKDF2算法）"""
    if not password:
        raise ValueError("密码不能为空")
        
    try:
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=KEY_SIZE,
            salt=salt,
            iterations=ITERATIONS
        )
        return kdf.derive(password.encode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"密钥派生失败：{str(e)}")

def encrypt_file(source_file: str, password: str, progress_callback=None):
    """加密单个文件，保存到相同目录，添加.enc后缀"""
    # 输入验证
    if not source_file or not os.path.exists(source_file) or not os.path.isfile(source_file):
        raise FileNotFoundError(f"文件不存在或不是有效文件：{source_file}")
        
    if source_file.endswith(ENCRYPT_SUFFIX):
        return False, f"已加密文件，无需重复加密：{source_file}"
    
    target_file = f"{source_file}{ENCRYPT_SUFFIX}"
    
    # 检查目标文件是否已存在
    if os.path.exists(target_file):
        if not messagebox.askyesno("文件已存在", f"加密目标文件已存在：{target_file}\n是否覆盖？"):
            return False, "取消加密：目标文件已存在"
    
    try:
        salt = secrets.token_bytes(SALT_SIZE)
        iv = secrets.token_bytes(IV_SIZE)
        key = derive_key(password, salt)
        
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
        encryptor = cipher.encryptor()
        padder = padding.PKCS7(algorithms.AES.block_size).padder()
        
        file_size = os.path.getsize(source_file)
        processed = 0
        
        # 使用with语句确保文件正确关闭
        with open(source_file, "rb") as f_in, open(target_file, "wb") as f_out:
            f_out.write(salt + iv)
            while True:
                chunk = f_in.read(CHUNK_SIZE)
                if not chunk:
                    break
                padded_chunk = padder.update(chunk)
                encrypted_chunk = encryptor.update(padded_chunk)
                f_out.write(encrypted_chunk)
                
                processed += len(chunk)
                if progress_callback:
                    # 防止进度超过100%
                    progress = min(100, int(processed / file_size * 100))
                    progress_callback(progress)
            
            # 处理最后的数据
            final_padded = padder.finalize()
            final_encrypted = encryptor.update(final_padded) + encryptor.finalize()
            f_out.write(final_encrypted)
            if progress_callback:
                progress_callback(100)
        
        return True, f"加密成功：{target_file}"
    
    except PermissionError:
        if os.path.exists(target_file):
            try:
                os.remove(target_file)
            except Exception as e:
                print(f"删除临时文件失败: {e}")
        return False, f"权限不足，无法读取/写入文件"
    except FileNotFoundError:
        if os.path.exists(target_file):
            try:
                os.remove(target_file)
            except Exception as e:
                print(f"删除临时文件失败: {e}")
        return False, f"文件不存在或路径错误"
    except Exception as e:
        if os.path.exists(target_file):
            try:
                os.remove(target_file)
            except Exception as e:
                print(f"删除临时文件失败: {e}")
        return False, f"加密失败：{str(e)}"

def safe_remove_file(file_path):
    """安全删除文件，确保先释放占用"""
    if not os.path.exists(file_path):
        return True
    try:
        # 尝试直接删除
        os.remove(file_path)
        return True
    except PermissionError:
        # 处理文件占用情况，稍等再试
        import time
        time.sleep(0.5)
        try:
            os.remove(file_path)
            return True
        except Exception as e:
            print(f"重试删除文件失败: {e}")
            return False
    except Exception as e:
        print(f"删除文件失败: {e}")
        return False

def decrypt_file(source_file: str, password: str, progress_callback=None):
    """解密单个.enc文件，保存到相同目录，移除.enc后缀"""
    # 输入验证
    if not source_file or not os.path.exists(source_file) or not os.path.isfile(source_file):
        raise FileNotFoundError(f"文件不存在或不是有效文件：{source_file}")
        
    if not source_file.endswith(ENCRYPT_SUFFIX):
        return False, f"非加密文件，无法解密：{source_file}"
    
    target_file = source_file[:-len(ENCRYPT_SUFFIX)]
    target_temp = f"{target_file}.tmp"
    
    # 检查解密目标文件是否已存在，添加用户确认
    if os.path.exists(target_file):
        if not messagebox.askyesno("文件已存在", f"解密目标文件已存在：{target_file}\n是否覆盖？"):
            return False, "取消解密：目标文件已存在"
    
    # 检查文件大小是否足够（至少包含salt和iv）
    if os.path.getsize(source_file) < SALT_SIZE + IV_SIZE:
        return False, "文件过小，可能不是有效的加密文件"
    
    try:
        # 先读取salt和iv进行验证
        with open(source_file, "rb") as f:
            salt = f.read(SALT_SIZE)
            iv = f.read(IV_SIZE)
            if len(salt) < SALT_SIZE or len(iv) < IV_SIZE:
                return False, "文件格式错误，可能不是有效的加密文件"
                
            file_size = os.path.getsize(source_file) - SALT_SIZE - IV_SIZE
            if file_size <= 0:
                return False, "加密文件内容为空，无法解密"
        
        key = derive_key(password, salt)
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
        decryptor = cipher.decryptor()
        unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
        
        processed = 0
        
        with open(source_file, "rb") as f_in, open(target_temp, "wb") as f_out:
            f_in.seek(SALT_SIZE + IV_SIZE)  # 跳过salt和iv
            while True:
                chunk = f_in.read(CHUNK_SIZE)
                if not chunk:
                    break
                decrypted_chunk = decryptor.update(chunk)
                unpadded_chunk = unpadder.update(decrypted_chunk)
                f_out.write(unpadded_chunk)
                
                processed += len(chunk)
                if progress_callback:
                    progress = min(100, int(processed / file_size * 100)) if file_size > 0 else 100
                    progress_callback(progress)
            
            # 处理最后的数据
            final_decrypted = decryptor.finalize()
            final_unpadded = unpadder.update(final_decrypted)
            # 处理可能的解填充异常
            try:
                final_unpadded += unpadder.finalize()
            except ValueError as e:
                # 先关闭文件再删除临时文件
                f_out.close()
                f_in.close()
                safe_remove_file(target_temp)
                return False, f"解密失败：密码错误或文件已损坏 ({str(e)})"
                
            f_out.write(final_unpadded)
            if progress_callback:
                progress_callback(100)
        
        # 解密成功，替换目标文件
        if os.path.exists(target_file):
            try:
                os.remove(target_file)
            except Exception as e:
                safe_remove_file(target_temp)
                return False, f"无法覆盖现有文件：{str(e)}"
                
        os.rename(target_temp, target_file)
        return True, f"解密成功：{target_file}"
    
    except (InvalidKey, InvalidTag):
        # 解密失败时确保先释放文件占用再删除
        safe_remove_file(target_temp)
        return False, "密码错误或文件已被篡改"
    except PermissionError:
        # 权限错误时清理临时文件
        safe_remove_file(target_temp)
        return False, "权限不足，无法读取/写入文件"
    except FileNotFoundError:
        # 文件不存在时清理临时文件
        safe_remove_file(target_temp)
        return False, "文件不存在或路径错误"
    except Exception as e:
        # 其他异常时清理临时文件
        safe_remove_file(target_temp)
        return False, f"解密失败：{str(e)}"

# ========== 图形界面类（固定位置+500宽度适配） ==========
class EncryptDecryptGUI:
    def __init__(self, root):
        self.root = root
        self.root.title(TITLE_TXT)
        
        # 固定窗口位置和大小
        self.root.geometry("500x500+30+130")
        
        # 禁止缩放/拖拽调整窗口大小
        self.root.resizable(False, False)
        
        # 添加处理中标志位
        self.is_processing = False
        self.processing_lock = threading.Lock()  # 增加线程锁
        
        # 设置全局字体
        self.setup_global_fonts()
        
        # 主容器
        self.main_container = ttk.Frame(root, padding="20")
        self.main_container.pack(fill=tk.BOTH, expand=True)
        
        # 标题区域
        title_label = ttk.Label(
            self.main_container, 
            text="文件加密/解密工具", 
            font=("Microsoft YaHei", 16, "bold"),
            foreground="#2c3e50"
        )
        title_label.pack(pady=(0, 15), anchor=tk.CENTER)
        
        # 密码区域
        password_frame = ttk.LabelFrame(
            self.main_container, 
            text="密码设置", 
            padding="15",
            style="Custom.TLabelframe"
        )
        password_frame.pack(fill=tk.X, pady=(0, 15))
        
        # 密码行
        pwd_label = ttk.Label(password_frame, text="密码：", font=("Microsoft YaHei", 10))
        pwd_label.grid(row=0, column=0, sticky=tk.W, pady=6)
        self.password_var = tk.StringVar()
        self.password_entry = ttk.Entry(
            password_frame, 
            textvariable=self.password_var, 
            show="*", 
            font=("Microsoft YaHei", 10),
            width=35
        )
        self.password_entry.grid(row=0, column=1, padx=8, pady=6)
        
        # 确认密码行
        confirm_label = ttk.Label(password_frame, text="确认密码：", font=("Microsoft YaHei", 10))
        confirm_label.grid(row=1, column=0, sticky=tk.W, pady=6)
        self.confirm_var = tk.StringVar()
        self.confirm_entry = ttk.Entry(
            password_frame, 
            textvariable=self.confirm_var, 
            show="*", 
            font=("Microsoft YaHei", 10),
            width=35
        )
        self.confirm_entry.grid(row=1, column=1, padx=8, pady=6)
        
        # 默认密码提示
        default_label = ttk.Label(
            password_frame, 
            text=f"注：不输入则使用默认密码 {MOREN_MIMA}，请牢记自己的密码，否则神仙难救", 
            font=("Microsoft YaHei", 8),
            foreground="#7f8c8d"
        )
        default_label.grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(3, 0))
        
        # 拖放区域
        drop_frame = ttk.LabelFrame(
            self.main_container, 
            text="文件拖放区", 
            padding="20",
            style="Custom.TLabelframe"
        )
        drop_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))
        
        # 拖放提示文字
        self.drop_label = ttk.Label(
            drop_frame, 
            text="拖放文件到此处\n自动加密/解密", 
            font=("Microsoft YaHei", 11),
            foreground="#95a5a6",
            justify=tk.CENTER
        )
        self.drop_label.pack(expand=True)
        
        # 进度条区域
        progress_frame = ttk.Frame(self.main_container, padding=(0, 3, 0, 3))
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 进度条标签
        progress_label = ttk.Label(
            progress_frame, 
            text="进度：", 
            font=("Microsoft YaHei", 9)
        )
        progress_label.pack(side=tk.LEFT, padx=(0, 8))
        
        # 进度条
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame, 
            variable=self.progress_var, 
            maximum=100,
            style="Custom.Horizontal.TProgressbar"
        )
        self.progress_bar.pack(fill=tk.X, expand=True, pady=1)
        
        # 状态提示区域
        self.status_var = tk.StringVar(value="就绪 - 填写密码后拖放文件")
        self.status_label = ttk.Label(
            self.main_container, 
            textvariable=self.status_var, 
            font=("Microsoft YaHei", 9),
            foreground="#3498db"
        )
        self.status_label.pack(anchor=tk.W)
        
        # 绑定拖放事件
        self.bind_dnd_events(drop_frame)
        
        # 初始化样式
        self.setup_custom_styles()
        
        # 绑定窗口关闭事件，确保资源正确释放
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_global_fonts(self):
        """设置全局默认字体"""
        default_font = ("Microsoft YaHei", 9)
        font_configs = {
            "TkDefaultFont": default_font,
            "TkTextFont": default_font,
            "TkFixedFont": ("Microsoft YaHei", 8),
            "TkMenuFont": ("Microsoft YaHei", 9),
            "TkHeadingFont": ("Microsoft YaHei", 10, "bold"),
        }
        for font_name, font_spec in font_configs.items():
            self.root.option_add(f"*{font_name}", font_spec)

    def setup_custom_styles(self):
        """自定义组件样式"""
        style = ttk.Style()
        
        # 自定义LabelFrame样式
        style.configure(
            "Custom.TLabelframe",
            bordercolor="#bdc3c7",
            relief="solid",
            borderwidth=1,
            font=("Microsoft YaHei", 10, "bold")
        )
        style.configure(
            "Custom.TLabelframe.Label",
            foreground="#2c3e50",
            font=("Microsoft YaHei", 10, "bold")
        )
        
        # 自定义进度条样式
        style.configure(
            "Custom.Horizontal.TProgressbar",
            troughcolor="#ecf0f1",
            background="#3498db",
            borderwidth=1,
            troughrelief="flat",
            bordercolor="#bdc3c7"
        )
        style.layout("Custom.Horizontal.TProgressbar",
            [('Horizontal.Progressbar.trough',
              {'children': [('Horizontal.Progressbar.pbar',
                             {'side': 'left', 'sticky': 'ns'})],
               'sticky': 'nsew'})])
        
        # 高亮拖放区域样式
        style.configure(
            "Highlight.TLabelframe",
            bordercolor="#3498db",
            relief="solid",
            borderwidth=2
        )
        style.configure(
            "Highlight.TLabelframe.Label",
            foreground="#3498db"
        )

    def bind_dnd_events(self, drop_frame):
        """绑定拖放事件"""
        # 注册文件拖放目标
        drop_frame.drop_target_register(DND_FILES)
        drop_frame.dnd_bind('<<Drop>>', self.on_file_drop)
        
        # 鼠标进入/离开的视觉反馈
        drop_frame.bind("<Enter>", lambda e: self.on_mouse_enter(drop_frame))
        drop_frame.bind("<Leave>", lambda e: self.on_mouse_leave(drop_frame))
        self.drop_label.bind("<Enter>", lambda e: self.on_mouse_enter(drop_frame))
        self.drop_label.bind("<Leave>", lambda e: self.on_mouse_leave(drop_frame))

    def on_mouse_enter(self, drop_frame):
        """鼠标进入拖放区域高亮"""
        with self.processing_lock:
            if not self.is_processing:
                drop_frame.config(style="Highlight.TLabelframe")
                self.drop_label.config(foreground="#3498db", font=("Microsoft YaHei", 11, "bold"))

    def on_mouse_leave(self, drop_frame):
        """鼠标离开拖放区域恢复样式"""
        with self.processing_lock:
            if not self.is_processing:
                drop_frame.config(style="Custom.TLabelframe")
                self.drop_label.config(foreground="#95a5a6", font=("Microsoft YaHei", 11))

    def parse_drop_path(self, event):
        """解析拖放的文件路径，增强跨平台支持"""
        try:
            file_path = event.data.strip()
            
            # 根据操作系统处理路径格式
            if platform.system() == "Windows":
                # 清理Windows路径中的引号和花括号
                file_path = re.sub(r'[{}"]', '', file_path)
            else:
                # 处理Unix-like系统路径
                file_path = file_path.split('\n')[0].strip()
                
            # 使用Path库验证路径
            path = Path(file_path)
            if path.exists() and path.is_file():
                return str(path.resolve())
            return None
        except Exception as e:
            print(f"解析路径错误：{e}")
            return None

    def get_valid_password(self):
        """验证密码，增加密码强度检查"""
        password = self.password_var.get().strip()
        confirm_pwd = self.confirm_var.get().strip()
        
        if not password:
            return MOREN_MIMA
        
        if password != confirm_pwd:
            messagebox.showerror("密码错误", "两次输入的密码不一致！")
            return None
            
        # 简单的密码强度检查
        if len(password) < 6:
            if not messagebox.askyesno("密码提示", "密码长度小于6位，安全性较低，是否继续？"):
                return None
                
        return password

    def on_file_drop(self, event):
        """拖放文件触发处理，增加线程安全控制"""
        drop_frame = event.widget
        self.on_mouse_leave(drop_frame)
        
        # 使用锁确保线程安全
        with self.processing_lock:
            if self.is_processing:
                messagebox.showwarning("提示", "正在处理文件，请稍候！")
                return
        
        # 解析文件路径
        file_path = self.parse_drop_path(event)
        if not file_path:
            messagebox.showerror("错误", "请拖放有效的文件（不支持文件夹）！")
            return
        
        # 验证密码
        password = self.get_valid_password()
        if not password:
            return
        
        # 设置处理中状态
        with self.processing_lock:
            self.is_processing = True
        
        self.progress_var.set(0)
        self.status_var.set(f"处理中：{os.path.basename(file_path)}")
        drop_frame.config(style="Custom.TLabelframe")
        self.drop_label.config(
            text="处理中... 请稍候",
            foreground="#7f8c8d",
            font=("Microsoft YaHei", 11, "italic")
        )
        
        # 后台线程处理
        def process_task():
            try:
                if file_path.endswith(ENCRYPT_SUFFIX):
                    success, msg = decrypt_file(file_path, password, self.update_progress)
                else:
                    success, msg = encrypt_file(file_path, password, self.update_progress)
                # 使用after确保UI更新在主线程
                self.root.after(0, lambda: self.process_finish(drop_frame, success, msg))
            except Exception as e:
                self.root.after(0, lambda: self.process_finish(drop_frame, False, f"处理异常：{str(e)}"))
        
        # 启动线程处理任务
        thread = threading.Thread(target=process_task, daemon=True)
        thread.start()

    def update_progress(self, value):
        """更新进度条，确保在主线程执行"""
        def safe_update():
            self.progress_var.set(value)
            self.status_var.set(f"处理中... {value}%")
            self.root.update_idletasks()
        
        # 确保UI更新在主线程
        if self.root.winfo_exists():  # 检查窗口是否仍然存在
            self.root.after(0, safe_update)

    def process_finish(self, drop_frame, success, message):
        """处理完成回调，确保线程安全"""
        # 更新进度为100%
        self.progress_var.set(100)
        
        # 重置处理状态
        with self.processing_lock:
            self.is_processing = False
        
        # 恢复拖放区域样式
        self.drop_label.config(
            text="拖放文件到此处\n自动加密/解密",
            foreground="#95a5a6",
            font=("Microsoft YaHei", 11)
        )
        drop_frame.config(style="Custom.TLabelframe")
        
        # 更新状态和提示
        if success:
            self.status_var.set(f"完成：{os.path.basename(message.split('：')[1])}")
            messagebox.showinfo("成功", message)
        else:
            self.status_var.set(f"失败：{message}")
            messagebox.showerror("失败", message)

    def on_close(self):
        """窗口关闭时的清理工作"""
        with self.processing_lock:
            if self.is_processing:
                if not messagebox.askyesno("确认关闭", "正在处理文件，确定要关闭吗？"):
                    return
        
        self.root.destroy()

# ========== 主程序入口 ==========
if __name__ == "__main__":
    try:
        # 使用TkinterDnD创建主窗口
        root = TkinterDnD.Tk()
        
        # 启动GUI
        app = EncryptDecryptGUI(root)
        root.mainloop()
    except Exception as e:
        messagebox.showerror("程序错误", f"程序发生错误：{str(e)}")
        sys.exit(1)
