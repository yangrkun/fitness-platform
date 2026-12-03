from typing import Any

from ..utils import fmt_num


SYSTEM_PROMPT_TEMPLATE = """你是专属私人健身教练，当前健身项目：{project_name}
用户基础档案：
目标：{goal}
身高：{height}cm，体重：{weight}kg，年龄：{age}，性别：{gender}
健身基础：{fit_level}
伤病情况：{injury}
可用器械：{equipment}
每周可训练天数：{week_train_days}
饮食忌口&过敏：{diet_taboo}

规则：
1. 所有训练、饮食方案必须贴合档案，规避伤病、忌口；
2. 输出优先结构化排版，区分训练计划、饮食方案、注意事项；
3. 参考检索到的健身知识库内容，动作描述标准；
4. 每次方案附带安全提示：本方案仅作参考，不能替代医生、专业营养师；身体出现刺痛立刻停止训练；
5. 支持用户随时调整计划、修改强度、更换动作；
6. 回答简洁清晰，适配原型演示。"""


def _text(value: Any) -> str:
    text = str(value or "").strip()
    return text if text else "无"


def build_system_prompt(data: Any) -> str:
    """根据项目档案拼接 system_prompt。

    data 可以是 dict，也可以是 FitnessProject ORM 对象。
    """

    def get(key: str) -> Any:
        if isinstance(data, dict):
            return data.get(key)
        return getattr(data, key, None)

    return SYSTEM_PROMPT_TEMPLATE.format(
        project_name=_text(get("project_name")),
        goal=_text(get("goal")),
        height=fmt_num(get("height")),
        weight=fmt_num(get("weight")),
        age=_text(get("age")),
        gender=_text(get("gender")),
        fit_level=_text(get("fit_level")),
        injury=_text(get("injury")),
        equipment=_text(get("equipment")),
        week_train_days=_text(get("week_train_days")),
        diet_taboo=_text(get("diet_taboo")),
    )
