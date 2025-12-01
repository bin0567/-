import tkinter as tk
from tkinter import filedialog, messagebox  # 用于文件选择和消息提示
from PIL import Image, ImageTk  # 用于图像处理和Tkinter显示
import cv2  # 用于OpenCV图像处理
from answer_sheet_recognizer import recognize  # 导入识别函数
from generate_answer_sheet import draw_blank_sheet, generate_random_answer_sheet  # 导入答题卡生成函数
import os


class AnswerSheetUI:
    """答题卡识别系统的图形用户界面类"""

    def __init__(self, root):
        """初始化UI界面

        Args:
            root: Tkinter主窗口对象
        """
        self.root = root
        self.root.title("答题卡识别系统")  # 窗口标题
        self.root.geometry("1200x800")  # 窗口尺寸
        self.root.resizable(False, False)  # 禁止窗口大小调整

        self.img_path = None  # 存储当前打开的图片路径
        self.test_sheet_count = 1  # 测试答题卡编号计数器
        self._create_widgets()  # 创建界面组件

    def _create_widgets(self):
        """创建界面所有组件（按钮、图片显示区、结果区等）"""
        # 按钮区域（顶部）
        btn_frame = tk.Frame(self.root, pady=10)  # 按钮容器
        btn_frame.pack(fill=tk.X)  # 水平填充

        # 添加功能按钮，绑定对应的回调函数
        tk.Button(btn_frame, text="打开答题卡", command=self.open_image, font=("黑体", 12), width=20).pack(side=tk.LEFT,
                                                                                                           padx=20)
        tk.Button(btn_frame, text="识别并评分", command=self.run_recognition, font=("黑体", 12), width=20).pack(
            side=tk.LEFT, padx=20)
        tk.Button(btn_frame, text="生成空白答题卡", command=self.generate_blank, font=("黑体", 12), width=20).pack(
            side=tk.LEFT, padx=20)
        tk.Button(btn_frame, text="生成随机答题卡", command=self.generate_three_random, font=("黑体", 12),
                  width=20).pack(side=tk.LEFT, padx=20)

        # 图片展示区域（中间）
        img_frame = tk.Frame(self.root)
        img_frame.pack(pady=5)

        # 原图显示区
        tk.Label(img_frame, text="原图", font=("黑体", 12)).pack(side=tk.TOP)
        self.original_img = tk.Label(img_frame, width=350, height=450, bg="#f0f0f0")  # 占位标签
        self.original_img.pack(side=tk.LEFT, padx=20)

        # 预处理后图显示区
        tk.Label(img_frame, text="预处理后图", font=("黑体", 12)).pack(side=tk.TOP)
        self.processed_img = tk.Label(img_frame, width=350, height=450, bg="#f0f0f0")  # 占位标签
        self.processed_img.pack(side=tk.LEFT, padx=20)

        # 得分统计区域（中下部）
        score_frame = tk.Frame(self.root, pady=5, bg="#e6f7ff")
        score_frame.pack(fill=tk.X, padx=20)

        # 得分统计标签
        tk.Label(score_frame, text="得分统计", font=("黑体", 14, "bold"), bg="#e6f7ff", padx=10).pack(side=tk.LEFT)
        self.score_label = tk.Label(score_frame, text="", font=("黑体", 12), fg="#d70000", bg="#e6f7ff", padx=20)  # 得分
        self.score_label.pack(side=tk.LEFT)
        self.acc_label = tk.Label(score_frame, text="", font=("黑体", 12), fg="#0066cc", bg="#e6f7ff", padx=20)  # 准确率
        self.acc_label.pack(side=tk.LEFT)
        self.stat_label = tk.Label(score_frame, text="", font=("黑体", 12), fg="#009933", bg="#e6f7ff", padx=20)  # 答题统计
        self.stat_label.pack(side=tk.LEFT)

        # 识别结果区域（底部）
        result_frame = tk.Frame(self.root)
        result_frame.pack(pady=5, fill=tk.BOTH, expand=True, padx=20)

        # 结果文本框及滚动条
        tk.Label(result_frame, text="识别结果（√正确/×错误/⚠️未答）", font=("黑体", 14)).pack(anchor=tk.W)
        self.result_text = tk.Text(result_frame, font=("宋体", 11), wrap=tk.WORD, height=10)  # 显示详细结果
        scrollbar = tk.Scrollbar(result_frame, command=self.result_text.yview)  # 垂直滚动条
        self.result_text.config(yscrollcommand=scrollbar.set)  # 关联文本框和滚动条
        self.result_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def open_image(self):
        """打开并加载答题卡图片，显示在界面上"""
        # 打开文件选择对话框，选择图片文件
        self.img_path = filedialog.askopenfilename(
            title="选择答题卡图片",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg")]
        )
        if not self.img_path:  # 未选择文件则返回
            return

        # 加载并缩放图片，显示在"原图"区域
        img = Image.open(self.img_path).resize((350, 450), Image.Resampling.LANCZOS)
        self.original_tk = ImageTk.PhotoImage(img)  # 转换为Tkinter可用格式
        self.original_img.config(image=self.original_tk, bg="white")  # 更新标签显示

        # 清空历史结果（文本和图片）
        self.result_text.delete(1.0, tk.END)
        self.score_label.config(text="")
        self.acc_label.config(text="")
        self.stat_label.config(text="")
        self.processed_img.config(image="", bg="#f0f0f0")
        messagebox.showinfo("提示", "图片加载成功！点击「识别并评分」")

    def run_recognition(self):
        """调用识别函数，处理图片并展示识别结果和得分"""
        if not self.img_path:  # 未打开图片时提示
            messagebox.showwarning("警告", "请先打开答题卡图片！")
            return

        try:
            # 调用识别函数，获取原始图、处理后图、答案和得分信息
            original_img, processed_img, _, score_info = recognize(self.img_path)

            # 显示预处理后的图片
            processed_rgb = cv2.cvtColor(processed_img, cv2.COLOR_GRAY2RGB)  # 转换为RGB格式（OpenCV默认BGR）
            processed_pil = Image.fromarray(processed_rgb).resize((350, 450), Image.Resampling.LANCZOS)  # 缩放
            self.processed_tk = ImageTk.PhotoImage(processed_pil)
            self.processed_img.config(image=self.processed_tk, bg="white")

            # 更新得分统计标签
            self.score_label.config(text=f"得分：{score_info['user_score']} / 100")
            self.acc_label.config(text=f"准确率：{score_info['accuracy']}%")
            self.stat_label.config(
                text=f"正确：{score_info['correct_num']} | 错误：{score_info['wrong_num']} | 未答：{score_info['unanswer_num']}")

            # 显示所有题目的识别结果
            self.result_text.delete(1.0, tk.END)  # 清空历史内容
            self.result_text.insert(tk.END, "=" * 120 + "\n")
            for q_num, user_ans, std_ans, status in score_info["all_questions"]:
                if status == "correct":
                    self.result_text.insert(tk.END, f"Q{q_num}：用户={user_ans} | 标准={std_ans} √\n")
                elif status == "wrong":
                    self.result_text.insert(tk.END, f"Q{q_num}：用户={user_ans} | 标准={std_ans} ×\n")
                else:
                    self.result_text.insert(tk.END, f"Q{q_num}：用户=未答 | 标准={std_ans} ⚠️\n")
            self.result_text.insert(tk.END, "=" * 120 + "\n")

            messagebox.showinfo("成功", "识别完成！")

        except Exception as e:  # 捕获并显示错误信息
            messagebox.showerror("错误", f"识别失败：{str(e)}")

    def generate_blank(self):
        """生成空白答题卡并提示保存路径"""
        try:
            draw_blank_sheet()  # 调用生成函数
            save_path = os.path.abspath("answer_sheets/standard_blank.png")  # 获取绝对路径
            messagebox.showinfo("成功", f"空白答题卡已生成\n保存路径：{save_path}")
        except Exception as e:
            messagebox.showerror("错误", f"生成失败：{str(e)}")

    def generate_three_random(self):
        """生成3张随机填涂的测试答题卡"""
        try:
            # 确保选项框坐标文件存在（若不存在则先生成空白答题卡）
            if not os.path.exists("answer_sheets/box_coords.txt"):
                box_coords = draw_blank_sheet()
            else:
                # 从文件加载选项框坐标
                with open("answer_sheets/box_coords.txt", "r") as f:
                    box_coords = []
                    for line in f:
                        # 解析坐标字符串为元组列表
                        coords = line.strip().strip('[]()').replace('), (', ';').split(';')
                        opt_boxes = [tuple(map(int, c.split(','))) for c in coords if c]
                        box_coords.append(opt_boxes)

            # 生成3张随机答题卡，编号递增
            start_count = self.test_sheet_count
            for _ in range(3):
                generate_random_answer_sheet(box_coords, self.test_sheet_count)
                self.test_sheet_count += 1

            messagebox.showinfo("生成成功",
                                f"已生成3张随机答题卡！\n编号：test_sheet_{start_count} ~ test_sheet_{self.test_sheet_count - 1}")
        except Exception as e:
            messagebox.showerror("错误", f"生成失败：{str(e)}")


# 程序入口：创建主窗口并启动UI
if __name__ == "__main__":
    root = tk.Tk()
    app = AnswerSheetUI(root)
    root.mainloop()