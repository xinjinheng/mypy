from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Union

# Forward declaration of TypeChecker to avoid circular imports
class TypeChecker: ...

# Import directly to avoid circular import issues
from mypy.nodes import (
    CallExpr, Expression, IfStmt, MatchStmt, WhileStmt, ForStmt,
    NameExpr, MemberExpr, IndexExpr, AssignStmt, TypeGuardExpr,
    IsinstanceExpr, OpExpr, Statement, Block
)
from mypy.types import (
    Type, UnionType, Instance, NoneType, TypeVarType, CallableType,
    TupleType, AnyType, get_proper_type, TypeOfAny
)
from mypy.binder import ConditionalTypeBinder, literal_hash, Key


@dataclass
class SymbolicState:
    """符号执行状态，包含变量的符号类型和路径约束"""
    var_types: Dict[Key, Type]  # 变量符号类型映射
    path_condition: str  # 路径约束条件
    depth: int  # 路径深度，用于控制路径爆炸


class SymbolicExecutionEngine:
    """基于符号执行的类型推导引擎"""
    
    def __init__(self, binder: ConditionalTypeBinder, checker: Optional['TypeChecker'] = None, max_depth: int = 10):
        self.binder = binder
        self.checker = checker
        self.max_depth = max_depth
        self.current_state: Optional[SymbolicState] = None
        self.explored_paths: List[SymbolicState] = []
        
    def initialize(self) -> None:
        """初始化符号执行状态"""
        self.current_state = SymbolicState(
            var_types={}, path_condition="True", depth=0
        )
    
    def execute_if_stmt(self, stmt: IfStmt) -> None:
        """执行if语句的符号路径探索"""
        if self.current_state is None:
            return
            
        # 探索then分支
        then_state = self._clone_state(self.current_state)
        then_state.path_condition += f" and ({self._expr_to_symbolic(stmt.expr)})"
        self._execute_block(then_state, stmt.body)
        
        # 探索else分支
        if stmt.else_body:
            else_state = self._clone_state(self.current_state)
            else_state.path_condition += f" and not ({self._expr_to_symbolic(stmt.expr)})"
            self._execute_block(else_state, stmt.else_body)
    
    def execute_match_stmt(self, stmt: MatchStmt) -> None:
        """执行match语句的符号路径探索"""
        if self.current_state is None:
            return
            
        for case in stmt.cases:
            if case.pattern:
                case_state = self._clone_state(self.current_state)
                # 简单处理，将模式匹配转换为符号条件
                pattern_cond = self._pattern_to_symbolic(case.pattern)
                case_state.path_condition += f" and ({pattern_cond})"
                self._execute_block(case_state, case.body)
    
    def execute_loop(self, stmt: Union[WhileStmt, ForStmt]) -> None:
        """执行循环的符号路径探索"""
        if self.current_state is None:
            return
            
        # 限制循环展开深度
        if self.current_state.depth >= self.max_depth:
            return
            
        loop_state = self._clone_state(self.current_state)
        loop_state.depth += 1
        
        if isinstance(stmt, WhileStmt):
            # 展开一次循环
            loop_state.path_condition += f" and ({self._expr_to_symbolic(stmt.expr)})"
            self._execute_block(loop_state, stmt.body)
        elif isinstance(stmt, ForStmt):
            # 简单处理for循环，视为一次迭代
            loop_state.path_condition += f" and (iterable({self._expr_to_symbolic(stmt.index)}) is not empty)"
            self._execute_block(loop_state, stmt.body)
    
    def execute_assign(self, stmt: AssignStmt) -> None:
        """执行赋值语句，更新符号状态"""
        if self.current_state is None:
            return
            
        for lvalue in stmt.lvalues:
            if isinstance(lvalue, (NameExpr, MemberExpr, IndexExpr)):
                key = literal_hash(lvalue)
                if key is not None:
                    rtype = self._infer_rvalue_type(stmt.rvalue)
                    self.current_state.var_types[key] = rtype
                    # 同时更新类型绑定器
                    self.binder.put(lvalue, rtype)
    
    def _execute_block(self, state: SymbolicState, block: List[Statement]) -> None:
        """执行语句块"""
        original_state = self.current_state
        self.current_state = state
        
        for stmt in block:
            if isinstance(stmt, IfStmt):
                self.execute_if_stmt(stmt)
            elif isinstance(stmt, MatchStmt):
                self.execute_match_stmt(stmt)
            elif isinstance(stmt, (WhileStmt, ForStmt)):
                self.execute_loop(stmt)
            elif isinstance(stmt, AssignStmt):
                self.execute_assign(stmt)
            # TODO: 处理更多语句类型
        
        self.explored_paths.append(self.current_state)
        self.current_state = original_state
    
    def _clone_state(self, state: SymbolicState) -> SymbolicState:
        """克隆符号状态"""
        return SymbolicState(
            var_types=state.var_types.copy(),
            path_condition=state.path_condition,
            depth=state.depth
        )
    
    def _expr_to_symbolic(self, expr: Expression) -> str:
        """将表达式转换为符号条件字符串"""
        # 简单实现，处理常见表达式类型
        if isinstance(expr, IsinstanceExpr):
            return f"isinstance({self._expr_to_symbolic(expr.expr)}, {expr.type.name})"
        elif isinstance(expr, TypeGuardExpr):
            return f"{self._expr_to_symbolic(expr.expr)}"
        elif isinstance(expr, OpExpr):
            return f"{self._expr_to_symbolic(expr.left)} {expr.op} {self._expr_to_symbolic(expr.right)}"
        elif isinstance(expr, NameExpr):
            return expr.name
        elif isinstance(expr, MemberExpr):
            return f"{self._expr_to_symbolic(expr.expr)}.{expr.name}"
        elif isinstance(expr, IndexExpr):
            return f"{self._expr_to_symbolic(expr.expr)}[{self._expr_to_symbolic(expr.index)}]"
        elif isinstance(expr, CallExpr):
            return f"{self._expr_to_symbolic(expr.callee)}(...)"
        return "True"
    
    def _pattern_to_symbolic(self, pattern: Any) -> str:
        """将match模式转换为符号条件"""
        # 简单实现，处理基本模式
        return "True"
    
    def _infer_rvalue_type(self, expr: Expression) -> Type:
        """推断右值的类型"""
        if self.checker:
            return self.checker.expr_checker().visit(expr)
        
        # 如果无法获取类型检查器，返回Any类型
        return AnyType(TypeOfAny.from_error)


def run_symbolic_execution(binder: ConditionalTypeBinder, block: Block, checker: Optional['TypeChecker'] = None) -> List[SymbolicState]:
    """运行符号执行并返回所有探索的路径状态"""
    engine = SymbolicExecutionEngine(binder, checker)
    engine.initialize()
    
    original_state = engine.current_state
    if original_state is not None:
        engine._execute_block(original_state, block.body)
    
    return engine.explored_paths