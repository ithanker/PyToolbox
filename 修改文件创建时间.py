import os
import datetime
import ctypes
import ctypes.wintypes
import sys

# Windows API常量定义
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
FILE_SHARE_DELETE = 0x00000004
OPEN_EXISTING = 3
FILE_ATTRIBUTE_NORMAL = 0x80
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

# 绑定Windows API
kernel32 = ctypes.WinDLL('kernel32.dll', use_last_error=True)

# 定义FILETIME结构体（Windows原生结构）
class FILETIME(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", ctypes.wintypes.DWORD),
        ("dwHighDateTime", ctypes.wintypes.DWORD)
    ]

# 声明API函数原型
kernel32.CreateFileW.argtypes = [
    ctypes.c_wchar_p,  # lpFileName
    ctypes.wintypes.DWORD,  # dwDesiredAccess
    ctypes.wintypes.DWORD,  # dwShareMode
    ctypes.c_void_p,  # lpSecurityAttributes
    ctypes.wintypes.DWORD,  # dwCreationDisposition
    ctypes.wintypes.DWORD,  # dwFlagsAndAttributes
    ctypes.c_void_p   # hTemplateFile
]
kernel32.CreateFileW.restype = ctypes.wintypes.HANDLE

kernel32.SetFileTime.argtypes = [
    ctypes.wintypes.HANDLE,  # hFile
    ctypes.POINTER(FILETIME),  # lpCreationTime
    ctypes.POINTER(FILETIME),  # lpLastAccessTime
    ctypes.POINTER(FILETIME)   # lpLastWriteTime
]
kernel32.SetFileTime.restype = ctypes.wintypes.BOOL

kernel32.CloseHandle.argtypes = [ctypes.wintypes.HANDLE]
kernel32.CloseHandle.restype = ctypes.wintypes.BOOL


def datetime_to_filetime(dt):
    """
    将带时区的datetime对象转换为Windows FILETIME结构体
    """
    # 转换为UTC时间
    dt_utc = dt.astimezone(datetime.timezone.utc)
    # 计算从1601-01-01 UTC到目标时间的100纳秒数
    epoch_1601 = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)
    delta = dt_utc - epoch_1601
    filetime_int = int(delta.total_seconds() * 10000000)  # 100纳秒单位
    # 拆分高低位
    ft = FILETIME()
    ft.dwLowDateTime = filetime_int & 0xFFFFFFFF
    ft.dwHighDateTime = (filetime_int >> 32) & 0xFFFFFFFF
    return ft


def set_windows_file_time(file_path, target_dt):
    """
    纯ctypes实现：修改Windows文件的创建/访问/修改时间
    """
    # 转换为FILETIME
    target_ft = datetime_to_filetime(target_dt)
    
    # 打开文件（获取可写句柄）
    hFile = kernel32.CreateFileW(
        file_path,
        GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        None,
        OPEN_EXISTING,
        FILE_ATTRIBUTE_NORMAL,
        None
    )
    
    if hFile == INVALID_HANDLE_VALUE:
        err = ctypes.get_last_error()
        raise OSError(err, f"打开文件失败（错误码{err}）：{ctypes.FormatError(err)}")
    
    try:
        # 设置文件时间（创建/访问/修改均为目标时间）
        success = kernel32.SetFileTime(
            hFile,
            ctypes.byref(target_ft),  # 创建时间
            ctypes.byref(target_ft),  # 访问时间
            ctypes.byref(target_ft)   # 修改时间
        )
        if not success:
            err = ctypes.get_last_error()
            raise OSError(err, f"修改时间失败（错误码{err}）：{ctypes.FormatError(err)}")
    finally:
        # 确保句柄关闭
        kernel32.CloseHandle(hFile)


def set_file_times(file_path, target_dt):
    """
    统一入口：仅处理Windows（无Linux/macOS兼容，如需可自行添加）
    """
    try:
        # 仅处理文件（跳过文件夹）
        if not os.path.isfile(file_path):
            return
        # 转换为绝对路径（避免相对路径问题）
        file_path = os.path.abspath(file_path)
        # 修改文件时间
        set_windows_file_time(file_path, target_dt)
        print(f"✅ 成功修改：{file_path}")
    except Exception as e:
        print(f"❌ 修改失败：{file_path} | 错误：{str(e)}")


def main():
    # ===================== 配置项 ======================
    TARGET_TIME = "2021-03-28 12:00:00"  # 目标时间（本地时间）
    TRAVERSE_SUBDIRS = False  # 是否遍历子文件夹
    # ===================================================

    # 校验系统（仅支持Windows）
    if os.name != 'nt':
        print("❌ 本脚本仅支持Windows系统！")
        sys.exit(1)

    # 解析目标时间并绑定本地时区
    try:
        target_dt = datetime.datetime.strptime(TARGET_TIME, "%Y-%m-%d %H:%M:%S")
        local_tz = datetime.datetime.now().astimezone().tzinfo  # 获取本地时区
        target_dt = target_dt.replace(tzinfo=local_tz)
    except ValueError as e:
        print(f"❌ 时间格式错误：{e}")
        print("   正确格式示例：2021-03-28 15:42:07")
        return

    # 开始处理
    current_dir = os.getcwd()
    print(f"📂 处理目录：{current_dir}")
    print(f"🎯 目标时间：{TARGET_TIME}")

    # 遍历文件
    if TRAVERSE_SUBDIRS:
        for root, _, files in os.walk(current_dir):
            for fname in files:
                set_file_times(os.path.join(root, fname), target_dt)
    else:
        for fname in os.listdir(current_dir):
            set_file_times(os.path.join(current_dir, fname), target_dt)

    print("\n🚀 处理完成！")


if __name__ == "__main__":
    main()
