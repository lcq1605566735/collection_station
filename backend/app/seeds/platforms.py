"""渠道字典初始化（幂等）。

@doc REQ-007：原型既有的 youtube、ins 已从渠道字典移除。
"""

from sqlalchemy.orm import Session

from app.models.platform import Platform

# id, name, short, color, tint, kinds, status
PLATFORMS = [
    ("douyin", "抖音", "抖", "#1b1a22", "#ececef", ["文章", "评论"], "active"),
    ("xhs", "小红书", "红", "#cf3b4a", "#fbe9eb", ["文章", "评论"], "active"),
    ("bili", "B 站", "B", "#1a8cbf", "#e4f2f8", ["文章", "评论"], "active"),
    ("weibo", "微博", "微", "#d98a1e", "#fbf0dd", ["文章", "评论"], "active"),
    ("wx", "公众号", "公", "#2b8a5c", "#e3f2e9", ["文章"], "active"),
    ("toutiao", "今日头条", "头", "#e2622b", "#fbeee4", ["文章", "评论"], "active"),
    ("zhihu", "知乎", "知", "#1f6fd0", "#e5eefb", ["文章", "评论"], "active"),
    ("baidu", "百度", "百", "#2932e1", "#e6e8fb", [], "reserved"),
    ("google", "谷歌", "G", "#4285f4", "#e6effd", [], "reserved"),
]


def run(db: Session) -> None:
    for sort_order, (pid, name, short, color, tint, kinds, status) in enumerate(PLATFORMS, start=1):
        if db.get(Platform, pid) is None:
            db.add(
                Platform(
                    id=pid,
                    name=name,
                    short=short,
                    color=color,
                    tint=tint,
                    kinds=list(kinds),
                    status=status,
                    sort_order=sort_order,
                )
            )
    db.flush()
