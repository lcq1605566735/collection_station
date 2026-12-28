from sqlalchemy.orm import Session

from app.seeds import platforms, tools, users


def run_seed(db: Session) -> None:
    """幂等初始化。各域只改自己的 app/seeds/<域>.py，这里只按顺序调用并统一提交。

    只初始化真实需要的基础数据：角色与用户、渠道字典、渠道工具。
    materials、tags、models、api_keys 只建表，不初始化任何数据。
    """
    for module in (users, platforms, tools):
        module.run(db)
    db.commit()
