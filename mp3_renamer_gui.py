import os
import re
import tkinter as tk
from tkinter import ttk, messagebox
import glob

class MP3Renamer:
    def __init__(self, root):
        self.root = root
        self.root.title("MP3文件批量重命名工具")
        self.root.geometry("600x450")
        self.root.resizable(True, True)
        
        # 获取脚本所在的根目录
        self.root_dir = os.path.dirname(os.path.abspath(__file__))
        
        # 设置中文字体支持
        self.style = ttk.Style()
        self.style.configure("TLabel", font=("SimHei", 10))
        self.style.configure("TButton", font=("SimHei", 10))
        self.style.configure("TEntry", font=("SimHei", 10))
        self.style.configure("TCheckbutton", font=("SimHei", 10))
        
        # 显示当前处理的目录
        self.directory_frame = ttk.Frame(root, padding="10")
        self.directory_frame.pack(fill=tk.X)
        
        ttk.Label(self.directory_frame, text="当前处理目录:").pack(side=tk.LEFT, padx=5)
        
        self.dir_path = tk.StringVar(value=self.root_dir)
        dir_entry = ttk.Entry(self.directory_frame, textvariable=self.dir_path, width=50)
        dir_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        dir_entry.configure(state="readonly")  # 设为只读，不能修改
        
        # 选项设置
        self.options_frame = ttk.LabelFrame(root, text="重命名选项", padding="10")
        self.options_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # 前缀设置
        ttk.Label(self.options_frame, text="添加前缀:").grid(row=0, column=0, sticky=tk.W, pady=5, padx=5)
        self.prefix = tk.StringVar(value="张学友")
        ttk.Entry(self.options_frame, textvariable=self.prefix, width=30).grid(row=0, column=1, sticky=tk.W, pady=5)
        
        # 替换设置
        ttk.Label(self.options_frame, text="替换名称:").grid(row=1, column=0, sticky=tk.W, pady=5, padx=5)
        
        self.replace_from = tk.StringVar()
        ttk.Entry(self.options_frame, textvariable=self.replace_from, width=15).grid(row=1, column=1, sticky=tk.W, pady=5, padx=(0,5))
        
        ttk.Label(self.options_frame, text="替换为:").grid(row=1, column=2, sticky=tk.W, pady=5)
        
        self.replace_to = tk.StringVar()
        ttk.Entry(self.options_frame, textvariable=self.replace_to, width=15).grid(row=1, column=3, sticky=tk.W, pady=5)
        
        # 后缀处理
        self.move_suffix = tk.BooleanVar(value=False)
        ttk.Checkbutton(self.options_frame, text="将歌名后的固定名称移到前面", variable=self.move_suffix).grid(row=2, column=0, columnspan=4, sticky=tk.W, pady=5, padx=5)
        
        ttk.Label(self.options_frame, text="要移动的后缀:").grid(row=3, column=0, sticky=tk.W, pady=5, padx=5)
        self.suffix_to_move = tk.StringVar(value="Live")
        ttk.Entry(self.options_frame, textvariable=self.suffix_to_move, width=30).grid(row=3, column=1, sticky=tk.W, pady=5)
        
        # 去除特殊符号选项
        self.remove_special = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.options_frame, text="去除文件名中的特殊符号", variable=self.remove_special).grid(row=4, column=0, columnspan=4, sticky=tk.W, pady=5, padx=5)
        
        # 预览和操作
        self.preview_frame = ttk.LabelFrame(root, text="预览", padding="10")
        self.preview_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # 创建预览表格
        columns = ("原文件名", "新文件名")
        self.preview_tree = ttk.Treeview(self.preview_frame, columns=columns, show="headings")
        
        self.preview_tree.heading("原文件名", text="原文件名")
        self.preview_tree.heading("新文件名", text="新文件名")
        
        self.preview_tree.column("原文件名", width=250, anchor=tk.W)
        self.preview_tree.column("新文件名", width=250, anchor=tk.W)
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(self.preview_frame, orient=tk.VERTICAL, command=self.preview_tree.yview)
        self.preview_tree.configure(yscroll=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.preview_tree.pack(fill=tk.BOTH, expand=True)
        
        # 按钮区域
        self.button_frame = ttk.Frame(root, padding="10")
        self.button_frame.pack(fill=tk.X)
        
        ttk.Button(self.button_frame, text="预览", command=self.preview).pack(side=tk.LEFT, padx=10)
        ttk.Button(self.button_frame, text="执行重命名", command=self.rename_files).pack(side=tk.RIGHT, padx=10)
        
        # 状态区域
        self.status_var = tk.StringVar(value="就绪 - 自动使用脚本所在目录")
        ttk.Label(root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W).pack(side=tk.BOTTOM, fill=tk.X)
        
        # 存储文件重命名信息
        self.rename_mapping = {}
    
    def get_mp3_files(self):
        if not self.root_dir or not os.path.isdir(self.root_dir):
            messagebox.showerror("错误", "脚本所在目录无效")
            return []
        
        # 获取所有MP3文件
        mp3_files = glob.glob(os.path.join(self.root_dir, "*.mp3"))
        mp3_files += glob.glob(os.path.join(self.root_dir, "*.MP3"))  # 处理大写扩展名
        return sorted(mp3_files)
    
    def process_filename(self, filename):
        # 分离文件名和扩展名
        name_part, ext_part = os.path.splitext(filename)
        
        # 替换名称
        replace_from = self.replace_from.get()
        replace_to = self.replace_to.get()
        if replace_from and replace_from in name_part:
            name_part = name_part.replace(replace_from, replace_to)
        
        # 移动后缀到前面
        if self.move_suffix.get():
            suffix = self.suffix_to_move.get()
            if suffix and name_part.endswith(suffix):
                # 移除后缀和可能的分隔符
                name_part = name_part[:-len(suffix)].rstrip(" -_")
                name_part = f"{suffix} - {name_part}"
        
        # 去除特殊符号
        if self.remove_special.get():
            name_part = re.sub(r'[^\w\s\u4e00-\u9fa5]', '', name_part)
            # 去除多余空格
            name_part = re.sub(r'\s+', ' ', name_part).strip()
        
        # 添加前缀
        prefix = self.prefix.get()
        if prefix:
            name_part = f"{prefix} - {name_part}"
        
        return f"{name_part}{ext_part}"
    
    def preview(self):
        # 清空预览
        for item in self.preview_tree.get_children():
            self.preview_tree.delete(item)
        
        self.rename_mapping.clear()
        mp3_files = self.get_mp3_files()
        
        if not mp3_files:
            self.status_var.set(f"在目录 {self.root_dir} 中未找到MP3文件")
            return
        
        for file_path in mp3_files:
            dir_name, file_name = os.path.split(file_path)
            new_file_name = self.process_filename(file_name)
            
            # 检查是否需要重命名
            if new_file_name != file_name:
                self.rename_mapping[file_path] = os.path.join(dir_name, new_file_name)
                self.preview_tree.insert("", tk.END, values=(file_name, new_file_name))
        
        self.status_var.set(f"找到 {len(mp3_files)} 个MP3文件，可重命名 {len(self.rename_mapping)} 个")
    
    def rename_files(self):
        if not self.rename_mapping:
            messagebox.showinfo("提示", "请先点击预览按钮查看可重命名的文件")
            return
        
        confirm = messagebox.askyesno("确认", f"即将重命名 {len(self.rename_mapping)} 个文件，是否继续？")
        if not confirm:
            return
        
        success_count = 0
        fail_count = 0
        
        # 处理可能的文件名重复
        new_paths = list(self.rename_mapping.values())
        for old_path, new_path in self.rename_mapping.items():
            # 检查新路径是否已存在，如果存在则添加序号
            if new_path in new_paths[:new_paths.index(new_path)]:
                dir_name, file_name = os.path.split(new_path)
                name_part, ext_part = os.path.splitext(file_name)
                counter = 1
                
                while os.path.exists(new_path):
                    new_file_name = f"{name_part}({counter}){ext_part}"
                    new_path = os.path.join(dir_name, new_file_name)
                    counter += 1
                
                # 更新映射
                self.rename_mapping[old_path] = new_path
        
        # 执行重命名
        for old_path, new_path in self.rename_mapping.items():
            try:
                os.rename(old_path, new_path)
                success_count += 1
            except Exception as e:
                print(f"重命名失败 {old_path}: {str(e)}")
                fail_count += 1
        
        messagebox.showinfo("完成", f"重命名完成！成功: {success_count} 个, 失败: {fail_count} 个")
        self.status_var.set(f"重命名完成！成功: {success_count} 个, 失败: {fail_count} 个")
        self.preview()  # 刷新预览

if __name__ == "__main__":
    root = tk.Tk()
    app = MP3Renamer(root)
    root.mainloop()
    