from PIL import Image, ImageDraw, ImageFont
import random
import os

# 答题卡生成配置字典，定义答题卡的尺寸、颜色、题目数量等基础参数
CONFIG = {
    "width": 827,  # 答题卡宽度（像素）
    "height": 1169,  # 答题卡高度（像素）
    "bg_color": (255, 255, 255),  # 背景颜色（白色）
    "line_color": (0, 0, 0),  # 线条/文字颜色（黑色）
    "fill_color": (0, 0, 0),  # 选项填涂颜色（黑色）
    "font_size": 14,  # 字体大小
    "question_num": 20,  # 总题目数量
    "options": ['A', 'B', 'C', 'D'],  # 每个题目的选项
    "col_num": 2,  # 题目列数（分两列排列）
    "per_col_ques": 10,  # 每列题目数量
    "cols_x": [100, 450],  # 两列题目的起始X坐标
    "start_y": 160,  # 第一题的起始Y坐标
    "box_size": 20,  # 选项框大小（像素）
    "option_gap": 60,  # 选项之间的水平间距（像素）
    "question_gap": 40  # 题目之间的垂直间距（像素）
}

# 输出文件夹路径，用于保存生成的答题卡
output_dir = "answer_sheets"
# 若文件夹不存在则创建
os.makedirs(output_dir, exist_ok=True)


def load_font():
    """加载字体文件，优先尝试黑体和Arial，失败则使用默认字体"""
    # 尝试加载常用字体，确保中文正常显示
    for font_name in ["simhei.ttf", "Arial.ttf"]:
        try:
            return ImageFont.truetype(font_name, CONFIG["font_size"])
        except:
            continue
    # 若指定字体加载失败，返回系统默认字体
    return ImageFont.load_default()


# 加载字体供全局使用
font = load_font()


def draw_blank_sheet():
    """绘制空白答题卡并保存选项框坐标（用于后续识别）"""
    # 创建空白图像作为答题卡画布
    img = Image.new("RGB", (CONFIG["width"], CONFIG["height"]), CONFIG["bg_color"])
    # 创建绘图对象
    draw = ImageDraw.Draw(img)

    # 绘制标题"Answer Sheet"并居中显示
    title_bbox = draw.textbbox((0, 0), "Answer Sheet", font=font)  # 获取文本边界框
    title_x = (CONFIG["width"] - (title_bbox[2] - title_bbox[0])) / 2  # 计算居中X坐标
    draw.text((title_x, 30), "Answer Sheet", fill=CONFIG["line_color"], font=font)

    # 绘制考生信息区域（姓名和ID）
    draw.text((50, 70), "Name: ________________________", fill=CONFIG["line_color"], font=font)
    draw.text((50, 100), "ID: ________________________", fill=CONFIG["line_color"], font=font)
    # 绘制分隔线
    draw.line((50, 130, CONFIG["width"] - 50, 130), fill=CONFIG["line_color"], width=2)

    box_coords = []  # 存储所有题目选项框的坐标（用于后续识别定位）

    # 按列绘制题目和选项
    for col in range(CONFIG["col_num"]):  # 遍历列
        for row in range(CONFIG["per_col_ques"]):  # 遍历行
            # 计算当前题目编号（如第1列第1行为1，第2列第1行为11）
            q_num = col * CONFIG["per_col_ques"] + row + 1
            # 计算当前题目的Y坐标
            q_y = CONFIG["start_y"] + row * CONFIG["question_gap"]
            # 绘制题号（如"Q1:"）
            draw.text((CONFIG["cols_x"][col], q_y), f"Q{q_num}:", fill=CONFIG["line_color"], font=font)

            opt_boxes = []  # 存储当前题目的四个选项框坐标
            # 绘制每个选项（A/B/C/D）及对应的方框
            for opt_idx, opt in enumerate(CONFIG["options"]):
                # 计算选项文字的X坐标
                opt_x = CONFIG["cols_x"][col] + 50 + opt_idx * CONFIG["option_gap"]
                # 绘制选项文字（如"A"）
                draw.text((opt_x, q_y), opt, fill=CONFIG["line_color"], font=font)

                # 计算选项框的左上角X坐标（在选项文字右侧）
                box_x = opt_x + 15
                # 定义选项框的坐标范围（左上角和右下角）
                box = (box_x, q_y, box_x + CONFIG["box_size"], q_y + CONFIG["box_size"])
                # 绘制选项框（空心矩形）
                draw.rectangle(box, outline=CONFIG["line_color"], width=1)
                # 记录当前选项框坐标
                opt_boxes.append(box)

            # 记录当前题目的所有选项框坐标
            box_coords.append(opt_boxes)

    # 保存空白答题卡图片
    img.save(f"{output_dir}/standard_blank.png")
    # 保存选项框坐标到文本文件（供识别程序使用）
    with open(f"{output_dir}/box_coords.txt", "w") as f:
        for coords in box_coords:
            f.write(f"{coords}\n")
    print("✅ 空白答题卡生成完成")
    return box_coords


def generate_random_answer_sheet(box_coords, sheet_num):
    """生成随机填涂的测试答题卡（用于测试识别功能）

    Args:
        box_coords: 选项框坐标列表（从空白答题卡获取）
        sheet_num: 答题卡编号（用于文件名）
    """
    # 创建空白图像作为答题卡画布
    img = Image.new("RGB", (CONFIG["width"], CONFIG["height"]), CONFIG["bg_color"])
    draw = ImageDraw.Draw(img)

    # 绘制标题（与空白答题卡一致）
    title_bbox = draw.textbbox((0, 0), "Answer Sheet", font=font)
    title_x = (CONFIG["width"] - (title_bbox[2] - title_bbox[0])) / 2
    draw.text((title_x, 30), "Answer Sheet", fill=CONFIG["line_color"], font=font)
    # 绘制考生信息（使用编号区分不同测试卡）
    draw.text((50, 70), f"Name: Student{sheet_num}", fill=CONFIG["line_color"], font=font)
    draw.text((50, 100), f"ID: 202300{sheet_num}", fill=CONFIG["line_color"], font=font)
    # 绘制分隔线
    draw.line((50, 130, CONFIG["width"] - 50, 130), fill=CONFIG["line_color"], width=2)

    # 为每个题目随机生成一个答案（A/B/C/D中随机选择）
    answers = [random.choice(CONFIG["options"]) for _ in range(CONFIG["question_num"])]

    # 绘制题目和填涂选项
    for col in range(CONFIG["col_num"]):
        for row in range(CONFIG["per_col_ques"]):
            # 计算当前题目索引和编号
            q_idx = col * CONFIG["per_col_ques"] + row
            q_num = q_idx + 1
            # 计算当前题目的Y坐标
            q_y = CONFIG["start_y"] + row * CONFIG["question_gap"]
            # 绘制题号
            draw.text((CONFIG["cols_x"][col], q_y), f"Q{q_num}:", fill=CONFIG["line_color"], font=font)

            # 获取当前题目的随机答案及对应的索引
            selected_opt = answers[q_idx]
            selected_idx = CONFIG["options"].index(selected_opt)

            # 绘制选项文字和选项框（选中的选项框将被填充）
            for opt_idx, opt in enumerate(CONFIG["options"]):
                opt_x = CONFIG["cols_x"][col] + 50 + opt_idx * CONFIG["option_gap"]
                draw.text((opt_x, q_y), opt, fill=CONFIG["line_color"], font=font)
                box_x = opt_x + 15
                box = (box_x, q_y, box_x + CONFIG["box_size"], q_y + CONFIG["box_size"])

                # 若为选中的选项，填充选项框；否则只绘制边框
                if opt_idx == selected_idx:
                    draw.rectangle(box, fill=CONFIG["fill_color"], outline=CONFIG["line_color"], width=1)
                else:
                    draw.rectangle(box, outline=CONFIG["line_color"], width=1)

    # 保存测试答题卡
    img_path = f"{output_dir}/test_sheet_{sheet_num}.png"
    img.save(img_path)
    print(f"✅ 测试答题卡{sheet_num}生成：{img_path}")


# 程序入口：生成空白答题卡和3张测试答题卡
if __name__ == "__main__":
    blank_coords = draw_blank_sheet()
    # 生成3张测试卡
    for i in range(1, 4):
        generate_random_answer_sheet(blank_coords, i)