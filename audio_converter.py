import librosa
import opuslib
import struct
import sys
import time
import numpy as np
import pyloudnorm as pyln
import os
import re
import warnings
import hashlib
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import threading
from datetime import datetime

# 抑制pyloudnorm的削波警告
warnings.filterwarnings("ignore", category=UserWarning, module="pyloudnorm.normalize")

# 配置
WATCH_DIRECTORY = os.getcwd()  # 监听当前目录
OUTPUT_DIRECTORY = "music"     # 输出目录
HISTORY_FILE = ".processed_audio_history.txt"  # 已处理文件记录
SUPPORTED_EXTENSIONS = ['.wav', '.mp3', '.flac', '.m4a', '.ogg', '.aac', '.wma', '.p3']

def log(message):
    """打印带时间戳的日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}")

def get_file_hash(file_path):
    """计算文件哈希值，用于唯一标识文件"""
    try:
        hasher = hashlib.md5()
        with open(file_path, 'rb') as f:
            buf = f.read(65536)
            while buf:
                hasher.update(buf)
                buf = f.read(65536)
        return hasher.hexdigest()
    except Exception as e:
        log(f"计算文件哈希失败: {str(e)}")
        return None

def load_processed_files():
    """加载已处理文件记录"""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return set(line.strip() for line in f if line.strip())
        except Exception as e:
            log(f"加载历史记录失败: {str(e)}")
    return set()

def save_processed_file(file_hash):
    """保存已处理文件记录"""
    try:
        with open(HISTORY_FILE, 'a', encoding='utf-8') as f:
            f.write(f"{file_hash}\n")
    except Exception as e:
        log(f"保存历史记录失败: {str(e)}")

def clean_filename(filename):
    """清理文件名：保留中文+英文（大小写），剔除数字、符号"""
    base_name = os.path.splitext(filename)[0]
    keep_chars = re.findall(r'[\u4e00-\u9fffA-Za-z]+', base_name)
    cleaned_name = ''.join(keep_chars)
    return cleaned_name if cleaned_name else 'unknown'

def limit_peak(audio, max_peak=0.95):
    """限制音频峰值，避免削波失真"""
    peak = np.max(np.abs(audio))
    if peak > max_peak:
        audio = audio * (max_peak / peak)
    return audio

def encode_audio_to_opus(input_path, output_path, target_lufs=None):
    """将单个音频文件编码为.p3格式"""
    try:
        # 加载音频文件
        audio, sample_rate = librosa.load(
            input_path, 
            sr=None, 
            mono=False, 
            dtype=np.float32,
            res_type='kaiser_fast'
        )
        
        # 转换为单声道
        if audio.ndim == 2:
            audio = librosa.to_mono(audio)
        
        # 响度归一化并限制峰值
        if target_lufs is not None:
            meter = pyln.Meter(sample_rate)
            current_loudness = meter.integrated_loudness(audio)
            
            # 限制最大增益
            gain = target_lufs - current_loudness
            max_gain = 12.0
            if gain > max_gain:
                gain = max_gain
                target_lufs = current_loudness + gain
                
            audio = pyln.normalize.loudness(audio, current_loudness, target_lufs)
            audio = limit_peak(audio)
        
        # 统一采样率为16000Hz
        target_sample_rate = 16000
        if sample_rate != target_sample_rate:
            audio = librosa.resample(audio, orig_sr=sample_rate, target_sr=target_sample_rate)
            sample_rate = target_sample_rate
        
        # 转换为int16格式
        audio = (audio * 32767).astype(np.int16)
        
        # 初始化Opus编码器
        encoder = opuslib.Encoder(sample_rate, 1, opuslib.APPLICATION_AUDIO)

        # 编码并保存
        with open(output_path, 'wb') as f:
            duration = 60  # 每帧60ms
            frame_size = int(sample_rate * duration / 1000)
            for i in range(0, len(audio), frame_size):
                frame = audio[i:i + frame_size]
                # 填充最后一帧
                if len(frame) < frame_size:
                    frame = np.pad(frame, (0, frame_size - len(frame)), mode='constant')
                opus_data = encoder.encode(frame.tobytes(), frame_size=frame_size)
                packet = struct.pack('>BBH', 0, 0, len(opus_data)) + opus_data
                f.write(packet)
        
        return True, f"处理成功"
    except Exception as e:
        return False, f"处理失败: {str(e)}"

def process_single_file(file_path, target_lufs=None):
    """处理单个文件，返回处理结果"""
    # 检查文件是否为支持的音频格式
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return False, "不支持的文件格式"
    
    # 检查文件是否已处理
    file_hash = get_file_hash(file_path)
    if not file_hash:
        return False, "无法计算文件哈希"
        
    processed_files = load_processed_files()
    if file_hash in processed_files:
        return False, "文件已处理过"
    
    # 确保输出目录存在
    os.makedirs(OUTPUT_DIRECTORY, exist_ok=True)
    
    # 清理文件名并生成输出路径
    filename = os.path.basename(file_path)
    cleaned_name = clean_filename(filename)
    output_filename = f"{cleaned_name}.p3"
    output_path = os.path.join(OUTPUT_DIRECTORY, output_filename)
    
    # 处理文件名重复
    counter = 1
    while os.path.exists(output_path):
        output_filename = f"{cleaned_name}_{counter}.p3"
        output_path = os.path.join(OUTPUT_DIRECTORY, output_filename)
        counter += 1
    
    # 处理文件
    log(f"开始处理新文件: {filename}")
    success, message = encode_audio_to_opus(file_path, output_path, target_lufs)
    
    if success:
        save_processed_file(file_hash)
        log(f"成功处理: {filename} -> {output_filename}")
        return True, message
    else:
        log(f"处理失败 {filename}: {message}")
        return False, message

class AudioFileHandler(FileSystemEventHandler):
    """文件系统事件处理器"""
    def __init__(self, target_lufs=None, disable_loudnorm=False):
        self.target_lufs = None if disable_loudnorm else target_lufs
        self.processing_files = set()  # 用于避免重复处理同一文件
    
    def on_created(self, event):
        """当有新文件创建时触发"""
        if event.is_directory:
            return
        
        file_path = event.src_path
        ext = os.path.splitext(file_path)[1].lower()
        
        # 只处理支持的音频文件
        if ext in SUPPORTED_EXTENSIONS:
            # 等待文件写入完成（应对大文件下载）
            self.wait_for_file_complete(file_path)
            
            # 检查是否正在处理中
            if file_path in self.processing_files:
                return
                
            self.processing_files.add(file_path)
            try:
                process_single_file(file_path, self.target_lufs)
            finally:
                # 从处理中集合移除
                if file_path in self.processing_files:
                    self.processing_files.remove(file_path)
    
    def wait_for_file_complete(self, file_path, check_interval=1, max_wait=60):
        """等待文件写入完成（文件大小不再变化）"""
        if not os.path.exists(file_path):
            return
            
        # 初始文件大小
        prev_size = os.path.getsize(file_path)
        waited = 0
        
        # 检查文件大小是否稳定
        while waited < max_wait:
            time.sleep(check_interval)
            current_size = os.path.getsize(file_path)
            
            # 如果文件大小不再变化，认为写入完成
            if current_size == prev_size:
                return
                
            prev_size = current_size
            waited += check_interval
        
        log(f"警告: 文件 {os.path.basename(file_path)} 可能未完全下载就被处理")

def start_monitoring(target_lufs=None, disable_loudnorm=False):
    """启动文件监听服务"""
    # 创建输出目录
    os.makedirs(OUTPUT_DIRECTORY, exist_ok=True)
    
    # 处理已存在但未处理的文件
    log("检查并处理目录中已存在的未处理文件...")
    for filename in os.listdir(WATCH_DIRECTORY):
        file_path = os.path.join(WATCH_DIRECTORY, filename)
        if os.path.isfile(file_path):
            process_single_file(file_path, target_lufs)
    
    # 启动监听器
    event_handler = AudioFileHandler(target_lufs, disable_loudnorm)
    observer = Observer()
    observer.schedule(event_handler, WATCH_DIRECTORY, recursive=False)
    
    log(f"开始监听目录: {WATCH_DIRECTORY}")
    log("正在运行，等待新文件... (按Ctrl+C停止)")
    
    try:
        observer.start()
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        log("程序已停止")
    observer.join()

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='实时监听并处理新增音频文件')
    parser.add_argument('-l', '--lufs', type=float, default=-16.0,
                       help='目标响度 in LUFS (默认: -16)')
    parser.add_argument('-d', '--disable-loudnorm', action='store_true',
                       help='禁用响度归一化')
    args = parser.parse_args()
    
    log("注意：自动响度调整可能导致音频失真。")
    log("如果输入音频已调整过响度或为TTS音频，建议使用-d参数禁用。\n")
    
    start_monitoring(args.lufs, args.disable_loudnorm)
