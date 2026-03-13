"""
海龟汤游戏引擎
管理游戏状态、安全词检测、回答逻辑。
可独立运行测试，也可作为模块嵌入 bot 消息处理管道。
"""

import random
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from scripts.puzzle_parser import Puzzle, load_all_puzzles, append_raw_text, contains_puzzle_pattern


class GameState(Enum):
    """玩家状态"""
    IDLE = "idle"           # 未在游戏中
    PLAYING = "playing"     # 正在猜谜
    WAITING = "waiting"     # 等待玩家选择（如：再来一碗？）


# ========== 安全词配置 ==========

ENTER_KEYWORDS = [
    "来一碗海龟汤", "海龟汤", "来碗汤", "开始海龟汤",
    "turtle soup", "猜谜", "来一碗", "再来一碗",
]

EXIT_KEYWORDS = [
    "不玩了", "退出游戏", "结束", "exit", "quit", "结束游戏",
]

REVEAL_KEYWORDS = [
    "揭晓答案", "公布答案", "答案", "揭底", "看答案",
]

HINT_KEYWORDS = [
    "提示", "hint", "给个提示", "线索",
]

SKIP_KEYWORDS = [
    "换一题", "下一题", "跳过", "skip", "next",
]


def _match_keywords(text: str, keywords: List[str]) -> bool:
    """检查文本是否包含任一关键词（大小写不敏感）"""
    text_lower = text.lower().strip()
    for kw in keywords:
        if kw.lower() in text_lower:
            return True
    return False


@dataclass
class PlayerSession:
    """单个玩家的游戏会话"""
    state: GameState = GameState.IDLE
    current_puzzle: Optional[Puzzle] = None
    played_ids: List[str] = field(default_factory=list)  # 已玩过的题目 ID
    question_count: int = 0                               # 当前题提问次数
    hint_count: int = 0                                   # 当前题已给提示次数


class TurtleSoupGame:
    """
    海龟汤游戏主引擎
    
    用法:
        puzzles = load_all_puzzles("puzzles/")
        game = TurtleSoupGame(puzzles, puzzle_dir="puzzles/")
        reply = game.process(user_id="user_123", message="来一碗海龟汤")
    """
    
    def __init__(self, puzzles: List[Puzzle], puzzle_dir: str = "puzzles"):
        self.puzzles = puzzles
        self.puzzle_dir = puzzle_dir
        self.sessions: Dict[str, PlayerSession] = {}
    
    def reload_puzzles(self):
        """重新加载题库（新题目追加后调用）"""
        self.puzzles = load_all_puzzles(self.puzzle_dir)
    
    def _handle_import(self, raw_text: str) -> str:
        """处理用户粘贴的题目文本"""
        new_puzzles = append_raw_text(raw_text, self.puzzle_dir)
        
        if not new_puzzles:
            # 解析出来但全是重复的，或者格式不对
            from scripts.puzzle_parser import parse_text
            parsed = parse_text(raw_text)
            if parsed:
                return f"📋 识别到 {len(parsed)} 道题，但全部已存在题库中，无需重复添加。"
            else:
                return "❌ 没有识别到有效题目。请确保文本中包含「汤面」和「汤底」关键词。"
        
        # 重新加载题库
        self.reload_puzzles()
        
        titles = []
        for p in new_puzzles:
            if p.title:
                titles.append(f"  📌 {p.title}")
            else:
                titles.append(f"  📌 {p.surface[:20]}...")
        
        title_list = "\n".join(titles)
        total = len(self.puzzles)
        
        return (
            f"✅ 成功录入 {len(new_puzzles)} 道新题！\n\n"
            f"{title_list}\n\n"
            f"当前题库共 {total} 道题。说「海龟汤」开始游戏～"
        )
    
    def _get_session(self, user_id: str) -> PlayerSession:
        if user_id not in self.sessions:
            self.sessions[user_id] = PlayerSession()
        return self.sessions[user_id]
    
    def _pick_puzzle(self, session: PlayerSession) -> Optional[Puzzle]:
        """随机选一道未玩过的题目"""
        available = [p for p in self.puzzles if p.id not in session.played_ids]
        if not available:
            # 全部玩过，重置
            session.played_ids.clear()
            available = self.puzzles
        if not available:
            return None
        return random.choice(available)
    
    def _start_game(self, session: PlayerSession) -> str:
        """开始一局新游戏"""
        puzzle = self._pick_puzzle(session)
        if puzzle is None:
            return "😅 题库空空如也，请先添加题目到 puzzles/ 目录。"
        
        session.state = GameState.PLAYING
        session.current_puzzle = puzzle
        session.played_ids.append(puzzle.id)
        session.question_count = 0
        session.hint_count = 0
        
        title_line = f"📌 {puzzle.title}\n\n" if puzzle.title else ""
        
        return (
            f"🐢 欢迎来到海龟汤！\n\n"
            f"我将给你一段离奇的故事，你需要通过提问还原真相。\n"
            f"我只能回答：是 / 不是 / 不相关 / 不确定 / 部分正确\n\n"
            f"💡 随时可以说「提示」获取线索，说「不玩了」退出游戏。\n\n"
            f"{'=' * 30}\n"
            f"【汤面】\n\n"
            f"{title_line}"
            f"{puzzle.surface}\n"
            f"{'=' * 30}\n\n"
            f"来吧，开始提问～"
        )
    
    def _handle_exit(self, session: PlayerSession) -> str:
        """退出游戏"""
        session.state = GameState.IDLE
        session.current_puzzle = None
        return "👋 游戏结束，下次再来猜谜！随时说「海龟汤」即可开始。"
    
    def _handle_reveal(self, session: PlayerSession) -> str:
        """揭晓答案"""
        puzzle = session.current_puzzle
        session.state = GameState.WAITING
        
        return (
            f"📖 好吧，谜底揭晓：\n\n"
            f"【汤底】\n"
            f"{puzzle.answer}\n\n"
            f"要再来一碗吗？说「来一碗」继续，说「不玩了」退出。"
        )
    
    def _handle_hint(self, session: PlayerSession) -> str:
        """
        生成提示。
        
        注意：这里返回的是提示策略的指令文本。
        如果你的 bot 接入了 LLM，可以将这段指令交给 LLM 来生成更自然的提示。
        如果没有 LLM，则使用预设的通用提示。
        """
        session.hint_count += 1
        puzzle = session.current_puzzle
        
        # 预设的通用提示方向（不含具体答案信息）
        generic_hints = [
            "💡 试着关注故事中人物的身份或职业。",
            "💡 想想这件事发生的时间和地点是否有特殊含义。",
            "💡 注意故事中提到的物品，它们可能不是你以为的用途。",
            "💡 考虑一下人物之间的关系。",
            "💡 这个故事的关键可能在于一个你忽略的细节。",
            "💡 试着从结果倒推原因。",
            "💡 换个角度想，故事里的某个行为可能有完全不同的动机。",
        ]
        
        hint_index = (session.hint_count - 1) % len(generic_hints)
        
        # 如果提示次数过多，给更强的引导
        if session.hint_count >= 5:
            answer_words = list(set(puzzle.answer))
            return (
                f"💡 你已经获取了 {session.hint_count} 次提示。\n"
                f"建议：这道题的答案与以下方向有关……试试大胆猜测完整故事？\n"
                f"（说「答案」可以直接查看汤底）"
            )
        
        return generic_hints[hint_index]
    
    def _handle_skip(self, session: PlayerSession) -> str:
        """跳过当前题目"""
        puzzle = session.current_puzzle
        reveal = f"【刚才那题的汤底】\n{puzzle.answer}\n\n"
        
        # 直接开新题
        new_puzzle = self._pick_puzzle(session)
        if new_puzzle is None:
            session.state = GameState.IDLE
            return f"{reveal}😅 没有更多题目了！请添加新题目到题库。"
        
        session.current_puzzle = new_puzzle
        session.played_ids.append(new_puzzle.id)
        session.question_count = 0
        session.hint_count = 0
        
        title_line = f"📌 {new_puzzle.title}\n\n" if new_puzzle.title else ""
        
        return (
            f"{reveal}"
            f"{'=' * 30}\n"
            f"【新的汤面】\n\n"
            f"{title_line}"
            f"{new_puzzle.surface}\n"
            f"{'=' * 30}\n\n"
            f"继续提问吧～"
        )
    
    def _handle_question(self, session: PlayerSession, message: str) -> str:
        """
        处理玩家提问。
        
        返回格式为指令文本，供 LLM 生成最终回复。
        如果 bot 不接入 LLM，可以基于简单关键词匹配给出回答。
        
        建议：将此方法的返回值作为 LLM 的 system prompt 使用。
        """
        session.question_count += 1
        puzzle = session.current_puzzle
        
        # 构造给 LLM 的判断指令
        # 如果你的 bot 直接调用 LLM API，传入以下 prompt
        llm_instruction = (
            f"你是海龟汤游戏的主持人。\n\n"
            f"【汤底（完整答案，仅你可见）】：\n{puzzle.answer}\n\n"
            f"玩家的提问是：「{message}」\n\n"
            f"请根据汤底判断玩家的提问，只回复以下之一：\n"
            f"- 「是」：提问内容与汤底一致\n"
            f"- 「不是」：提问内容与汤底矛盾\n"
            f"- 「不相关」：汤底未涉及此信息\n"
            f"- 「部分正确」：提问部分正确，可补充一个方向提示\n"
            f"- 「不确定」：无法从汤底判断\n\n"
            f"如果玩家的陈述已经基本还原了汤底的核心情节，回复：\n"
            f"「🎉 恭喜你猜对了！」然后展示完整汤底。\n\n"
            f"绝对不要主动透露汤底内容。回复要简短。"
        )
        
        return llm_instruction
    
    def process(self, user_id: str, message: str) -> dict:
        """
        主处理入口。
        
        Returns:
            dict: {
                "reply": str,          # 回复文本（或 LLM 指令）
                "type": str,           # "direct" 直接回复 | "llm_prompt" 需要 LLM 处理
                "game_active": bool,   # 当前是否在游戏中
                "puzzle_id": str|None  # 当前题目 ID
            }
        """
        session = self._get_session(user_id)
        message = message.strip()
        
        # ===== IDLE 状态：检测进入关键词 或 题目粘贴 =====
        if session.state == GameState.IDLE:
            if _match_keywords(message, ENTER_KEYWORDS):
                reply = self._start_game(session)
                return {
                    "reply": reply,
                    "type": "direct",
                    "game_active": True,
                    "puzzle_id": session.current_puzzle.id if session.current_puzzle else None
                }
            
            # 检测是否在粘贴题目（同时包含"汤面"和"汤底"）
            if contains_puzzle_pattern(message):
                reply = self._handle_import(message)
                return {
                    "reply": reply,
                    "type": "direct",
                    "game_active": False,
                    "puzzle_id": None
                }
            
            # 不在游戏中，不处理
            return {
                "reply": None,
                "type": "pass",
                "game_active": False,
                "puzzle_id": None
            }
        
        # ===== WAITING 状态：等待"再来一碗"或"退出" =====
        if session.state == GameState.WAITING:
            if _match_keywords(message, EXIT_KEYWORDS):
                reply = self._handle_exit(session)
                return {"reply": reply, "type": "direct", "game_active": False, "puzzle_id": None}
            
            if _match_keywords(message, ENTER_KEYWORDS):
                reply = self._start_game(session)
                return {
                    "reply": reply,
                    "type": "direct",
                    "game_active": True,
                    "puzzle_id": session.current_puzzle.id if session.current_puzzle else None
                }
            
            return {
                "reply": "说「来一碗」继续下一题，说「不玩了」退出游戏～",
                "type": "direct",
                "game_active": True,
                "puzzle_id": None
            }
        
        # ===== PLAYING 状态 =====
        
        # 检测退出
        if _match_keywords(message, EXIT_KEYWORDS):
            reply = self._handle_exit(session)
            return {"reply": reply, "type": "direct", "game_active": False, "puzzle_id": None}
        
        # 检测揭晓答案
        if _match_keywords(message, REVEAL_KEYWORDS):
            reply = self._handle_reveal(session)
            return {
                "reply": reply,
                "type": "direct",
                "game_active": True,
                "puzzle_id": session.current_puzzle.id
            }
        
        # 检测提示
        if _match_keywords(message, HINT_KEYWORDS):
            reply = self._handle_hint(session)
            return {
                "reply": reply,
                "type": "direct",
                "game_active": True,
                "puzzle_id": session.current_puzzle.id
            }
        
        # 检测换题
        if _match_keywords(message, SKIP_KEYWORDS):
            reply = self._handle_skip(session)
            return {
                "reply": reply,
                "type": "direct",
                "game_active": True,
                "puzzle_id": session.current_puzzle.id if session.current_puzzle else None
            }
        
        # 正常提问 → 返回 LLM 指令
        llm_prompt = self._handle_question(session, message)
        return {
            "reply": llm_prompt,
            "type": "llm_prompt",
            "game_active": True,
            "puzzle_id": session.current_puzzle.id
        }


# ========== CLI 测试模式 ==========
if __name__ == "__main__":
    """
    命令行测试游戏流程：
    python -m scripts.game_engine
    """
    import sys
    
    puzzle_dir = sys.argv[1] if len(sys.argv) > 1 else "puzzles"
    puzzles = load_all_puzzles(puzzle_dir)
    
    if not puzzles:
        print("题库为空！请先在 puzzles/ 目录下添加题目。")
        sys.exit(1)
    
    print(f"已加载 {len(puzzles)} 道题目。输入「海龟汤」开始游戏。\n")
    
    game = TurtleSoupGame(puzzles, puzzle_dir=puzzle_dir)
    user_id = "test_user"
    
    while True:
        try:
            msg = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break
        
        if not msg:
            continue
        
        result = game.process(user_id, msg)
        
        if result["type"] == "pass":
            print("(未触发游戏，正常对话)")
            continue
        elif result["type"] == "direct":
            print(f"\nbot: {result['reply']}\n")
        elif result["type"] == "llm_prompt":
            print(f"\n[LLM 指令] {result['reply'][:100]}...")
            print("(实际部署时，这段会发给 LLM 处理)\n")
            # CLI 模式下简单模拟
            print("bot: 🤔 （模拟回答）不相关\n")
