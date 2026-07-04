"""
QQ飞车官网活动信息抓取
来源：https://speed.qq.com/main.shtml

三个数据源：
1. 新闻列表（综合/活动/公告/赛事 4个tab）—— 来自页面 HTML 的 ul.news-list
2. 活动卡片（正在进行/免费福利/商城特惠/长期活动）—— 来自 idata_ad_14386.js 的 JSON
3. 赛事列表（谁是车王/全国公开赛/SSC 3个tab）—— 来自页面 HTML 的 ul.match_list
"""
import json
import re
import urllib.request

from scrapling.parser import Selector

MAIN_URL = "https://speed.qq.com/main.shtml"
ADS_URL  = "https://ossweb-img.qq.com/images/clientpop/idata_ad/idata_ad_14386.js"
BASE     = "https://speed.qq.com"

NEWS_TABS  = ["综合", "活动", "公告", "赛事"]
ACT_TABS   = ["正在进行", "免费福利", "商城特惠", "长期活动"]
MATCH_TABS = ["谁是车王", "全国公开赛", "SSC"]


def _abs(href: str) -> str:
    if not href:
        return ""
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        return BASE + href
    return href


def parse_news_and_match(page):
    """从主页 HTML 中提取新闻列表和赛事列表"""
    news_items = []
    for tab_name, ul in zip(NEWS_TABS, page.css("ul.news-list")):
        for li in ul.css("li"):
            a = li.css("a").first
            if not a:
                continue
            news_items.append({
                "source":   "news",
                "tab":      tab_name,
                "category": (li.css("span.car::text").get() or "").strip("[]"),
                "title":    (a.css("::text").get() or "").strip(),
                "url":      _abs(a.attrib.get("href", "")),
                "date":     (li.css("em.news-time::text").get() or "").strip(),
            })

    match_items = []
    for tab_name, ul in zip(MATCH_TABS, page.css("ul.match_list")):
        for li in ul.css("li"):
            a = li.css("a").first
            if not a:
                continue
            match_items.append({
                "source": "match",
                "tab":    tab_name,
                "title":  (a.css("::text").get() or "").strip(),
                "url":    _abs(a.attrib.get("href", "")),
                "date":   (li.css("em.news-time::text").get() or "").strip(),
            })

    return news_items, match_items


UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def _http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read()


def parse_activity_cards():
    """从 idata_ad JS 接口提取活动卡片"""
    text = _http_get(ADS_URL).decode("utf-8", errors="replace")

    # 形如：var gAds14386={...};
    m = re.search(r"var\s+gAds14386\s*=\s*(\{.*?\});?\s*$", text, re.S)
    if not m:
        # 兜底：从第一个 { 到最后一个 }
        m = re.search(r"(\{.*\})", text, re.S)
    data = json.loads(m.group(1))

    # 数据源会出现多个 banner_id 对应同一个活动（标题+起止时间完全一致），按内容去重
    by_key = {}
    for group, banners in data.items():
        if not isinstance(banners, dict):
            continue
        for banner_id, info in banners.items():
            if not isinstance(info, dict):
                continue
            key = (info.get("Fname"), info.get("beginTime"), info.get("endTime"))
            item = by_key.get(key)
            if item is None:
                by_key[key] = {
                    "source":     "activity_card",
                    "group":      group,
                    "groups":     [group],
                    "banner_id":  banner_id,
                    "title":      info.get("Fname"),
                    "url":        info.get("adUrl"),
                    "image":      _abs(info.get("imgUrl", "")),
                    "begin_time": info.get("beginTime"),
                    "end_time":   info.get("endTime"),
                    "memo":       info.get("ad_memo"),
                }
            elif group not in item["groups"]:
                item["groups"].append(group)

    # 按 begin_time 倒序（最近开始的在前），无开始时间的排最后
    return sorted(
        by_key.values(),
        key=lambda x: (x.get("begin_time") or "", x.get("banner_id") or ""),
        reverse=True,
    )


def fetch_all() -> dict:
    """抓取全部三个数据源，返回结构化字典"""
    from datetime import datetime

    raw = _http_get(MAIN_URL)
    page = Selector(content=raw, encoding="gbk", url=MAIN_URL)
    news, match = parse_news_and_match(page)
    activities = parse_activity_cards()

    return {
        "updated_at":     datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "news_list":      news,
        "activity_cards": activities,
        "match_list":     match,
    }


def main():
    result = fetch_all()
    with open("qq_speed_activities.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"更新时间：{result['updated_at']}")
    print(f"新闻条目：{len(result['news_list'])}")
    print(f"活动卡片：{len(result['activity_cards'])}")
    print(f"赛事条目：{len(result['match_list'])}")


if __name__ == "__main__":
    main()
