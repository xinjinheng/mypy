from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Set, Union

from mypy.types import (
    Type, UnionType, Instance, NoneType, TypeVarType, CallableType,
    TupleType, AnyType, get_proper_type, is_subtype, is_same_type
)
from mypy.subtypes import is_protocol_implementation


@dataclass
class TypeConstraint:
    """类型约束表示"""
    left_type: Type
    relation: str  # 约束关系: "subtype", "same", "instanceof"
    right_type: Type
    condition: str  # 路径条件


class TypeConstraintSolver:
    """类型约束求解器"""
    
    def __init__(self):
        self.constraints: List[TypeConstraint] = []
    
    def add_constraint(self, constraint: TypeConstraint) -> None:
        """添加类型约束"""
        self.constraints.append(constraint)
    
    def solve(self) -> Dict[str, Set[Type]]:
        """求解类型约束，返回变量的可能类型集合"""
        solution: Dict[str, Set[Type]] = {}
        
        for constraint in self.constraints:
            if constraint.relation == "subtype":
                if is_subtype(constraint.left_type, constraint.right_type):
                    self._update_solution(solution, constraint)
            elif constraint.relation == "same":
                if is_same_type(constraint.left_type, constraint.right_type):
                    self._update_solution(solution, constraint)
            elif constraint.relation == "instanceof":
                if self._is_instance_of(constraint.left_type, constraint.right_type):
                    self._update_solution(solution, constraint)
        
        return solution
    
    def _is_instance_of(self, left: Type, right: Type) -> bool:
        """检查类型是否为特定实例类型"""
        left = get_proper_type(left)
        right = get_proper_type(right)
        
        if isinstance(left, Instance) and isinstance(right, TypeType):
            instance_of = get_proper_type(right.item)
            if isinstance(instance_of, Instance):
                return is_subtype(left, instance_of)
        return False
    
    def _update_solution(self, solution: Dict[str, Set[Type]], constraint: TypeConstraint) -> None:
        """更新求解结果"""
        # 简单实现，将约束转换为变量类型集合
        # TODO: 实现基于符号变量的更复杂求解
        left_str = self._type_to_string(constraint.left_type)
        right_str = self._type_to_string(constraint.right_type)
        
        if left_str not in solution:
            solution[left_str] = set()
        
        solution[left_str].add(constraint.right_type)
    
    def _type_to_string(self, typ: Type) -> str:
        """将类型转换为字符串表示"""
        typ = get_proper_type(typ)
        
        if isinstance(typ, Instance):
            return typ.type.fullname
        elif isinstance(typ, TypeVarType):
            return typ.name
        elif isinstance(typ, UnionType):
            return " | ".join(self._type_to_string(item) for item in typ.items)
        elif isinstance(typ, TupleType):
            return f"tuple[{' ,'.join(self._type_to_string(item) for item in typ.items)}]"
        elif isinstance(typ, CallableType):
            return "Callable"
        elif isinstance(typ, NoneType):
            return "None"
        elif isinstance(typ, AnyType):
            return "Any"
        return str(typ)


def generate_constraints_from_symbolic_state(state: "SymbolicState") -> List[TypeConstraint]:
    """从符号状态生成类型约束"""
    from mypy.symbolic_execution import SymbolicState
    
    constraints: List[TypeConstraint] = []
    
    for key, typ in state.var_types.items():
        # 为每个变量类型生成基本约束
        constraint = TypeConstraint(
            left_type=typ,
            relation="subtype",
            right_type=typ,  # 自身约束
            condition=state.path_condition
        )
        constraints.append(constraint)
    
    return constraints