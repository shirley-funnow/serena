"""
Minimal Core Implementation of Serena
=====================================

This is a simplified demonstration of Serena's core architecture and principles.
It implements the three-layer architecture in ~200 lines to show how the system works.

核心原理 (Core Principles):
1. Agent Layer - 統一協調器 (Unified Orchestrator)
2. Language Server Abstraction - 語言無關的符號操作 (Language-agnostic symbol operations)
3. Tool System - 可擴展的操作系統 (Extensible operation system)

設計模式 (Design Patterns):
- Strategy Pattern: 不同語言的 LSP 實現
- Template Method: 統一的工具執行流程
- Registry Pattern: 自動工具註冊
- Context Manager: 安全的文件操作
"""

from abc import ABC, abstractmethod
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Callable, Protocol


# ============================================================================
# Layer 1: Language Server Abstraction (語言服務抽象層)
# ============================================================================
# 提供統一接口來操作不同編程語言的代碼符號


class SymbolInfo:
    """代表代碼中的符號（函數、類等）"""

    def __init__(self, name: str, kind: str, location: str):
        self.name = name
        self.kind = kind  # "function", "class", "variable", etc.
        self.location = location


class LanguageServer(ABC):
    """
    語言服務器的抽象接口
    核心思想：為不同語言提供統一的代碼分析接口
    """

    def __init__(self, project_root: str):
        self.project_root = project_root
        self._cache: dict[str, list[SymbolInfo]] = {}

    @abstractmethod
    def get_symbols(self, file_path: str) -> list[SymbolInfo]:
        """獲取文件中的所有符號"""
        pass

    @abstractmethod
    def find_definition(self, file_path: str, line: int, column: int) -> SymbolInfo | None:
        """查找符號定義"""
        pass

    def start(self) -> None:
        """啟動語言服務器"""
        print(f"Starting {self.__class__.__name__} for {self.project_root}")

    def stop(self) -> None:
        """停止語言服務器"""
        print(f"Stopping {self.__class__.__name__}")


class PythonLanguageServer(LanguageServer):
    """Python 語言服務器實現"""

    def get_symbols(self, file_path: str) -> list[SymbolInfo]:
        # 簡化實現：實際會調用 Pyright/Jedi LSP
        if file_path in self._cache:
            return self._cache[file_path]

        # 模擬獲取符號
        symbols = [
            SymbolInfo("main", "function", f"{file_path}:10:0"),
            SymbolInfo("MyClass", "class", f"{file_path}:20:0"),
        ]
        self._cache[file_path] = symbols
        return symbols

    def find_definition(self, file_path: str, line: int, column: int) -> SymbolInfo | None:
        # 簡化實現：實際會通過 LSP textDocument/definition 請求
        return SymbolInfo("example_function", "function", f"{file_path}:15:4")


# ============================================================================
# Layer 2: Tool System (工具系統層)
# ============================================================================
# 定義可擴展的工具接口和執行機制


class ApplyMethodProtocol(Protocol):
    """工具 apply 方法的協議"""

    def __call__(self, **kwargs: Any) -> str:
        pass


class Tool(ABC):
    """
    工具基類
    核心思想：統一的執行流程 + 可擴展的具體實現
    """

    def __init__(self, agent: "Agent"):
        self.agent = agent

    @classmethod
    def get_name(cls) -> str:
        """從類名生成工具名稱（snake_case）"""
        name = cls.__name__.replace("Tool", "")
        return "".join(["_" + c.lower() if c.isupper() else c for c in name]).lstrip("_")

    @abstractmethod
    def apply(self, **kwargs) -> str:
        """
        具體工具實現此方法
        子類必須實現這個方法來定義工具的具體行為
        """
        pass

    def apply_ex(self, **kwargs) -> str:
        """
        執行工具的統一入口（模板方法模式）
        處理：
        1. 日誌記錄
        2. 異常捕獲
        3. 結果返回
        """
        print(f"[Tool] Executing {self.get_name()} with args: {kwargs}")

        try:
            # 檢查前置條件：是否有活動項目
            if self.agent.active_project is None:
                return "Error: No active project"

            # 執行具體工具邏輯
            result = self.apply(**kwargs)

            # 記錄使用統計
            self.agent._record_tool_usage(self.get_name(), kwargs, result)

            return result

        except Exception as e:
            error_msg = f"Error executing {self.get_name()}: {e}"
            print(f"[Error] {error_msg}")
            return error_msg


# 具體工具實現示例


class FindSymbolTool(Tool):
    """查找代碼符號的工具"""

    def apply(self, symbol_name: str, file_path: str | None = None) -> str:
        """
        查找指定符號

        Args:
            symbol_name: 要查找的符號名稱
            file_path: 可選的文件路徑限制

        Returns:
            符號信息的字符串表示
        """
        ls = self.agent.language_server
        if ls is None:
            return "Language server not available"

        # 搜索符號
        if file_path:
            symbols = ls.get_symbols(file_path)
        else:
            # 簡化：實際會搜索整個項目
            symbols = ls.get_symbols("main.py")

        matching = [s for s in symbols if symbol_name in s.name]
        if not matching:
            return f"Symbol '{symbol_name}' not found"

        return "\n".join([f"- {s.name} ({s.kind}) at {s.location}" for s in matching])


class ReadFileTool(Tool):
    """讀取文件內容的工具"""

    def apply(self, file_path: str, start_line: int = 0, end_line: int = -1) -> str:
        """
        讀取文件內容

        Args:
            file_path: 文件相對路徑
            start_line: 起始行（可選）
            end_line: 結束行（可選，-1 表示到末尾）

        Returns:
            文件內容
        """
        # 簡化實現
        return f"[Content of {file_path} from line {start_line} to {end_line}]"


# ============================================================================
# Layer 3: Agent (代理協調層)
# ============================================================================
# 統一協調工具、語言服務器和項目


class Project:
    """項目配置"""

    def __init__(self, name: str, root: str, language: str):
        self.name = name
        self.root = root
        self.language = language


class Agent:
    """
    核心代理類
    核心思想：統一協調器，管理項目、工具、語言服務器
    """

    def __init__(self):
        self.active_project: Project | None = None
        self.language_server: LanguageServer | None = None

        # 單線程執行器確保任務按順序執行
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="AgentExecutor")

        # 註冊所有工具
        self._tools: dict[str, Tool] = {}
        self._register_tools()

        # 使用統計
        self._tool_usage_stats: dict[str, int] = {}

    def _register_tools(self) -> None:
        """自動註冊所有工具類（註冊表模式）"""
        for tool_class in [FindSymbolTool, ReadFileTool]:
            tool = tool_class(self)
            self._tools[tool.get_name()] = tool

    def activate_project(self, project: Project) -> None:
        """
        激活項目
        1. 設置活動項目
        2. 啟動對應的語言服務器
        """
        print(f"[Agent] Activating project: {project.name}")
        self.active_project = project

        # 根據項目語言啟動對應的語言服務器（工廠模式）
        if project.language == "python":
            self.language_server = PythonLanguageServer(project.root)
        else:
            raise ValueError(f"Unsupported language: {project.language}")

        self.language_server.start()

    def issue_task(self, task: Callable[[], Any]) -> Future:
        """
        提交任務到執行器
        關鍵：單線程執行器確保任務線性執行
        """
        print(f"[Agent] Scheduling task: {task.__name__}")
        return self._executor.submit(task)

    def execute_tool(self, tool_name: str, **kwargs) -> str:
        """
        執行指定工具
        這是 MCP 服務器調用的主要入口
        """
        if tool_name not in self._tools:
            return f"Error: Unknown tool '{tool_name}'"

        tool = self._tools[tool_name]

        # 通過執行器提交任務（保證線性執行）
        def task():
            return tool.apply_ex(**kwargs)

        future = self.issue_task(task)
        return future.result()  # 同步等待結果

    def _record_tool_usage(self, tool_name: str, input_args: dict, output: str) -> None:
        """記錄工具使用統計"""
        self._tool_usage_stats[tool_name] = self._tool_usage_stats.get(tool_name, 0) + 1

    def get_available_tools(self) -> list[str]:
        """獲取所有可用工具"""
        return list(self._tools.keys())

    def shutdown(self) -> None:
        """關閉代理，清理資源"""
        if self.language_server:
            self.language_server.stop()
        self._executor.shutdown(wait=True)


# ============================================================================
# Demo Usage (演示使用)
# ============================================================================


def main():
    """演示核心功能"""
    print("=" * 60)
    print("Serena Minimal Core Implementation Demo")
    print("=" * 60)

    # 1. 創建代理
    agent = Agent()

    # 2. 激活項目
    project = Project(name="MyProject", root="/path/to/project", language="python")
    agent.activate_project(project)

    # 3. 列出可用工具
    print(f"\n[Demo] Available tools: {agent.get_available_tools()}\n")

    # 4. 執行工具 - 查找符號
    result1 = agent.execute_tool("find_symbol", symbol_name="main", file_path="main.py")
    print(f"\n[Demo] Find symbol result:\n{result1}\n")

    # 5. 執行工具 - 讀取文件
    result2 = agent.execute_tool("read_file", file_path="main.py", start_line=0, end_line=10)
    print(f"\n[Demo] Read file result:\n{result2}\n")

    # 6. 查看統計
    print(f"[Demo] Tool usage stats: {agent._tool_usage_stats}")

    # 7. 清理
    agent.shutdown()

    print("\n" + "=" * 60)
    print("核心特性總結 (Core Features Summary):")
    print("=" * 60)
    print("1. ✓ 三層架構: Agent -> Language Server -> Tools")
    print("2. ✓ 語言無關: 統一接口支持多種編程語言")
    print("3. ✓ 可擴展性: 通過繼承 Tool 類輕鬆添加新工具")
    print("4. ✓ 任務隔離: ThreadPoolExecutor 保證線性執行")
    print("5. ✓ 錯誤處理: 統一的異常捕獲和日誌記錄")
    print("6. ✓ 設計模式: Strategy, Template Method, Registry, Factory")
    print("=" * 60)


if __name__ == "__main__":
    main()
