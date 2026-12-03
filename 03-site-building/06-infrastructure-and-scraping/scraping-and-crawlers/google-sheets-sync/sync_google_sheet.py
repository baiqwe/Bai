import csv
import json
import os
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET

TOKEN_PATH = "/opt/data/home/.orca/bots/bot/config/google_sheets_token.json"
SHEET_ID = "<GOOGLE_SHEET_ID>"

MASTER_DIR_CSV = "/opt/data/home/.orca/bots/bot/data/master_directory_pool.csv"
XLSX_PATH = "/opt/data/home/.config/orca/agent-session-attachments/324ebe42-4b63-41ea-8b57-d344be54023a/342e2c4cd7fc435da2e1681771645397.xlsx"
AUDIT_7D_CSV = "/opt/data/home/.orca/bots/bot/reports/sites_7d_homepage_audit_2026-12-01.csv"
TODAY_NEW_CSV = "/opt/data/home/.orca/bots/bot/reports/backlinks_today_new_2026-12-02.csv"


def get_access_token():
    with open(TOKEN_PATH, "r", encoding="utf-8") as f:
        tok = json.load(f)
    # Refresh token to always guarantee a fresh access_token
    data = urllib.parse.urlencode({
        "client_id": tok["client_id"],
        "client_secret": tok["client_secret"],
        "refresh_token": tok["refresh_token"],
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request(tok.get("token_uri", "https://oauth2.googleapis.com/token"), data=data, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        new_tok = json.loads(r.read().decode("utf-8"))
    tok["access_token"] = new_tok["access_token"]
    if new_tok.get("expires_in"):
        tok["expires_in"] = new_tok["expires_in"]
    with open(TOKEN_PATH, "w", encoding="utf-8") as f:
        json.dump(tok, f, indent=2)
    os.chmod(TOKEN_PATH, 0o600)
    return tok["access_token"]


def api_call(token, method, path, body=None):
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}{path}"
    headers = {"Authorization": f"Bearer {token}"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Sheets API {method} {path} failed ({e.code}): {e.read().decode('utf-8', errors='ignore')}")


def ensure_tabs(token, tab_names):
    meta = api_call(token, "GET", "?fields=sheets.properties")
    existing = {s["properties"]["title"]: s["properties"]["sheetId"] for s in meta.get("sheets", [])}
    reqs = []
    for name in tab_names:
        if name not in existing:
            reqs.append({"addSheet": {"properties": {"title": name}}})
    if reqs:
        res = api_call(token, "POST", ":batchUpdate", {"requests": reqs})
        for reply in res.get("replies", []):
            if "addSheet" in reply:
                p = reply["addSheet"]["properties"]
                existing[p["title"]] = p["sheetId"]
    return existing


def write_tab(token, tab_name, rows):
    # Clear existing values first
    enc = urllib.parse.quote(f"'{tab_name}'!A:Z", safe="!:")
    api_call(token, "POST", f"/values/{enc}:clear", {})
    # Write values
    enc_range = urllib.parse.quote(f"'{tab_name}'!A1", safe="!:")
    api_call(
        token,
        "PUT",
        f"/values/{enc_range}?valueInputOption=USER_ENTERED",
        {"range": f"'{tab_name}'!A1", "majorDimension": "ROWS", "values": rows},
    )


def format_headers(token, sheet_ids):
    reqs = []
    for sid in sheet_ids:
        reqs.append({
            "updateSheetProperties": {
                "properties": {"sheetId": sid, "gridProperties": {"frozenRowCount": 1}},
                "fields": "gridProperties.frozenRowCount",
            }
        })
        reqs.append({
            "repeatCell": {
                "range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1},
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": {"red": 0.92, "green": 0.95, "blue": 0.99},
                        "textFormat": {"bold": True},
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat)",
            }
        })
    api_call(token, "POST", ":batchUpdate", {"requests": reqs})


def load_csv_rows(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_xlsx_rows(path):
    with zipfile.ZipFile(path) as z:
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        ss = [
            "".join(t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("s:si", ns)
        ]
        sroot = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        rows = []
        for row in sroot.findall(".//s:sheetData/s:row", ns):
            vals = []
            for c in row.findall("s:c", ns):
                t = c.attrib.get("t")
                v = c.find("s:v", ns)
                if v is None:
                    vals.append("")
                elif t == "s":
                    vals.append(ss[int(v.text)])
                else:
                    vals.append(v.text)
            rows.append(vals)
    return rows


def main():
    token = get_access_token()
    tab_names = ["外链目录池", "博客评论外链源", "近7天活跃站(94)", "每日新增站点"]
    tab_ids = ensure_tabs(token, tab_names)

    # 1. 外链目录池 (605)
    dir_rows = [["域名", "官网链接", "提交/原始链接", "名称", "收录榜单数", "来源榜单"]]
    for r in load_csv_rows(MASTER_DIR_CSV):
        dir_rows.append([r["domain"], r["url"], r["submit_or_raw_url"], r["name"], r["source_count"], r["sources"]])
    write_tab(token, "外链目录池", dir_rows)
    print(f"Synced 外链目录池: {len(dir_rows)-1} rows")

    # 2. 博客评论外链源 (226)
    if os.path.exists(XLSX_PATH):
        xrows = load_xlsx_rows(XLSX_PATH)
        blog_rows = [["类型", "URL", "来源发现", "是否有验证码", "外链策略", "链接格式", "含URL字段"]]
        for r in xrows[1:]:
            if len(r) >= 2 and r[1].startswith("http"):
                blog_rows.append((r + [""] * 7)[:7])
        write_tab(token, "博客评论外链源", blog_rows)
        print(f"Synced 博客评论外链源: {len(blog_rows)-1} rows")

    # 3. 近7天活跃站(94)
    if os.path.exists(AUDIT_7D_CSV):
        a_rows = [["排名", "域名", "站点链接", "上线时间(RDAP)", "7天留链页数", "首页标题/定位", "首页内容与结构规则总结", "变现信号", "技术栈", "多语言数"]]
        for r in load_csv_rows(AUDIT_7D_CSV):
            a_rows.append([
                r["rank"], r["domain"], r["url"], r["reg_date"], r["sources_7d"],
                r["homepage_title"], r["homepage_rule_summary"], r["monetization"],
                r["stack"], r["hreflang_count"],
            ])
        write_tab(token, "近7天活跃站(94)", a_rows)
        print(f"Synced 近7天活跃站(94): {len(a_rows)-1} rows")

    # 4. 每日新增站点 (87)
    if os.path.exists(TODAY_NEW_CSV):
        t_rows = [["扫描日期", "状态", "域名", "站点链接", "上线时间(RDAP)", "今日新增页数", "今日留链次数", "最新留链日期", "首页标题", "锚文本示例", "来源资源页示例"]]
        for r in load_csv_rows(TODAY_NEW_CSV):
            t_rows.append([
                "2026-12-02", r["status"], r["domain"], r["url"], r["reg_date"],
                r["new_sources"], r["new_hits"], r["latest_date"], r["title"],
                r["top_anchors"], r["sample_source"],
            ])
        write_tab(token, "每日新增站点", t_rows)
        print(f"Synced 每日新增站点: {len(t_rows)-1} rows")

    format_headers(token, [tab_ids[n] for n in tab_names])
    print("Formatted headers & frozen row 1 on all 4 tabs! Sync complete.")


if __name__ == "__main__":
    main()
