import os
import time
import datetime
import ctypes
import ctypes.wintypes
import sys

# ===================== 核心配置项（请根据需求修改）=====================
TARGET_TIME = "2020-11-07 12:00:00"  # 目标创建/修改时间（本地时间）
TRAVERSE_SUBDIRS = False  # 是否遍历子文件夹（True=是，False=仅当前文件夹）
# 图片/视频扩展名列表（可按需补充）
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp', '.heic')
VIDEO_EXT = ('.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.mpeg', '.mpg', '.3gp')
# =======================================================================

# Windows API常量/结构体/函数声明（无需修改）
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
FILE_SHARE_DELETE = 0x00000004
OPEN_EXISTING = 3
FILE_ATTRIBUTE_NORMAL = 0x80
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

kernel32 = ctypes.WinDLL('kernel32.dll', use_last_error=True)

class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", ctypes.wintypes.DWORD), ("dwHighDateTime", ctypes.wintypes.DWORD)]

kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.wintypes.DWORD, ctypes.wintypes.DWORD,
                                 ctypes.c_void_p, ctypes.wintypes.DWORD, ctypes.wintypes.DWORD, ctypes.c_void_p]
kernel32.CreateFileW.restype = ctypes.wintypes.HANDLE
kernel32.SetFileTime.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(FILETIME),
                                 ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME)]
kernel32.SetFileTime.restype = ctypes.wintypes.BOOL
kernel32.CloseHandle.argtypes = [ctypes.wintypes.HANDLE]
kernel32.CloseHandle.restype = ctypes.wintypes.BOOL


def datetime_to_filetime(dt):
    """将带时区的datetime转为Windows FILETIME结构体"""
    dt_utc = dt.astimezone(datetime.timezone.utc)
    epoch_1601 = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)
    delta = dt_utc - epoch_1601
    filetime_int = int(delta.total_seconds() * 10000000)
    ft = FILETIME()
    ft.dwLowDateTime = filetime_int & 0xFFFFFFFF
    ft.dwHighDateTime = (filetime_int >> 32) & 0xFFFFFFFF
    return ft


def modify_file_time(file_path, target_dt):
    """修改Windows文件的创建/修改时间（纯原生API）"""
    if not os.path.isfile(file_path):
        return False

    target_ft = datetime_to_filetime(target_dt)
    hFile = kernel32.CreateFileW(
        file_path, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        None, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, None
    )

    if hFile == INVALID_HANDLE_VALUE:
        err = ctypes.get_last_error()
        raise OSError(err, f"打开文件失败：{ctypes.FormatError(err)}")

    try:
        success = kernel32.SetFileTime(hFile, ctypes.byref(target_ft),
                                       ctypes.byref(target_ft), ctypes.byref(target_ft))
        if not success:
            err = ctypes.get_last_error()
            raise OSError(err, f"修改时间失败：{ctypes.FormatError(err)}")
        return True
    finally:
        kernel32.CloseHandle(hFile)


def get_unique_new_name(dir_path, base_name, ext):
    """生成唯一文件名（避免重名，自动加序号）"""
    new_name = f"{base_name}{ext}"
    counter = 1
    while os.path.exists(os.path.join(dir_path, new_name)):
        new_name = f"{base_name}_{counter}{ext}"
        counter += 1
    return new_name


def rename_file(file_path, target_dt):
    """按规则重命名文件（图片/视频区分处理）"""
    dir_path, old_name = os.path.split(file_path)
    old_ext = os.path.splitext(old_name)[1].lower()  # 统一转小写判断类型
    script_name = os.path.basename(__file__)  # 获取脚本自身文件名

    # 跳过脚本自身
    if old_name == script_name:
        return file_path

    # 生成重命名核心部分（关键修改：仅保留年月日）
    date_str = target_dt.strftime("%Y%m%d")  # 创建日期格式：20210328（原%Y%m%d%H%M%S）
    ms_stamp = int(time.time() * 1000)  # 当前毫秒级时间戳
    ms_suffix = str(ms_stamp)[-6:]  # 取后6位

    # 区分图片/视频/其他类型
    if old_ext in IMAGE_EXT:
        base_name = f"IMG_{date_str}_{ms_suffix}"
    elif old_ext in VIDEO_EXT:
        base_name = f"VID_{date_str}_{ms_suffix}"
    else:
        return file_path  # 非图片/视频保留原名

    # 生成唯一新文件名
    new_name = get_unique_new_name(dir_path, base_name, old_ext)
    new_path = os.path.join(dir_path, new_name)

    # 执行重命名
    if new_path != file_path:
        os.rename(file_path, new_path)
        print(f"📝 重命名：{old_name} → {new_name}")
    return new_path


def process_single_file(file_path, target_dt):
    """处理单个文件：修改时间 + 重命名"""
    script_name = os.path.basename(__file__)
    # 跳过脚本自身
    if os.path.basename(file_path) == script_name:
        print(f"⏭️  跳过脚本自身：{file_path}")
        return

    # 跳过文件夹
    if not os.path.isfile(file_path):
        return

    try:
        # 第一步：修改文件时间
        modify_file_time(file_path, target_dt)
        print(f"🕒 时间修改完成：{file_path}")

        # 第二步：重命名文件
        new_file_path = rename_file(file_path, target_dt)

    except Exception as e:
        print(f"❌ 处理失败：{file_path} | 错误：{str(e)}")


def main():
    # 校验系统（仅支持Windows）
    if os.name != 'nt':
        print("❌ 本脚本仅支持Windows系统！")
        sys.exit(1)

    # 解析目标时间并绑定本地时区
    try:
        target_dt = datetime.datetime.strptime(TARGET_TIME, "%Y-%m-%d %H:%M:%S")
        local_tz = datetime.datetime.now().astimezone().tzinfo
        target_dt = target_dt.replace(tzinfo=local_tz)
    except ValueError as e:
        print(f"❌ 时间格式错误：{e}")
        print("   正确格式示例：2021-03-28 15:42:07")
        return

    # 开始处理
    current_dir = os.getcwd()
    print(f"📂 开始处理目录：{current_dir}")
    print(f"🎯 目标时间：{TARGET_TIME}")
    print(f"🔍 是否遍历子文件夹：{TRAVERSE_SUBDIRS}")
    print("-" * 50)

    # 遍历文件
    if TRAVERSE_SUBDIRS:
        for root, _, files in os.walk(current_dir):
            for fname in files:
                process_single_file(os.path.join(root, fname), target_dt)
    else:
        for fname in os.listdir(current_dir):
            process_single_file(os.path.join(current_dir, fname), target_dt)

    print("-" * 50)
    print("🚀 所有文件处理完成！")


if __name__ == "__main__":
    main()
