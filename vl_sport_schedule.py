import asyncio
import re
import sys
from playwright.async_api import async_playwright

# 解決 Windows 終端機顯示中文可能出現的亂碼問題
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

async def get_schedule(target_date):
    """
    查詢緯來體育台節目表
    :param target_date: 格式如 "5/4" 或 "5月4日"
    """
    async with async_playwright() as p:
        # 啟動瀏覽器
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        try:
            await page.goto('https://sport.vl.com.tw/chn/jc.aspx', wait_until="networkidle")

            # 1. 統一日期格式為 "M月D日"
            match = re.search(r'(\d+)[/\-月](\d+)', target_date)
            if not match:
                return f"錯誤：日期格式無效 ({target_date})，請使用 5/4 或 5月4日"
            
            search_str = f"{match.group(1)}月{match.group(2)}日"

            # 2. 精確定位：從 strong 標籤往上溯源至正確的父表格
            target_data = await page.evaluate("""
                (search_str) => {
                    const allStrongs = Array.from(document.querySelectorAll('strong'));
                    const header = allStrongs.find(el => el.innerText.includes(search_str));
                    
                    if (!header) return null;

                    // 往上尋找包含節目明細的正確表格層級
                    let current = header;
                    let bestTable = null;
                    while (current && current !== document.body) {
                        if (current.tagName === 'TABLE') {
                            const rows = current.querySelectorAll('tr');
                            // 判斷條件：行數夠多且內容包含時間格式
                            if (rows.length > 5 && current.innerText.match(/\\d{2}:\\d{2}/)) {
                                bestTable = current;
                                break; 
                            }
                        }
                        current = current.parentElement;
                    }

                    if (!bestTable) return null;

                    const rows = Array.from(bestTable.querySelectorAll('tr'));
                    const dailyData = [];
                    
                    rows.forEach(row => {
                        const cells = row.querySelectorAll('td');
                        if (cells.length >= 2) {
                            const time = cells[0].innerText.trim();
                            const title = cells[1].innerText.trim();
                            if (/^\\d{2}:\\d{2}$/.test(time)) {
                                dailyData.push({"time": time, "program": title});
                            }
                        }
                    });
                    
                    // 去重
                    const uniqueData = [];
                    const seen = new Set();
                    dailyData.forEach(item => {
                        const key = `${item.time}-${item.program}`;
                        if (!seen.has(key)) {
                            uniqueData.push(item);
                            seen.add(key);
                        }
                    });

                    return uniqueData.length > 0 ? uniqueData : null;
                }
            """, search_str)

            if not target_data:
                return f"找不到 {search_str} 的節目表，請確認該日期是否在本週範圍內。"

            return target_data

        except Exception as e:
            return f"發生錯誤: {str(e)}"
        finally:
            await browser.close()

from datetime import datetime

async def main():
    # 檢查是否有輸入命令列參數 (例如: python vl_sport_schedule.py 5/5)
    if len(sys.argv) > 1:
        test_date = sys.argv[1]
    else:
        # 自動獲取今天的日期，並格式化為 "M/D" (例如: 5/4)
        now = datetime.now()
        test_date = f"{now.month}/{now.day}" 
    
    print(f"正在搜尋今日 ({test_date}) 的緯來體育台節目表...")
    
    results = await get_schedule(test_date)
    
    if isinstance(results, list):
        print(f"\n=== {test_date} 緯來體育台節目表 ===")
        print(f"{'時間':<10} {'節目名稱'}")
        print("-" * 40)
        for item in results:
            print(f"{item['time']:<10} {item['program']}")
    else:
        print(results)

if __name__ == "__main__":
    asyncio.run(main())
