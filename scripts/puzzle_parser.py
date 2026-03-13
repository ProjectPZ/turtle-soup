"""
海龟汤题目解析器
支持从原始文本中自动识别并提取题目，无需特殊格式化。
识别规则：以"汤面"和"汤底"关键词为锚点自动切分。
"""

import re
import os
import json
import hashlib
from dataclasses import dataclass, asdict
from typing import List, Optional
from pathlib import Path


@dataclass
class Puzzle:
    """单道海龟汤题目"""
    id: str               # 基于内容的唯一哈希 ID
    title: str             # 标题（可为空）
    surface: str           # 汤面
    answer: str            # 汤底
    source_file: str       # 来源文件
    tags: List[str]        # 标签（可选，从文件名推断）

    def to_dict(self):
        return asdict(self)


def _generate_id(surface: str, answer: str) -> str:
    """根据汤面+汤底内容生成唯一 ID，用于去重"""
    content = f"{surface.strip()}|{answer.strip()}"
    return hashlib.md5(content.encode("utf-8")).hexdigest()[:12]


def _clean_text(text: str) -> str:
    """清理文本：去除首尾空白，合并多余空行"""
    text = text.strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def _extract_tag_from_filename(filename: str) -> List[str]:
    """从文件名推断标签，如 '经典题.txt' -> ['经典题']"""
    name = Path(filename).stem
    # 去掉常见后缀词
    name = re.sub(r"(题目|题库|合集|汇总|puzzles?)$", "", name)
    if name:
        return [name]
    return []


def parse_text(raw_text: str, source_file: str = "") -> List[Puzzle]:
    """
    从原始文本中解析海龟汤题目。
    
    识别策略：
    1. 以"汤面"关键词为起始锚点
    2. 以"汤底"关键词为分隔
    3. 下一个"汤面"或文本结束为当前题的终止点
    4. 汤面之前的短行（≤20字）识别为标题
    
    支持的关键词变体：
    - 汤面：/ 汤面:/ 汤面 / 【汤面】
    - 汤底：/ 汤底:/ 汤底 / 【汤底】
    """
    puzzles = []
    tags = _extract_tag_from_filename(source_file)
    
    # 统一关键词格式
    # 匹配"汤面"及其后面可能跟的标点/空格
    surface_pattern = r"(?:【汤面】|汤面\s*[:：]\s*|汤面\s*\n)"
    answer_pattern = r"(?:【汤底】|汤底\s*[:：]\s*|汤底\s*\n)"
    
    # 找到所有汤面和汤底的位置
    surface_matches = list(re.finditer(surface_pattern, raw_text))
    answer_matches = list(re.finditer(answer_pattern, raw_text))
    
    if not surface_matches or not answer_matches:
        return puzzles
    
    for i, s_match in enumerate(surface_matches):
        # 找到这个汤面之后最近的汤底
        a_match = None
        for am in answer_matches:
            if am.start() > s_match.end():
                a_match = am
                break
        
        if a_match is None:
            continue
        
        # 确定当前题目的结束位置（下一个汤面的开头，或文本末尾）
        if i + 1 < len(surface_matches):
            end_pos = surface_matches[i + 1].start()
        else:
            end_pos = len(raw_text)
        
        # 提取汤面内容：从汤面关键词结束到汤底关键词开始
        surface_text = _clean_text(raw_text[s_match.end():a_match.start()])
        
        # 提取汤底内容：从汤底关键词结束到题目结束
        answer_text = _clean_text(raw_text[a_match.end():end_pos])
        
        # 尝试提取标题：汤面关键词之前的短行
        title = ""
        pre_text = raw_text[:s_match.start()] if i == 0 else raw_text[
            (surface_matches[i - 1].start() if i > 0 else 0):s_match.start()
        ]
        
        # 如果不是第一题，从上一题汤底之后取
        if i > 0:
            prev_answer_end = 0
            for am in answer_matches:
                if am.start() < s_match.start():
                    prev_answer_end = am.end()
            pre_text = raw_text[prev_answer_end:s_match.start()]
        
        pre_lines = [l.strip() for l in pre_text.strip().split("\n") if l.strip()]
        if pre_lines:
            candidate = pre_lines[-1]
            # 标题判定：长度 ≤20，不含汤面/汤底关键词，不像正文
            if (len(candidate) <= 20 
                and "汤面" not in candidate 
                and "汤底" not in candidate
                and not candidate.endswith(("。", "？", "！", ".", "?", "!"))):
                title = candidate
        
        if surface_text and answer_text:
            puzzle_id = _generate_id(surface_text, answer_text)
            puzzles.append(Puzzle(
                id=puzzle_id,
                title=title,
                surface=surface_text,
                answer=answer_text,
                source_file=source_file,
                tags=tags
            ))
    
    return puzzles


def parse_file(filepath: str) -> List[Puzzle]:
    """解析单个文件"""
    with open(filepath, "r", encoding="utf-8") as f:
        raw_text = f.read()
    return parse_text(raw_text, source_file=os.path.basename(filepath))


def load_all_puzzles(puzzle_dir: str) -> List[Puzzle]:
    """
    加载目录下所有 .txt 文件中的题目，自动去重。
    
    Args:
        puzzle_dir: puzzles 目录路径
    
    Returns:
        去重后的所有题目列表
    """
    all_puzzles = []
    seen_ids = set()
    
    puzzle_path = Path(puzzle_dir)
    if not puzzle_path.exists():
        return all_puzzles
    
    for txt_file in sorted(puzzle_path.glob("*.txt")):
        try:
            file_puzzles = parse_file(str(txt_file))
            for p in file_puzzles:
                if p.id not in seen_ids:
                    seen_ids.add(p.id)
                    all_puzzles.append(p)
        except Exception as e:
            print(f"[WARNING] 解析 {txt_file.name} 时出错: {e}")
    
    return all_puzzles


def append_raw_text(raw_text: str, puzzle_dir: str, filename: str = "user_added.txt") -> List[Puzzle]:
    """
    将用户粘贴的原始文本追加到题库文件，并返回新解析到的题目。
    
    流程：
    1. 先解析文本，确认包含有效题目
    2. 与现有题库去重
    3. 将原始文本追加写入文件
    4. 返回新增的题目列表
    
    Args:
        raw_text: 用户粘贴的原始文本
        puzzle_dir: puzzles 目录路径
        filename: 写入的目标文件名
    
    Returns:
        新增的题目列表（已去重）
    """
    # 先解析，看看有没有有效题目
    new_puzzles = parse_text(raw_text, source_file=filename)
    if not new_puzzles:
        return []
    
    # 加载现有题库，用于去重
    existing = load_all_puzzles(puzzle_dir)
    existing_ids = {p.id for p in existing}
    
    # 过滤掉重复的
    truly_new = [p for p in new_puzzles if p.id not in existing_ids]
    if not truly_new:
        return []
    
    # 追加写入文件
    target_path = Path(puzzle_dir) / filename
    target_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(target_path, "a", encoding="utf-8") as f:
        f.write("\n\n")
        f.write(raw_text.strip())
        f.write("\n")
    
    return truly_new


def contains_puzzle_pattern(text: str) -> bool:
    """
    快速检测一段文本是否包含海龟汤题目的特征。
    用于在聊天消息中判断用户是否在粘贴题目（而非正常对话）。
    
    判定条件：同时包含"汤面"和"汤底"关键词。
    """
    return bool(
        re.search(r"汤面", text) and re.search(r"汤底", text)
    )


def export_json(puzzles: List[Puzzle], output_path: str):
    """将题目列表导出为 JSON 文件（调试/备份用）"""
    data = [p.to_dict() for p in puzzles]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ========== CLI 入口 ==========
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python puzzle_parser.py <puzzles_dir> [output.json]")
        print("示例: python puzzle_parser.py ./puzzles ./puzzles_index.json")
        sys.exit(1)
    
    puzzle_dir = sys.argv[1]
    puzzles = load_all_puzzles(puzzle_dir)
    
    print(f"共解析到 {len(puzzles)} 道题目：")
    for p in puzzles:
        title_display = p.title if p.title else "(无标题)"
        print(f"  [{p.id}] {title_display} | 汤面前20字: {p.surface[:20]}...")
    
    if len(sys.argv) >= 3:
        export_json(puzzles, sys.argv[2])
        print(f"\n已导出到 {sys.argv[2]}")
