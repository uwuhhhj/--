"""
画画推理游戏 - Drawing Detective Game
玩家需要从多幅画中找出哪些是AI画的
"""

import tkinter as tk
from tkinter import messagebox, simpledialog
import random
import json
import os
from PIL import Image, ImageDraw, ImageTk
from datetime import datetime
from google import genai
# 尝试导入Gemini API，如果失败则只使用离线模式
try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    print("警告: google-generativeai未安装，只能使用离线模式")

class DrawingGame:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("画画推理游戏 - Drawing Detective")
        self.root.geometry("800x700")

        # 游戏配置
        self.canvas_size = 50
        self.pixel_size = 10  # 显示时每个像素放大10倍
        self.display_size = self.canvas_size * self.pixel_size

        # 游戏状态
        self.current_player = 0
        self.num_players = 2
        self.current_topic = ""
        self.drawings = []  # 存储所有作品
        self.ai_indices = []  # 记录哪些是AI作品
        self.game_phase = "setup"  # setup, drawing, voting, result

        # AI配置
        self.ai_mode = "offline"  # offline 或 online
        self.gemini_api_key = "你不会真觉得这个是apikey吧"

        # 题库
        self.topics = [
            "猫", "狗", "房子", "树", "太阳",
            "月亮", "星星", "花", "车", "人",
            "笑脸", "心形", "苹果", "鱼", "鸟"
        ]

        # 创建目录
        self.setup_directories()

        # 初始化界面
        self.setup_ui()

    def setup_directories(self):
        """创建必要的目录"""
        os.makedirs("drawings", exist_ok=True)
        os.makedirs("ai_library", exist_ok=True)
        os.makedirs("history", exist_ok=True)

    def setup_ui(self):
        """设置用户界面"""
        # 顶部信息栏
        self.info_frame = tk.Frame(self.root, bg="#f0f0f0", height=80)
        self.info_frame.pack(fill=tk.X, padx=10, pady=5)
        self.info_frame.pack_propagate(False)

        self.topic_label = tk.Label(self.info_frame, text="题目：等待开始",
                                     font=("Arial", 16, "bold"), bg="#f0f0f0")
        self.topic_label.pack(pady=5)

        self.player_label = tk.Label(self.info_frame, text="",
                                      font=("Arial", 12), bg="#f0f0f0")
        self.player_label.pack()

        # 主内容区域
        self.content_frame = tk.Frame(self.root)
        self.content_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 显示开始界面
        self.show_start_screen()

    def show_start_screen(self):
        """显示开始界面"""
        self.clear_content()

        welcome_label = tk.Label(self.content_frame,
                                text="欢迎来到画画推理游戏！",
                                font=("Arial", 20, "bold"))
        welcome_label.pack(pady=30)

        info_text = """
        游戏规则：
        1. 两位玩家轮流根据题目作画
        2. 画布：50×50像素，黑白两色
        3. AI会模仿人类画风创作
        4. 最后投票猜出哪些是AI画的
        """
        info_label = tk.Label(self.content_frame, text=info_text,
                             font=("Arial", 12), justify=tk.LEFT)
        info_label.pack(pady=20)

        # AI模式选择
        mode_frame = tk.Frame(self.content_frame)
        mode_frame.pack(pady=20)

        tk.Label(mode_frame, text="AI模式：", font=("Arial", 12)).pack(side=tk.LEFT)

        self.ai_mode_var = tk.StringVar(value="offline")
        tk.Radiobutton(mode_frame, text="离线模式（本地图库）",
                      variable=self.ai_mode_var, value="offline",
                      font=("Arial", 11)).pack(side=tk.LEFT, padx=10)

        online_btn = tk.Radiobutton(mode_frame, text="在线模式（Gemini API）",
                      variable=self.ai_mode_var, value="online",
                      font=("Arial", 11))
        online_btn.pack(side=tk.LEFT, padx=10)

        # 如果Gemini不可用，禁用在线模式
        if not GEMINI_AVAILABLE:
            online_btn.config(state=tk.DISABLED)

        start_btn = tk.Button(self.content_frame, text="开始游戏",
                             font=("Arial", 14, "bold"),
                             bg="#4CAF50", fg="white",
                             command=self.start_game, width=15, height=2)
        start_btn.pack(pady=30)

    def clear_content(self):
        """清空内容区域"""
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def start_game(self):
        """开始游戏"""
        self.ai_mode = self.ai_mode_var.get()
        self.current_topic = random.choice(self.topics)
        self.drawings = []
        self.ai_indices = []
        self.current_player = 0
        self.game_phase = "drawing"

        self.topic_label.config(text=f"题目：{self.current_topic}")
        self.show_drawing_canvas()

    def show_drawing_canvas(self):
        """显示画布界面"""
        self.clear_content()

        # 玩家信息
        self.player_label.config(text=f"玩家 {self.current_player + 1} 的回合")

        # 创建画布
        canvas_frame = tk.Frame(self.content_frame)
        canvas_frame.pack(pady=20)

        self.canvas = tk.Canvas(canvas_frame, width=self.display_size,
                               height=self.display_size, bg="white",
                               cursor="cross")
        self.canvas.pack()

        # 初始化画布数据
        self.pixels = [[0 for _ in range(self.canvas_size)]
                      for _ in range(self.canvas_size)]

        # 绑定鼠标事件
        self.canvas.bind("<B1-Motion>", self.paint)
        self.canvas.bind("<Button-1>", self.paint)

        # 工具栏
        self.create_toolbar()

    def create_toolbar(self):
        """创建工具栏"""
        toolbar = tk.Frame(self.content_frame)
        toolbar.pack(pady=10)

        # 当前工具
        self.current_tool = "pen"

        # 画笔按钮
        pen_btn = tk.Button(toolbar, text="画笔", width=10,
                           command=lambda: self.set_tool("pen"))
        pen_btn.pack(side=tk.LEFT, padx=5)

        # 橡皮擦按钮
        eraser_btn = tk.Button(toolbar, text="橡皮擦", width=10,
                              command=lambda: self.set_tool("eraser"))
        eraser_btn.pack(side=tk.LEFT, padx=5)

        # 清空画布按钮
        clear_btn = tk.Button(toolbar, text="清空画布", width=10,
                             command=self.clear_canvas)
        clear_btn.pack(side=tk.LEFT, padx=5)

        # 完成按钮
        finish_btn = tk.Button(toolbar, text="完成作品", width=10,
                              bg="#2196F3", fg="white",
                              command=self.finish_drawing)
        finish_btn.pack(side=tk.LEFT, padx=5)

    def set_tool(self, tool):
        """设置当前工具"""
        self.current_tool = tool

    def paint(self, event):
        """绘画功能"""
        x = event.x // self.pixel_size
        y = event.y // self.pixel_size

        if 0 <= x < self.canvas_size and 0 <= y < self.canvas_size:
            if self.current_tool == "pen":
                self.pixels[y][x] = 1
                color = "black"
            else:  # eraser
                self.pixels[y][x] = 0
                color = "white"

            # 绘制像素
            x1 = x * self.pixel_size
            y1 = y * self.pixel_size
            x2 = x1 + self.pixel_size
            y2 = y1 + self.pixel_size
            self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=color)

    def clear_canvas(self):
        """清空画布"""
        self.canvas.delete("all")
        self.pixels = [[0 for _ in range(self.canvas_size)]
                      for _ in range(self.canvas_size)]

    def finish_drawing(self):
        """完成绘画"""
        # 保存图片
        img_path = self.save_drawing()
        self.drawings.append({
            'path': img_path,
            'player': self.current_player + 1,
            'is_ai': False
        })

        # 下一个玩家
        self.current_player += 1

        if self.current_player < self.num_players:
            # 继续下一个玩家
            self.show_drawing_canvas()
        else:
            # 所有玩家完成，AI开始创作
            self.ai_create_drawings()

    def save_drawing(self):
        """保存绘画为图片"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"drawings/player_{self.current_player + 1}_{timestamp}.png"

        # 创建50x50的图片
        img = Image.new('L', (self.canvas_size, self.canvas_size), color=255)
        pixels = img.load()

        for y in range(self.canvas_size):
            for x in range(self.canvas_size):
                if self.pixels[y][x] == 1:
                    pixels[x, y] = 0  # 黑色

        img.save(filename)
        return filename

    def ai_create_drawings(self):
        """AI创作绘画"""
        self.clear_content()
        self.player_label.config(text="AI正在创作中...")

        loading_label = tk.Label(self.content_frame,
                                text="AI正在模仿人类画风创作...",
                                font=("Arial", 14))
        loading_label.pack(pady=50)

        # 延迟执行AI创作，让界面更新
        self.root.after(1000, self._ai_create_process)

    def _ai_create_process(self):
        """AI创作处理"""
        # AI生成数量不超过人类玩家数
        num_ai_drawings = random.randint(1, self.num_players)

        if self.ai_mode == "offline":
            self._ai_offline_mode(num_ai_drawings)
        else:
            self._ai_online_mode(num_ai_drawings)

        # 进入投票阶段
        self.show_voting_screen()

    def _ai_offline_mode(self, num_ai_drawings):
        """AI离线模式：从本地图库选择"""
        # 创建一些简单的AI图片（如果不存在）
        self._create_sample_ai_images()

        # 从AI图库中随机选择
        ai_images = [f for f in os.listdir("ai_library") if f.endswith('.png')]

        if len(ai_images) == 0:
            # 如果没有AI图库，生成简单图案
            for i in range(num_ai_drawings):
                img_path = self._generate_simple_pattern(i)
                self.drawings.append({
                    'path': img_path,
                    'player': 'AI',
                    'is_ai': True
                })
                self.ai_indices.append(len(self.drawings) - 1)
        else:
            # 从图库中选择
            selected = random.sample(ai_images, min(num_ai_drawings, len(ai_images)))
            for img_name in selected:
                src_path = os.path.join("ai_library", img_name)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                dst_path = f"drawings/ai_{timestamp}.png"

                # 复制图片
                img = Image.open(src_path)
                img.save(dst_path)

                self.drawings.append({
                    'path': dst_path,
                    'player': 'AI',
                    'is_ai': True
                })
                self.ai_indices.append(len(self.drawings) - 1)

    def _ai_online_mode(self, num_ai_drawings):
        """AI在线模式：使用Gemini API生成"""
        try:
            client = genai.Client(api_key=self.gemini_api_key)

            prompt = (
                f"Create a simple black and white 50x50 pixel drawing of '{self.current_topic}' "
                "in a human-like style. Keep it minimal and pixelated."
            )

            reference_drawings = []
            if self.drawings:
                reference_drawings = random.sample(
                    self.drawings,
                    min(num_ai_drawings, len(self.drawings))
                )

            for i in range(num_ai_drawings):
                base_image = None
                if reference_drawings:
                    ref = reference_drawings[i % len(reference_drawings)]
                    with Image.open(ref['path']) as img:
                        base_image = img.copy()

                contents = [prompt]
                if base_image is not None:
                    contents.append(base_image)

                response = client.models.generate_content(
                    model="gemini-2.5-flash-image",
                    contents=contents,
                )

                saved = False
                for part in response.parts:
                    if part.inline_data is not None:
                        gen_image = part.as_image()
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                        img_path = f"drawings/ai_online_{timestamp}.png"
                        gen_image.save(img_path)
                        self.drawings.append({
                            'path': img_path,
                            'player': 'AI',
                            'is_ai': True
                        })
                        self.ai_indices.append(len(self.drawings) - 1)
                        saved = True
                        break

                if not saved:
                    img_path = self._generate_simple_pattern(i)
                    self.drawings.append({
                        'path': img_path,
                        'player': 'AI',
                        'is_ai': True
                    })
                    self.ai_indices.append(len(self.drawings) - 1)

        except Exception as e:
            print(f"AI在线模式错误: {e}")
            self._ai_offline_mode(num_ai_drawings)

    def _generate_simple_pattern(self, index):
        """生成简单图案"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"drawings/ai_pattern_{index}_{timestamp}.png"

        img = Image.new('L', (self.canvas_size, self.canvas_size), color=255)
        draw = ImageDraw.Draw(img)

        # 根据索引生成不同图案
        patterns = [
            lambda: draw.ellipse([10, 10, 40, 40], fill=0),  # 圆形
            lambda: draw.rectangle([15, 15, 35, 35], fill=0),  # 方形
            lambda: draw.line([25, 10, 25, 40], fill=0, width=2),  # 竖线
            lambda: draw.line([10, 25, 40, 25], fill=0, width=2),  # 横线
        ]

        pattern_func = patterns[index % len(patterns)]
        pattern_func()

        img.save(filename)
        return filename

    def _create_sample_ai_images(self):
        """创建示例AI图片库"""
        if len(os.listdir("ai_library")) > 0:
            return  # 已有图片，不需要创建

        # 创建几个简单的示例图片
        patterns = [
            ("circle", lambda d: d.ellipse([15, 15, 35, 35], fill=0)),
            ("square", lambda d: d.rectangle([15, 15, 35, 35], fill=0)),
            ("cross", lambda d: [d.line([25, 10, 25, 40], fill=0, width=2),
                                d.line([10, 25, 40, 25], fill=0, width=2)]),
        ]

        for name, draw_func in patterns:
            img = Image.new('L', (self.canvas_size, self.canvas_size), color=255)
            draw = ImageDraw.Draw(img)
            result = draw_func(draw)
            if isinstance(result, list):
                pass
            img.save(f"ai_library/{name}.png")

    def show_voting_screen(self):
        """显示投票界面"""
        self.clear_content()
        self.player_label.config(text="投票阶段：找出AI的作品")

        # 打乱作品顺序
        random.shuffle(self.drawings)

        # 显示所有作品
        tk.Label(self.content_frame, text="请选择你认为是AI画的作品（可多选）：",
                font=("Arial", 12, "bold")).pack(pady=10)

        # 创建滚动区域
        canvas_container = tk.Canvas(self.content_frame, height=400)
        scrollbar = tk.Scrollbar(self.content_frame, orient="vertical",
                                command=canvas_container.yview)
        scrollable_frame = tk.Frame(canvas_container)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas_container.configure(scrollregion=canvas_container.bbox("all"))
        )

        canvas_container.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas_container.configure(yscrollcommand=scrollbar.set)

        canvas_container.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 显示作品网格
        self.vote_vars = []
        cols = 3
        for i, drawing in enumerate(self.drawings):
            row = i // cols
            col = i % cols

            frame = tk.Frame(scrollable_frame, relief=tk.RAISED, borderwidth=2)
            frame.grid(row=row, column=col, padx=10, pady=10)

            # 显示图片
            img = Image.open(drawing['path'])
            img = img.resize((100, 100), Image.NEAREST)
            photo = ImageTk.PhotoImage(img)
            # 需要保持引用
            if not hasattr(self, 'photos'):
                self.photos = []
            self.photos.append(photo)

            label = tk.Label(frame, image=photo)
            label.pack()

            # 复选框
            var = tk.BooleanVar()
            self.vote_vars.append(var)
            cb = tk.Checkbutton(frame, text=f"作品 {i+1}", variable=var)
            cb.pack()

        # 提交按钮
        submit_btn = tk.Button(self.content_frame, text="提交投票",
                              font=("Arial", 12, "bold"),
                              bg="#FF9800", fg="white",
                              command=self.submit_votes)
        submit_btn.pack(pady=20)

    def submit_votes(self):
        """提交投票"""
        # 统计投票结果
        voted_indices = [i for i, var in enumerate(self.vote_vars) if var.get()]

        # 计算得分 - 正确识别的数量
        correct = 0
        total_ai = sum(1 for d in self.drawings if d['is_ai'])

        # 统计正确选中的AI作品
        correct_ai = 0
        for idx in voted_indices:
            if self.drawings[idx]['is_ai']:
                correct_ai += 1

        # 统计错误选中的人类作品
        wrong_human = 0
        for idx in voted_indices:
            if not self.drawings[idx]['is_ai']:
                wrong_human += 1

        # 统计漏选的AI作品
        missed_ai = 0
        for i, drawing in enumerate(self.drawings):
            if drawing['is_ai'] and i not in voted_indices:
                missed_ai += 1

        # 计算最终得分：正确选中的AI - 错误选中的人类
        correct = correct_ai

        # 显示结果
        self.show_result_screen(correct, total_ai, voted_indices, wrong_human, missed_ai)

    def show_result_screen(self, correct, total_ai, voted_indices, wrong_human, missed_ai):
        """显示结果界面"""
        self.clear_content()
        self.player_label.config(text="游戏结束")

        # 结果标题
        result_text = f"你猜对了 {correct}/{total_ai} 个AI作品！"
        color = "green" if correct == total_ai and wrong_human == 0 else "orange"
        result_label = tk.Label(self.content_frame, text=result_text,
                               font=("Arial", 18, "bold"), fg=color)
        result_label.pack(pady=20)

        # 详细统计
        stats_text = f"\n统计信息：\n"
        stats_text += f"✓ 正确识别的AI作品：{correct} 个\n"
        stats_text += f"✗ 误判的人类作品：{wrong_human} 个\n"
        stats_text += f"⊗ 漏选的AI作品：{missed_ai} 个\n"

        stats_label = tk.Label(self.content_frame, text=stats_text,
                              font=("Arial", 12), justify=tk.LEFT, fg="blue")
        stats_label.pack(pady=10)

        # 显示详细结果
        detail_text = "作品详情：\n\n"
        for i, drawing in enumerate(self.drawings):
            is_ai = drawing['is_ai']
            voted = i in voted_indices

            # 判断结果
            if is_ai and voted:
                result = "✓ 正确！"
                color_mark = "🟢"
            elif is_ai and not voted:
                result = "✗ 漏选"
                color_mark = "🔴"
            elif not is_ai and voted:
                result = "✗ 误判"
                color_mark = "🔴"
            else:  # not is_ai and not voted
                result = "✓ 正确！"
                color_mark = "🟢"

            status = "AI作品" if is_ai else "人类作品"
            voted_mark = "（你选了）" if voted else ""
            detail_text += f"{color_mark} 作品 {i+1}: {status} {voted_mark} - {result}\n"

        detail_label = tk.Label(self.content_frame, text=detail_text,
                               font=("Arial", 11), justify=tk.LEFT)
        detail_label.pack(pady=10)

        # 按钮区域
        btn_frame = tk.Frame(self.content_frame)
        btn_frame.pack(pady=20)

        restart_btn = tk.Button(btn_frame, text="再玩一局",
                               font=("Arial", 12, "bold"),
                               bg="#4CAF50", fg="white",
                               command=self.show_start_screen, width=12)
        restart_btn.pack(side=tk.LEFT, padx=10)

        quit_btn = tk.Button(btn_frame, text="退出游戏",
                            font=("Arial", 12, "bold"),
                            bg="#f44336", fg="white",
                            command=self.root.quit, width=12)
        quit_btn.pack(side=tk.LEFT, padx=10)

    def run(self):
        """运行游戏"""
        self.root.mainloop()


if __name__ == "__main__":
    game = DrawingGame()
    game.run()
