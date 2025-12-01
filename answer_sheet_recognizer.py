import cv2
import numpy as np
import os

# 识别配置参数，控制答题卡识别的关键阈值和参数
CONFIG = {
    "fill_pixel_min": 5,  # 选项框被视为"填涂"的最小像素数（过滤噪声）
    "threshold": 0.05,  # 填涂占比阈值（填涂像素/总像素 > 该值则视为选中）
    "coord_file": "answer_sheets/box_coords.txt",  # 选项框坐标文件路径
    "options": ['A', 'B', 'C', 'D'],  # 选项列表（与生成时一致）
    "question_num": 20,  # 总题目数量（与生成时一致）
    "per_ques_score": 5,  # 每题分值（总分100）
    "fixed_width": 827,  # 标准答题卡宽度（用于校正）
    "fixed_height": 1169,  # 标准答题卡高度（用于校正）
    "size_tolerance": 20  # 尺寸容差（与标准尺寸差异在此范围内则无需校正）
}

# 标准答案（固定为A、B、C、D循环，共20题）
STANDARD_ANSWER = ['A', 'B', 'C', 'D'] * 5


def order_points(pts):
    """对四边形顶点进行排序（按左上、右上、右下、左下的顺序）

    Args:
        pts: 四边形顶点坐标列表（4个点）
    Returns:
        排序后的顶点坐标（按左上→右上→右下→左下）
    """
    rect = np.zeros((4, 2), dtype="float32")
    # 左上角点：x+y之和最小；右下角点：x+y之和最大
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]  # 左上
    rect[2] = pts[np.argmax(s)]  # 右下
    # 右上角点：x-y之差最小；左下角点：x-y之差最大
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]  # 右上
    rect[3] = pts[np.argmax(diff)]  # 左下
    return rect


def four_point_transform_fixed_size(image, pts, fixed_width, fixed_height):
    """对图像进行透视变换，将四边形区域转换为固定尺寸的矩形

    Args:
        image: 原始图像
        pts: 四边形顶点坐标
        fixed_width: 目标宽度
        fixed_height: 目标高度
    Returns:
        透视变换后的图像（固定尺寸）
    """
    rect = order_points(pts)  # 排序顶点
    # 定义目标矩形的四个顶点（左上角→右上角→右下角→左下角）
    dst = np.array([
        [0, 0],
        [fixed_width - 1, 0],
        [fixed_width - 1, fixed_height - 1],
        [0, fixed_height - 1]], dtype="float32")
    # 计算透视变换矩阵并应用
    M = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(image, M, (fixed_width, fixed_height))


def auto_rotate(image):
    """基于直线检测自动旋转图像，校正倾斜

    Args:
        image: 输入图像
    Returns:
        旋转校正后的图像（若检测到倾斜）或原图（未检测到倾斜）
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  # 转为灰度图
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)  # 边缘检测
    # 霍夫直线检测（检测图像中的直线）
    lines = cv2.HoughLines(edges, 1, np.pi / 180, threshold=100)

    if lines is not None:
        angles = []
        for line in lines[:20]:  # 取前20条线计算角度（减少计算量）
            _, theta = line[0]  # 直线角度（弧度）
            angle = theta * 180 / np.pi - 90  # 转换为旋转角度（度）
            if -45 < angle < 45:  # 只考虑小角度倾斜（避免过度旋转）
                angles.append(angle)
        if angles:  # 若有有效角度，取中位数进行旋转
            median_angle = np.median(angles)
            h, w = image.shape[:2]
            # 计算旋转矩阵（以图像中心为旋转点）
            M = cv2.getRotationMatrix2D((w // 2, h // 2), median_angle, 1.0)
            # 应用旋转
            return cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC)
    return image  # 未检测到有效直线则返回原图


def correct_image(image):
    """校正答题卡图像为标准尺寸（透视变换+旋转）

    Args:
        image: 输入图像（可能存在倾斜或变形）
    Returns:
        校正后的标准尺寸图像；若无法检测外框则返回None
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  # 转为灰度图
    blurred = cv2.GaussianBlur(gray, (7, 7), 2)  # 高斯模糊去噪
    edged = cv2.Canny(blurred, 25, 100)  # 边缘检测
    # 膨胀操作：增强边缘连接
    edged = cv2.dilate(edged, np.ones((3, 3), np.uint8), iterations=1)

    # 寻找轮廓（只检测外轮廓）
    cnts = cv2.findContours(edged.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    doc_cnt = None  # 存储答题卡外框轮廓

    if cnts:
        # 按轮廓面积降序排序，优先处理大轮廓（答题卡外框通常是最大的）
        for c in sorted(cnts, key=cv2.contourArea, reverse=True):
            area = cv2.contourArea(c)
            if area < 10000:  # 过滤过小的轮廓（排除噪声）
                continue
            # 轮廓近似（将轮廓简化为多边形）
            peri = cv2.arcLength(c, closed=True)  # 计算轮廓周长
            approx = cv2.approxPolyDP(c, 0.05 * peri, closed=True)  # 近似多边形
            if len(approx) == 4:  # 找到四边形轮廓（答题卡外框）
                doc_cnt = approx
                break

    if doc_cnt is not None:
        # 透视变换到标准尺寸，并旋转校正
        warped = four_point_transform_fixed_size(
            image, doc_cnt.reshape(4, 2), CONFIG["fixed_width"], CONFIG["fixed_height"])
        return auto_rotate(warped)
    return None  # 未找到有效外框


def load_box_coords():
    """加载选项框坐标（从生成的文本文件中）

    Returns:
        选项框坐标列表，结构为：[题目1的4个选项框, 题目2的4个选项框, ...]
    Raises:
        Exception: 若坐标文件不存在或格式错误
    """
    if not os.path.exists(CONFIG["coord_file"]):
        raise Exception("请先运行generate_answer_sheet.py生成坐标文件")

    box_coords = []
    with open(CONFIG["coord_file"], "r") as f:
        for line in f:
            # 解析坐标字符串（格式如"[(x1,y1,x2,y2), (x1,y1,x2,y2), ...]"）
            coords = line.strip().strip('[]()').replace('), (', ';').split(';')
            # 转换为整数元组列表
            opt_boxes = [tuple(map(int, c.split(','))) for c in coords if c]
            box_coords.append(opt_boxes)

    # 校验题目数量是否与配置一致
    if len(box_coords) != CONFIG["question_num"]:
        raise Exception(f"坐标文件错误：需{CONFIG['question_num']}题，实际{len(box_coords)}题")
    return box_coords


def is_standard_size(image):
    """判断图像尺寸是否接近标准尺寸（在容差范围内）

    Args:
        image: 输入图像
    Returns:
        True：尺寸符合标准；False：尺寸不符
    """
    h, w = image.shape[:2]
    return (abs(w - CONFIG["fixed_width"]) <= CONFIG["size_tolerance"] and
            abs(h - CONFIG["fixed_height"]) <= CONFIG["size_tolerance"])


def preprocess_image(img_path):
    """图像预处理：校正尺寸+二值化（为后续识别做准备）

    Args:
        img_path: 图像文件路径
    Returns:
        original_img: 校正后的原图（用于显示）
        thresh: 二值化处理后的图像（用于识别填涂）
    Raises:
        Exception: 若图像无法读取或校正失败
    """
    img = cv2.imread(img_path)
    if img is None:
        raise Exception(f"无法读取图片：{img_path}")

    # 若尺寸接近标准，则无需校正；否则进行校正
    if is_standard_size(img):
        corrected_img = img
    else:
        corrected_img = correct_image(img)
        if corrected_img is None:
            raise Exception("未检测到答题卡外框，无法校正")

    # 二值化处理（将图像转为黑白，突出填涂区域）
    gray = cv2.cvtColor(corrected_img, cv2.COLOR_BGR2GRAY)  # 转为灰度图
    # 自适应阈值二值化（适应不同光照）
    thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
    # 闭运算：填充小漏洞，增强填涂区域的连通性
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))

    return corrected_img, thresh


def recognize_answers(processed_img, box_coords):
    """识别用户填涂的答案（根据选项框的填涂像素占比）

    Args:
        processed_img: 二值化处理后的图像
        box_coords: 选项框坐标列表
    Returns:
        用户答案列表，格式为：[(题号, 答案), ...]，未填涂则答案为None
    """
    user_answers = []
    for q_idx in range(CONFIG["question_num"]):  # 遍历每个题目
        opt_boxes = box_coords[q_idx]  # 当前题目的4个选项框
        max_ratio = 0.0  # 最大填涂占比
        selected = None  # 选中的选项

        for opt_idx, (x1, y1, x2, y2) in enumerate(opt_boxes):  # 遍历每个选项
            if x2 <= x1 or y2 <= y1:  # 跳过无效坐标（防止计算错误）
                continue
            # 提取选项框区域（ROI：感兴趣区域）
            roi = processed_img[y1:y2, x1:x2]
            total_pixels = roi.size  # 选项框总像素数
            if total_pixels == 0:
                continue

            # 计算填涂像素数（二值化图像中，填涂区域为黑色（0），背景为白色（255））
            fill_pixels = total_pixels - cv2.countNonZero(roi)
            if fill_pixels < CONFIG["fill_pixel_min"]:  # 过滤噪声（像素太少视为未填）
                continue

            # 计算填涂占比（填涂像素/总像素）
            ratio = fill_pixels / total_pixels
            # 若占比超过阈值且为当前题目最大，则视为选中该选项
            if ratio > max_ratio and ratio >= CONFIG["threshold"]:
                max_ratio = ratio
                selected = CONFIG["options"][opt_idx]

        # 记录当前题目的识别结果
        user_answers.append((q_idx + 1, selected))
    return user_answers


def calculate_score(user_answers):
    """计算得分及答题情况统计（与标准答案对比）

    Args:
        user_answers: 用户答案列表
    Returns:
        得分统计字典，包含总分、正确率、各题对错情况等
    """
    result = {
        "user_score": 0,  # 总分
        "correct_num": 0,  # 正确题数
        "wrong_num": 0,  # 错误题数
        "unanswer_num": 0,  # 未答题数
        "wrong_details": [],  # 错误题目详情（题号, 用户答案, 标准答案）
        "unanswer_details": [],  # 未答题目题号
        "all_questions": []  # 所有题目的结果（用于展示）
    }

    # 遍历每个题目，与标准答案对比
    for q_idx in range(CONFIG["question_num"]):
        q_num = q_idx + 1
        user_ans = user_answers[q_idx][1]  # 用户答案
        std_ans = STANDARD_ANSWER[q_idx]  # 标准答案

        if user_ans is None:  # 未填涂
            result["unanswer_num"] += 1
            result["unanswer_details"].append(q_num)
            result["all_questions"].append((q_num, user_ans, std_ans, "unanswer"))
        elif user_ans == std_ans:  # 正确
            result["correct_num"] += 1
            result["user_score"] += CONFIG["per_ques_score"]
            result["all_questions"].append((q_num, user_ans, std_ans, "correct"))
        else:  # 错误
            result["wrong_num"] += 1
            result["wrong_details"].append((q_num, user_ans, std_ans))
            result["all_questions"].append((q_num, user_ans, std_ans, "wrong"))

    # 计算准确率（保留1位小数）
    result["accuracy"] = round((result["correct_num"] / CONFIG["question_num"]) * 100, 1)
    return result


def recognize(img_path):
    """答题卡识别主函数（统一入口）

    Args:
        img_path: 答题卡图片路径
    Returns:
        original_img: 校正后的原图
        processed_img: 预处理后的二值化图
        user_answers: 用户答案列表
        score_info: 得分统计信息
    """
    box_coords = load_box_coords()  # 加载选项框坐标
    original_img, processed_img = preprocess_image(img_path)  # 预处理图像
    user_answers = recognize_answers(processed_img, box_coords)  # 识别答案
    score_info = calculate_score(user_answers)  # 计算得分
    return original_img, processed_img, user_answers, score_info