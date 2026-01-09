import json
import os
from datetime import datetime
import traceback

class GameSaveEditor:
    def __init__(self, save_file_path):
        self.save_path = os.path.abspath(save_file_path)
        self.backup_path = None
        self.save_data = None
        self.header_data = None
        self.main_data = None

    def load_save(self):
        """优先使用utf-8-sig编码，完整解析存档（外层+内层）"""
        encodings = ['utf-8-sig', 'utf-8', 'gbk', 'gb2312']
        file_content = None

        # 多编码尝试读取文件
        for encoding in encodings:
            try:
                with open(self.save_path, 'r', encoding=encoding) as f:
                    file_content = f.read().strip()
                print(f"✅ 成功以 {encoding} 编码读取存档（自动处理BOM标记）")
                break
            except (FileNotFoundError, UnicodeDecodeError):
                continue
            except Exception as e:
                print(f"❌ 以 {encoding} 编码读取失败：{str(e)}")
                continue

        if file_content is None:
            print(f"❌ 错误：无法读取存档文件 {self.save_path}，请检查路径是否正确")
            return False

        # 手动清理残留BOM字符
        if file_content.startswith('\ufeff'):
            file_content = file_content.lstrip('\ufeff')
            print("✅ 已手动清理存档开头的UTF-8 BOM隐藏字符")

        # 外层JSON解析（核心步骤，避免NoneType错误）
        try:
            self.save_data = json.loads(file_content)
            print("✅ 外层JSON解析成功！")
        except json.JSONDecodeError as e:
            print(f"❌ 错误：外层JSON解析失败（存档格式损坏），详情：{str(e)}")
            print(f"📌 异常位置：行 {e.lineno}，列 {e.colno}")
            return False
        except Exception as e:
            print(f"❌ 错误：外层JSON解析异常，详情：{str(e)}")
            traceback.print_exc()
            return False

        # 验证外层结构并解析内层数据
        try:
            if 'keys' not in self.save_data or 'values' not in self.save_data:
                print("❌ 错误：存档外层格式不匹配，缺少keys/values字段")
                return False
            if len(self.save_data['values']) < 2:
                print("❌ 错误：存档values数组长度不足，至少需要2个元素（header+save000）")
                return False

            # 兼容嵌套字典/字符串格式，解析内层数据
            if isinstance(self.save_data['values'][0], str):
                self.header_data = json.loads(self.save_data['values'][0])
            else:
                self.header_data = self.save_data['values'][0]
            if isinstance(self.save_data['values'][1], str):
                self.main_data = json.loads(self.save_data['values'][1])
            else:
                self.main_data = self.save_data['values'][1]

            print("✅ 存档完整解析成功！（外层+内层数据均正常）")
            return True
        except json.JSONDecodeError as e:
            print(f"❌ 错误：内层JSON解析失败（存档格式损坏），详情：{str(e)}")
            print(f"📌 异常位置：行 {e.lineno}，列 {e.colno}")
            return False
        except Exception as e:
            print(f"❌ 加载存档失败：{str(e)}")
            traceback.print_exc()
            return False

    def backup_save(self):
        """备份存档（二进制模式，避免编码问题）"""
        if not os.path.exists(self.save_path):
            print(f"❌ 无法备份：存档文件 {self.save_path} 不存在")
            return False

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.backup_path = f"{self.save_path}.backup_{timestamp}"
            with open(self.save_path, 'rb') as src, open(self.backup_path, 'wb') as dst:
                dst.write(src.read())
            print(f"✅ 存档备份成功：{self.backup_path}")
            return True
        except Exception as e:
            print(f"⚠️  备份警告：备份失败（不影响后续修改），详情：{str(e)}")
            return False

    def validate_count(self, count_name, count_value):
        """验证水晶数量合法性（非负整数，可选限制最大值）"""
        try:
            count_value = int(count_value)
        except (ValueError, TypeError):
            print(f"❌ 错误：{count_name}必须是整数（如 999、10000）")
            return False, None

        if count_value < 0:
            print(f"❌ 错误：{count_name}必须是非负整数（不能为负数）")
            return False, None

        if count_value > 999999:
            confirm = input(f"⚠️  警告：{count_name}超过999999，可能导致游戏异常，是否继续？(y/n)：").strip().lower()
            if confirm != 'y':
                return False, None

        return True, count_value

    def modify_magic_crystal(self, new_count):
        """
        精准修改魔法水晶数量（仅更新playerParameter下的有效字段，移除无效头部数据更新）
        游戏实际读取的位置：main_data -> playerParameter -> magicCrystalCount
        """
        # 先验证数值合法性
        is_valid, valid_count = self.validate_count("魔法水晶数量", new_count)
        if not is_valid:
            return False

        try:
            # 仅校验并更新实际生效的字段（移除头部headerArray的无效更新）
            if not self.main_data:
                print(f"❌ 错误：主存档数据不存在，无法修改魔法水晶")
                return False

            if 'playerParameter' not in self.main_data:
                print(f"❌ 错误：主存档中未找到playerParameter字段，无法修改魔法水晶")
                return False

            # 精准更新magicCrystalCount（游戏实际读取的位置）
            self.main_data['playerParameter']['magicCrystalCount'] = valid_count
            print(f"✅ 魔法水晶数量已精准修改为：{valid_count}（仅更新playerParameter下有效字段）")
            return True
        except Exception as e:
            print(f"❌ 修改魔法水晶失败：{str(e)}")
            traceback.print_exc()
            return False

    def modify_item_crystal(self, item_name, new_count):
        """修改魔力水晶/护甲水晶数量（保持原有逻辑不变）"""
        item_cn_name = "魔力水晶" if item_name == "Item_ManaCrystal" else "护甲水晶"
        is_valid, valid_count = self.validate_count(item_cn_name, new_count)
        if not is_valid:
            return False

        try:
            if not self.main_data or 'itemDictionary' not in self.main_data:
                print(f"❌ 错误：主存档中未找到道具字典，无法修改{item_cn_name}")
                return False

            item_dict = self.main_data['itemDictionary'].get(item_name)
            if not item_dict:
                print(f"❌ 错误：未找到{item_cn_name}（{item_name}）数据")
                return False

            item_dict['count'] = valid_count
            print(f"✅ {item_cn_name}数量已修改为：{valid_count}")
            return True
        except Exception as e:
            print(f"❌ 修改{item_cn_name}失败：{str(e)}")
            traceback.print_exc()
            return False

    def save_modified(self):
        """保存修改后的存档（保持原有逻辑不变）"""
        if not self.save_data or not self.header_data or not self.main_data:
            print("❌ 错误：无有效存档数据可保存")
            return False

        try:
            # 重新序列化嵌套数据
            if isinstance(self.save_data['values'][0], str):
                self.save_data['values'][0] = json.dumps(self.header_data, ensure_ascii=False)
            else:
                self.save_data['values'][0] = self.header_data

            if isinstance(self.save_data['values'][1], str):
                self.save_data['values'][1] = json.dumps(self.main_data, ensure_ascii=False)
            else:
                self.save_data['values'][1] = self.main_data

            # 保存时使用utf-8-sig，兼容BOM格式
            with open(self.save_path, 'w', encoding='utf-8-sig') as f:
                json.dump(self.save_data, f, ensure_ascii=False, indent=2)

            print("✅ 修改后的存档已成功保存！")
            return True
        except Exception as e:
            print(f"❌ 保存存档失败：{str(e)}")
            traceback.print_exc()
            return False

def main():
    # 配置存档路径（请根据实际情况修改）
    SAVE_FILE_PATH = "savefile.sav"
    # 绝对路径示例：
    # SAVE_FILE_PATH = "C:/Users/Administrator/Desktop/save.sav.txt"

    editor = GameSaveEditor(SAVE_FILE_PATH)

    if not editor.load_save():
        input("\n按回车键退出...")
        return

    editor.backup_save()

    while True:
        print("\n===== 游戏存档修改工具（魔法水晶精准生效版） =====")
        print("1. 修改魔法水晶数量（仅更新playerParameter有效字段）")
        print("2. 修改魔力水晶数量（道具）")
        print("3. 修改护甲水晶数量（道具）")
        print("4. 保存修改并退出")
        print("5. 放弃修改并退出")

        try:
            choice = input("\n请输入操作编号（1-5）：").strip()
            if not choice:
                print("❌ 输入错误：请不要输入空值，请选择1-5之间的编号")
                continue

            if choice == '1':
                new_count = input("请输入新的魔法水晶数量（非负整数，建议≤999999）：").strip()
                if not new_count:
                    print("❌ 输入错误：请不要输入空值")
                    continue
                editor.modify_magic_crystal(new_count)

            elif choice == '2':
                new_count = input("请输入新的魔力水晶数量（非负整数，建议≤999）：").strip()
                if not new_count:
                    print("❌ 输入错误：请不要输入空值")
                    continue
                editor.modify_item_crystal("Item_ManaCrystal", new_count)

            elif choice == '3':
                new_count = input("请输入新的护甲水晶数量（非负整数，建议≤999）：").strip()
                if not new_count:
                    print("❌ 输入错误：请不要输入空值")
                    continue
                editor.modify_item_crystal("Item_ArmorCrystal", new_count)

            elif choice == '4':
                if editor.save_modified():
                    print("🎉 所有操作完成！修改已生效，请重启游戏查看")
                break

            elif choice == '5':
                print("❌ 已放弃所有修改，即将退出")
                break

            else:
                print("❌ 输入错误：请选择1-5之间的有效编号")
        except Exception as e:
            print(f"⚠️  操作异常：{str(e)}")
            traceback.print_exc()
            continue

    input("\n按回车键退出...")

if __name__ == "__main__":
    main()
