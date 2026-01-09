"""
img2jpg.py
JPG格式转换器
将当前文件夹下其他格式图片转换为JPG格式
安装
pip install pillow -i https://pypi.tuna.tsinghua.edu.cn/simple
"""
import os
from PIL import Image

def convert_non_jpg_to_jpg():
    """
    将当前文件夹下所有非jpg/jpeg格式的图片无损转换为jpg格式
    处理透明通道（PNG）时设置白色背景，避免黑底
    """
    # 定义需要转换的图片格式（不区分大小写）
    supported_formats = ('.png', '.bmp', '.gif', '.tiff', '.webp')
    # 获取当前工作目录
    current_dir = os.getcwd()
    
    # 遍历当前目录下的所有文件
    for filename in os.listdir(current_dir):
        # 获取文件完整路径
        file_path = os.path.join(current_dir, filename)
        
        # 跳过文件夹，只处理文件
        if os.path.isdir(file_path):
            continue
        
        # 获取文件扩展名（小写）
        file_ext = os.path.splitext(filename)[1].lower()
        
        # 跳过jpg/jpeg文件，只处理指定格式的图片
        if file_ext in ('.jpg', '.jpeg'):
            continue
        
        # 只处理支持的图片格式
        if file_ext in supported_formats:
            try:
                # 构造新的文件名（替换扩展名为jpg）
                new_filename = os.path.splitext(filename)[0] + '.jpg'
                new_file_path = os.path.join(current_dir, new_filename)
                
                # 避免覆盖已存在的jpg文件
                if os.path.exists(new_file_path):
                    print(f"{new_filename} 已存在，跳过转换")
                    continue
                
                # 打开图片
                with Image.open(file_path) as img:
                    # 处理透明通道（RGBA格式）
                    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
                        # 创建白色背景的新图片
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        # 将原图片粘贴到背景上，保留透明度
                        background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else img.getchannel('A'))
                        # 保存为JPG，质量100（无损）
                        background.save(new_file_path, 'JPEG', quality=100, optimize=False)
                    else:
                        # 直接转换为RGB并保存
                        img.convert('RGB').save(new_file_path, 'JPEG', quality=100, optimize=False)
                
                print(f"成功转换：{filename} -> {new_filename}")
            
            except Exception as e:
                print(f"转换失败 {filename}：{str(e)}")

if __name__ == "__main__":
    print("开始转换非JPG格式图片为JPG格式...\n")
    convert_non_jpg_to_jpg()
    print("\n转换完成！")
    input("\n\n按回车键退出程序...")
