/**
 * Translation Script for InkyPi
 * Translates the backend web UI between English (en) and Traditional Chinese (zh-TW),
 * and adds a language switcher button to the page header.
 *
 * The selected language is stored in localStorage under 'inkypi-lang'.
 * To translate a new string, add it to TRANSLATIONS (exact text) or PATTERNS (text with variables).
 */

(function initTranslation() {
    const LANG_KEY = 'inkypi-lang';
    const EN_LANG = 'en';
    const ZH_LANG = 'zh-TW';

    // ------------------------------------------------------------------
    // English -> Traditional Chinese (exact match, whitespace-normalized)
    // ------------------------------------------------------------------
    const TRANSLATIONS = {
        // ===== Header / navigation =====
        "Plugins": "外掛",
        "Sort": "排序",
        "List": "清單",
        "Grid": "格狀",
        "Reorder plugins": "重新排序外掛",
        "Switch view": "切換檢視",
        "Drag plugins to reorder. Click \"Save\" when done.": "拖曳外掛以重新排序，完成後請點擊「儲存」。",
        "API Keys": "API 金鑰",
        "Settings": "設定",
        "Playlists": "播放清單",
        "Toggle Dark Mode": "切換深色模式",
        "Toggle Light Mode": "切換淺色模式",
        "Current Image": "目前畫面",
        "Back": "返回",
        "← Back": "← 返回",

        // ===== Common buttons / words =====
        "Save": "儲存",
        "Delete": "刪除",
        "Search": "搜尋",
        "Save As...": "另存為...",
        "Update Now": "立即更新",
        "Add to Playlist": "加入播放清單",
        "Type something...": "請輸入...",
        "Type to search...": "輸入以搜尋...",
        "Enter a number": "請輸入數字",
        "Choose file": "選擇檔案",
        "No file chosen": "未選擇檔案",
        "Preview": "預覽",
        "Plugin Icon": "外掛圖示",

        // ===== Response modal / generic messages =====
        "Success!": "成功！",
        "Error!": "錯誤！",
        "An error occurred while processing your request.": "處理您的請求時發生錯誤。",

        // ===== Playlists page =====
        "New Playlist": "新增播放清單",
        "Update Playlist": "更新播放清單",
        "Playlist Name:": "播放清單名稱：",
        "Playlist Name": "播放清單名稱",
        "Display from": "顯示時段",
        "Displayed Now": "目前顯示中",
        "Refreshed": "已更新",
        "Edit Refresh Settings": "編輯更新設定",
        "Display Now": "立即顯示",
        "Delete Plugin Instance": "刪除外掛實例",
        "Click to view full size": "點擊查看原始大小",
        "Plugin Instance Preview": "外掛實例預覽",
        "Plugin:": "外掛：",
        "Instance:": "實例：",

        // ===== Plugin page =====
        "Requires API Key": "需要 API 金鑰",
        "Refresh Settings": "更新設定",
        "Style": "樣式",
        "Frame:": "外框：",
        "Margins:": "邊界：",
        "Top": "上",
        "Bottom": "下",
        "Left": "左",
        "Right": "右",
        "Background:": "背景：",
        "Color": "顏色",
        "Image": "圖片",
        "Blur": "模糊",
        "Upload Image": "上傳圖片",
        "Text Color:": "文字顏色：",
        "Playlist:": "播放清單：",
        "Instance Name:": "實例名稱：",

        // ===== Refresh settings form =====
        "Refresh": "更新頻率",
        "Determines how often the data and image should be refreshed.": "決定資料與圖片的更新頻率。",
        "Every": "每",
        "Daily at": "每天於",
        "Minute": "分鐘",
        "Hour": "小時",
        "Day": "天",
        "minute": "分鐘",
        "hour": "小時",
        "day": "天",
        "Please select a refresh type": "請選擇更新方式",
        "Please enter a valid interval": "請輸入有效的間隔",
        "Please select a time unit": "請選擇時間單位",
        "Please select a refresh time": "請選擇更新時間",
        "Failed to update refresh settings": "更新設定失敗",

        // ===== Settings page =====
        "Download Logs": "下載記錄檔",
        "Reboot": "重新開機",
        "Shutdown": "關機",
        "Device Name:": "裝置名稱：",
        "Orientation:": "顯示方向：",
        "Horizontal": "橫向",
        "Vertical": "直向",
        "Invert Image": "反轉圖片",
        "Time Zone:": "時區：",
        "Time Format:": "時間格式：",
        "12 Hour (AM/PM)": "12 小時制 (上午/下午)",
        "24 Hour": "24 小時制",
        "Plugin Cycle Interval:": "外掛輪播間隔：",
        "Determines how often the display switches to a new plugin.": "決定螢幕多久切換到下一個外掛。",
        "Log System Stats": "記錄系統狀態",
        "Image Settings": "圖片設定",
        "Saturation:": "飽和度：",
        "Contrast:": "對比：",
        "Sharpness:": "銳利度：",
        "Brightness:": "亮度：",
        "Inky Driver Saturation:": "Inky 驅動飽和度：",
        "The system is rebooting. The UI will be unavailable until the reboot is complete.": "系統正在重新開機，重新開機完成前將無法使用介面。",
        "The system is shutting down. The UI will remain unavailable until it is manually restarted.": "系統正在關機，手動重新啟動前將無法使用介面。",

        // ===== API Keys page =====
        "No API keys configured yet.": "尚未設定任何 API 金鑰。",
        "Add keys below to enable plugin features.": "請在下方新增金鑰以啟用外掛功能。",
        "+ Add API Key": "+ 新增 API 金鑰",
        "Add API Key": "新增 API 金鑰",
        "Quick Add:": "快速新增：",
        "Please enter a value for new API keys": "請為新的 API 金鑰輸入值",
        "Failed to save API keys": "儲存 API 金鑰失敗",
        "KEY_NAME": "金鑰名稱",
        "Enter value": "輸入金鑰值",
        "(unchanged)": "（未變更）",

        // ===== WiFi page =====
        "WiFi Networks": "WiFi 網路",
        "The device automatically joins a saved network when it is in range.": "裝置會在訊號範圍內自動連線至已儲存的網路。",
        "Saved Networks": "已儲存的網路",
        "Add Network": "新增網路",
        "WiFi name": "WiFi 名稱",
        "Scan": "掃描",
        "Scanning...": "掃描中...",
        "Password": "密碼",
        "Password (leave empty for an open network)": "密碼（開放網路請留空）",
        "Hidden network": "隱藏的網路",
        "No saved networks yet.": "尚未儲存任何網路。",
        "Connected": "已連線",
        "Connect": "連線",
        "Forget": "忘記",
        "Forget this network?": "要忘記此網路嗎？",
        "Forget the network in use? The device will go offline unless another saved network is in range.": "要忘記目前使用中的網路嗎？除非範圍內有其他已儲存的網路，否則裝置將會離線。",
        "Connecting. This page may stop responding if the device changes network.": "正在連線。若裝置切換網路，此頁面可能會停止回應。",
        "Connected to the network.": "已連線至網路。",
        "Could not connect. Check the password and that the network is in range.": "無法連線。請確認密碼正確，且網路在訊號範圍內。",
        "Lost contact with the device. It may have moved to another network.": "與裝置失去連線，裝置可能已切換至其他網路。",
        "No networks found": "找不到任何網路",
        "WiFi network saved.": "WiFi 網路已儲存。",
        "WiFi network removed.": "WiFi 網路已移除。",
        "NetworkManager is not available on this device": "此裝置無法使用 NetworkManager",
        "NetworkManager did not respond in time": "NetworkManager 回應逾時",
        "NetworkManager could not complete the request": "NetworkManager 無法完成要求",
        "WiFi name must be 1 to 32 characters": "WiFi 名稱長度須為 1 至 32 個字元",
        "WiFi password must be 8 to 63 characters": "WiFi 密碼長度須為 8 至 63 個字元",
        "This network is already saved. Enter a password to update it.": "此網路已儲存。請輸入密碼以更新。",
        "This network uses a login type that cannot be edited here": "此網路的登入方式無法在此編輯",
        "Saved network not found": "找不到已儲存的網路",
        "Already connecting to a network": "正在連線至網路",
        "Invalid request": "要求無效",

        // ===== Backend messages (blueprints/*.py) =====
        "Saved settings.": "設定已儲存。",
        "Display updated": "畫面已更新",
        "Created new Playlist!": "已建立新的播放清單！",
        "Deleted plugin instance.": "已刪除外掛實例。",
        "Scheduled refresh configured.": "已設定排程更新。",
        "Failed to add to playlist": "加入播放清單失敗",
        "Failed to create playlist": "建立播放清單失敗",
        "Failed to delete playlist": "刪除播放清單失敗",
        "Failed to write .env file": "寫入 .env 檔案失敗",
        "Image not found": "找不到圖片",
        "Instance name can only contain alphanumeric characters and spaces": "實例名稱只能包含英數字元與空格",
        "Instance name is required": "請輸入實例名稱",
        "Missing required fields": "缺少必填欄位",
        "Order must be a list": "排序資料格式錯誤",
        "Playlist name is required": "請輸入播放清單名稱",
        "Playlist not found": "找不到播放清單",
        "Plugin cycle interval must be less than 24 hours": "外掛輪播間隔必須小於 24 小時",
        "Plugin cycle interval unit is required": "請選擇外掛輪播間隔單位",
        "Plugin instance not found": "找不到外掛實例",
        "Refresh interval is required": "請輸入更新間隔",
        "Refresh interval unit is required": "請選擇更新間隔單位",
        "Refresh time is required": "請選擇更新時間",
        "Refresh type is required": "請選擇更新方式",
        "Start time and End time are required": "請選擇開始與結束時間",
        "Time format is required": "請選擇時間格式",
        "Time Zone is required": "請輸入時區",

        // ===== Plugin names (plugin-info.json display_name) =====
        "AI Image": "AI 圖像",
        "AI Text": "AI 文字",
        "NASA Astronomy Picture Of the Day": "NASA 每日天文圖",
        "Calendar": "行事曆",
        "Clock": "時鐘",
        "Daily Comic": "每日漫畫",
        "Countdown": "倒數計時",
        "Image Album": "相簿",
        "Image Folder": "圖片資料夾",
        "Image Upload": "圖片上傳",
        "Image URL": "圖片網址",
        "Today's Newspaper": "今日報紙",
        "RSS Feed": "RSS 訂閱",
        "Screenshot": "網頁截圖",
        "To-Do List": "待辦清單",
        "Weather": "天氣",
        "Wikipedia:Picture of the day": "維基百科：每日圖片",
        "Year Progress": "年度進度",

        // ===== Shared plugin setting labels =====
        "Title:": "標題：",
        "Title": "標題",
        "Date": "日期",
        "Date (optional)": "日期（選填）",
        "Randomize date": "隨機日期",
        "Font Size:": "字體大小：",
        "Extra Small": "特小",
        "Smaller": "較小",
        "Small": "小",
        "Normal": "一般",
        "Large": "大",
        "Larger": "較大",
        "Extra Larger": "特大",
        "Orientation": "方向",
        "Scale to Fit:": "縮放至符合畫面：",
        "Random Order:": "隨機順序：",

        // AI Image / AI Text
        "Text Prompt:": "文字提示：",
        "Image Model:": "圖像模型：",
        "Quality:": "品質：",
        "Randomize Text Prompt:": "隨機文字提示：",
        "Text Model:": "文字模型：",
        "Standard": "標準",
        "High": "高",
        "Medium": "中",
        "Low": "低",

        // Calendar
        "Calendars:": "行事曆：",
        "Add Calendar": "新增行事曆",
        "Calendar URL": "行事曆網址",
        "Layout:": "版面配置：",
        "Week": "週",
        "Multi-Week": "多週",
        "Month": "月",
        "Language:": "語言：",
        "Display:": "顯示：",
        "Weekends": "週末",
        "Event Time": "活動時間",
        "Now Indicator": "目前時間指示線",
        "Previous Days": "過去的日期",
        "Week Start Day:": "每週起始日：",
        "Sunday": "星期日",
        "Monday": "星期一",
        "Tuesday": "星期二",
        "Wednesday": "星期三",
        "Thursday": "星期四",
        "Friday": "星期五",
        "Saturday": "星期六",
        "Time Interval:": "時間區間：",
        "Display Weeks:": "顯示週數：",

        // Clock
        "Clock Face:": "錶面樣式：",
        "Primary Color:": "主要顏色：",
        "Secondary Color:": "次要顏色：",

        // Comic
        "Comic:": "漫畫：",
        "Show Comic Title and Caption:": "顯示漫畫標題與說明：",

        // GitHub
        "Type:": "類型：",
        "Contributions": "貢獻圖",
        "Sponsors": "贊助者",
        "Stars": "星星數",
        "GitHub Username:": "GitHub 使用者名稱：",
        "GitHub Username": "GitHub 使用者名稱",
        "Repository:": "儲存庫：",
        "GitHub Repository": "GitHub 儲存庫",
        "Grid Colors:": "格子顏色：",

        // Image Album / Folder / Upload / URL
        "Album Provider:": "相簿服務：",
        "Base URL:": "基礎網址：",
        "Album Name:": "相簿名稱：",
        "Folder path:": "資料夾路徑：",
        "Choose Image": "選擇圖片",
        "Image URL:": "圖片網址：",
        "Warning: Do not run with untrusted URLs, as it may pose a security risk. This may also fail if the image takes too long to load.": "警告：請勿使用不受信任的網址，可能造成安全風險。若圖片載入時間過長，也可能會失敗。",

        // Newspaper
        "Newspaper:": "報紙：",
        "Location:": "地點：",

        // RSS
        "Include Images:": "包含圖片：",
        "RSS Feed Url:": "RSS 訂閱網址：",
        "Warning: Do not run with untrusted URLs, as it may pose a security risk.": "警告：請勿使用不受信任的網址，可能造成安全風險。",

        // Screenshot
        "URL:": "網址：",
        "Warning: Do not run with untrusted URLs, as it may pose a security risk. This may also fail if the website takes too long to load.": "警告：請勿使用不受信任的網址，可能造成安全風險。若網站載入時間過長，也可能會失敗。",

        // To-Do List
        "List Style:": "清單樣式：",
        "Disc (●)": "實心圓 (●)",
        "Square (◼)": "方塊 (◼)",
        "Diamond (◆)": "菱形 (◆)",
        "Decimal": "數字",
        "Roman Numeral": "羅馬數字",
        "Alphabetical": "英文字母",
        "+ Add List": "+ 新增清單",
        "List title": "清單標題",
        "Delete List": "刪除清單",
        "Enter your tasks...": "輸入待辦事項...",

        // Unsplash
        "Search Query:": "搜尋關鍵字：",
        "Optional: Search for an image on Unsplash. If not provided, a random image will be fetched.": "選填：在 Unsplash 上搜尋圖片。若未填寫，將隨機取得一張圖片。",
        "Collections:": "收藏集：",
        "e.g. 1234,5678": "例如 1234,5678",
        "Optional: Comma-separated list of Unsplash collection IDs.": "選填：以逗號分隔的 Unsplash 收藏集 ID。",
        "Content Filter:": "內容過濾：",
        "Avoid nudity and violence": "避免裸露與暴力內容",
        "No filtering": "不過濾",
        "Color:": "顏色：",
        "Any": "不限",
        "Black and White": "黑白",
        "Black": "黑色",
        "White": "白色",
        "Yellow": "黃色",
        "Orange": "橘色",
        "Red": "紅色",
        "Purple": "紫色",
        "Magenta": "洋紅色",
        "Green": "綠色",
        "Teal": "藍綠色",
        "Blue": "藍色",
        "Landscape": "橫向",
        "Portrait": "直向",

        // Weather
        "Location: ": "地點：",
        "Location": "地點",
        "Latitude": "緯度",
        "Longitude": "經度",
        "Select Location": "選擇位置",
        "Weather Provider:": "天氣資料來源：",
        "Units:": "單位：",
        "Metric (°C)": "公制 (°C)",
        "Imperial (°F)": "英制 (°F)",
        "Standard (K)": "標準 (K)",
        "Custom": "自訂",
        "Refresh Time": "更新時間",
        "Metrics": "天氣指標",
        "Weather Graph": "天氣圖表",
        "Rain Amount": "降雨量",
        "Moon Phase": "月相",
        "Graph icons every": "圖表圖示間隔",
        "hours": "小時",
        "Forecast": "預報",
        "days": "天",
        "Weather Alerts": "天氣警特報",
        "Forecast Summary": "天氣概況",
        "CWA weather and typhoon warnings for the selected county (中央氣象署 only).": "所選縣市的天氣與颱風警特報（僅限中央氣象署）。",
        "CWA text forecast for the selected district (中央氣象署 only).": "所選鄉鎮市區的文字天氣預報（僅限中央氣象署）。",
        "Use Location Time Zone": "使用該地點時區",
        "Use Local Time Zone": "使用本機時區",
        "Data is still loading, please wait a moment.": "資料仍在載入中，請稍候。",
        "Please enter a valid numeric Longitude and Latitude first.": "請先輸入有效的經緯度數值。",
        "Those coordinates are outside of our mapped county boundaries.": "該座標不在已知的縣市範圍內。",

        // Wikipedia picture of the day
        "If the date field is blank it will default to today's date. This is useful when adding to a playlist.": "若日期欄位空白，將預設為今天。加入播放清單時很實用。",
        "Shrink the image to fit the display": "縮小圖片以符合螢幕",
    };

    // Strings that depend on where they appear (checked before TRANSLATIONS)
    const CONTEXT_TRANSLATIONS = [
        // Calendar layout buttons: Day / Week / Month -> 日 / 週 / 月 view
        { selector: '#viewSelector', map: { "Day": "日", "List": "清單" } },
    ];

    // Elements whose text is split by inline markup (e.g. <code>), translated as a whole block
    const HTML_BLOCKS = {
        '.info-banner-text': {
            "API keys are stored in the .env file on the device. For security, existing values are never displayed. To change a key, delete it and add a new one. Some plugins may require a restart after changing keys.":
                "API 金鑰儲存在裝置上的 <code>.env</code> 檔案中。為了安全起見，現有的金鑰值不會顯示；若要變更金鑰，請先刪除再重新新增。變更金鑰後，部分外掛可能需要重新啟動。"
        }
    };

    // Traditional Chinese -> English, for strings hard-coded in Chinese (weather plugin)
    const EN_REVERSE = {
        "尋找": "Find",
        "縣市：": "County/City:",
        "選擇縣市": "Select county/city",
        "鄉鎮市區：": "Township/District:",
        "請先選擇縣市": "Select a county/city first",
        "請選擇鄉鎮市區": "Select a township/district",
        "中央氣象署": "Central Weather Administration (CWA)",
    };

    // ------------------------------------------------------------------
    // Pattern translations for strings containing variable values
    // ------------------------------------------------------------------
    const MONTHS = {
        Jan: 1, Feb: 2, Mar: 3, Apr: 4, May: 5, Jun: 6,
        Jul: 7, Aug: 8, Sep: 9, Oct: 10, Nov: 11, Dec: 12
    };

    /** "4:30 PM" -> "下午 4:30" */
    function translateClock(t) {
        const m = t.match(/^(\d{1,2}:\d{2})\s*(AM|PM)$/i);
        if (!m) return t;
        return (m[2].toUpperCase() === 'AM' ? '上午 ' : '下午 ') + m[1];
    }

    /** Translate relative times from blueprints/playlist.py format_relative_time() */
    function translateRelativeTime(text) {
        let m;
        if (text === "just now") return "剛剛";
        if ((m = text.match(/^(\d+) minutes? ago$/))) return `${m[1]} 分鐘前`;
        if ((m = text.match(/^(\d+) hours? ago$/))) return `${m[1]} 小時前`;
        if ((m = text.match(/^today at (.+)$/))) return `今天 ${translateClock(m[1])}`;
        if ((m = text.match(/^yesterday at (.+)$/))) return `昨天 ${translateClock(m[1])}`;
        if ((m = text.match(/^([A-Z][a-z]{2}) (\d{1,2}) at (.+)$/)) && MONTHS[m[1]]) {
            return `${MONTHS[m[1]]}月${m[2]}日 ${translateClock(m[3])}`;
        }
        return null;
    }

    const PATTERNS = [
        // Status prefixes added by the frontend: "Success! <msg>", "Error!  <msg>", "Error: <msg>"
        [/^Success!\s+([\s\S]+)$/, (m) => `成功！${tr(m[1])}`],
        [/^Error!\s+([\s\S]+)$/, (m) => `錯誤！${tr(m[1])}`],
        [/^Error:\s+([\s\S]+)$/, (m) => `錯誤：${tr(m[1])}`],

        // Playlists page
        [/^Refreshed (.+)$/, (m) => {
            const t = translateRelativeTime(m[1]);
            return t ? `更新於 ${t}` : null;
        }],
        [/^Plugin: (.*) \| Instance: (.*)$/, (m) => `外掛：${tr(m[1])} | 實例：${m[2]}`],

        // Backend messages with names
        [/^Deleted playlist '(.+)'!$/, (m) => `已刪除播放清單「${m[1]}」！`],
        [/^Updated playlist '(.+)'!$/, (m) => `已更新播放清單「${m[1]}」！`],
        [/^Playlist '(.+)' does not exist$/, (m) => `播放清單「${m[1]}」不存在`],
        [/^Playlist with name '(.+)' already exists$/, (m) => `名稱為「${m[1]}」的播放清單已存在`],
        [/^Playlist (.+) not found$/, (m) => `找不到播放清單「${m[1]}」`],
        [/^Plugin '(.+)' not found$/, (m) => `找不到外掛「${m[1]}」`],
        [/^Plugin instance '(.+)' already exists$/, (m) => `外掛實例「${m[1]}」已存在`],
        [/^Plugin instance '(.+)' not found$/, (m) => `找不到外掛實例「${m[1]}」`],
        [/^Plugin instance: (.+) does not exist$/, (m) => `外掛實例「${m[1]}」不存在`],
        [/^Updated plugin instance (.+)\.$/, (m) => `已更新外掛實例「${m[1]}」。`],
        [/^Saved (\d+) API key\(s\)\. Some plugins may require restart to pick up changes\.$/,
            (m) => `已儲存 ${m[1]} 組 API 金鑰。部分外掛可能需要重新啟動才會套用變更。`],
        [/^Invalid key format: (.+)$/, (m) => `金鑰格式無效：${m[1]}`],
        [/^Error saving API keys: ([\s\S]*)$/, (m) => `儲存 API 金鑰時發生錯誤：${m[1]}`],
        [/^Error reading logs: ([\s\S]*)$/, (m) => `讀取記錄檔時發生錯誤：${m[1]}`],
        [/^Error writing \.env file: ([\s\S]*)$/, (m) => `寫入 .env 檔案時發生錯誤：${m[1]}`],
        [/^Error parsing \.env file: ([\s\S]*)$/, (m) => `解析 .env 檔案時發生錯誤：${m[1]}`],
        [/^File not found: (.+)$/, (m) => `找不到檔案：${m[1]}`],
        [/^Plugin directory not found: (.+)$/, (m) => `找不到外掛目錄：${m[1]}`],
        [/^An error occurred: ([\s\S]*)$/, (m) => `發生錯誤：${m[1]}`],

        // "<Plugin name> icon" alt text
        [/^(.+) icon$/, (m) => TRANSLATIONS[m[1]] ? `${TRANSLATIONS[m[1]]} 圖示` : null],
    ];

    // ------------------------------------------------------------------
    // Core translation helpers
    // ------------------------------------------------------------------
    const currentLang = getLang();
    const isZh = currentLang === ZH_LANG;

    function getLang() {
        try {
            return localStorage.getItem(LANG_KEY) === ZH_LANG ? ZH_LANG : EN_LANG;
        } catch (e) {
            return EN_LANG;
        }
    }

    function normalize(text) {
        return text.replace(/\s+/g, ' ').trim();
    }

    /**
     * Translate a string for the current language. Returns null when no translation exists.
     * @param {string} text
     * @param {Element} [contextEl] element the text belongs to (for context-specific strings)
     */
    function translateString(text, contextEl) {
        if (text == null) return null;
        const key = normalize(String(text));
        if (!key) return null;

        if (!isZh) {
            return EN_REVERSE[key] || null;
        }

        if (contextEl && contextEl.closest) {
            for (const ctx of CONTEXT_TRANSLATIONS) {
                if (contextEl.closest(ctx.selector) && ctx.map[key]) return ctx.map[key];
            }
        }
        if (Object.prototype.hasOwnProperty.call(TRANSLATIONS, key)) return TRANSLATIONS[key];

        for (const [regex, fn] of PATTERNS) {
            const m = key.match(regex);
            if (m) {
                const result = fn(m);
                if (result) return result;
            }
        }
        return null;
    }

    /** Translate a string, falling back to the original text. */
    function tr(text, contextEl) {
        return translateString(text, contextEl) || text;
    }

    // Elements whose content is user data and must never be translated
    const SKIP_SELECTOR = [
        'script', 'style', 'textarea', 'code', 'pre',
        '.lang-toggle', '.playlist-title', '.plugin-instance', '.file-name', '#fileNameText',
        '[translate="no"]', '.notranslate'
    ].join(',');

    function shouldSkip(el) {
        return !el || (el.closest && el.closest(SKIP_SELECTOR) !== null);
    }

    function translateTextNode(node) {
        const parent = node.parentElement;
        if (shouldSkip(parent)) return;
        const text = node.nodeValue;
        const translated = translateString(text, parent);
        if (translated && translated !== normalize(text)) {
            const leading = text.match(/^\s*/)[0];
            const trailing = text.match(/\s*$/)[0];
            node.nodeValue = leading + translated + trailing;
        }
    }

    const ATTRIBUTES = ['placeholder', 'title', 'alt', 'aria-label', 'data-hover-text'];

    function translateAttributes(el) {
        if (shouldSkip(el)) return;
        for (const attr of ATTRIBUTES) {
            if (el.hasAttribute(attr)) {
                const translated = translateString(el.getAttribute(attr), el);
                if (translated) el.setAttribute(attr, translated);
            }
        }
        if (el.tagName === 'INPUT' && (el.type === 'button' || el.type === 'submit')) {
            const translated = translateString(el.value, el);
            if (translated) el.value = translated;
        }
    }

    function translateHtmlBlocks(root) {
        if (!isZh) return;
        for (const [selector, map] of Object.entries(HTML_BLOCKS)) {
            const matches = root.matches && root.matches(selector) ? [root] : [];
            root.querySelectorAll && matches.push(...root.querySelectorAll(selector));
            for (const el of matches) {
                const html = map[normalize(el.textContent)];
                if (html) el.innerHTML = html;
            }
        }
    }

    /** Translate a node and all of its descendants (text + attributes). */
    function translateDOM(root) {
        root = root || document.body;
        if (!root) return;

        if (root.nodeType === Node.TEXT_NODE) {
            translateTextNode(root);
            return;
        }
        if (root.nodeType !== Node.ELEMENT_NODE) return;

        translateHtmlBlocks(root);

        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
        let textNode;
        const textNodes = [];
        while ((textNode = walker.nextNode())) textNodes.push(textNode);
        textNodes.forEach(translateTextNode);

        translateAttributes(root);
        root.querySelectorAll('[placeholder], [title], [alt], [aria-label], [data-hover-text], input[type="button"], input[type="submit"]')
            .forEach(translateAttributes);
    }

    // ------------------------------------------------------------------
    // Language switcher button
    // ------------------------------------------------------------------
    function addLanguageToggle() {
        if (document.querySelector('.lang-toggle')) return;

        const langBtn = document.createElement('button');
        langBtn.type = 'button';
        langBtn.className = 'settings-button lang-toggle';
        langBtn.title = 'Switch Language / 切換語言';
        langBtn.setAttribute('aria-label', 'Switch Language / 切換語言');
        langBtn.style.fontSize = '1rem';
        langBtn.style.cursor = 'pointer';
        langBtn.style.display = 'inline-flex';
        langBtn.style.alignItems = 'center';
        langBtn.style.justifyContent = 'center';
        langBtn.style.gap = '5px';
        // Show the language you will switch TO
        langBtn.innerHTML = '<span style="font-size: 1.1rem;">🌐</span> ' + (isZh ? 'EN' : '繁中');

        langBtn.addEventListener('click', (e) => {
            e.preventDefault();
            try {
                localStorage.setItem(LANG_KEY, isZh ? EN_LANG : ZH_LANG);
            } catch (err) { /* storage unavailable */ }
            window.location.reload();
        });

        const styleAsHeaderButton = () => {
            langBtn.style.backgroundColor = 'var(--bg-secondary, #eee)';
            langBtn.style.color = 'var(--text-primary, #333)';
            langBtn.style.padding = '8px 12px';
            langBtn.style.borderRadius = '8px';
            langBtn.style.border = 'none';
        };

        const darkToggle = document.querySelector('.dark-mode-toggle');
        const header = document.querySelector('.header');
        const headerContent = document.querySelector('.header-content');

        if (darkToggle) {
            // Main page: next to the dark mode toggle
            darkToggle.parentNode.insertBefore(langBtn, darkToggle.nextSibling);
        } else if (header) {
            header.appendChild(langBtn);
        } else if (headerContent) {
            styleAsHeaderButton();
            const children = Array.from(headerContent.children);
            if (children.length > 1 && children[1].tagName === 'DIV') {
                // Existing actions container (e.g. Settings page)
                langBtn.style.marginRight = '8px';
                children[1].insertBefore(langBtn, children[1].firstChild);
            } else {
                // Title (and maybe a single button): wrap the toggle with any existing button
                const btnContainer = document.createElement('div');
                btnContainer.style.display = 'flex';
                btnContainer.style.gap = '8px';
                btnContainer.style.alignItems = 'center';
                if (children.length > 1) {
                    headerContent.insertBefore(btnContainer, children[1]);
                    btnContainer.appendChild(langBtn);
                    btnContainer.appendChild(children[1]);
                } else {
                    btnContainer.appendChild(langBtn);
                    headerContent.appendChild(btnContainer);
                }
            }
        } else {
            const frame = document.querySelector('.frame');
            if (frame) {
                const topBar = document.createElement('div');
                topBar.style.display = 'flex';
                topBar.style.justifyContent = 'flex-end';
                topBar.style.width = '100%';
                topBar.appendChild(langBtn);
                frame.insertBefore(topBar, frame.firstChild);
            }
        }
    }

    // ------------------------------------------------------------------
    // Hooks for dynamic messages
    // ------------------------------------------------------------------
    function interceptMessages() {
        if (typeof window.showResponseModal === 'function' && !window.showResponseModal.__translated) {
            const original = window.showResponseModal;
            window.showResponseModal = function (status, message) {
                return original.call(this, status, tr(message));
            };
            window.showResponseModal.__translated = true;
        }
        if (!window.alert.__translated) {
            const originalAlert = window.alert;
            window.alert = function (message) {
                return originalAlert.call(window, tr(message));
            };
            window.alert.__translated = true;
        }
        if (!window.confirm.__translated) {
            const originalConfirm = window.confirm;
            window.confirm = function (message) {
                return originalConfirm.call(window, tr(message));
            };
            window.confirm.__translated = true;
        }
    }

    function observeChanges() {
        const observer = new MutationObserver((mutations) => {
            for (const mutation of mutations) {
                if (mutation.type === 'childList') {
                    mutation.addedNodes.forEach((node) => translateDOM(node));
                } else if (mutation.type === 'characterData') {
                    translateTextNode(mutation.target);
                } else if (mutation.type === 'attributes') {
                    translateAttributes(mutation.target);
                }
            }
        });
        observer.observe(document.body, {
            childList: true,
            subtree: true,
            characterData: true,
            attributes: true,
            attributeFilter: ATTRIBUTES,
        });
    }

    function initialize() {
        addLanguageToggle();

        if (isZh) {
            document.documentElement.setAttribute('lang', 'zh-Hant-TW');
            const titleTranslated = translateString(document.title);
            if (titleTranslated) document.title = titleTranslated;
            interceptMessages();
        }

        translateDOM(document.body);
        observeChanges();
    }

    // Expose for plugins / debugging: window.inkyI18n.t("Save")
    window.inkyI18n = { lang: currentLang, t: tr };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initialize);
    } else {
        initialize();
    }
})();
