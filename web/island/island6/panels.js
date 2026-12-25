// 新岛的功能面板：报名表 + 我的/战报/补装/复盘/战卡/拍卖/捐精/风球。逻辑从 v4 搬来（port.py 生成初版，之后直接改本文件）
const{T,lang,setLang,LANGS}=(()=>{
// 公会岛多语言：界面照旧写简体中文，这里按整句换成当前语言。打包时并进 panels.js。
// 每行：简体|繁體|English|ไทย|한국어|Tiếng Việt。{} 是会变的内容（数字、名字），各语言里按出现顺序对应，{2} 表示第 2 个。
// 含“ · ”“ ｜ ”“ + ”的句子会先拆开逐段翻译，所以每段单独写一行就行。漏翻的会记在 __i18n.miss，测试会检查。
const DICT=`公会岛|公會島|Guild Island|เกาะกิลด์|길드 섬|Đảo Guild
⟦guild⟧公会岛|⟦guild⟧公會島|Guild Island|เกาะกิลด์|길드 섬|Đảo Guild
MASS营地|MASS營地|MASS Camp|ค่าย MASS|MASS 캠프|Trại MASS
战报|戰報|Battle Reports|รายงานการต่อสู้|전투 보고서|Báo cáo trận
补装|補裝|Regear|ชดเชยอุปกรณ์|재보급|Regear
复盘|復盤|Replays|รีเพลย์|리플레이|Xem lại trận
复盘大厅|復盤大廳|Replay Hall|ห้องรีเพลย์|리플레이 홀|Sảnh xem lại
战卡|戰卡|Battle Cards|การ์ดศึก|배틀 카드|Thẻ chiến
拍卖|拍賣|Auction|ประมูล|경매|Đấu giá
有抽奖可以参加|有抽獎可以參加|A giveaway is open|มีการจับรางวัลเปิดอยู่|참가할 수 있는 추첨이 있습니다|Có đợt rút thăm đang mở
免费参加，到点自动开奖|免費參加，到點自動開獎|Free to enter, drawn automatically|เข้าร่วมฟรี จับอัตโนมัติ|무료 참가, 자동 추첨|Miễn phí, tự động rút
捐精|捐精|Focus Donate|บริจาคโฟกัส|집중 기부|Quyên góp focus
{} {} 号位 {}|{} {} 號位 {}|{} slot {} {}|{} ตำแหน่ง {} {}|{} {}번 {}|{} vị trí {} {}
风球|風球|Vortex|Vortex|Vortex|Vortex
我的|我的|Profile|โปรไฟล์|내 정보|Hồ sơ
首页|首頁|Home|หน้าแรก|홈|Trang chủ
账目|帳目|Accounts|บัญชี|계정 내역|Tài khoản
MASS记录|MASS紀錄|MASS History|ประวัติ MASS|MASS 기록|Lịch sử MASS
抽奖|抽獎|Prize draw|สุ่มรางวัล|추첨|Rút thưởng
奖励|獎勵|Rewards|รางวัล|보상|Phần thưởng
⟦coin⟧|⟦coin⟧|⟦coin_en⟧|⟦coin_en⟧|⟦coin_en⟧|⟦coin_en⟧
⟦coin⟧ {}|⟦coin⟧ {}|⟦coin_en⟧ {}|⟦coin_en⟧ {}|⟦coin_en⟧ {}|⟦coin_en⟧ {}
经典版|經典版|Classic site|เว็บแบบเดิม|클래식 버전|Bản cổ điển
换回经典版成员站，这台电脑以后默认打开它|換回經典版成員站，這台電腦以後預設開啟它|Switch to the classic site and open it by default on this computer|กลับไปใช้เว็บแบบเดิม และเปิดเป็นค่าเริ่มต้นบนเครื่องนี้|클래식 버전으로 전환하고 이 컴퓨터의 기본값으로 사용|Chuyển về bản cổ điển và mặc định mở trên máy này
语言|語言|Language|ภาษา|언어|Ngôn ngữ
选择语言|選擇語言|Choose your language|เลือกภาษา|언어 선택|Chọn ngôn ngữ
语言没有保存成功，请重试|語言沒有儲存成功，請重試|Couldn't save the language, please try again|บันทึกภาษาไม่สำเร็จ ลองอีกครั้ง|언어를 저장하지 못했습니다. 다시 시도해 주세요|Chưa lưu được ngôn ngữ, hãy thử lại
今日待办|今日待辦|Today|วันนี้|오늘 할 일|Việc hôm nay
正在读取 MASS…|正在讀取 MASS…|Loading MASS…|กำลังโหลด MASS…|MASS 불러오는 중…|Đang tải MASS…
看最近死亡和申请进度|看最近死亡和申請進度|Recent deaths and claims|ดูการตายล่าสุดและคำขอ|최근 사망 및 신청 현황|Lần chết gần đây và đơn
拆卡和卡册|拆卡和卡冊|Open packs, view cards|เปิดซองและดูการ์ด|카드 뽑기와 앨범|Mở gói và bộ thẻ
返回岛上|返回島上|Back to island|กลับไปที่เกาะ|섬으로 돌아가기|Về đảo
正在打开…|正在開啟…|Opening…|กำลังเปิด…|여는 중…|Đang mở…
功能页面|功能頁面|Page|หน้า|페이지|Trang
成员站页面|成員站頁面|Member site|เว็บสมาชิก|멤버 사이트|Trang thành viên
页面没有打开，请返回岛上再试一次|頁面沒有開啟，請返回島上再試一次|The page didn't open. Go back to the island and try again|เปิดหน้าไม่ได้ กลับไปที่เกาะแล้วลองใหม่|페이지가 열리지 않았습니다. 섬으로 돌아가 다시 시도하세요|Trang chưa mở được. Về đảo rồi thử lại
新徽章|新徽章|New badges|เหรียญใหม่|새 배지|Huy hiệu mới
正在读取补装…|正在讀取補裝…|Loading regear…|กำลังโหลดการชดเชย…|재보급 불러오는 중…|Đang tải regear…
补装暂时读不到|補裝暫時讀不到|Regear unavailable right now|โหลดการชดเชยไม่ได้ชั่วคราว|재보급을 불러올 수 없음|Tạm thời chưa tải được regear
{} 件补装等待审核|{} 件補裝等待審核|{} regear claims pending|รอตรวจ {} รายการ|재보급 {}건 심사 대기|{} đơn regear chờ duyệt
没有等待审核的补装|沒有等待審核的補裝|No pending regear|ไม่มีคำขอที่รอตรวจ|심사 대기 중인 재보급 없음|Không có đơn regear chờ duyệt
{} 张抽卡券可用|{} 張抽卡券可用|{} card tickets available|มีตั๋วสุ่มการ์ด {} ใบ|카드 뽑기권 {}장 사용 가능|Có {} vé rút thẻ
{} 张抽卡券|{} 張抽卡券|{} card tickets|ตั๋วสุ่มการ์ด {} ใบ|카드 뽑기권 {}장|{} vé rút thẻ
抽卡券 {}|抽卡券 {}|Card tickets {}|ตั๋วสุ่มการ์ด {}|카드 뽑기권 {}|Vé rút thẻ {}
没有抽卡券|沒有抽卡券|No card tickets|ไม่มีตั๋วสุ่มการ์ด|카드 뽑기권 없음|Không có vé rút thẻ
点这里去拆卡|點這裡去拆卡|Open packs here|กดเพื่อเปิดซอง|여기서 카드 뽑기|Bấm để mở gói
看看卡册|看看卡冊|View your cards|ดูอัลบั้มการ์ด|카드 앨범 보기|Xem bộ thẻ
{} MASS 已报名|{} MASS 已報名|{} MASS: signed up|{} MASS สมัครแล้ว|{} MASS 신청 완료|{} MASS: đã đăng ký
{} MASS 未报名|{} MASS 未報名|{} MASS: not signed up|{} MASS ยังไม่สมัคร|{} MASS 미신청|{} MASS: chưa đăng ký
MASS 暂时读不到|MASS 暫時讀不到|MASS unavailable right now|โหลด MASS ไม่ได้ชั่วคราว|MASS를 불러올 수 없음|Tạm thời chưa tải được MASS
暂无开放的 MASS|暫無開放的 MASS|No open MASS|ยังไม่มี MASS เปิดรับ|열린 MASS 없음|Chưa có MASS mở
正在自动重试|正在自動重試|Retrying automatically|กำลังลองใหม่อัตโนมัติ|자동으로 다시 시도 중|Đang tự thử lại
开放后会显示在这里|開放後會顯示在這裡|It will show here once open|จะแสดงที่นี่เมื่อเปิดรับ|열리면 여기에 표시됩니다|Sẽ hiện ở đây khi mở
主团|主團|Main|ทีมหลัก|본대|Đội chính
主团 {}|主團 {}|Main {}|ทีมหลัก {}|본대 {}|Đội chính {}
已开组|已開組|Started|เริ่มแล้ว|시작됨|Đã bắt đầu
{} 天后|{} 天後|in {} d|อีก {} วัน|{}일 후|{} ngày nữa
今晚 {}|今晚 {}|Tonight {}|คืนนี้ {}|오늘 밤 {}|Tối nay {}
已报 {}|已報 {}|{} signed up|สมัครแล้ว {}|신청 {}|Đã đăng ký {}
已报 ✓|已報 ✓|signed up ✓|สมัครแล้ว ✓|신청 완료 ✓|đã đăng ký ✓
最近一场 击杀 {}|最近一場 擊殺 {}|Latest: {} kills|ล่าสุด: สังหาร {}|최근 처치 {}|Gần nhất: hạ {}
死亡 {}|死亡 {}|{} deaths|ตาย {}|사망 {}|chết {}
主堡|主堡|Castle|ปราสาท|성|Lâu đài
账目与名牌|帳目與名牌|Accounts and nameplate|บัญชีและป้ายชื่อ|계정 내역과 이름표|Tài khoản và bảng tên
昨晚 击杀 {}|昨晚 擊殺 {}|Last night: {} kills|เมื่อคืน: สังหาร {}|어젯밤 처치 {}|Tối qua: hạ {}
公会战报|公會戰報|Guild battle reports|รายงานศึกของกิลด์|길드 전투 보고서|Báo cáo trận của guild
最近死亡与补装|最近死亡與補裝|Recent deaths and regear|การตายล่าสุดและการชดเชย|최근 사망과 재보급|Lần chết gần đây và regear
提交视频、看点评|提交影片、看點評|Submit videos, read reviews|ส่งวิดีโอและดูคำวิจารณ์|영상 제출, 평가 보기|Gửi video, xem nhận xét
拆卡与卡册|拆卡與卡冊|Packs and card album|เปิดซองและอัลบั้ม|카드 뽑기와 앨범|Mở gói và bộ thẻ
公会拍卖|公會拍賣|Guild auction|ประมูลของกิลด์|길드 경매|Đấu giá guild
登记专注、看排行|登記專注、看排行|Log focus, see rankings|บันทึกโฟกัสและดูอันดับ|포커스 등록, 순위 보기|Ghi focus, xem hạng
风球奖励|風球獎勵|Vortex rewards|รางวัล Vortex|Vortex 보상|Thưởng Vortex
找不到这场 MASS。|找不到這場 MASS。|This MASS wasn't found.|ไม่พบ MASS นี้|이 MASS를 찾을 수 없습니다.|Không tìm thấy MASS này.
这场 MASS 已过期或取消，不能再报名。|這場 MASS 已過期或取消，不能再報名。|This MASS has ended or was cancelled. Sign-up is closed.|MASS นี้หมดเวลาหรือถูกยกเลิก สมัครไม่ได้แล้ว|이 MASS는 종료되었거나 취소되어 신청할 수 없습니다.|MASS này đã hết hạn hoặc bị hủy, không thể đăng ký.
这场 MASS 已过期或取消，历史报名由管理员管理。|這場 MASS 已過期或取消，歷史報名由管理員管理。|This MASS has ended or was cancelled. Admins manage past sign-ups.|MASS นี้หมดเวลาหรือถูกยกเลิก ผู้ดูแลจัดการประวัติการสมัคร|종료되었거나 취소된 MASS입니다. 지난 신청은 관리자가 관리합니다.|MASS này đã hết hạn hoặc bị hủy, đăng ký cũ do quản trị viên quản lý.
这场报名已封存，不能再报名或换位置。|這場報名已封存，不能再報名或換位置。|Sign-up is closed. You can't join or move.|ปิดรับสมัครแล้ว สมัครหรือย้ายตำแหน่งไม่ได้|신청이 마감되어 신청하거나 이동할 수 없습니다.|Đăng ký đã khóa, không thể đăng ký hay đổi vị trí.
这场报名已封存，不能再取消。|這場報名已封存，不能再取消。|Sign-up is closed. You can't cancel now.|ปิดรับสมัครแล้ว ยกเลิกไม่ได้|신청이 마감되어 취소할 수 없습니다.|Đăng ký đã khóa, không thể hủy.
岗位不存在。|崗位不存在。|This slot doesn't exist.|ไม่มีตำแหน่งนี้|없는 슬롯입니다.|Vị trí không tồn tại.
这是指挥的位置，已锁定。|這是指揮的位置，已鎖定。|This slot is locked for the caller.|ตำแหน่งนี้ล็อกไว้ให้ผู้บัญชาการ|지휘관 자리로 고정되어 있습니다.|Vị trí này dành cho chỉ huy, đã khóa.
这是炸弹队队长的位置，已锁定。|這是炸彈隊隊長的位置，已鎖定。|This slot is locked for the Bomb Squad captain.|ตำแหน่งนี้ล็อกไว้ให้หัวหน้าทีมระเบิด|폭탄 팀 팀장 자리로 고정되어 있습니다.|Vị trí này dành cho đội trưởng đội bom, đã khóa.
你是本场指挥，位置已由管理员锁定，不能换位置。|你是本場指揮，位置已由管理員鎖定，不能換位置。|You're the caller. An admin locked your slot, so you can't move.|คุณเป็นผู้บัญชาการ ผู้ดูแลล็อกตำแหน่งไว้ ย้ายไม่ได้|지휘관 자리는 관리자가 고정하여 이동할 수 없습니다.|Bạn là chỉ huy, vị trí đã bị khóa nên không thể đổi.
你是炸弹队队长，位置已由管理员锁定，不能换位置。|你是炸彈隊隊長，位置已由管理員鎖定，不能換位置。|You're a Bomb Squad captain. An admin locked your slot, so you can't move.|คุณเป็นหัวหน้าทีมระเบิด ผู้ดูแลล็อกตำแหน่งไว้ ย้ายไม่ได้|폭탄 팀 팀장 자리는 관리자가 고정하여 이동할 수 없습니다.|Bạn là đội trưởng đội bom, vị trí đã bị khóa nên không thể đổi.
你是本场指挥，位置已由管理员锁定，需要管理员取消。|你是本場指揮，位置已由管理員鎖定，需要管理員取消。|You're the caller. Ask an admin to cancel your locked slot.|คุณเป็นผู้บัญชาการ ต้องให้ผู้ดูแลยกเลิกให้|지휘관 자리는 관리자에게 취소를 요청하세요.|Bạn là chỉ huy, cần quản trị viên hủy giúp.
你是炸弹队队长，位置已由管理员锁定，需要管理员取消。|你是炸彈隊隊長，位置已由管理員鎖定，需要管理員取消。|You're a Bomb Squad captain. Ask an admin to cancel your locked slot.|คุณเป็นหัวหน้าทีมระเบิด ต้องให้ผู้ดูแลยกเลิกให้|폭탄 팀 팀장 자리는 관리자에게 취소를 요청하세요.|Bạn là đội trưởng đội bom, cần quản trị viên hủy giúp.
你在这场里没有报名。|你在這場裡沒有報名。|You aren't signed up for this session.|คุณไม่ได้สมัครรอบนี้|이 세션에 신청하지 않았습니다.|Bạn chưa đăng ký trận này.
仅限炸弹队「{}」名单内成员报名，请联系队长或管理员。|僅限炸彈隊「{}」名單內成員報名，請聯絡隊長或管理員。|Only members listed in Bomb Squad "{}" can join. Contact the captain or an admin.|เฉพาะรายชื่อทีมระเบิด "{}" เท่านั้น ติดต่อหัวหน้าหรือผู้ดูแล|폭탄 팀 "{}" 명단의 멤버만 신청할 수 있습니다. 팀장이나 관리자에게 문의하세요.|Chỉ thành viên trong danh sách đội bom "{}" được đăng ký. Hãy liên hệ đội trưởng hoặc quản trị viên.
你的炸弹队本场已开组，请报名自己的炸弹队。|你的炸彈隊本場已開組，請報名自己的炸彈隊。|Your Bomb Squad is open for this session. Please join your own squad.|ทีมระเบิดของคุณเปิดรับในรอบนี้ กรุณาสมัครทีมของคุณ|이번 세션에 본인의 폭탄 팀이 열려 있습니다. 자기 팀에 신청하세요.|Đội bom của bạn đã mở trong trận này, hãy đăng ký đội của mình.
这个位置已经有人了，请选别的位置。|這個位置已經有人了，請選別的位置。|This slot is taken. Please pick another.|ตำแหน่งนี้มีคนแล้ว กรุณาเลือกตำแหน่งอื่น|이미 찬 자리입니다. 다른 자리를 선택하세요.|Vị trí này đã có người, hãy chọn vị trí khác.
这把武器不在这个位置的可选范围里。|這把武器不在這個位置的可選範圍裡。|This weapon isn't allowed in this slot.|อาวุธนี้ใช้ในตำแหน่งนี้ไม่ได้|이 자리에서 선택할 수 없는 무기입니다.|Vũ khí này không dùng được ở vị trí này.
请先登录。|請先登入。|Please log in first.|กรุณาเข้าสู่ระบบก่อน|먼저 로그인해 주세요.|Hãy đăng nhập trước.
请选择要报名的场次。|請選擇要報名的場次。|Please choose a session.|กรุณาเลือกรอบ|신청할 세션을 선택하세요.|Hãy chọn trận muốn đăng ký.
只能同时报名同一晚的多个时间段。|只能同時報名同一晚的多個時間段。|You can only join several sessions on the same night.|สมัครหลายรอบพร้อมกันได้เฉพาะคืนเดียวกัน|같은 날 밤의 세션만 함께 신청할 수 있습니다.|Chỉ đăng ký cùng lúc các trận trong cùng một đêm.
请先登录|請先登入|Please log in|กรุณาเข้าสู่ระบบ|로그인해 주세요|Hãy đăng nhập
登录后回到这一页，会自动进岛。|登入後回到這一頁，會自動進島。|Log in and you'll be taken to the island.|เข้าสู่ระบบแล้วจะเข้าเกาะอัตโนมัติ|로그인하면 자동으로 섬에 들어갑니다.|Đăng nhập xong sẽ tự vào đảo.
去登录|去登入|Log in|เข้าสู่ระบบ|로그인|Đăng nhập
登录已过期|登入已過期|Session expired|เซสชันหมดอายุ|로그인이 만료되었습니다|Phiên đã hết hạn
重新登录后回到这一页，会自动继续。|重新登入後回到這一頁，會自動繼續。|Log in again to continue.|เข้าสู่ระบบอีกครั้งเพื่อดำเนินการต่อ|다시 로그인하면 계속됩니다.|Đăng nhập lại để tiếp tục.
连不上服务器|連不上伺服器|Can't reach the server|เชื่อมต่อเซิร์ฟเวอร์ไม่ได้|서버에 연결할 수 없습니다|Không kết nối được máy chủ
{}。会自动重试，也可以马上再试一次。|{}。會自動重試，也可以馬上再試一次。|{}. It retries automatically, or try again now.|{} ระบบจะลองใหม่เอง หรือกดลองตอนนี้|{}. 자동으로 다시 시도하며, 지금 바로 시도할 수도 있습니다.|{}. Sẽ tự thử lại, hoặc bấm thử ngay.
重试|重試|Retry|ลองอีกครั้ง|다시 시도|Thử lại
网络不通或服务器没有回应|網路不通或伺服器沒有回應|No connection or the server didn't respond|ไม่มีเครือข่ายหรือเซิร์ฟเวอร์ไม่ตอบ|네트워크 오류이거나 서버 응답이 없습니다|Mất mạng hoặc máy chủ không phản hồi
没有收到服务器回应，正在重新核对|沒有收到伺服器回應，正在重新核對|No response from the server, checking again|เซิร์ฟเวอร์ไม่ตอบ กำลังตรวจสอบอีกครั้ง|서버 응답이 없어 다시 확인 중|Máy chủ không phản hồi, đang kiểm tra lại
服务器暂时出错（{}）|伺服器暫時出錯（{}）|Server error ({})|เซิร์ฟเวอร์ขัดข้อง ({})|서버 오류({})|Máy chủ lỗi ({})
没有读到|沒有讀到|Not loaded|โหลดไม่ได้|불러오지 못함|Chưa tải được
{}，正在自动重试|{}，正在自動重試|{}, retrying automatically|{} กำลังลองใหม่อัตโนมัติ|{}, 자동으로 다시 시도 중|{}, đang tự thử lại
名单没有更新：{}，正在重试|名單沒有更新：{}，正在重試|Roster not updated: {}, retrying|รายชื่อยังไม่อัปเดต: {} กำลังลองใหม่|명단이 갱신되지 않음: {}, 다시 시도 중|Danh sách chưa cập nhật: {}, đang thử lại
坦克|坦克|Tank|แทงก์|탱커|Tank
辅助|輔助|Support|สนับสนุน|지원|Support
治疗|治療|Healer|ฮีลเลอร์|힐러|Healer
输出|輸出|DPS|DPS|딜러|DPS
战坐|戰坐|Battle mount|พาหนะสงคราม|전투 탈것|Battle mount
战斗坐骑|戰鬥坐騎|Battle mount|พาหนะสงคราม|전투 탈것|Battle mount
坐骑|坐騎|Mount|พาหนะ|탈것|Thú cưỡi
自由位|自由位|Free slot|ตำแหน่งอิสระ|자유 슬롯|Vị trí tự do
自|自|F|F|F|F
一队|一隊|Team 1|ทีม 1|1팀|Đội 1
二队|二隊|Team 2|ทีม 2|2팀|Đội 2
三队|三隊|Team 3|ทีม 3|3팀|Đội 3
四队|四隊|Team 4|ทีม 4|4팀|Đội 4
尾队|尾隊|Tail team|ทีมท้าย|후미 팀|Đội cuối
特殊位|特殊位|Special slots|ตำแหน่งพิเศษ|특수 슬롯|Vị trí đặc biệt
炸弹队|炸彈隊|Bomb Squad|ทีมระเบิด|폭탄 팀|Đội bom
没有这个位置|沒有這個位置|No such slot|ไม่มีตำแหน่งนี้|없는 슬롯|Không có vị trí này
已封存|已封存|Archived|ปิดแล้ว|보관 완료|Đã khóa
有人了|有人了|Taken|มีคนแล้ว|선점됨|Đã có người
已锁定|已鎖定|Locked|ล็อกแล้ว|잠김|Đã khóa
你已锁定|你已鎖定|You're locked in|คุณถูกล็อก|배정 고정됨|Bạn đã bị khóa
仅限名单|僅限名單|List only|เฉพาะรายชื่อ|명단 전용|Chỉ danh sách
请报炸弹队|請報炸彈隊|Join Bomb Squad|สมัครทีมระเบิด|폭탄 팀 신청|Vào đội bom
这个位置由管理员锁定|這個位置由管理員鎖定|Locked by an admin|ผู้ดูแลล็อกตำแหน่งนี้|관리자가 고정한 슬롯|Quản trị viên đã khóa vị trí này
这场已封存|這場已封存|This session is archived|รอบนี้ปิดแล้ว|이 세션은 보관됨|Trận này đã khóa
点击取消报名|點擊取消報名|Click to cancel sign-up|กดเพื่อยกเลิกการสมัคร|클릭하여 신청 취소|Bấm để hủy đăng ký
第{}场|第{}場|Session {}|รอบ {}|{}차|Trận {}
第{}场 {}|第{}場 {}|Session {} {}|รอบ {} {}|{}차 {}|Trận {} {}
第 {} 场|第 {} 場|Session {}|รอบ {}|{}차|Trận {}
{}场|{}場|S{}|รอบ {}|{}차|T{}
退第{}场|退第{}場|Leave S{}|ออกรอบ {}|{}차 취소|Rời T{}
退{}场|退{}場|Leave S{}|ออกรอบ {}|{}차 취소|Rời T{}
都报|都報|All|ทุกรอบ|모두|Tất cả
都退|都退|Leave all|ออกทั้งหมด|모두 취소|Rời hết
退出|退出|Leave|ออก|취소|Rời
不报|不報|Cancel|ยกเลิก|취소|Thôi
不退|不退|Keep|ไม่ออก|유지|Giữ lại
选择|選擇|Pick|เลือก|선택|Chọn
换到这里|換到這裡|Move here|ย้ายมาที่นี่|여기로 이동|Chuyển tới đây
{} 号位|{} 號位|Slot {}|ตำแหน่ง {}|{}번|Vị trí {}
空位|空位|Open|ว่าง|빈자리|Trống
可换 {} 把|可換 {} 把|{} swaps|เปลี่ยนได้ {} ชิ้น|교체 {}개|đổi được {}
你的主玩武器|你的主玩武器|your main weapon|อาวุธหลักของคุณ|내 주력 무기|vũ khí chính của bạn
你的补位武器|你的補位武器|your backup weapon|อาวุธสำรองของคุณ|내 대체 무기|vũ khí phụ của bạn
{}：点一下只看这把武器的位置|{}：點一下只看這把武器的位置|{}: show only slots for this weapon|{}: ดูเฉพาะตำแหน่งของอาวุธนี้|{}: 이 무기의 슬롯만 보기|{}: chỉ xem vị trí của vũ khí này
我的武器|我的武器|My weapons|อาวุธของฉัน|내 무기|Vũ khí của tôi
还没填写主玩和补位武器|還沒填寫主玩和補位武器|No main or backup weapons set|ยังไม่ได้ตั้งอาวุธหลักและสำรอง|주력·대체 무기를 아직 설정하지 않았습니다|Chưa chọn vũ khí chính và phụ
主玩|主玩|Main|ถนัดหลัก|주력|Chính
补位|補位|Backup|สำรอง|대체|Phụ
在成员站的 MASS 页修改|在成員站的 MASS 頁修改|Edit on the MASS page of the classic site|แก้ไขที่หน้า MASS ของเว็บเดิม|클래식 버전의 MASS 페이지에서 수정|Sửa ở trang MASS của bản cổ điển
修改 ↗|修改 ↗|Edit ↗|แก้ไข ↗|수정 ↗|Sửa ↗
去填写 ↗|去填寫 ↗|Set up ↗|ไปตั้งค่า ↗|설정 ↗|Thiết lập ↗
全部|全部|All|ทั้งหมด|전체|Tất cả
适合我|適合我|For me|เหมาะกับฉัน|내게 맞는|Hợp với tôi
现在没有开放报名的 MASS|現在沒有開放報名的 MASS|No MASS is open for sign-up|ยังไม่มี MASS ที่เปิดรับสมัคร|신청 가능한 MASS가 없습니다|Chưa có MASS nào mở đăng ký
报名表没有读到|報名表沒有讀到|Couldn't load the sign-up sheet|โหลดใบสมัครไม่ได้|신청 명단을 불러오지 못했습니다|Chưa tải được bảng đăng ký
全团总览|全團總覽|Overview|ภาพรวม|전체 보기|Tổng quan
{} 已报名|{} 已報名|{} signed up|สมัครแล้ว {}|{} 신청|{} đã đăng ký
我在这|我在這|I'm here|ฉันอยู่นี่|내 위치|Tôi ở đây
空 {}|空 {}|{} open|ว่าง {}|빈자리 {}|trống {}
已满|已滿|Full|เต็มแล้ว|마감|Đầy
点开看大图|點開看大圖|Click to enlarge|กดเพื่อดูแบบใหญ่|클릭하여 확대|Bấm để phóng to
队长 {}|隊長 {}|Captain {}|หัวหน้า {}|팀장 {}|Đội trưởng {}
← 全部队伍|← 全部隊伍|← All teams|← ทุกทีม|← 모든 팀|← Tất cả đội
{}月{}日 出战名单|{}月{}日 出戰名單|MASS roster {}/{}|รายชื่อ MASS {2}/{1}|{}월 {}일 출전 명단|Danh sách MASS {2}/{1}
今晚出战名单|今晚出戰名單|Tonight's roster|รายชื่อคืนนี้|오늘 밤 출전 명단|Danh sách tối nay
距开组|距開組|Starts in|เริ่มใน|시작까지|Bắt đầu sau
已报名|已報名|Signed up|สมัครแล้ว|신청 완료|Đã đăng ký
第{}场 {} {} 号位 {}|第{}場 {} {} 號位 {}|S{} {} slot {} {}|รอบ {} {} ตำแหน่ง {} {}|{}차 {} {}번 {}|T{} {} vị trí {} {}
第{}场武器|第{}場武器|S{} weapon|อาวุธรอบ {}|{}차 무기|Vũ khí T{}
第{}场请选武器|第{}場請選武器|S{}: pick a weapon|รอบ {}: เลือกอาวุธ|{}차 무기 선택|T{}: chọn vũ khí
武器|武器|Weapon|อาวุธ|무기|Vũ khí
请选武器|請選武器|Pick a weapon|เลือกอาวุธ|무기를 선택하세요|Hãy chọn vũ khí
换武器|換武器|Change weapon|เปลี่ยนอาวุธ|무기 변경|Đổi vũ khí
选武器|選武器|Pick weapon|เลือกอาวุธ|무기 선택|Chọn vũ khí
点同一场的其他空位可以换位|點同一場的其他空位可以換位|Click another open slot to move|กดตำแหน่งว่างอื่นในรอบเดียวกันเพื่อย้าย|같은 차수의 다른 빈자리를 누르면 이동|Bấm vị trí trống khác cùng trận để đổi
点自己的铭牌取消|點自己的銘牌取消|click your nameplate to cancel|กดป้ายชื่อตัวเองเพื่อยกเลิก|내 이름표를 누르면 취소|bấm bảng tên của bạn để hủy
点空位的“选择”即可报名|點空位的「選擇」即可報名|Click "Pick" on an open slot to sign up|กด "เลือก" ที่ตำแหน่งว่างเพื่อสมัคร|빈자리의 "선택"을 누르면 신청됩니다|Bấm "Chọn" ở vị trí trống để đăng ký
可以只报一场，也可以都报|可以只報一場，也可以都報|Join one session or all|สมัครรอบเดียวหรือทุกรอบก็ได้|한 차수만 또는 모두 신청 가능|Đăng ký một trận hoặc tất cả
点队名可放大单队|點隊名可放大單隊|click a team name to enlarge|กดชื่อทีมเพื่อขยาย|팀 이름을 누르면 확대|bấm tên đội để phóng to
只完成了 {} 场：{}|只完成了 {} 場：{}|Only {} session(s) done: {}|สำเร็จเพียง {} รอบ: {}|{}개 차수만 완료: {}|Chỉ xong {} trận: {}
报名成功|報名成功|Signed up|สมัครสำเร็จ|신청되었습니다|Đăng ký thành công
已取消报名|已取消報名|Sign-up cancelled|ยกเลิกการสมัครแล้ว|신청이 취소되었습니다|Đã hủy đăng ký
武器已保存|武器已儲存|Weapon saved|บันทึกอาวุธแล้ว|무기를 저장했습니다|Đã lưu vũ khí
武器目录没有读到，请重试|武器目錄沒有讀到，請重試|Couldn't load the weapon list, please try again|โหลดรายการอาวุธไม่ได้ ลองอีกครั้ง|무기 목록을 불러오지 못했습니다. 다시 시도하세요|Chưa tải được danh sách vũ khí, hãy thử lại
选择你的{}武器|選擇你的{}武器|Pick your {} weapon|เลือกอาวุธ {} ของคุณ|{} 무기 선택|Chọn vũ khí {} của bạn
搜索武器或俗称|搜尋武器或俗稱|Search weapons|ค้นหาอาวุธ|무기 검색|Tìm vũ khí
关闭|關閉|Close|ปิด|닫기|Đóng
没有匹配的武器|沒有符合的武器|No matching weapons|ไม่พบอาวุธ|일치하는 무기가 없습니다|Không có vũ khí phù hợp
骑龙环岛|騎龍環島|Dragon Ride|ขี่มังกรรอบเกาะ|드래곤 비행|Cưỡi rồng
自由飞|自由飛|Fly freely|บินอิสระ|자유 비행|Bay tự do
随处降落|隨處降落|land anywhere|ลงจอดได้ทุกที่|어디든 착륙|đáp mọi nơi
撞上礁石！|撞上礁石！|Hit a rock!|ชนโขดหิน!|바위에 충돌!|Đâm phải đá!
跳过|跳過|Skip|ข้าม|건너뛰기|Bỏ qua
浮空水道|浮空水道|Skyriver|สายน้ำลอยฟ้า|하늘 물길|Dòng sông trên không
悬空绕岛|懸空繞島|aerial loop|ลอยวนรอบเกาะ|섬을 도는 공중 물길|lơ lửng quanh đảo
跃入大海|躍入大海|splash finish|กระโจนลงทะเล|바다로 점프|lao xuống biển
公会排行榜|公會排行榜|Guild Leaderboard|อันดับกิลด์|길드 순위표|Bảng xếp hạng bang
石环|石環|Rings|วงแหวน|고리|Vòng đá
飞跃！|飛躍！|Leap!|กระโจน!|점프!|Bay qua!
快 {} 秒|快 {} 秒|{}s ahead|เร็วกว่า {} วิ|{}초 빠름|Nhanh hơn {} giây
慢 {} 秒|慢 {} 秒|{}s behind|ช้ากว่า {} วิ|{}초 느림|Chậm hơn {} giây
弯道走内侧更近，断流处会自动飞过去|彎道走內側更近，斷流處會自動飛過去|Take bends on the inside; gaps are jumped for you|เข้าโค้งด้านในจะใกล้กว่า ช่วงน้ำขาดจะกระโดดข้ามเอง|커브는 안쪽이 빠르고, 끊긴 곳은 자동으로 뛰어넘습니다|Ôm cua phía trong sẽ gần hơn, chỗ đứt dòng tự bay qua
正在读取排行榜…|正在讀取排行榜…|Loading leaderboard…|กำลังโหลดอันดับ…|순위표 불러오는 중…|Đang tải bảng xếp hạng…
排行榜暂时读不到|排行榜暫時讀不到|Leaderboard unavailable right now|ยังโหลดอันดับไม่ได้|순위표를 불러올 수 없습니다|Chưa tải được bảng xếp hạng
网络不通，成绩没有上传|網路不通，成績沒有上傳|No connection, time not uploaded|เชื่อมต่อไม่ได้ ยังไม่ได้ส่งเวลา|연결 실패, 기록이 전송되지 않음|Mất mạng, chưa gửi được thành tích
这一局没有登记，成绩没有上传|這一局沒有登記，成績沒有上傳|This run was not registered, time not uploaded|รอบนี้ไม่ได้ลงทะเบียน ยังไม่ได้ส่งเวลา|등록되지 않은 판이라 기록이 전송되지 않음|Lượt này chưa đăng ký, chưa gửi thành tích
还没有人完赛，第一名等你来拿|還沒有人完賽，第一名等你來拿|Nobody has finished yet. First place is open|ยังไม่มีใครเข้าเส้นชัย ที่หนึ่งรอคุณอยู่|아직 완주자가 없습니다. 1위에 도전하세요|Chưa ai về đích, hạng nhất đang chờ bạn
共 {} 人完赛|共 {} 人完賽|{} finishers|เข้าเส้นชัย {} คน|완주 {}명|{} người về đích
本机预览，名字是演示数据|本機預覽，名字是示範資料|Local preview, sample names|พรีวิวในเครื่อง ชื่อเป็นข้อมูลตัวอย่าง|로컬 미리보기, 이름은 예시입니다|Bản xem thử, tên chỉ là ví dụ
只有在册成员的成绩能上榜。|只有在冊成員的成績能上榜。|Only current guild members can be ranked.|เฉพาะสมาชิกกิลด์ปัจจุบันเท่านั้นที่ติดอันดับได้|현재 길드원만 순위에 오를 수 있습니다.|Chỉ thành viên hiện tại mới được xếp hạng.
这一局已经失效，成绩没有上传。|這一局已經失效，成績沒有上傳。|This run has expired, time not uploaded.|รอบนี้หมดอายุแล้ว ยังไม่ได้ส่งเวลา|만료된 판이라 기록이 전송되지 않았습니다.|Lượt này đã hết hạn, chưa gửi thành tích.
这个成绩不合理，没有上传。|這個成績不合理，沒有上傳。|That time looks impossible, not uploaded.|เวลานี้ผิดปกติ ไม่ได้ส่ง|비정상적인 기록이라 전송되지 않았습니다.|Thành tích bất thường, không được gửi.
环岛划船赛|環島划船賽|Island Regatta|แข่งพายเรือรอบเกาะ|섬 일주 보트 경주|Đua thuyền quanh đảo
一圈 1.2 公里|一圈 1.2 公里|1.2 km lap|รอบละ 1.2 กม.|한 바퀴 1.2km|Vòng 1,2 km
有加速包|有加速包|speed boosts|มีตัวเร่งความเร็ว|가속 아이템|có tăng tốc
冲浪|衝浪|Surfing|โต้คลื่น|서핑|Lướt sóng
大浪钻管|大浪鑽管|Ride the barrel|ลอดท่อคลื่น|배럴 라이딩|Chui ống sóng
腾空转体|騰空轉體|spin in the air|หมุนตัวกลางอากาศ|공중 회전|xoay người trên không
暂停|暫停|Pause|หยุดชั่วคราว|일시정지|Tạm dừng
继续|繼續|Resume|เล่นต่อ|계속|Tiếp tục
已暂停，按 P 继续|已暫停，按 P 繼續|Paused. Press P to resume|หยุดชั่วคราว กด P เพื่อเล่นต่อ|일시정지됨. P를 눌러 계속|Đã tạm dừng, nhấn P để tiếp tục
骑哪条龙|騎哪條龍|Your dragon|เลือกมังกร|드래곤 선택|Chọn rồng
白金飞龙|白金飛龍|Platinum Wyvern|มังกรแพลทินัม|백금 비룡|Phi long bạch kim
珊瑚幼龙|珊瑚幼龍|Coral Hatchling|ลูกมังกรปะการัง|산호 새끼용|Rồng con san hô
去哪里降落|去哪裡降落|Land at|ลงจอดที่|착륙 장소|Đáp xuống
西沙滩|西沙灘|West Beach|หาดตะวันตก|서쪽 해변|Bãi Tây
东沙滩|東沙灘|East Beach|หาดตะวันออก|동쪽 해변|Bãi Đông
声音 关|聲音 關|Sound off|ปิดเสียง|소리 끔|Tắt tiếng
声音 开|聲音 開|Sound on|เปิดเสียง|소리 켬|Bật tiếng
最好成绩|最好成績|Best|ดีที่สุด|최고 기록|Tốt nhất
最好成绩 {} 分|最好成績 {} 分|Best {} pts|ดีที่สุด {} แต้ม|최고 {}점|Tốt nhất {} điểm
最好成绩 {}，差 {} 秒|最好成績 {}，差 {} 秒|Best {}, {}s behind|ดีที่สุด {} ช้ากว่า {} วิ|최고 기록 {}, {}초 차이|Tốt nhất {}, kém {} giây
最好成绩 {}|最好成績 {}|Best {}|ดีที่สุด {}|최고 기록 {}|Tốt nhất {}
比上次最好快了 {} 秒|比上次最好快了 {} 秒|{}s faster than your best|เร็วกว่าเดิม {} วิ|이전 최고 기록보다 {}초 빠름|Nhanh hơn kỷ lục cũ {} giây
第一次完赛，已记为你的最好成绩|第一次完賽，已記為你的最好成績|First finish, saved as your best|จบครั้งแรก บันทึกเป็นสถิติแล้ว|첫 완주, 최고 기록으로 저장됨|Lần đầu về đích, đã lưu làm kỷ lục
吃到 {} 个加速包|吃到 {} 個加速包|{} boosts collected|เก็บตัวเร่ง {} ชิ้น|가속 아이템 {}개 획득|Nhặt {} tăng tốc
阿浪|阿浪|Alang|อาหลาง|아랑|A Lang
海雀|海雀|Puffin|พัฟฟิน|바다오리|Hải Tước
老船长|老船長|Old Captain|กัปตันเฒ่า|늙은 선장|Lão Thuyền Trưởng
我的最好|我的最好|My best|สถิติของฉัน|내 최고 기록|Kỷ lục của tôi
用时|用時|Time|เวลา|시간|Thời gian
浮门|浮門|Gate|ประตู|게이트|Cổng
名次|名次|Rank|อันดับ|순위|Hạng
或|或|or|หรือ|또는|hoặc
划桨|划槳|row|พาย|노 젓기|chèo
转向|轉向|steer|เลี้ยว|방향 전환|rẽ
减速|減速|slow down|ชะลอ|감속|giảm tốc
碰到闪电就加速，连着吃更久|碰到閃電就加速，連著吃更久|Hit lightning to boost; chain them to last longer|ชนสายฟ้าเพื่อเร่ง เก็บต่อเนื่องได้นานขึ้น|번개에 닿으면 가속, 연속으로 먹으면 더 오래|Chạm tia sét để tăng tốc, ăn liên tiếp sẽ lâu hơn
重新开始|重新開始|restart|เริ่มใหม่|다시 시작|chơi lại
划！|划！|Row!|พาย!|출발!|Chèo!
撞上了！|撞上了！|Crash!|ชนแล้ว!|충돌!|Va chạm!
方向反了|方向反了|Wrong way|ผิดทาง|반대 방향입니다|Sai hướng
错过浮门，回头再过|錯過浮門，回頭再過|Missed the gate, go back|พลาดประตู ย้อนกลับไป|게이트를 놓쳤습니다. 돌아가세요|Lỡ cổng, quay lại
加速 ×{}|加速 ×{}|Boost ×{}|เร่ง ×{}|가속 ×{}|Tăng tốc ×{}
加速！|加速！|Boost!|เร่ง!|가속!|Tăng tốc!
我|我|Me|ฉัน|나|Tôi
{}（电脑）|{}（電腦）|{} (CPU)|{} (คอมพิวเตอร์)|{} (컴퓨터)|{} (máy)
第一名！|第一名！|1st place!|ที่ 1!|1등!|Hạng nhất!
第 {} 名|第 {} 名|Place {}|อันดับ {}|{}등|Hạng {}
还在划|還在划|Still rowing|ยังพายอยู่|경주 중|Đang chèo
再来一局|再來一局|Play again|เล่นอีกครั้ง|한 판 더|Chơi lại
加速中|加速中|Boosting|กำลังเร่ง|가속 중|Đang tăng tốc
船速|船速|Speed|ความเร็ว|속도|Tốc độ
终点 {} 米|終點 {} 米|Finish {} m|เส้นชัย {} ม.|결승선 {}m|Đích {} m
起点 {} 米|起點 {} 米|Start {} m|จุดเริ่ม {} ม.|출발선 {}m|Xuất phát {} m
{} 号门 {} 米|{} 號門 {} 米|Gate {} {} m|ประตู {} {} ม.|{}번 게이트 {}m|Cổng {} {} m
高度|高度|Height|ความสูง|고도|Độ cao
速度|速度|Speed|ความเร็ว|속도|Tốc độ
地面|地面|Ground|พื้น|지면|Mặt đất
米|米|m|ม.|m|m
往上飞、俯冲|往上飛、俯衝|climb, dive|บินขึ้น ดิ่งลง|상승, 급강하|bay lên, bổ nhào
转弯，方向键也行|轉彎，方向鍵也行|turn (arrow keys too)|เลี้ยว (ใช้ลูกศรได้)|회전 (방향키 가능)|rẽ (dùng phím mũi tên cũng được)
空格|空白鍵|Space|Space|Space|Space
冲刺|衝刺|dash|พุ่ง|돌진|lao nhanh
悬停|懸停|hover|ลอยตัว|정지 비행|lơ lửng
就近降落|就近降落|land nearby|ลงจอดใกล้ ๆ|가까운 곳에 착륙|đáp gần đây
翻滚|翻滾|roll|ม้วนตัว|구르기|lộn vòng
喷火|噴火|breathe fire|พ่นไฟ|불 뿜기|phun lửa
滚轮|滾輪|Wheel|ลูกกลิ้ง|휠|Con lăn
远近|遠近|zoom|ซูม|확대/축소|thu phóng
拖动鼠标|拖動滑鼠|Drag|ลากเมาส์|드래그|Kéo chuột
看四周|看四周|look around|มองรอบ ๆ|둘러보기|nhìn quanh
往前走、后退|往前走、後退|walk, back up|เดินหน้า ถอยหลัง|전진, 후진|đi tới, lùi
转身|轉身|turn|หันตัว|방향 전환|xoay người
起飞|起飛|take off|บินขึ้น|이륙|cất cánh
已经在这里了|已經在這裡了|You're already here|อยู่ที่นี่แล้ว|이미 여기에 있습니다|Bạn đang ở đây rồi
附近没有能落脚的平地|附近沒有能落腳的平地|No flat ground nearby|ไม่มีที่ราบให้ลงจอดแถวนี้|근처에 착륙할 평지가 없습니다|Gần đây không có chỗ bằng để đáp
降落点|降落點|Landing spot|จุดลงจอด|착륙 지점|Điểm đáp
飞得太远了，掉头回岛|飛得太遠了，掉頭回島|Too far out, turning back|ไกลเกินไป กำลังกลับเกาะ|너무 멀리 왔습니다. 섬으로 돌아갑니다|Bay quá xa, đang quay lại đảo
按 E 进去|按 E 進去|Press E to enter|กด E เพื่อเข้า|E를 눌러 들어가기|Nhấn E để vào
到了，{}|到了，{}|Arrived: {}|ถึงแล้ว: {}|도착: {}|Đã tới: {}
前面过不去，换个方向或按空格起飞|前面過不去，換個方向或按空白鍵起飛|Blocked. Turn, or press Space to take off|ไปต่อไม่ได้ เลี้ยวหรือกด Space เพื่อบิน|막혔습니다. 방향을 바꾸거나 Space로 이륙하세요|Bị chặn. Đổi hướng hoặc nhấn Space để bay
{} {} 米|{} {} 米|{} {} m|{} {} ม.|{} {}m|{} {} m
正在准备，马上好…|正在準備，馬上好…|Getting ready…|กำลังเตรียม…|준비 중…|Đang chuẩn bị…
没有加载成功，点一下重试|沒有載入成功，點一下重試|Didn't load, click to retry|โหลดไม่สำเร็จ กดเพื่อลองใหม่|불러오지 못했습니다. 눌러서 다시 시도|Chưa tải được, bấm để thử lại
得分|得分|Score|คะแนน|점수|Điểm
连击|連擊|Combo|คอมโบ|콤보|Liên hoàn
机会|機會|Lives|โอกาส|기회|Lượt
转弯，拐得越急水花越大|轉彎，拐得越急水花越大|turn; sharper turns throw more spray|เลี้ยว ยิ่งหักแรงน้ำยิ่งกระเซ็น|회전, 급할수록 물보라가 커짐|rẽ, càng gắt nước bắn càng nhiều
加速，冲上浪顶会飞出去|加速，衝上浪頂會飛出去|speed up; launch off the lip|เร่ง พุ่งขึ้นยอดคลื่นจะลอยตัว|가속, 파도 꼭대기에서 도약|tăng tốc, lên đỉnh sóng sẽ bay ra
减速，等卷浪追上来钻进水管|減速，等捲浪追上來鑽進水管|slow down to let the barrel catch you|ชะลอให้ท่อคลื่นไล่ทัน|감속해 배럴이 따라오게 하기|giảm tốc để ống sóng đuổi kịp
空中松开再按：|空中鬆開再按：|In the air, release and press:|กลางอากาศ ปล่อยแล้วกดใหม่:|공중에서 뗐다가 다시 누르기:|Trên không, thả rồi nhấn lại:
转体|轉體|spin|หมุนตัว|스핀|xoay
空翻|空翻|flip|ตีลังกา|플립|lộn
起跳，空中按住抓板|起跳，空中按住抓板|jump; hold in the air to grab|กระโดด กดค้างกลางอากาศเพื่อจับบอร์ด|점프, 공중에서 누르면 그랩|nhảy, giữ trên không để nắm ván
镜头远近|鏡頭遠近|camera distance|ระยะกล้อง|카메라 거리|khoảng cách camera
在水管里|在水管裡|In the barrel|อยู่ในท่อ|배럴 안|Trong ống
{} 秒|{} 秒|{} s|{} วิ|{}초|{} giây
{} 米|{} 米|{} m|{} ม.|{}m|{} m
新纪录！|新紀錄！|New record!|สถิติใหม่!|신기록!|Kỷ lục mới!
这一局结束|這一局結束|Run over|จบรอบ|이번 판 종료|Kết thúc lượt
最长管浪|最長管浪|Longest barrel|ท่อยาวสุด|최장 배럴|Ống dài nhất
最高腾空|最高騰空|Highest air|ลอยสูงสุด|최고 점프|Bay cao nhất
最高时速|最高時速|Top speed|ความเร็วสูงสุด|최고 속도|Tốc độ cao nhất
还剩 {} 次|還剩 {} 次|{} left|เหลือ {} ครั้ง|{}번 남음|còn {} lượt
没翻正，拍在水上了|沒翻正，拍在水上了|Bad landing|ลงผิดท่า|착지 실패|Đáp hỏng
{} 连{}|{} 連{}|{}x {}|{}x {}|{}연속 {}|{}x {}
前空翻|前空翻|Front flip|ตีลังกาหน้า|프론트 플립|Lộn trước
后空翻|後空翻|Backflip|ตีลังกาหลัง|백플립|Lộn sau
抓板|抓板|Grab|จับบอร์ด|그랩|Nắm ván
腾空 {} 米|騰空 {} 米|Air {} m|ลอย {} ม.|점프 {}m|Bay {} m
冲太高，被浪唇拍下来了|衝太高，被浪唇拍下來了|Too high, the lip knocked you down|สูงเกินไป โดนยอดคลื่นตบ|너무 높아 파도에 맞았습니다|Lên quá cao, bị sóng đánh xuống
被白浪卷走了|被白浪捲走了|Swept away by whitewater|โดนฟองคลื่นพัดไป|흰 파도에 휩쓸렸습니다|Bị sóng bạc cuốn đi
管浪 {} 秒|管浪 {} 秒|Barrel {} s|ท่อคลื่น {} วิ|배럴 {}초|Ống sóng {} giây
浪壁急转|浪壁急轉|Snap|หักเลี้ยวบนหน้าคลื่น|스냅|Rẽ gắt trên sóng`;
const COL={'zh-TW':1,en:2,th:3,ko:4,vi:5},LANGS={'zh-CN':'简体中文','zh-TW':'繁體中文',en:'English',th:'ไทย',ko:'한국어',vi:'Tiếng Việt'},CJK=/[\u4e00-\u9fff]/,KEY='guildkit-demo-language';
const EX=new Map,PT=[];for(const l of DICT.split('\n')){const a=l.split('|');if(a[0].includes('{}'))PT.push([new RegExp('^'+a[0].split('{}').map(s=>s.replace(/[.*+?^$()|[\]\\]/g,'\\$&')).join('(.+?)')+'$'),a]);else EX.set(a[0],a)}
PT.sort((x,y)=>y[1][0].replace(/\{\}/g,'').length-x[1][0].replace(/\{\}/g,'').length);      // 固定字越多越具体，先匹配
let cur='zh-CN';const miss=new Set;
const pick=()=>{try{const v=localStorage.getItem(KEY);if(LANGS[v])return v}catch{}const n=(navigator.language||'').toLowerCase();return/^zh-(tw|hk|mo)|hant/.test(n)?'zh-TW':['th','ko','vi','en'].find(k=>n.startsWith(k))||'zh-CN'};
// 译不出来返回 null，由调用方决定留原文
function T1(s){const c=COL[cur],a=EX.get(s);if(a)return a[c];const ar=/^([◀▶]\s*)?(.*?)(\s*[◀▶])?$/.exec(s);if(ar&&(ar[1]||ar[3])){const y=T1(ar[2]);return y===null?null:(ar[1]||'')+y+(ar[3]||'')}
 for(const p of[' ｜ ',' · ',' + '])if(s.includes(p)){let ok=0;const r=s.split(p).map(x=>{if(!CJK.test(x))return x;const y=T1(x.trim());if(y===null)return x;ok=1;return y}).join(p);return ok?r:null}
 for(const[re,a]of PT){const m=re.exec(s);if(m){let i=0;return a[c].replace(/\{(\d?)\}/g,(_,n)=>{const v=m[n?+n:++i];return CJK.test(v)?T1(v)??v:v})}}
 return null}
function T(s){if(cur==='zh-CN'||!CJK.test(s))return s;const m=/^(\s*)([\s\S]*?)(\s*)$/.exec(s),r=T1(m[2]);if(r===null){miss.add(m[2]);return s}return m[1]+r+m[3]}
// 服务器给的报错走成员站同一份词典（locales.js 的 mtr 认全局 lang）
// 译不全就整句留原文，不要半句中文半句外文
const srv=s=>{const r=T(s);if(cur==='zh-CN'||r!==s||!CJK.test(s))return r;const m=/^([^：]{1,40})：(.+)$/.exec(s.trim());if(m){const y=T1(m[2]);if(y!==null)return m[1]+': '+y}if(typeof window.mtr==='function')try{const y=window.mtr(s);if(cur==='zh-TW'||!CJK.test(y))return y}catch{}return s};
const seen=new WeakMap,SKIP='.slot-id,#hdName,#hdLang,script,style,[data-raw]',ATT=['title','aria-label','placeholder'];
const conv=(o,k,v,f)=>{let m=seen.get(o);const st=m&&m[k],src=st&&v===st[1]?st[0]:v;if(!CJK.test(src))return v;const out=f(src);if(!m)seen.set(o,m={});m[k]=[src,out];return out};
const text=n=>{const p=n.parentElement;if(!p||!n.nodeValue||p.closest(SKIP))return;const v=n.nodeValue,o=conv(n,'t',v,p.closest('#pgtoast,.mer,#liveGate')?srv:T);if(o!==v)n.nodeValue=o};
const attr=e=>{if(e.closest('#hdLang'))return;for(const k of ATT){const v=e.getAttribute(k);if(v){const o=conv(e,k,v,T);if(o!==v)e.setAttribute(k,o)}}};
const walk=r=>{if(r.nodeType===3)return text(r);if(r.nodeType!==1)return;attr(r);const w=document.createTreeWalker(r,5);while(w.nextNode()){const n=w.currentNode;n.nodeType===3?text(n):attr(n)}};
const lang=()=>cur;
function setLang(c){if(!LANGS[c])return;cur=c;window.lang=c;document.documentElement.lang=c;try{localStorage.setItem(KEY,c)}catch{}miss.clear();walk(document.body);document.title=T('⟦guild⟧公会岛');dispatchEvent(new CustomEvent('isle:lang',{detail:c}))}

new MutationObserver(L=>{if(cur==='zh-CN')return;for(const m of L){if(m.type==='characterData')text(m.target);else if(m.type==='attributes')attr(m.target);else for(const n of m.addedNodes)walk(n)}}).observe(document.body,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:ATT});
setLang(pick());globalThis.__i18n={T,setLang,miss,get lang(){return cur}};

return{T,lang,setLang,LANGS}})();
const Q=new URLSearchParams(location.search),SNAP=Q.has('snap');
const cl=(v,a,b)=>Math.min(b,Math.max(a,v)),$=id=>document.getElementById(id);
const SITES=[['me','我的'],['mass','MASS营地'],['battles','战报'],['regear','补装'],['review','复盘大厅'],['cards','战卡'],['auction','拍卖'],['focus','捐精'],['reward','风球']].map(([id,n])=>({id,n})),byId=Object.fromEntries(SITES.map(s=>[s.id,s]));
// 武器图标先用本机小图，没有的（防具等）再向官方图标站要
globalThis.icErr=e=>{const id=e.dataset.i;if(id){e.dataset.i='';e.src='https://render.albiononline.com/v1/item/'+encodeURIComponent(id)+'.png?size=64'}else e.style.visibility='hidden'};
const icImg=(id,c)=>`<img class="${c}" src="https://render.albiononline.com/v1/item/${encodeURIComponent(id)}.png?size=64" data-i="" alt="" loading="lazy" onerror="icErr(this)">`;
let focus=null;const board=$('board');
/*LIVE-BEGIN 正式模式：在成员站 /island/ 下打开时读成员站真实接口。报名在天空 HUD 里直接提交，其余页面内嵌原版成员站，由原版自己提交（2026-12-22 接通） */
const LIVE=/^\/island(\/|$)/.test(location.pathname),LV={};
// 读取 12 秒没回应算失败（官方死亡接口慢，放宽到 60 秒）；提交给 25 秒
const API=async(p,data,ms)=>{const post=data!==undefined,ac=new AbortController(),tm=setTimeout(()=>ac.abort(),ms||(post?25000:p==='regear'?60000:12000));let r=null,j=null;
 const q=!post&&window.__pre&&window.__pre[p];if(q)delete window.__pre[p];
 try{if(q)r=await Promise.race([q,new Promise((_,no)=>ac.signal.addEventListener('abort',no,{once:true}))]).catch(()=>null);if(!r)r=await fetch('/api/'+p,{method:post?'POST':'GET',headers:post?{'Content-Type':'application/json'}:{},body:post?JSON.stringify(data):undefined,cache:'no-store',credentials:'same-origin',signal:ac.signal});try{j=await r.json()}catch{}}catch{const e=new Error(post?'没有收到服务器回应，正在重新核对':'网络不通或服务器没有回应');e.net=1;throw e}finally{clearTimeout(tm)}
 if(r.status===401)LV.expired?.();if(!r.ok||!j||j.error){const e=new Error((j&&j.error)||('服务器暂时出错（'+r.status+'）'));e.status=r.status;throw e}return j};
if(LIVE){
 document.head.insertAdjacentHTML('beforeend',`<style>#liveGate{position:fixed;inset:0;z-index:99;display:grid;place-items:center;background:rgba(17,34,52,.55);font:15px system-ui,"Microsoft YaHei"}#liveGate>div{background:#fdf6e6;color:#14263a;border-radius:6px;padding:26px 34px;text-align:center;max-width:420px}#liveGate h3{margin:0 0 10px;font-size:22px}#liveGate a{display:inline-block;margin-top:12px;padding:10px 22px;border-radius:4px;background:#c8313a;color:#fff;font-weight:800;text-decoration:none}#liveGate button{margin-top:12px;padding:10px 22px;border:0;border-radius:4px;background:#c8313a;color:#fff;font:800 15px system-ui,"Microsoft YaHei";cursor:pointer}#liveGate p{margin:0;line-height:1.7}</style>`);
 const gate=(t,h)=>{document.getElementById('liveGate')?.remove();document.body.insertAdjacentHTML('beforeend',`<div id="liveGate" role="alertdialog" aria-label="${t}"><div><h3>${t}</h3>${h}</div></div>`)};
 // 去新标签页登录，回到这一页时自动认出来并刷新
 const back=()=>{const f=()=>{if(!document.hidden)API('session').then(x=>{if(x.logged)location.reload()}).catch(()=>{})};document.addEventListener('visibilitychange',f);addEventListener('focus',f)};
 globalThis.__verIsle=()=>{try{localStorage.getItem('guildkit-ver')||localStorage.setItem('guildkit-ver','island')}catch{}};      // 从岛去登录的，登录后直接回岛
 const LOGIN='<a href="/" onclick="__verIsle()">去登录</a>';
 LV.expired=()=>{if(LV.gone)return;LV.gone=1;gate('登录已过期','<p>重新登录后回到这一页，会自动继续。</p>'+LOGIN);back()};
 let ses=null;for(let k=0;;k++){try{ses=await API('session');break}catch(e){gate('连不上服务器','<p>'+e.message+'。会自动重试，也可以马上再试一次。</p><button type="button" data-rt>重试</button>');await new Promise(ok=>{const t=setTimeout(ok,6000);document.querySelector('[data-rt]').onclick=()=>{clearTimeout(t);ok()}})}}document.getElementById('liveGate')?.remove();
 if(!ses||!ses.logged){LV.gone=1;gate('请先登录','<p>登录后回到这一页，会自动进岛。</p>'+LOGIN);back();await new Promise(()=>{})}
 // 从没选过语言的成员：原版页面会一直停在选语言，内嵌页打不开。在这里先选好再进岛
 if(ses.viewer&&!ses.viewer.lang){document.head.insertAdjacentHTML('beforeend','<style>#liveGate .lg{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:16px}#liveGate .lg button{margin:0}#liveGate .lg button:disabled{opacity:.5}</style>');
  gate('选择语言',`<p id="lgMsg" role="status">${lang().startsWith('zh')?'Choose your language':''}</p><div class="lg">${Object.entries(LANGS).map(([k,n])=>`<button type="button" lang="${k}" data-lg="${k}">${n}</button>`).join('')}</div>`);
  const box=document.querySelector('#liveGate .lg'),bs=[...box.children];(bs.find(b=>b.dataset.lg===lang())||bs[0]).focus();
  await new Promise(ok=>{box.onclick=async e=>{const b=e.target.closest('[data-lg]');if(!b)return;const c=b.dataset.lg;setLang(c);bs.forEach(x=>x.disabled=true);try{await API('language',{lang:c});ses.viewer.lang=c;document.getElementById('liveGate').remove();ok()}catch(x){if(LV.gone)return;bs.forEach(y=>y.disabled=false);$('lgMsg').textContent=T('语言没有保存成功，请重试');b.focus()}}})}
 LV.name=(ses.viewer&&ses.viewer.name)||'';if(ses.viewer&&ses.viewer.lang&&ses.viewer.lang!==lang())setLang(ses.viewer.lang);
 const T0=['mass-weapons','mass','card-styles','summary','coin','guild-battles?grouping=saved','cards','honors'];
 const R=await Promise.all(T0.map(p=>API(p).catch(e=>({__err:e.message}))));LV.err=T0.filter((p,i)=>R[i]&&R[i].__err).map((p,i)=>p);if(/没开放/.test((R[T0.indexOf('cards')]||{}).__err||''))document.head.insertAdjacentHTML('beforeend','<style>[data-go=cards]{display:none!important}</style>');
 const bal=null,gbc=null,auc=null,raf=null,foc=null,rew=null,watch=null;const [mwp,mass,sty,sum,coin,gbs,cards,hon]=R.map(x=>x&&x.__err?null:x);
 // 各场都读到才算一次完整的名单；有一场没读到就整体报错，不拿半份数据顶替
 LV.acts=async m=>{const L=[];if(m&&m.active){L.push(m.active);for(const x of m.active.mates||[]){if(x.id===m.active.id)continue;const r=await API('mass?id='+encodeURIComponent(x.id));if(r&&r.active&&r.active.id===x.id)L.push(r.active)}}return L.sort((a,b)=>(a.slot||0)-(b.slot||0))};
 LV.rev=null;LV.massErr=mass?'':(R[1]&&R[1].__err)||'没有读到';let acts=[];try{acts=await LV.acts(mass);if(mass)LV.rev=mass.revision||null}catch(e){LV.massErr=e.message}
 await new Promise(ok=>{if(window.ITEM_NAMES)return ok();const s=document.createElement('script');s.src='../locales.js?v=member-i18n-3-vi2-aw2-wd1-i18n2-cm1-dw1';s.onload=ok;s.onerror=ok;document.head.appendChild(s)});
 const ROLEN={ROLE_LOOTER:'Looter'},IN=id=>{if(ROLEN[id])return ROLEN[id];const N=window.ITEM_NAMES||{},b=String(id||'').split('@')[0].replace(/^T\d+_/,'');return N[b]?N[b][{'zh-CN':0,'zh-TW':1,ko:3}[lang()]??2]||N[b][0]:/MOUNT/.test(id)?'战斗坐骑':undefined};
 LV.MP={me:LV.name,acts:acts,styles:(sty&&sty.styles)||{},names:new Proxy({},{get:(_,k)=>typeof k==='string'?IN(k):undefined})};
 LV.PV={me:{name:LV.name},account:sum&&coin?{coin:sum.coin,coin_totals:null,total:coin.total,rows:coin.rows||[],balances:(bal||[]).slice(0,40)}:null,battles:gbs,cards,auction:auc,raffle:raf,focus:foc,reward:rew};
 LV.PVA=cards?{me:{name:LV.name},cards}:null;
 LV.WP={report_saved:gbs,report_current:gbc,details:{},combined:null,watch:((watch&&watch.guilds)||[]).map(g=>({...g,details:{}}))};
 const fm=n=>{n=+n||0;const a=Math.abs(n);return(n<0?'-':'')+(a>=1e9?+(a/1e9).toFixed(2)+'b':a>=1e6?+(a/1e6).toFixed(1)+'m':a>=1e3?Math.round(a/1e3)+'k':a)};
 const A0=LV.MP.acts[0],mine=LV.MP.acts.some(a=>a.rows.some(r=>r.member&&r.member.toLowerCase()===LV.name.toLowerCase())),fill=a=>a?`${a.rows.filter(r=>r.member).length}/${a.rows.length}`:'',hm=a=>a?String(a.start).slice(11,16):'';
 LV.labels=S=>{const L={mass:A0?`${String(A0.start).slice(5,10)} ${hm(A0)} · ${fill(A0)}`:'暂无开放的 MASS',me:sum?'⟦coin⟧ '+fm(sum.coin):'我的账目',battles:gbs&&gbs.battles&&gbs.battles[0]?`最近 击杀 ${gbs.battles[0].kills} · 死亡 ${gbs.battles[0].deaths}`:'公会战报',regear:'最近死亡与补装',cards:cards?'抽卡券 '+(cards.tickets||0):'战卡',auction:'公会拍卖',focus:'本周捐精',reward:'风球奖励'};for(const s of S)if(L[s.id])s.live=L[s.id]};
 LV.quests=()=>[['mass','⚑',A0?(mine?'这场 MASS 已报名':'这场 MASS 还没报名'):'暂无开放的 MASS',A0?`${String(A0.start).slice(5,10)} ${hm(A0)} · ${fill(A0)}`:'',''],['regear','⚒','补装','看最近死亡和申请进度',''],['cards','✦',cards?`${cards.tickets||0} 张抽卡券`:'战卡',cards?'⟦coin⟧ '+fm(cards.coin):'','']];
 LV.rgP=API('regear');LV.rgDone=0;
 LV.loadRg=()=>{LV.rgP=API('regear');return LV.rgP};
 LV.rgMap=b=>(b&&b.deaths||[]).map(e=>{const st=!e.state?(e.can_claim?'none':'old'):e.state==='rejected'?(e.withdrawn?'withdrawn':'rejected'):e.state,dt=e.detail||{};return{id:String(e.event),ev:e.event,at:e.stamp,killer:e.killer,guild:e.killer_guild,ip:e.ip,fame:dt.fame||0,st,gear:(dt.victim_items||e.items||[]).map(i=>[i.label,i.type]),kgear:(dt.killer_items||[]).map(i=>i.type),bag:(dt.inventory||[]).length}});
 LV.unread=hon&&hon.unread||0;LV.MW=mwp;
}
/*LIVE-END*/
const MP=LIVE?LV.MP:await fetch('sand_assets/mass_preview.json').then(r=>r.ok?r.json():null).catch(()=>null);
const ROLE={tank:['坦克','#3b82f6'],support:['辅助','#a855f7'],healer:['治疗','#22a55e'],dps:['输出','#ef4444'],battle_mount:['战坐','#14a89a'],looter:['Looter','#e09a16']},TN={one:'一队',two:'二队','team-2':'二队','team-3':'三队','team-4':'四队',tail:'尾队',special:'特殊位'};
const E=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),ME_NAME=MP?.me||'成员',isMe=n=>!!n&&n.toLowerCase()===ME_NAME.toLowerCase();
const mkS=a=>{const order=[],G={};for(const r of a.rows||[]){if(!G[r.team]){const bm=(a.bombs||[]).find(b=>b.id===r.team);G[r.team]={id:r.team,bomb:!!r.bomb,label:bm?'炸弹队 · '+bm.name:(TN[r.team]||r.team),captain:bm?.captain||'',rows:[]};order.push(r.team)}G[r.team].rows.push(r)}order.sort((x,y)=>(G[x].bomb-G[y].bomb)||((x==='special')-(y==='special')));return{id:a.id,open:a.open!==false,teams:a.signupTeams||null,start:a.start,groups:order.map(k=>G[k]),rows:a.rows||[]}};
const SES=(MP?MP.acts:[]).map(mkS);
const freeR=id=>/^FREE_(TANK|HEALER|SUPPORT|DPS)$/.exec(String(id||''))?.[1].toLowerCase()||'';
const WN=id=>id==='ROLE_LOOTER'?'Looter':freeR(id)?'自由位 · '+ROLE[freeR(id)][0]:(MP?.names?.[id])||id,STY=n=>{const v=MP?.styles?.[String(n).toLowerCase()]?.s||'';return v==='bubble'?'':v};
const icon=id=>freeR(id)?'<span class="wi none">自</span>':!id||id.startsWith('ROLE_')?`<span class="wi none">L</span>`:icImg(id,'wi');
let curS=0,curT='all',pending=null,pendLv=null,busy=false;const hhmm=x=>String(x).slice(11,16),myRow=i=>SES[i]?.rows.find(r=>isMe(r.member)),filled=()=>SES[curS].rows.filter(r=>r.member).length;
// 能不能报：和成员站、后端同一套规则（封存、指挥和队长锁定、炸弹队名单）
const why=(i,key)=>{const a=SES[i],r=a?.rows.find(x=>x.key===key);if(!r)return'没有这个位置';if(!a.open)return'已封存';if(r.member)return'有人了';if(r.locked)return'已锁定';if(a.rows.some(x=>x.locked&&isMe(x.member)))return'你已锁定';if(a.teams&&!a.teams.includes(r.team))return r.bomb?'仅限名单':'请报炸弹队';return''},canTake=(i,key)=>!why(i,key);
const plate=(r,me)=>`<b class="slot-id${me?' my-id':''}" ${me?'data-leave title="点击取消报名"':''} style="--sc:#c9a14a"><span class="slot-name jns${STY(r.member)?' ns-'+STY(r.member):''}">${E(r.member)}</span></b>`;
const takeBtn=r=>{if(pending===r.key){const free=SES.map(x=>!x.rows.find(q=>q.key===r.key)?.member);return `<span class="pick">${SES.map((x,i)=>free[i]?`<button data-join="${i}">第${i+1}场</button>`:'').join('')}${free.every(Boolean)&&SES.length>1?'<button data-join="all">都报</button>':''}<button data-join="x">✕</button></span>`}return `<button class="take" data-take="${E(r.key)}">${myRow(curS)?'换到这里':'选择'}</button>`};
const posHTML=(r,ov)=>{const[rn,sc]=ROLE[r.role]||['','#999'],me=isMe(r.member),w=r.pick||r.equipment;if(ov&&pending===r.key)return `<div class="pos free" style="--sc:${sc}" data-key="${E(r.key)}" title="${E(WN(w))} · ${rn}"><i>${r.index+1}</i>${icon(w)}${takeBtn(r)}</div>`;return `<div class="pos${me?' mine':''}${r.member?'':' free'}" style="--sc:${sc}" data-key="${E(r.key)}" title="${r.index+1} 号位 · ${E(WN(w))} · ${rn}"><i>${r.index+1}</i>${icon(w)}<span class="wp">${E(WN(w))}<small>${rn}${r.alts?.length?` · 可换 ${r.alts.length} 把`:''}</small></span>${r.member?plate(r,me):takeBtn(r)}</div>`};
const tileHTML=r=>{const me=isMe(r.member),[rn,sc]=ROLE[r.role]||['','#999'];return `<button class="tile${me?' mine':r.member?' used':' free'}" style="--sc:${sc}" data-goto="${E(r.team)}" data-k="${E(r.key)}" title="${r.index+1} 号位 · ${E(WN(r.pick||r.equipment))} · ${rn}${r.member?' · '+E(r.member):' · 空位'}">${icon(r.pick||r.equipment)}</button>`};
// 我的 MASS 武器（主玩 / 可补位）：放在顶栏，名单里能打的位置标出来；筛选只调暗，不挪位置
let MW=LIVE?LV.MW:{main:['T8_MAIN_MACE','T8_2H_HAMMER'],fill:['T8_2H_HOLYSTAFF_HELL']};const wk=id=>/^(ROLE_)?BATTLE_MOUNT$/.test(id)?'MOUNT':String(id||'').split('@')[0].replace(/^T\d+_/,'');let MWM,MWF;const mwSet=()=>{MWM=new Set((MW?.main||[]).map(wk));MWF=new Set((MW?.fill||[]).map(wk))};mwSet();
const rk=r=>[r.role==='battle_mount'?'MOUNT':wk(r.equipment),...(r.alts||[]).map(wk)],fit1=r=>{const a=rk(r);return a.some(x=>MWM.has(x))?1:a.some(x=>MWF.has(x))?2:0};
let flt='';const hit=(r,free)=>!flt||(flt==='free'?free:flt==='my'?free&&fit1(r)>0:flt.startsWith('w:')?rk(r).includes(flt.slice(2)):r.role===flt);
const fbar=()=>{const n={},free=k=>SES.some((x,i)=>canTake(i,k)),seen=new Set();let nf=0,nm=0;for(const x of SES)for(const r of x.rows){if(seen.has(r.key))continue;seen.add(r.key);if(free(r.key)){nf++;n[r.role]=(n[r.role]||0)+1;if(fit1(r))nm++}}
 const b=(k,t,c,cls='')=>`<button data-f="${k}" class="${flt===k?'on ':''}${cls}">${t}${c==null?'':`<u>${c}</u>`}</button>`,wb=(id,i,m)=>`<button data-f="w:${wk(id)}" class="wp1${flt==='w:'+wk(id)?' on':''}" title="${E(WN(id))}：点一下只看这把武器的位置">${m?`<i>${i+1}</i>`:''}${wk(id)==='MOUNT'?'<span class="wi none">坐骑</span>':icon(id)}</button>`,has=MWM.size+MWF.size;
 return `<div class="mybar"><div class="myw"><span>我的武器</span>${!MW?'<em>没有读到</em>':!has?'<em>还没填写主玩和补位武器</em>':(MWM.size?`<small class="m1">主玩</small>${MW.main.map((x,i)=>wb(x,i,1)).join('')}`:'')+(MWF.size?`<small class="m2">补位</small>${MW.fill.map((x,i)=>wb(x,i,0)).join('')}`:'')}<a href="/#mass" target="_blank" rel="noopener" title="在成员站的 MASS 页修改">${has?'修改':'去填写'} ↗</a></div><nav>${b('','全部')}${b('free','空位',nf)}${has?b('my','适合我',nm,'my'):''}${Object.keys(ROLE).filter(k=>SES.some(x=>x.rows.some(r=>r.role===k))).map(k=>`<button data-f="${k}" class="${flt===k?'on':''}" style="--sc:${ROLE[k][1]}"><s></s>${ROLE[k][0]}<u>${n[k]||0}</u></button>`).join('')}</nav></div>`};
function renderBoard(){if(!SES.length){board.innerHTML=`<header><div class="ttl"><h3>${LIVE&&!LV.massErr?'现在没有开放报名的 MASS':'报名表没有读到'}</h3>${LIVE&&LV.massErr?`<p class="mer">${E(LV.massErr)}，正在自动重试</p>`:''}</div></header>`;$('rally').innerHTML='';return}const S0=SES[curS],total=S0.rows.length,n=filled();
 const rail=`<button class="rt${curT==='all'?' on':''}" data-tab="all"><b>全团总览</b><small>${n}/${total} 已报名</small></button>`+S0.groups.map(g=>{const f=g.rows.filter(r=>r.member).length,me=g.rows.some(r=>isMe(r.member));return `<button class="rt${curT===g.id?' on':''}${g.bomb?' bomb':''}" data-tab="${E(g.id)}"><b>${E(g.label)}${me?'<u>我在这</u>':''}</b><small>${f}/${g.rows.length}${g.rows.length-f?` · 空 ${g.rows.length-f}`:' · 已满'}</small><i class="bar"><u style="width:${f/g.rows.length*100}%"></u></i></button>`}).join('');
 const NS=SES.length,RM=SES.map(x=>new Map(x.rows.map(r=>[r.key,r]))),GS=[];for(const x of SES)for(const g of x.groups)if(!GS.some(q=>q.id===g.id))GS.push(g);
 const tag1=(r,i,sp)=>{const m=isMe(r.member),lk=r.locked||!SES[i].open;return `<b class="slot-id${sp?' sp':''}${m?' my-id':''}${!sp&&r.member.length>12?' ln':''}" ${m?lk?`title="${r.locked?'这个位置由管理员锁定':'这场已封存'}"`:`data-lvm="${E(r.key)}" role="button" title="点击取消报名"`:''} style="--sc:#c9a14a"><span class="slot-name jns${STY(r.member)?' ns-'+STY(r.member):''}">${E(r.member)}</span></b>`};
 const cell=(r,i)=>!r?'<span class="na">—</span>':r.member?isMe(r.member)&&pendLv===r.key&&SES[i].open&&!r.locked?`<span class="pick lv"><button data-lv="${i}">退出</button><button data-x aria-label="不退">✕</button></span>`:tag1(r,i):canTake(i,r.key)?`<button class="take" data-j="${i}" data-key="${E(r.key)}">选择</button>`:`<span class="na" title="${why(i,r.key)}">${why(i,r.key)}</span>`;
 const row2=r0=>{const rs=RM.map(m=>m.get(r0.key)),[rn,sc]=ROLE[r0.role]||['','#999'],w=r0.pick||r0.equipment,me=rs.some(r=>r&&isMe(r.member)),free=rs.some((r,i)=>r&&canTake(i,r.key)),K=E(r0.key),allFree=NS>1&&rs.every(r=>r&&!r.member),same=NS>1&&rs.every(r=>r&&r.member&&r.member.toLowerCase()===rs[0].member.toLowerCase()),sn=i=>NS>2?`${i+1}场`:`第${i+1}场`;const ok=SES.map((x,i)=>canTake(i,r0.key)),any=ok.some(Boolean);let cells;if(allFree)cells=!any?`<span class="na sp">${why(0,r0.key)}</span>`:pending===r0.key?`<span class="pick sp">${SES.map((x,i)=>ok[i]?`<button data-j="${i}" data-key="${K}">${sn(i)}</button>`:'').join('')}${ok.every(Boolean)?`<button data-j="all" data-key="${K}">都报</button>`:''}<button data-x aria-label="不报">✕</button></span>`:`<button class="take sp" data-take="${K}">选择</button>`;else if(same){const m=isMe(rs[0].member);cells=m&&pendLv===r0.key?`<span class="pick sp lv">${SES.map((x,i)=>x.open&&!RM[i].get(r0.key).locked?`<button data-lv="${i}">退${sn(i)}</button>`:'').join('')}<button data-lv="all">都退</button><button data-x aria-label="不退">✕</button></span>`:tag1(rs[0],0,1)}else cells=rs.map(cell).join('');const ft=fit1(r0);return `<div class="pos${me?' mine':''}${free?' free':''}${free&&ft?' f'+ft:''}${hit(r0,free)?'':' dim'}" style="--sc:${sc}" data-key="${E(r0.key)}" title="${r0.index+1} 号位 · ${E(WN(w))} · ${rn}${ft?ft===1?' · 你的主玩武器':' · 你的补位武器':''}"><i>${r0.index+1}</i>${icon(w)}<span class="wp">${E(WN(w))}<small>${rn}</small></span>${cells}</div>`};
 const hd=`<div class="ph"><i></i><i></i><span></span>${SES.map((x,i)=>`<b class="s${i}">第${i+1}场 ${hhmm(x.start)}</b>`).join('')}</div>`,cnt=g=>RM.map((m,i)=>`<u class="s${i}">${g.rows.filter(r=>m.get(r.key)?.member).length}/${g.rows.length}</u>`).join(' · ');
 const sect=(g,per)=>{const ch=[];for(let i=0;i<g.rows.length;i+=per)ch.push(hd+g.rows.slice(i,i+per).map(row2).join(''));return `<div class="cols" style="--rows:${per+1};--s:${ch.length}">${ch.join('')}</div>`};
 const pbar=g=>`<span class="tb">${RM.map((m,i)=>`<u class="s${i}" style="width:${g.rows.filter(r=>m.get(r.key)?.member).length/g.rows.length*100}%"></u>`).join('')}</span>`;
 let main;if(curT==='all'){const tc=GS.reduce((t,g)=>t+Math.ceil(g.rows.length/20),0);main=`<div class="ov2${tc>5?' narrow':''}" style="--c:${tc};--ns:${NS}">${GS.map(g=>`<section class="${g.bomb?'bomb':''}" style="--s:${Math.ceil(g.rows.length/20)}"><h4 data-tab="${E(g.id)}" title="点开看大图">${E(g.label)}${g.captain?`<small>队长 ${E(g.captain)}</small>`:''}<em>${cnt(g)}</em>${pbar(g)}</h4>${sect(g,20)}</section>`).join('')}</div>`}
 else{const g=GS.find(x=>x.id===curT)||GS[0],n=Math.ceil(g.rows.length/10);main=`<div class="ov2 big" style="--c:${n};--ns:${NS}"><section class="${g.bomb?'bomb':''}" style="--s:${n}"><h4><button class="bk" data-tab="all">← 全部队伍</button>${E(g.label)}${g.captain?`<small>队长 ${E(g.captain)}</small>`:''}<em>${cnt(g)}</em></h4>${sect(g,10)}</section></div>`}
 board.innerHTML=`<header><div class="hr"><div class="ttl"><h3>${LIVE?`${+S0.start.slice(5,7)}月${+S0.start.slice(8,10)}日 出战名单`:'今晚出战名单'}</h3></div><div class="kv"><small>距开组</small><b data-cd></b></div>${SES.map((x,i)=>{const mg=x.groups.filter(g=>!g.bomb).flatMap(g=>g.rows),bg=x.groups.filter(g=>g.bomb).flatMap(g=>g.rows),c=a=>a.filter(r=>r.member).length;return `<div class="kv sx s${i}"><small>第 ${i+1} 场 · ${hhmm(x.start)}${myRow(i)?' · 已报 ✓':''}</small><b>主团 <span id="hmain${i}">${c(mg)}</span><em>/${mg.length}</em>${bg.length?` <u>BS <span id="hbs${i}">${c(bg)}</span><em>/${bg.length}</em></u>`:''}</b></div>`}).join('')}</div>${fbar()}</header><div class="body"><div class="main">${main}</div></div>`;
 const mm=SES.map((x,i)=>[i,myRow(i)]).filter(x=>x[1]),rl=document.getElementById('rally');rl.classList.toggle('done',!!mm.length);
 // 几选一和自由位：报上名以后在这里选具体哪把
 const wl=mm.map(([i,r])=>{if(r.locked||!SES[i].open)return'';const f=freeR(r.equipment),o=f?[]:[r.equipment,...(r.alts||[])].filter(x=>x&&!x.startsWith('ROLE_'));if(!f&&o.length<2)return'';return `<div class="rw"><span>${SES.length>1?`第${i+1}场`:''}${r.pick?'武器':'请选武器'}</span>${f?`${r.pick?icon(r.pick):''}<button class="fw" data-fw="${i}">${r.pick?'换武器':'选武器'}</button>`:o.map(w=>`<button data-wp="${i}" data-w="${E(w)}" class="${r.pick===w?'on':''}" title="${E(WN(w))}" aria-pressed="${r.pick===w}">${icon(w)}</button>`).join('')}</div>`}).join('');
 rl.innerHTML=(mm.length?`<b>已报名 · ${mm.map(([i,r])=>`第${i+1}场 ${E((SES[i].groups.find(g=>g.id===r.team)||{}).label||'')} ${r.index+1} 号位 ${E(WN(r.pick||r.equipment))}`).join(' ｜ ')}</b>`+wl+`<small>点同一场的其他空位可以换位 · 点自己的铭牌取消</small>`:`<b>点空位的“选择”即可报名</b><small>${SES.length>1?'可以只报一场，也可以都报 · ':''}点自己的铭牌取消 · 点队名可放大单队</small>`)+(LIVE&&LV.massErr?`<small class="mer">名单没有更新：${E(LV.massErr)}，正在重试</small>`:'');
 board.classList.toggle('busy',busy);rl.classList.toggle('busy',busy);
 globalThis.__today?.()}
/* 报名、退出、选武器：正式模式发成员站同一套接口，成败都以重新读到的名单为准；预览只改本页 */
function setBusy(v){busy=v;board.classList.toggle('busy',v);$('rally').classList.toggle('busy',v)}
async function sync(force){if(!LIVE||LV.gone||sync.on&&!force||busy&&!force)return;const n=sync.n=(sync.n||0)+1;sync.on=1;sync.at=Date.now();let ch=!!force;
 try{const m=await API('mass'+(LV.rev&&!force&&!LV.massErr?'?since='+encodeURIComponent(LV.rev):''));if(!m.unchanged){const A=await LV.acts(m);if(n!==sync.n)return;const j=JSON.stringify(A);if(j!==LV.actsJ){ch=true;LV.actsJ=j;SES.splice(0,SES.length,...A.map(mkS));if(curS>=SES.length)curS=0;if(pending&&!SES.some((_,i)=>canTake(i,pending)))pending=null;if(pendLv&&!SES.some((_,i)=>myRow(i)?.key===pendLv))pendLv=null}LV.rev=m.revision||null}if(LV.massErr){LV.massErr='';ch=true}}
 catch(e){if(n===sync.n&&LV.massErr!==e.message){LV.massErr=e.message;ch=true}}finally{if(n===sync.n)sync.on=0}
 if(ch&&n===sync.n){renderBoard();globalThis.__today?.()}}
async function send(list,ok){if(busy)return;setBusy(true);let er='',done=0;for(const[op,d]of list){try{await API(op,d);done++}catch(e){er=e.message;break}}
 pending=pendLv=null;await sync(true);setBusy(false);renderBoard();if(LV.gone)return;if(er)pgToast(done?`只完成了 ${done} 场：${er}`:er,1);else pgToast(ok)}
function join(I,key){I=I.filter(i=>canTake(i,key));if(!I.length){pending=null;return renderBoard()}
 if(!LIVE){for(const i of I){const o=myRow(i);if(o){o.member='';o.pick=''}SES[i].rows.find(x=>x.key===key).member=ME_NAME}pending=pendLv=null;return renderBoard()}
 const ids=I.map(i=>SES[i].id);return send([['mass-signup',ids.length>1?{id:ids[0],ids,key}:{id:ids[0],key}]],'报名成功')}
function leave(I){I=I.filter(i=>{const r=myRow(i);return r&&!r.locked&&SES[i].open});if(!I.length){pendLv=null;return renderBoard()}
 if(!LIVE){for(const i of I){const r=myRow(i);r.member='';r.pick=''}pending=pendLv=null;return renderBoard()}
 return send(I.map(i=>['mass-cancel',{id:SES[i].id}]),'已取消报名')}
function arm(i,w){const r=myRow(i);if(!r||r.pick===w)return;if(!LIVE){r.pick=w;return renderBoard()}return send([['mass-signup',{id:SES[i].id,key:r.key,weapon:w}]],'武器已保存')}
$('rally').addEventListener('click',e=>{if(busy)return;const a=e.target.closest('[data-wp]'),f=e.target.closest('[data-fw]');if(a)arm(+a.dataset.wp,a.dataset.w);else if(f)freeW(+f.dataset.fw)});
// 自由位：从武器目录里按位置挑
async function freeW(i){const r=myRow(i),role=r&&freeR(r.equipment);if(!role)return;if(!window.WEAPON_CATALOG)await new Promise(ok=>{const c=document.createElement('script');c.src='../catalog.js';c.onload=c.onerror=ok;document.head.appendChild(c)});
 const L=(window.WEAPON_CATALOG?.weapons||[]).filter(w=>w.roles.includes(role));if(!L.length)return pgToast('武器目录没有读到，请重试',1);$('fwp')?.remove();
 document.body.insertAdjacentHTML('beforeend',`<div id="fwp" role="dialog" aria-modal="true" aria-label="选武器"><div><header><b>选择你的${ROLE[role][0]}武器</b><input type="search" placeholder="搜索武器或俗称" aria-label="搜索武器或俗称"><button data-c>关闭 <kbd>Esc</kbd></button></header><div class="g"></div></div></div>`);
 const d=$('fwp'),inp=d.querySelector('input'),pt=()=>{const q=inp.value.trim().toLowerCase(),A=L.filter(w=>!q||[w.id,WN(w.id),...w.names,...(w.aliases||[])].some(x=>String(x).toLowerCase().includes(q)));d.querySelector('.g').innerHTML=A.length?A.map(w=>`<button data-w="${E(w.id)}" class="${w.id===r.pick?'on':''}">${icImg(w.id,'wi')}<span>${E(lang()==='zh-CN'?w.names[0]:WN(w.id)||w.names[0])}</span></button>`).join(''):'<p>没有匹配的武器</p>'};pt();inp.oninput=pt;inp.focus();
 d.onclick=e=>{const b=e.target.closest('[data-w]');if(b){d.remove();arm(i,b.dataset.w)}else if(e.target===d||e.target.closest('[data-c]'))d.remove()}}
if(LIVE){LV.actsJ=JSON.stringify(MP.acts);
 // 看着报名表时 4 秒对一次版本号，其他时候 20 秒；没变化服务器只回一行
 setInterval(()=>{if(!document.hidden&&Date.now()-(sync.at||0)>(LV.massErr?5000:focus==='mass'?4000:20000))sync()},1000);
 document.addEventListener('visibilitychange',()=>{if(document.hidden||LV.gone)return;sync();API('mass-weapons').then(w=>{MW=w;mwSet();if(focus==='mass')renderBoard()}).catch(()=>{})});
 {const dw=()=>{if(!document.hidden&&!LV.gone)API('draws').then(x=>{LV.draws=(x.draws||[]).filter(d=>d.status==='open');globalThis.__today?.()}).catch(()=>{})};setTimeout(dw,2500);setInterval(dw,60000)}
 setInterval(()=>{if(!document.hidden&&!LV.gone)API('card-styles').then(x=>{if(x&&x.styles)MP.styles=x.styles}).catch(()=>{})},120000)}
board.addEventListener('click',e=>{const q=x=>e.target.closest(x);let el;
 if(el=q('[data-f]')){flt=flt===el.dataset.f?'':el.dataset.f;pending=pendLv=null;renderBoard();return}
 if(q('[data-x]')){pending=pendLv=null;renderBoard();return}
 if(busy)return;
 if(el=q('[data-j]')){const key=el.dataset.key;join(el.dataset.j==='all'?SES.map((_,i)=>i):[+el.dataset.j],key);return}
 if(el=q('[data-lv]')){leave(el.dataset.lv==='all'?SES.map((_,i)=>i):[+el.dataset.lv]);return}
if(el=q('[data-lvm]')){pendLv=el.dataset.lvm;pending=null;renderBoard();return}
 if(el=q('[data-take]')){const key=el.dataset.take;pendLv=null;pending=key;renderBoard();return}
 if(el=q('[data-goto]')){curT=el.dataset.goto;const k=el.dataset.k,r=SES[curS].rows.find(x=>x.key===k);pending=r&&!r.member&&SES.length>1?k:null;renderBoard();return}
 if(el=q('[data-tab]')){curT=el.dataset.tab;pending=null;renderBoard()}});
const PV=LIVE?LV.PV:await fetch('sand_assets/pages_preview.json').then(r=>r.ok?r.json():null).catch(()=>null),PVA=LIVE?LV.PVA:await fetch('sand_assets/pages_preview_alt.json').then(r=>r.ok?r.json():null).catch(()=>null);
const pgS={tab:{},sort:'kills',rwHist:[],fo:[],style:null,big:null,bid:null,open:null,foQ:'',foF:''},p2=n=>String(n).padStart(2,'0'),
 M$=n=>{const a=Math.abs(n),s=n<0?'-':'';return s+(a>=1e9?+(a/1e9).toFixed(2)+'B':a>=1e6?+(a/1e6).toFixed(2)+'M':a>=1e3?Math.round(a/1e3)+'K':a)},N$=n=>Number(n||0).toLocaleString('en-US'),
 DT=t=>{const d=new Date(t*1000+288e5);return`${p2(d.getUTCMonth()+1)}-${p2(d.getUTCDate())} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`},
 nameTag=n=>`<b class="slot-id" style="--sc:#c9a14a"><span class="slot-name jns${STY(n)?' ns-'+STY(n):''}">${E(n)}</span></b>`,
 wIcon=id=>id?icImg(id,'pw'):'<span class="pw"></span>',
 pgTabs=(id,L)=>{const cur=pgS.tab[id]||(pgS.tab[id]=L[0][0]);return`<nav class="pgt">${L.map(([k,n,c])=>`<button data-pgtab="${k}" class="${k===cur?'on':''}">${n}${c!=null?`<u>${c}</u>`:''}</button>`).join('')}</nav>`},
 pgStats=L=>`<div class="pgs">${L.map(([a,b,c])=>`<div class="${c||''}"><b>${a}</b><small>${b}</small></div>`).join('')}</div>`,pgEmpty=t=>`<p class="pge">${t}</p>`,pgDemo=t=>LIVE?'':`<p class="pgd">示例 · ${t}</p>`;
function pgToast(t,bad){const e=document.getElementById('pgtoast');e.textContent=t;e.className='on'+(bad?' bad':'');clearTimeout(pgToast.t);pgToast.t=setTimeout(()=>e.className='',2400)}
/* ---------- 要塞：我的账目 ---------- */
function pgMe(){const a=PV?.account,b=PV?.battles;if(!a)return pgEmpty('没有读到账目数据');
 const led=`<ul class="pgl">${a.rows.map(r=>`<li class="${r.reversed||r.reversal?'rev':''}"><time>${DT(r.at)}</time><span>${E(r.reason)}${r.reversed?' <i>已撤销</i>':r.reversal?' <i>撤销冲回</i>':''}</span><b class="${r.amount<0?'neg':'pos'}">${r.amount>0?'+':''}${M$(r.amount)}</b></li>`).join('')}</ul>${a.total>a.rows.length?`<p class="pgn">共 ${a.total} 条，${LIVE?'这里显示':'预览只带了'}最近 ${a.rows.length} 条</p>`:''}`;
 const war=b?`<h5>我的战绩</h5>`+pgStats([[b.me.kills,'击杀'],[b.me.deaths,'死亡'],[b.me.kd_label,'K/D'],[b.me.attendance,'出勤']])+`<table class="pgb"><tr><th></th><th class="l">常用武器</th><th>场次</th><th>击杀</th><th>K/D</th></tr>${b.weapons.slice(0,4).map(w=>`<tr><td>${wIcon(w.id)}</td><td class="l">${E(w.name)}</td><td>${w.attendance}</td><td>${w.kills}</td><td>${w.kd_label}</td></tr>`).join('')}</table>`:'';
 return pgStats([[M$(a.coin),'⟦coin⟧ 余额','hot'],...(a.coin_totals?[['+'+M$(a.coin_totals.in),'累计收入'],['-'+M$(a.coin_totals.out),'累计支出']]:[[a.total,'流水笔数'],[a.rows[0]?(a.rows[0].amount>0?'+':'')+M$(a.rows[0].amount):'—','最近一笔']])])+`<div class="pg2"><section><h5>流水 <u>${a.total}</u></h5>${led}</section><section>${war}<h5>公会余额榜</h5><ol class="pgr">${a.balances.map((r,i)=>`<li class="${isMe(r.name)?'me':''}${r.active?'':' off'}"><i>${i+1}</i>${nameTag(r.name)}${r.active?'':'<small>已离会</small>'}<b>${M$(r.balance)}</b></li>`).join('')}</ol><p class="pgn">显示余额前 ${a.balances.length} 名</p></section></div>`}
/* ---------- 战报（按成员站原版：时间范围/分组切换、三栏、多选合并、单场详情、关注公会与小队配置） ---------- */
const WP=LIVE?LV.WP:await fetch('sand_assets/watch_preview.json').then(r=>r.ok?r.json():null).catch(()=>null);
pgS.bt={gq:'',gb:'',gsq:0,view:'list',range:'all',grp:'saved',sel:[],id:null,gid:null,gopen:null,sq:0,q:'',only:false,gf:'',page:0,size:20,gp:0,ap:0,wsort:'attendance'};
const BJ=iso=>{const t=typeof iso==='number'?iso*1000:Date.parse(iso);if(!t)return'—';const d=new Date(t+288e5);return`${d.getUTCFullYear()}/${p2(d.getUTCMonth()+1)}/${p2(d.getUTCDate())} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`},
 KD=(k,d)=>d?(k/d).toFixed(2):(k?'∞':'—'),FM=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?Math.round(n/1e3)+'k':String(n||0),
 btRep=()=>WP?.['report_'+pgS.bt.grp]||WP?.report_saved||PV?.battles,
 btMet=(l,v,hot)=>`<div class="btm${hot?' hot':''}"><small>${l}</small><b>${v}</b></div>`;
function btRows(){const R=btRep(),r=pgS.bt.range;if(!R)return[];const now=Date.now()/1e3,from=r==='month'?now-30*86400:r==='week'?now-7*86400:0;return R.battles.filter(x=>x.at>=from)}
function btList(){const R=btRep(),B=pgS.bt,rows=btRows(),g=R.guild;const mine=rows.filter(x=>x.me),mk=mine.reduce((a,x)=>a+x.me.kills,0),md=mine.reduce((a,x)=>a+x.me.deaths,0),gk=rows.reduce((a,x)=>a+x.kills,0),gd=rows.reduce((a,x)=>a+x.deaths,0);
 const top=`<div class="btbar"><nav class="btseg">${[['all','全部历史'],['month','过去30天'],['week','过去7天']].map(([k,n])=>`<button data-btrange="${k}" class="${B.range===k?'on':''}">${n}</button>`).join('')}</nav><select id="btgrp" data-btgrp><option value="saved" ${B.grp==='saved'?'selected':''}>按历史保存分组</option><option value="current" ${B.grp==='current'?'selected':''}>按当前名单回看</option></select><span class="btsrc">真实战报 · 本地已保存数据</span></div>`;
 const left=`<section class="btcard"><h5>我的战报出勤</h5><div class="btms">${btMet('出勤',mine.length,1)}${btMet('击杀',mk)}${btMet('死亡',md)}${btMet('KD',KD(mk,md))}</div></section>
<section class="btcard"><h5>⟦guild⟧公会</h5><div class="btms">${btMet('有效战报',rows.length,1)}${btMet('击杀',N$(gk))}${btMet('死亡',N$(gd))}${btMet('KD',KD(gk,gd))}</div>${B.range==='all'?`<p class="pgn">去重参战成员 <b>${g.people}</b> 人</p>`:''}<p class="pgn">整场≥100人 · ⟦guild⟧所属联盟≥60人</p></section>
<section class="btcard"><h5>分组 <small>${B.grp==='saved'?'按历史保存':'按当前名单'}</small></h5>${[['主团',R.main],...R.bomb_teams.map(t=>['炸弹队 · '+t.name,t])].map(([n,t],i)=>`<div class="btgrp${i?' bomb':''}"><b>${E(n)}</b><span>出勤 ${t.attendance} · ${t.kills}/${t.deaths} · KD ${t.kd_label}</span></div>`).join('')}</section>`;
 const sel=B.sel.length,mid=`<section class="btcard"><h5>历史战报列表 <u>${rows.length}</u><button class="pgbtn sm" data-btmerge ${sel>=2&&sel<=50?'':'disabled'}>${sel?`合并查看 · ${sel} 场`:'勾选 2 场以上可合并'}</button>${sel?'<button class="pgbtn ghost sm" data-btclr>清空</button>':''}</h5>
<ul class="btl">${rows.slice(0,120).map(x=>{const on=B.sel.includes(String(x.id)),has=!!WP?.details?.[x.id];return`<li class="${on?'on':''}"><label class="btck"><input type="checkbox" data-btsel="${x.id}" ${on?'checked':''}></label><button class="btrow" data-btopen="${x.id}"><span><small>${BJ(x.at)}</small><b>#${x.id}</b>${x.me?`<em class="btme">${wIcon(x.me.weapon)}参战 ${x.me.kills}/${x.me.deaths}</em>`:''}${has||LIVE?'':'<i class="btnod" title="预览没有带这场的详情">·</i>'}</span><span class="btsc"><b class="pos">${x.kills}</b><small>/</small><b class="neg">${x.deaths}</b><em>KD ${x.kd_label}</em></span></button></li>`}).join('')}</ul>${rows.length>120?`<p class="pgn">预览只列出最近 120 场</p>`:''}</section>`;
 const W=R.weapons||[],ws=B.wsort,WL=[...W].sort((a,b)=>(b[ws]??-1)-(a[ws]??-1));
 const right=`<section class="btcard"><h5>我的武器记录</h5><table class="pgb"><tr><th></th><th class="l">武器</th>${[['attendance','出勤'],['kills','击杀'],['deaths','死亡'],['kd','KD']].map(([k,n])=>`<th><button data-btws="${k}" class="${ws===k?'on':''}">${n}</button></th>`).join('')}</tr>${WL.map(w=>`<tr><td>${wIcon(w.id)}</td><td class="l">${E(w.name)}</td><td>${w.attendance}</td><td>${w.kills}</td><td>${w.deaths}</td><td>${w.kd_label}</td></tr>`).join('')||'<tr><td colspan="6">还没有武器记录</td></tr>'}</table></section>
<section class="btcard"><h5>关注公会</h5>${(WP?.watch||[]).map(w=>{const s=w.summary;return`<button class="btwg" data-btguild="${w.guild_id}"><span><b>${E(w.name)}</b><small>最近30天 · 整场≥100人 · 公会出勤≥${w.min_players}人</small>${w.roles?.main?`<small class="btrl">指挥 ${E(w.roles.main)}${(w.roles.bombs||[]).length?' · 炸弹队 '+w.roles.bombs.map(E).join('/'):''}</small>`:''}</span><span class="btwk">${s?`<b>${KD(s.kills,s.deaths)}</b><small>KD · ${s.kills}/${s.deaths}</small><small><b>${s.avg_attendance}</b> 人 平均出勤</small>`:'<small>暂无</small>'}</span><i>›</i></button>`}).join('')||pgEmpty('后台没有设置关注公会')}</section>`;
 return top+`<div class="bt3"><div>${left}</div><div>${mid}</div><div>${right}</div></div>`}
function btPager(n,size,cur,key){const pages=Math.max(1,Math.ceil(n/size));return pages>1?`<div class="btpg"><button data-btpg="${key}:-1" ${cur?'':'disabled'}>‹</button><span>${cur+1}/${pages}</span><button data-btpg="${key}:1" ${cur<pages-1?'':'disabled'}>›</button></div>`:''}
/* 合并多场的各公会组队：同名玩家跨场合并；以该公会人数最多的一场为基准，别场的小队按成员重合度对到基准场的队号 */
function gsqMerge(ids){const per=ids.map(i=>WP?.gsq?.[i]).filter(Boolean);if(!per.length)return null;const G={};
 per.forEach((L,bi)=>L.forEach(g=>{(G[g.g]=G[g.g]||{g:g.g,al:g.al,jg:g.jg,b:[]}).b.push(g)}));
 const out=Object.values(G).map(x=>{const anc=x.b.reduce((a,b)=>b.n>a.n?b:a),own={};anc.sq.forEach(q=>q.p.forEach(p=>own[p.n]=q.l));
  const P={};x.b.forEach(gb=>gb.sq.forEach(q=>{let lab=q.l;if(gb!==anc&&q.l!=='未识别'){const c={};q.p.forEach(p=>{const l=own[p.n];if(l&&l!=='未识别')c[l]=(c[l]||0)+1});const best=Object.entries(c).sort((a,b)=>b[1]-a[1])[0];lab=best?best[0]:q.l+'′'}
   q.p.forEach(p=>{const o=P[p.n]=P[p.n]||{n:p.n,k:0,d:0,f:0,ip:0,bf:-1,l:'未识别',r:'unknown',w:''};o.k+=p.k;o.d+=p.d;o.f+=p.f;o.ip=Math.max(o.ip,+p.ip||0);
    const pl=own[p.n]&&own[p.n]!=='未识别'?own[p.n]:lab;if(p.f>o.bf||(o.l==='未识别'&&pl!=='未识别')){if(!(o.l!=='未识别'&&pl==='未识别')){o.l=pl;o.r=p.r;o.w=p.w||o.w;o.bf=p.f}}})}));
  const sq={};Object.values(P).forEach(p=>{p.ip=p.ip||'';(sq[p.l]=sq[p.l]||{l:p.l,p:[]}).p.push(p)});
  const arr=Object.values(sq).sort((a,b)=>(a.l==='未识别')-(b.l==='未识别')||String(a.l).localeCompare(String(b.l),'zh',{numeric:true}));
  const all=Object.values(P);return{g:x.g,al:x.al,jg:x.jg,n:all.length,k:all.reduce((a,p)=>a+p.k,0),d:all.reduce((a,p)=>a+p.d,0),f:all.reduce((a,p)=>a+p.f,0),sq:arr}});
 return out.sort((a,b)=>(b.jg?1:0)-(a.jg?1:0)||b.n-a.n)}
function btGsq(d,comb){const B=pgS.bt,ids=comb?(d.battle_ids||[]).map(String):[String(d.id)],bid=ids.includes(B.gb)?B.gb:(comb?'all':ids[0]),L=bid==='all'?gsqMerge(ids):WP?.gsq?.[bid];
 const bsel=comb?`<nav class="btgbn"><button data-btgb="all" class="${bid==='all'?'on':''}">合并 ${ids.length} 场<small>默认</small></button>${ids.map(i=>`<button data-btgb="${i}" class="${i===bid?'on':''}">#${i}<small>${BJ((WP?.details?.[i]||{}).start)}</small></button>`).join('')}</nav>`:'';
 if(!L)return`<section class="btcard btgs"><h5>各公会组队</h5>${bsel}${pgEmpty(LIVE?'正式库还没有保存击杀记录，各公会组队解析暂未接入':'预览没有带这场的组队解析')}</section>`;
 const g=L.find(x=>x.g===B.gq)||L[0],sqs=g.sq,k=Math.min(B.gsq,sqs.length-1),q=sqs[k];
 const wc={};for(const p of [].concat(...sqs.map(x=>x.p)))if(p.w){const b=p.w.replace(/^T\d+_/,'').split('@')[0];(wc[b]=wc[b]||{w:p.w,n:0}).n++}
 const rc={};for(const p of [].concat(...sqs.map(x=>x.p)))rc[p.r]=(rc[p.r]||0)+1;
 const qk=x=>x.reduce((a,p)=>a+p.k,0),qd=x=>x.reduce((a,p)=>a+p.d,0),qf=x=>x.reduce((a,p)=>a+p.f,0);
 const chips=`<nav class="btgq">${L.map(x=>`<button data-btgq="${E(x.g)}" class="${x===g?'on':''}${x.jg?' jg':''}"><b>${E(x.g)}</b><small>${x.n} 人 · KD ${KD(x.k,x.d)}</small></button>`).join('')}</nav>`;
 const head=`<div class="btgh"><div><h4>${E(g.g)}</h4><p>${g.al?E(g.al)+' · ':''}${g.n} 人 · ${sqs.filter(x=>x.l!=='未识别').length} 队</p></div><div class="btms four">${btMet('击杀 / 死亡',`${g.k} / ${g.d}`)}${btMet('KD',KD(g.k,g.d),1)}${btMet('击杀 Fame',FM(g.f))}${btMet('人均 Fame',FM(g.f/g.n))}</div></div>
<div class="btgcomp"><span class="btgroles">${['tank','support','healer','dps','battle_mount','unknown'].filter(r=>rc[r]).map(r=>`<em class="r-${r}"><i>${RK[r][0]}</i>${RK[r][1]} ${rc[r]}</em>`).join('')}</span><span class="btgw">${Object.values(wc).sort((a,b)=>b.n-a.n).slice(0,14).map(x=>`<em title="${x.n} 人">${wIcon(x.w)}<b>${x.n}</b></em>`).join('')}</span></div>`;
 const ord=['tank','support','healer','dps','battle_mount','unknown'];
 const sq=`<div class="btsqg">${sqs.map(q=>`<div class="btsq"><header><b>${q.l==='未识别'?'未识别':q.l+' 队'}</b><span>${q.p.length} 人 · ${qk(q.p)}/${qd(q.p)} · KD ${KD(qk(q.p),qd(q.p))} · ${FM(qf(q.p))}</span></header><ol><li class="hd"><i></i><span></span><b>ID</b><span class="ip">装等</span><span>杀/死</span><span>Fame</span></li>${[...q.p].sort((a,b)=>ord.indexOf(a.r)-ord.indexOf(b.r)||b.k-a.k).map(p=>`<li class="r-${p.r}"><i title="${RK[p.r][1]}">${RK[p.r][0]}</i>${wIcon(p.w)}<b title="${E(p.n)}">${g.jg?nameTag(p.n):E(p.n)}</b><span class="ip">${p.ip||'—'}</span><span>${p.k}/${p.d}</span><span>${FM(p.f)}</span></li>`).join('')}</ol></div>`).join('')}</div>`;
 return`<section class="btcard btgs"><h5>各公会组队 <small>${comb?(bid==='all'?'已合并 '+ids.length+' 场 · 同一人只算一次，击杀死亡 Fame 相加 · 也可点单场查看':'单场 #'+bid):'本场'}</small></h5>${bsel}${chips}${head}${sq}<p class="pgn">小队由官方击杀记录里“每次击杀时的同队名单”合并反推，再用击杀 Fame 把没有击杀的人归到对应小队；这是估计，不是官方组队信息。公会参战 3 人以上才列出。</p></section>`}
function btDetail(){const B=pgS.bt,comb=B.id==='combined',d=comb?WP?.combined:WP?.details?.[B.id];const back=`<button class="btback" data-btback>‹ 战报</button>`;
 if(!d||d.error)return back+pgEmpty(d?.error||'预览没有带这场战报的详情（只带了最近 12 场和一份合并示例）');
 const G=d.groups||{},grpCard=`<section class="btcard"><h5>⟦guild⟧主团与炸弹队</h5>${G.main?`<div class="btgrp"><b>主团</b><span>${G.main.attendance!=null?`出勤 ${G.main.attendance} · `:''}${G.main.kills}/${G.main.deaths} · KD ${G.main.kd_label}</span></div>`:''}${(G.bombs||[]).map(t=>`<div class="btgrp bomb"><b>炸弹队 · ${E(t.name)}</b><span>${t.attendance!=null?`出勤 ${t.attendance} · `:''}${t.kills}/${t.deaths} · KD ${t.kd_label}</span></div>`).join('')}</section>`;
 const tbl=(title,L,key,cur)=>{const pg=L.slice(cur*10,cur*10+10);return`<section class="btcard"><h5>${title} <u>${L.length}</u></h5><table class="pgb"><tr><th class="l">名称</th><th>人数</th><th>击杀</th><th>死亡</th><th>击杀 Fame</th></tr>${pg.map(x=>`<tr class="${x.name==='⟦game⟧'?'me':''}"><td class="l">${E(x.name||'（无）')}</td><td>${x.players}</td><td>${x.kills}</td><td>${x.deaths}</td><td>${FM(x.kill_fame)}</td></tr>`).join('')}</table>${btPager(L.length,10,cur,key)}</section>`};
 const q=B.q.trim().toLowerCase(),P=(d.players||[]).filter(p=>(!B.only||p.guildkit)&&(!B.gf||p.guild===B.gf)&&(!q||String(p.name).toLowerCase().includes(q))),pp=P.slice(B.page*B.size,B.page*B.size+B.size),gl=[...new Set((d.players||[]).map(p=>p.guild).filter(Boolean))].sort();
 const players=`<section class="btcard"><h5>参战人员与装备 <u>${P.length}</u></h5><div class="btfl"><input id="btq" placeholder="搜索 ID" value="${E(B.q)}" autocomplete="off"><label class="btsw"><input type="checkbox" data-btonly ${B.only?'checked':''}>只看⟦guild⟧</label><select id="btgf" data-btgf><option value="">全部公会</option>${gl.map(g=>`<option ${g===B.gf?'selected':''}>${E(g)}</option>`).join('')}</select><select id="btsz" data-btsz>${[20,50,100].map(n=>`<option value="${n}" ${n===B.size?'selected':''}>每页 ${n}</option>`).join('')}</select></div>
<table class="pgb btp"><tr><th class="l">ID</th><th class="l">公会</th><th>武器</th><th>击杀</th><th>死亡</th><th>KD</th><th>击杀 Fame</th><th>死亡 Fame</th></tr>${pp.map(p=>`<tr class="${p.mine?'me':p.guildkit?'jg':''}"><td class="l">${p.guildkit?nameTag(p.name):E(p.name)}</td><td class="l"><small>${E(p.guild||'—')}</small></td><td>${wIcon(p.weapon)}</td><td>${p.kills}</td><td>${p.deaths}</td><td>${KD(p.kills,p.deaths)}</td><td>${FM(p.kill_fame)}</td><td>${FM(p.death_fame)}</td></tr>`).join('')||'<tr><td colspan="8">没有符合条件的人</td></tr>'}</table>${btPager(P.length,B.size,B.page,'p')}${LIVE?'':'<p class="pgn">预览只带了每场击杀 Fame 最高的 220 人</p>'}</section>`;
 const head=`<div class="btdh">${back}<div><h4>${comb?'合并查看':'战报详情'} ${comb?'':`<small>#${d.id}</small>`}</h4><p>${BJ(d.start)} — ${BJ(d.end)}（北京时间）</p></div></div>${comb?`<section class="btcard btmrg"><b>已合并 ${d.battle_count} 份战报</b><span>${(d.battle_ids||[]).map(i=>'#'+i).join(' · ')}</span><small>同一个人在多场里只算一次，击杀死亡按场相加</small></section>`:''}`;
 return head+`<div class="btms wide">${btMet('参战人数',d.total,1)}${btMet('全场击杀 / 死亡',`${N$(d.kills)} / ${N$(d.deaths)}`)}${btMet('⟦guild⟧击杀 / 死亡',`${d.guildkit_kills} / ${d.guildkit_deaths}`)}${btMet('参战公会',(d.guilds||[]).length)}</div>${btGsq(d,comb)}<div class="bt2"><div>${grpCard}${tbl('参战联盟',d.alliances||[],'a',B.ap)}${tbl('参战公会',d.guilds||[],'g',B.gp)}</div><div>${players}</div></div>`}
const RK={tank:['坦','坦克'],support:['辅','辅助'],healer:['奶','治疗'],dps:['D','输出'],battle_mount:['战','战争坐骑'],unknown:['?','未识别']};
function btGuild(){const B=pgS.bt,w=(WP?.watch||[]).find(x=>x.guild_id===B.gid),back=`<button class="btback" data-btback>‹ 战报</button>`;if(!w)return back+pgEmpty('这个公会已不在关注列表里。');
 const s=w.summary||{battles:0,kills:0,deaths:0,avg_attendance:0,unique_players:0},r=w.roles||{};
 const roles=(r.main||(r.deputies||[]).length||(r.bombs||[]).length)?`<div class="btroles">${r.main?`<span><small>主 caller</small><b>${E(r.main)}</b></span>`:''}${(r.deputies||[]).length?`<span><small>副 caller</small>${r.deputies.map(n=>`<b>${E(n)}</b>`).join('')}</span>`:''}${(r.bombs||[]).length?`<span><small>炸弹队指挥</small>${r.bombs.map(n=>`<b>${E(n)}</b>`).join('')}</span>`:''}</div>`:'';
 const det=id=>{const d=w.details?.[id];if(!d)return`<p class="pgn">${LIVE?(LV.werr?.[id]||'正在读取这场的小队配置…'):'预览没有带这场的小队详情（正式版点开时会读击杀记录反推各队配置）'}</p>`;const S=d.squads||[],k=Math.min(B.sq,S.length-1),q=S[k];
  const ord=['tank','support','healer','dps','battle_mount','unknown'],pl=[...q.players].sort((a,b)=>(a.name===q.caller?-1:b.name===q.caller?1:0)||ord.indexOf(a.role_key)-ord.indexOf(b.role_key));
  return`${d.main_caller?`<p class="btmc"><b>本场指挥</b> ${E(d.main_caller)} <small>${d.commander_role==='deputy'?'主 caller 不在，副 caller 代指挥':'主 caller 在场'}</small></p>`:''}<div class="btsqg">${S.map(q=>`<div class="btsq${q.bomb?' bomb':''}"><header><b>${q.key==='unassigned'?'未识别':q.label+' 队'}</b><span>${q.size} 人 · ${q.kills}/${q.deaths} · KD ${KD(q.kills,q.deaths)}</span>${q.caller?`<em>${q.bomb?'炸弹队':'指挥'} · ${E(q.caller)}</em>`:''}</header><ol><li class="hd"><i></i><span></span><b>ID</b><span class="ip">装等</span><span>杀/死</span><span>Fame</span></li>${[...q.players].sort((a,b)=>(a.name===q.caller?-1:b.name===q.caller?1:0)||ord.indexOf(a.role_key)-ord.indexOf(b.role_key)).map(p=>`<li class="r-${p.role_key||'unknown'}${p.call?' call':''}"><i title="${(RK[p.role_key]||RK.unknown)[1]}">${(RK[p.role_key]||RK.unknown)[0]}</i>${wIcon(p.weapon)}<b>${E(p.name)}${p.call?`<em>${p.call==='bomb'?'炸弹队指挥':p.name===d.main_caller?'指挥':'副'}</em>`:''}</b><span class="ip">${p.ip?Math.round(p.ip):'—'}</span><span>${p.kills}/${p.deaths}</span><span>${FM(p.fame)}</span></li>`).join('')}</ol></div>`).join('')}</div><p class="pgn">各队由官方击杀记录里“每次击杀时的小队成员”合并反推，再用 fame 把没有击杀的人补进对应小队；这是估计，不是官方组队信息。${d.truncated?' 战斗太大只读了前一部分击杀，可能漏掉部分小队。':''}</p>`};
 return`<div class="btdh">${back}<div><h4>${E(w.name)}</h4><p>最近30天 · 整场≥100人 · 公会出勤≥${w.min_players}人${w.alliance?' · '+E(w.alliance):''}</p></div></div>
<div class="bt2"><div><section class="btcard"><h5>${(w.merged||[]).length?'联盟战报统计':'战报统计'}</h5><div class="btms">${btMet('战报场数',s.battles,1)}${btMet('击杀',s.kills)}${btMet('死亡',s.deaths)}${btMet('KD',KD(s.kills,s.deaths))}</div><p class="pgn">出勤 <b>${s.unique_players}</b> 人 · 平均出勤 <b>${s.avg_attendance}</b></p>${roles}</section></div>
<div><section class="btcard"><h5>战报列表 <u>${(w.battles||[]).length}</u></h5><ul class="btl g">${(w.battles||[]).map(b=>{const open=B.gopen===String(b.id);return`<li class="${open?'open':''}"><button class="btrow" data-btgopen="${b.id}"><span><small>${BJ(b.start)}</small><b>#${b.id}</b><em class="btme">出勤 ${b.attendance}</em>${w.details?.[b.id]?'<em class="btsqtag">有小队详情</em>':''}</span><span class="btsc"><b class="pos">${b.kills}</b><small>/</small><b class="neg">${b.deaths}</b><em>KD ${KD(b.kills,b.deaths)}</em></span></button>${open?`<div class="btx"><div class="btctx"><span>整场人数 <b>${b.total_players}</b></span><span>出勤 <b>${b.attendance}</b></span><span>击杀 <b>${b.kills}</b></span><span>死亡 <b>${b.deaths}</b></span></div>${det(String(b.id))}</div>`:''}</li>`}).join('')||pgEmpty('近期没有符合条件的战斗')}</ul></section></div></div>`}
if(LIVE){const rr=()=>{if(focus==='battles')pgRender(1)};
 LV.det=id=>{if(WP.details[id]&&!WP.details[id].error)return;WP.details[id]={error:'正在读取这场战报…'};API('battle-detail?id='+encodeURIComponent(id)).then(r=>{WP.details[id]=r}).catch(e=>{WP.details[id]={error:e.message}}).then(rr)};
 LV.comb=ids=>{WP.combined={error:'正在合并 '+ids.length+' 场战报…'};API('battle-detail?id='+ids.map(encodeURIComponent).join(',')).then(r=>{WP.combined=r}).catch(e=>{WP.combined={error:e.message}}).then(rr)};
 LV.werr={};LV.wdet=(gid,id)=>{const w=WP.watch.find(x=>x.guild_id===gid);if(!w||w.details[id])return;delete LV.werr[id];API('watch-battle?id='+encodeURIComponent(id)+'&guild='+encodeURIComponent(gid)).then(r=>{w.details[id]=r}).catch(e=>{LV.werr[id]=e.message}).then(rr)};
 const cn=document.getElementById('chipName');if(cn)cn.textContent=LV.name}
function pgBattles(){if(!btRep())return pgEmpty('没有读到战报数据');const v=pgS.bt.view;return v==='detail'?btDetail():v==='guild'?btGuild():btList()}
{const P=document.getElementById('panel'),B=()=>pgS.bt,go=(k=1)=>pgRender(k);
 P.addEventListener('click',e=>{const q=x=>e.target.closest(x);let el;if(focus!=='battles')return;
  if(el=q('[data-btrange]')){B().range=el.dataset.btrange;B().sel=[];return go()}
  if(el=q('[data-btsel]')){const id=el.dataset.btsel,s=B().sel;el.checked?s.includes(id)||s.push(id):s.splice(s.indexOf(id),1);if(s.length>50){s.pop();el.checked=false;pgToast('最多合并 50 场',1)}return go()}
  if(q('[data-btclr]')){B().sel=[];return go()}
  if(q('[data-btmerge]')){const s=B().sel;if(s.length<2)return;Object.assign(B(),{gq:'',gb:'',gsq:0,view:'detail',id:'combined',q:'',only:false,gf:'',page:0,gp:0,ap:0});if(LIVE)LV.comb(s);else pgToast('预览用的是一份固定的三场合并示例，正式版按你勾选的场次合并');return go(0)}
  if(el=q('[data-btopen]')){if(LIVE)LV.det(el.dataset.btopen);Object.assign(B(),{gq:'',gb:'',gsq:0,view:'detail',id:el.dataset.btopen,q:'',only:false,gf:'',page:0,gp:0,ap:0});return go(0)}
  if(el=q('[data-btws]')){B().wsort=el.dataset.btws;return go()}
  if(el=q('[data-btguild]')){Object.assign(B(),{view:'guild',gid:el.dataset.btguild,gopen:null,sq:0});return go(0)}
  if(el=q('[data-btgopen]')){const id=el.dataset.btgopen;if(LIVE)LV.wdet(B().gid,id);B().gopen=B().gopen===id?null:id;B().sq=0;return go()}
  if(el=q('[data-btsq]')){B().sq=+el.dataset.btsq;return go()}
  if(el=q('[data-btgq]')){B().gq=el.dataset.btgq;B().gsq=0;return go()}
  if(el=q('[data-btgb]')){B().gb=el.dataset.btgb;B().gsq=0;return go()}
  if(el=q('[data-btgs]')){B().gsq=+el.dataset.btgs;return go()}
  if(q('[data-btback]')){B().view='list';return go(0)}
  if(q('[data-btonly]')){B().only=!B().only;B().page=0;return go()}
  if(el=q('[data-btpg]')){const[k,d]=el.dataset.btpg.split(':');const key=k==='p'?'page':k==='g'?'gp':'ap';B()[key]=Math.max(0,B()[key]+ +d);return go()}});
 P.addEventListener('change',e=>{if(focus!=='battles')return;const t=e.target;if(t.id==='btgrp'){B().grp=t.value;B().sel=[];go()}else if(t.id==='btgf'){B().gf=t.value;B().page=0;go()}else if(t.id==='btsz'){B().size=+t.value;B().page=0;go()}});
 P.addEventListener('input',e=>{if(focus==='battles'&&e.target.id==='btq'){B().q=e.target.value;B().page=0;go()}})}
/* ---------- 铁匠屋：补装（按成员站原版三栏：最近死亡 | 详情 | 虹吸碎装 + 申请记录） ---------- */
const RGL={none:'可申请',pending:'待核验',approved:'已核验，等待补装',done:'补装完成',rejected:'已拒绝',withdrawn:'已撤回',old:'不在补装范围'},RPOS=[['dps','输出'],['tank','坦克'],['support','辅助'],['healer','治疗'],['t10','T10']],mfmt=n=>+(n/1e6).toFixed(2)+'m',kfmt=n=>n>=1e6?+(n/1e6).toFixed(1)+'M':Math.round(n/1e3)+'k';
let RGD=LIVE?[]:(()=>{const now=Date.now()/1e3,W0=PV?.battles?.weapons?.[0]?.id||'T8_MAIN_MACE',set=[['主手',W0],['副手','T8_OFF_SHIELD'],['头盔','T8_HEAD_PLATE_SET1'],['衣服','T8_ARMOR_PLATE_SET1'],['鞋子','T8_SHOES_PLATE_SET1'],['披风','T8_CAPEITEM_FW_MARTLOCK'],['坐骑','T8_MOUNT_ARMORED_HORSE']],
  K=[['T8_2H_CLEAVER_HELL','T8_HEAD_LEATHER_SET1','T8_ARMOR_LEATHER_SET2','T8_SHOES_LEATHER_SET1'],['T8_2H_BOW_AVALON','T8_HEAD_LEATHER_SET3','T8_ARMOR_LEATHER_SET1','T8_SHOES_CLOTH_SET1'],['T8_MAIN_FROSTSTAFF_AVALON','T8_OFF_BOOK','T8_HEAD_CLOTH_SET1','T8_ARMOR_CLOTH_SET1','T8_SHOES_CLOTH_SET2']];
 return[[.2,'none'],[1.1,'pending'],[2.3,'done'],[4.2,'none'],[9,'old']].map(([d,st],i)=>({id:'e'+i,ev:482913370-i*7411,at:now-d*86400-3600*i,killer:'示例击杀者'+(i+1),guild:['Morning Star','','SURF','Elevate','KFC'][i],ip:1380+i*23,fame:[412000,268000,530000,197000,301000][i],st,gear:set,kgear:K[i%3],bag:3+i}))})();
if(LIVE){const rgGo=()=>LV.rgP.then(b=>{RGD=LV.rgMap(b);LV.rgDone=1;if(RGD[0]&&!RGD.find(x=>x.id===pgS.rg.sel))pgS.rg.sel=RGD[0].id}).catch(e=>{LV.rgErr=e.message;LV.rgDone=1}).then(()=>{if(focus==='regear')pgRender(1)});rgGo();LV.rgGo=rgGo}
pgS.rg={sel:'e0',pos:{},bag:false,st:{}};const rgSt=d=>pgS.rg.st[d.id]||d.st;
function pgRegear(){if(LIVE&&!RGD.length)return`<div class="rgp"><header class="rgh"><div><h4>补装</h4><p>死亡记录来自官方接口，约有 6～7 分钟延迟</p></div><button class="pgbtn ghost" data-rgref>刷新死亡记录</button></header>${pgEmpty(LV.rgErr||(LV.rgDone?'最近没有死亡记录':'正在读取官方死亡记录…'))}</div>`;const R=pgS.rg,d=RGD.find(x=>x.id===R.sel)||RGD[0],st=rgSt(d),pos=R.pos[d.id]??'tank',recs=RGD.filter(x=>['pending','approved','done','rejected','withdrawn'].includes(rgSt(x)));
 const tag=s=>`<em class="st ${s==='none'?'none':s==='done'?'done':s==='pending'||s==='approved'?'pending':''}">${RGL[s]}</em>`,gi=L=>`<div class="gear">${L.map(x=>wIcon(Array.isArray(x)?x[1]:x)).join('')}</div>`;
 const btn=st==='none'?`<button class="pgbtn big wide" data-rgsub="${d.id}" ${pos?'':'disabled'}>申请补装${pos?'':'（先选位置）'}</button>`:`<button class="pgbtn big wide" disabled>${{pending:'已提交，等待处理',approved:'已提交，等待处理',done:'这条已经补装完成',rejected:'已拒绝',withdrawn:'申请补装',old:'这条死亡不在补装范围（超过 7 天或补装起算前）'}[st]}</button>`;
 return`<div class="rgp"><header class="rgh"><div><h4>补装</h4><p>补装起算 12-01 · 只受理最近 7 天 · 死亡记录来自官方接口，约有 6～7 分钟延迟</p></div><button class="pgbtn ghost" data-rgref>刷新死亡记录</button></header>
<section><h5>我的最近死亡 <u>${RGD.length}</u></h5><p class="hint">只显示最近 10 条；不在补装范围的记录会灰显。</p><ul class="dl">${RGD.map(x=>{const s=rgSt(x);return`<li data-rgsel="${x.id}" class="${x.id===d.id?'on':''}${s==='old'?' old':''}"><div><b>${DT(x.at)}</b><small>#${x.ev}</small></div><div><span>${E(x.killer)}</span><small>${E(x.guild||'无公会')} · IP ${x.ip}</small></div><div class="r"><small>${kfmt(x.fame)} 声望</small>${tag(s)}</div></li>`}).join('')}</ul></section>
<section class="det"><div class="dh"><div><small>#${d.ev}</small><h5>${DT(d.at)} 死亡</h5><p>${E(d.killer)} · ${E(d.guild||'无公会')} · ${kfmt(d.fame)} 声望 · IP ${d.ip}</p></div>${tag(st)}</div>
<div class="gg"><div><small>我 · 死亡时装备</small>${gi(d.gear)}</div><div><small>击杀者 · 击杀者装备</small>${gi(d.kgear)}</div></div>
<button class="bag" data-rgbag>背包里的物品 ${d.bag} 种 ${R.bag?'▴收起':'▾展开'}</button>${R.bag?`<div class="gear sm">${['T8_POTION_HEAL','T8_MEAL_STEW','T7_POTION_ENERGY','T8_2H_TOOL_SIEGEHAMMER','T6_BAG','T8_MEAL_OMELETTE','T7_POTION_STONESKIN'].slice(0,d.bag).map(wIcon).join('')}</div>`:''}
<h6>我的位置</h6><div class="chips sm">${RPOS.map(([k,n])=>`<button data-rgpos="${k}" class="${k===pos?'on':''}" ${st==='none'?'':'disabled'}>${n}</button>`).join('')}</div><p class="hint">默认：坦克（来自当晚 MASS 报名）</p>
<h6>本次补装清单（管理员核对后发放实物）</h6>${st==='old'?pgEmpty('无可补装备'):`<ul class="bl">${d.gear.slice(0,5).map(([n,id])=>`<li>${wIcon(id)}<span>${n}</span><small>${E(itName(id))}</small></li>`).join('')}</ul>`}
${btn}${st==='pending'?`<button class="pgbtn ghost wide" data-rgback="${d.id}">撤回申请</button><p class="hint">管理员核验之前可以撤回，撤回后这条死亡可以重新申请。</p>`:''}</section>
<section><div class="card"><h5>虹吸碎装 / 4.4 觉醒武器补装</h5><p class="hint">1 张截图每个位置只能提交 1 件（主手、副手、头盔、衣服、鞋子各最多 1 件）</p><div class="shot">点击或拖入截图<small>${LIVE?'请到成员站上传':'预览版不上传'}</small></div><button class="pgbtn wide" disabled>先放入截图</button></div>
<h5>我的申请记录</h5>${recs.length?`<ul class="rl">${recs.map(x=>{const s=rgSt(x);return`<li><div><b>补装 · ${RPOS.find(q=>q[0]===(R.pos[x.id]??'tank'))[1]}</b><small>${DT(x.at)}</small></div>${tag(s)}${s==='pending'?`<button class="pgbtn ghost" data-rgback="${x.id}">撤回</button>`:''}</li>`}).join('')}</ul>`:pgEmpty('还没有申请记录')}</section></div>${pgDemo('死亡记录、击杀者和装备是示例；正式版来自官方死亡接口')}`}
/* ---------- 灯塔：风球奖励（按成员站原版三栏：①类别数量 ②截图 | ③队友 | 统计 + 记录） ---------- */
pgS.rw={kind:-1,qty:1,who:[],q:'',shots:0};
function pgReward(){const rw=PV?.reward;if(!rw)return pgEmpty('没有读到奖励数据');const s=pgS.rw,k=rw.kinds[s.kind],n=1+s.who.length,total=k?k.price*s.qty:0,each=Math.floor(total/n),q=s.q.toLowerCase(),cand=q?rw.members.filter(m=>!isMe(m.name)&&!s.who.includes(m.name)&&m.name.toLowerCase().includes(q)).slice(0,10):[],st=rw.stats,H=pgS.rwHist;
 const sub=!s.shots?'先上传截图':!k?'先选奖励类别':`提交审核 · ${k.kind} × ${s.qty}`,stat=(t,x)=>`<div><small>${t}</small><b>${x.balls}</b><i>球</i><b>${x.vortex}</b><i>风</i><b>${mfmt(x.share)}</b><i>分到</i></div>`;
 return`<div class="rgp aw"><header class="rgh"><div><h4>风球奖励</h4><p>上传截图、点选队友，提交后由管理员审核；通过后⟦coin⟧按人数均分入账。</p></div></header>
<section><h5>① 奖励类别和数量</h5><div class="chips kinds">${rw.kinds.map((x,i)=>`<button data-rwk="${i}" class="${i===s.kind?'on':''}">${E(x.kind)}<small>${mfmt(x.price)}</small></button>`).join('')}</div><div class="step"><button data-rwq="-1">−</button><b>${s.qty}</b><button data-rwq="1">+</button><small>1–${rw.max_quantity}</small></div>
<h5>② 截图 <u>${s.shots}/${rw.max_images}</u></h5><button class="shot" data-rwshot>点击或拖入截图<small>也可以直接粘贴(Ctrl+V)${LIVE?'':' · 预览版点一下模拟放入'}</small></button>${s.shots?`<div class="thumbs">${Array.from({length:s.shots},(_,i)=>`<span>截图 ${i+1}<small>已上传</small></span>`).join('')}</div>`:''}</section>
<section><h5>③ 队友 <u>${n} 人参与均分</u></h5><p class="hint">上传队伍面板截图，会自动认出队友。</p><input id="rwq" placeholder="输入游戏 ID 点选；也可一次粘贴多个名字" value="${E(s.q)}" autocomplete="off">${cand.length?`<div class="cand">${cand.map(m=>`<button data-rwadd="${E(m.name)}">${E(m.name)}</button>`).join('')}</div>`:''}
<div class="who"><span class="self">${nameTag(ME_NAME)}<i>自己</i></span>${s.who.map(x=>`<button data-rwdel="${E(x)}">${nameTag(x)}<i>✕</i></button>`).join('')}</div>
<div class="tot"><div><small>总额</small><b>${k?mfmt(total):'—'}</b></div><div><small>每人约</small><b>${k?mfmt(each):'—'}</b></div></div><button class="pgbtn big wide" data-rwsub ${s.shots&&k?'':'disabled'}>${sub}</button></section>
<section><div class="card"><h5>我参与的奖励</h5>${stat('累计',st.total)}${stat('本月',st.month)}${st.total.claims?'':'<p class="hint">还没有审核通过的记录</p>'}${H.length?`<p class="hint">另有 ${H.length} 个待审核，通过后计入。</p>`:''}</div>
<h5>我的奖励记录</h5>${H.length?`<ul class="rl">${H.map((r,i)=>`<li><div><b>${E(r.kind)} ×${r.qty}</b><small>我分得 ${mfmt(r.each)} · ${r.n} 人 · ${DT(r.at).slice(0,5).replace('-','/')}</small></div><em class="st pending">待审核</em><button class="pgbtn ghost" data-rwback="${i}">撤回</button></li>`).join('')}</ul>`:pgEmpty('还没有奖励记录')}</section></div>`}
/* ---------- 金库：战卡 ---------- */
let fcP=null;const loadFaces=()=>fcP||(fcP=(async()=>{for(const c of['cards.css','tiers.css','member-faces.css','new-faces.css']){const l=document.createElement('link');l.rel='stylesheet';l.href='../cards/'+c;document.head.appendChild(l)}
 for(const j of['holo.js','art.js','faces.js','member-faces.js','new-faces.js'])await new Promise((ok,no)=>{const s=document.createElement('script');s.src='../cards/'+j;s.onload=ok;s.onerror=no;document.head.appendChild(s)});return window.GUILDKIT_FACES})().catch(e=>{console.error(e);return null}));
const SN={E:'史诗款',X:'传说款',L:'限量款',bubble:'泡泡款',glitch:'故障款',blaze:'炎魂款',d1:'白金款',d5:'黄金款',d10:'至尊款',d20:'帝王款 · 酒红金',d20k:'帝王款 · 曜石黑',d20g:'帝王款 · 翡翠绿',d20n:'帝王款 · 深海蓝',d20i:'帝王款 · 象牙白',d20p:'帝王款 · 紫晶'},snm=s=>SN[s]||s;
function pgCards(){const c=PV?.cards,a=PVA?.cards;if(!c)return pgEmpty('没有读到战卡数据');const mp=c.mass_progress,col=a?.cards||[],un=a?.style?.unlocked||[],cur=pgS.style??a?.style?.choice;
 const pack=`<div class="pack"><div class="pk5"><i></i><i></i><i></i><i></i><i></i></div><div><h4>一包 5 张</h4><p>参加 MASS 攒抽卡券，也可以直接用⟦coin⟧ 开。</p>
<div class="mp"><span>再参加 <b>${mp.need}</b> 场 MASS 得 1 张券</span><i><u style="width:${Math.round(mp.count%mp.per/mp.per*100)}%"></u></i><small>每 ${mp.per} 场 1 张 · 已累计 ${mp.count} 场</small></div>
<div class="go2"><button class="pgbtn big" data-draw="t" ${c.tickets?'':'disabled'}>用 1 张券开包</button><button class="pgbtn big gold" data-draw="c">花 ${M$(c.price)} 开包</button></div>
${c.next_release?`<p class="pgn">下一批限量卡 ${DT(c.next_release.at)} 放出 · ${c.next_release.count} 张</p>`:''}</div></div>`;
 const IMP=['d20','d20k','d20g','d20n','d20i','d20p'],IMPN={d20:'酒红金',d20k:'曜石黑',d20g:'翡翠绿',d20n:'深海蓝',d20i:'象牙白',d20p:'紫晶'},hasImp=un.some(x=>IMP.includes(x)),solo=un.filter(x=>!IMP.includes(x)),ucnt=solo.length+(hasImp?1:0);
 const idBtn=s=>`<button data-style="${s??''}" class="${(s??'')===(cur??'')?'on':''}"><b class="slot-id" style="--sc:#c9a14a"><span class="slot-name jns${s&&s!=='bubble'?' ns-'+s:''}">${E(ME_NAME)}</span></b><small>${s?snm(s):'默认'}</small></button>`;
 const impOn=IMP.includes(cur??''),impCur=impOn?cur:(IMP.find(x=>un.includes(x))||'d20');
 const impCard=hasImp?`<div class="idimp"><button data-style="${impCur}" class="${impOn?'on':''}"><b class="slot-id" style="--sc:#c9a14a"><span class="slot-name jns ns-${impCur}">${E(ME_NAME)}</span></b><small>帝王款 · ${IMPN[impCur]}</small></button><div class="cp-sw">${IMP.map(k=>`<button data-style="${k}" class="sw sw-${k}" title="${IMPN[k]}" aria-pressed="${impOn&&cur===k}"></button>`).join('')}</div></div>`:'';
 const ids=un.length?`<h5>个性 ID <u>${ucnt}</u></h5><p class="pgi">点一下就换上，MASS 报名表里所有人都能看到。帝王款点下面的小圆点切换配色。</p><div class="ids">${[null,...solo].map(idBtn).join('')}${impCard}</div>`:'';
 const feed=`<h5>最近出货</h5><ul class="pgc feed">${c.recent_limited.map(r=>`<li><span class="ball lim">限</span><div><b>${E(r.title)}</b><small>#${r.serial}/${r.total} · ${DT(r.at)}</small></div>${nameTag(r.who)}</li>`).join('')}</ul>`;
 const book=`<h5>卡册 <u>${col.length}</u></h5>`+(col.length?`<div class="book">${col.map((x,i)=>`<button data-card="${i}" title="${E(x.title)}"><span class="fh" data-fh="${i}"></span><small>${E(x.kind_text||x.title)}${x.count>1?' ×'+x.count:''}</small></button>`).join('')}</div>${pgDemo('卡册用 '+E(PVA.me.name)+' 的收藏演示，卡面是成员站现有的真实卡面')}`:pgEmpty('卡册还是空的'));
 return pgStats([[c.tickets,'抽卡券','hot'],[M$(c.coin),'⟦coin⟧'],[col.length,'卡册'],[ucnt,'个性 ID']])+`<div class="pg2"><section><h5>开包</h5>${pack}${feed}${ids}</section><section>${book}</section></div>`}
function pgFit(host,fz){const c=fz.querySelector('.jc3');if(!c)return;const r=c.getBoundingClientRect(),f=fz.getBoundingClientRect(),h=host.getBoundingClientRect();if(!r.width)return;const k=h.width/r.width;fz.style.transformOrigin='0 0';fz.style.transform=`translate(${(-(r.left-f.left)*k).toFixed(1)}px,${(-(r.top-f.top)*k).toFixed(1)}px) scale(${k.toFixed(4)})`}
const pgFix=b=>({...b,html:b.html.replace(/(["'(])icons\//g,'$1../icons/'),img:typeof b.img==='string'?b.img.replace(/^icons\//,'../icons/'):b.img});
async function pgCardsAfter(){const hosts=[...document.querySelectorAll('#pbody [data-fh]')],big=document.querySelector('#pgbig .fhb');if(!hosts.length&&!big)return;const F=await loadFaces();if(!F)return;const col=PVA.cards.cards;
 let nb=0;for(const el of hosts){if(!el.isConnected)return;if(el.dataset.m)continue;if(nb++)await new Promise(r=>setTimeout(r,16)); // 一帧画一张，不卡飞入
  el.dataset.m=1;try{const b=pgFix(F.build(col[+el.dataset.fh]));el.innerHTML=`<div class="fz tw t-${b.t??1}"><div class="jsc"><div class="jc3 c-${b.r}">${b.html}</div></div></div>`;pgFit(el,el.firstChild)}catch(e){el.textContent='卡面载入失败'}}
 if(big&&!big.dataset.m&&pgS.big!=null){big.dataset.m=1;try{big.innerHTML='<div class="fz"></div>';F.mount(big.firstChild,pgFix(F.build(col[pgS.big])));pgFit(big,big.firstChild)}catch(e){console.error(e)}}}
/* ---------- 海边集市：拍卖 ---------- */
const AU=LIVE?null:(()=>{const r=PV?.auction?.recent?.[0];return r?{...r,id:'demo',status:'live',ends:Date.now()/1e3+5400,top_bid:r.start_price+r.step*6,least:r.start_price+r.step*7,bids:7,mine:false,history:r.history.slice(-6).map((x,i)=>({...x,amount:r.start_price+r.step*(6-i),at:Date.now()/1e3-600*(i+1),me:false}))}:null})();if(AU)AU.top_name=AU.history[0]?.who||AU.top_name;
{const cb=document.querySelectorAll('#top .chip b');if(PV?.account&&cb[1])cb[1].textContent=M$(PV.account.coin)}
function pgAuction(){const a=PV?.auction;if(!a)return pgEmpty('没有读到拍卖数据');const held=AU?.mine?AU.top_bid:0,live=[...a.auctions,...(AU?[AU]:[])];
 const L=live.length?live.map(x=>{const left=Math.max(0,x.ends-Date.now()/1e3),bid=pgS.bid??x.least;return`<article class="lot"><div class="img">⚖</div><div class="inf"><h4>${E(x.name)}${x.id==='demo'?'<u>预览示例</u>':''}</h4><p>起拍 ${M$(x.start_price)} · 每次至少加 ${M$(x.step)} · 已出价 ${x.bids} 次</p>
<div class="now"><span>当前 <b>${M$(x.top_bid)}</b></span>${x.mine?'<em class="st done">你领先</em>':nameTag(x.top_name)}<time>剩 ${Math.floor(left/3600)} 小时 ${Math.floor(left%3600/60)} 分</time></div>
<div class="bidrow"><button data-bidadj="-1">−</button><b>${M$(bid)}</b><button data-bidadj="1">+</button><button class="pgbtn" data-bid ${x.mine?'disabled':''}>${x.mine?'已是最高价':'出价'}</button></div><small class="pgn">出价会冻结对应的⟦coin⟧，被超过后自动解冻；最后 2 小时内有人出价会顺延。</small>
<ul class="his">${x.history.slice(0,6).map(q=>`<li>${q.me?'<b>我</b>':E(q.who)}<span>${M$(q.amount)}</span><time>${DT(q.at)}</time></li>`).join('')}</ul></div></article>`}).join(''):pgEmpty('现在没有进行中的拍卖');
 const D=`<ul class="pgc">${a.recent.map((x,i)=>`<li class="lotd" data-lot="${i}"><span class="ball">⚖</span><div><b>${E(x.name)}</b><small>${E(x.status_text)} · ${x.bids} 次出价 · ${DT(x.settled||x.ends)}</small></div>${x.top_name?nameTag(x.top_name):''}<b class="price">${x.final_price?M$(x.final_price):'—'}</b>${pgS.open===i?`<ul class="his wide">${x.history.map(q=>`<li>${E(q.who)}<span>${M$(q.amount)}</span><time>${DT(q.at)}</time></li>`).join('')}</ul>`:''}</li>`).join('')}</ul><p class="pgn">点一条看出价记录</p>`;
 return pgStats([[M$(a.coin),'⟦coin⟧'],[M$(a.held+held),'出价冻结'],[M$(a.available-held),'可用','hot']])+`<div class="pg2"><section><h5>竞拍中 <u>${live.length}</u></h5>${L}</section><section><h5>已结束 <u>${a.recent.length}</u></h5>${D}</section></div>`}
/* ---------- 风车磨坊：捐精 ---------- */
/* 装备名联想：和成员站同一份官方译名表（../locales.js 里的 ITEM_NAMES），打开捐精页时才加载 */
let itP=null,itL=null;const loadItems=()=>itP||(itP=new Promise(ok=>{if(window.ITEM_NAMES)return ok();const s=document.createElement('script');s.src='../locales.js?v=member-i18n-3-vi2-aw2-wd1-i18n2-cm1-dw1';s.onload=ok;s.onerror=ok;document.head.appendChild(s)}).then(()=>{itL=Object.entries(window.ITEM_NAMES||{}).map(([id,r])=>({id,zh:r[0],en:r[2]||'',key:(r.join(' ')+' '+id).toLowerCase()}));if(focus==='focus')pgRender(1)}));
const foIcon=(id,lv,sz=64)=>id?`https://render.albiononline.com/v1/item/${encodeURIComponent('T8_'+id+(lv>8?'@'+(lv-8):''))}.png?size=${sz}`:'';
function foSug(){const q=pgS.foE.trim().toLowerCase();if(!q||!itL)return[];const h=itL.filter(x=>x.key.includes(q));h.sort((a,b)=>(b.zh.toLowerCase().startsWith(q)-a.zh.toLowerCase().startsWith(q))||a.zh.length-b.zh.length);return h.slice(0,8)}
Object.assign(pgS,{foE:'',foId:'',foName:'',foLv:8,foN:1,foShots:0});
function pgFocus(){const f=PV?.focus;if(!f)return pgEmpty('没有读到捐精数据');loadItems();const mine=pgS.fo.reduce((a,x)=>({focus:a.focus+x.focus,qty:a.qty+x.qty}),{focus:0,qty:0}),B=[...f.board.map(x=>({...x})),...(mine.focus?[{name:ME_NAME,focus:f.totals.week.focus+mine.focus,qty:f.totals.week.qty+mine.qty,count:pgS.fo.length,me:true}]:[])].sort((x,y)=>y.focus-x.focus);
 const S=pgS,sug=S.foId?[]:foSug(),ready=S.foId&&S.foShots&&parseInt(S.foF,10)>0&&S.foN>0,why=!S.foId?'先选装备':!S.foShots?'先放入截图':!(parseInt(S.foF,10)>0)?'填专注点数':'登记';
 const gear=S.foId?`<div class="fogear"><img src="${foIcon(S.foId,S.foLv)}" alt=""><div><b>${E(S.foName)}</b><small>T${S.foLv} · 已锁定</small></div><button class="pgbtn ghost" data-founlock>换一件</button></div>`
  :`<div class="fosearch"><input id="foE" placeholder="${itL?'输入名称搜索，例如 阔刃 / Claymore':'装备名称表载入中…'}" value="${E(S.foE)}" autocomplete="off">${sug.length?`<ul class="fosug">${sug.map((x,i)=>`<li data-fopick="${E(x.id)}" data-foname="${E(x.zh)}"><img src="${foIcon(x.id,S.foLv,40)}" alt="" loading="lazy"><b>${E(x.zh)}</b><small>${E(x.en)}</small></li>`).join('')}</ul>`:S.foE&&itL?'<p class="hint">没有找到，换个关键字试试</p>':''}</div>`;
 const thumbs=S.foShots?`<div class="thumbs">${Array.from({length:S.foShots},(_,i)=>`<span>截图 ${i+1}<small>已上传</small></span>`).join('')}</div>`:'';
 const form=`<div class="fcard"><h5>登记一笔捐精</h5>
<label class="fl">装备</label>${gear}
<div class="frow3"><div><label class="fl">装备等级</label><div class="chips sm">${[8,9,10,11].map(l=>`<button data-folv="${l}" class="${l===S.foLv?'on':''}">T${l}</button>`).join('')}</div></div>
<div><label class="fl">件数</label><div class="step"><button data-fon="-1">−</button><b>${S.foN}</b><button data-fon="1">+</button></div></div>
<div><label class="fl">专注点数</label><input id="foF" inputmode="numeric" placeholder="例如 30000" value="${E(S.foF)}"></div></div>
<label class="fl">截图 <u>${S.foShots}/${f.max_images}</u></label><button class="shot" data-foshot>点击或拖入截图<small>至少 1 张、最多 ${f.max_images} 张：做装备时的专注消耗或成品截图 · 也可以 Ctrl+V 粘贴${LIVE?'':' · 预览版点一下模拟放入'}</small></button>${thumbs}
<p class="hint">提交即计入本周排行，24 小时内可以删掉报错的记录</p><button class="pgbtn big wide" data-fosub ${ready?'':'disabled'}>${why}</button></div>
<div class="fcard"><h5>我的登记</h5>${pgS.fo.length?`<ul class="pgc">${pgS.fo.map((r,i)=>`<li><img class="pw" src="${foIcon(r.id,r.lv,40)}" alt=""><div><b>T${r.lv} ${E(r.name)} × ${r.qty}</b><small>${N$(r.focus)} 专注 · ${DT(r.at)}</small></div><span></span><button class="pgbtn ghost" data-fodel="${i}">删除</button></li>`).join('')}</ul>`:pgEmpty('本周还没有登记')}</div>`;
 const board=`<h5>本周排行 <u>${B.length}</u></h5><ol class="pgr big">${B.map((r,i)=>`<li class="${r.me?'me':''}"><i class="r${i+1}">${i+1}</i>${nameTag(r.name)}<small>${r.qty} 件 · ${r.count} 次</small><b>${N$(r.focus)}</b></li>`).join('')}</ol><p class="pgn">每周一清零重新排名</p>`;
 return pgStats([[N$(f.guild.focus+mine.focus),'本周全会专注','hot'],[f.guild.qty+mine.qty,'件数'],[f.guild.people+(mine.focus?1:0),'参与人数'],[N$(f.totals.week.focus+mine.focus),'我的本周']])+`<div class="fopg"><section>${form}</section><section><div class="fcard">${board}</div></section></div>`}
/* ---------- 复盘（照成员站“复盘”页：我的复盘 + 复盘大厅） ---------- */
const RVP={temp_days:2,grace_hours:48,days:14,newbie_days:7,
 positions:[{id:'dps',name:'DPS',required:true,open:true,source:'video',until:'2027-01-03T12:00:00'},{id:'support',name:'辅助',required:false},{id:'healer',name:'奶妈',required:false},{id:'tank',name:'坦克',required:true,open:true,source:'pending',until:'2026-12-23T22:00:00',expiring:true},{id:'t10',name:'T10',required:true,open:false}],
 grades:[],
 mine:[{id:1,status:'pending',category:'tank',category_name:'坦克',url:'https://www.bilibili.com/video/BV1xx411c7mD/',note:'示例：坦克视角',created:'2026-12-20T21:40:00'},{id:2,status:'approved',category:'dps',category_name:'DPS',grade:'8',grade_name:'8',weapon:'T8_2H_DUALSCIMITAR_UNDEAD',weapon_name:'魔刃双弯刀',comment:'进场时机很好，残血时可以更早拉开。',tags:['进场时机'],url:'https://www.bilibili.com/video/BV1xx411c7mD/',note:'一点点近期的内容',created:'2026-12-18T22:10:00',reviewed:'2026-12-19T10:00:00'}],
 library:[
  {id:'d1',comments:2,category:'tank',category_name:'坦克',grade:'9',grade_name:'9',weapon:'T8_2H_ICEGAUNTLETS_HELL',weapon_name:'恶魔之牙',weapon_family:'hammer',name:'示例成员A',url:'https://www.bilibili.com/video/BV1xx411c7mD/',note:'示例：坦克视角',comment:'开团节奏和控制衔接都很标准，适合新坦克反复看。\n第 3 分钟那次绕后开得非常果断。',tags:['开团控场','走位'],reviewed:'2026-12-20T12:00:00'},
  {id:'d2',comments:1,category:'dps',category_name:'DPS',grade:'8',grade_name:'8',weapon:'T8_2H_DUALSCIMITAR_UNDEAD',weapon_name:'魔刃双弯刀',weapon_family:'sword',name:'示例成员B',url:'https://www.bilibili.com/video/BV1xx411c7mD/',note:'一点点近期的内容',comment:'进场时机很好，残血时可以更早拉开。',tags:['进场时机'],reviewed:'2026-12-19T10:00:00'},
  {id:'d3',comments:0,category:'healer',category_name:'奶妈',grade:'6',grade_name:'6',weapon:'T8_2H_HOLYSTAFF_HELL',weapon_name:'堕神法杖',weapon_family:'holy',name:'示例成员C',url:'https://www.bilibili.com/video/BV1xx411c7mD/',note:'奶妈视角 · 城门战',comment:'抬血及时，注意别站在队伍最前面。',tags:['站位'],reviewed:'2026-12-18T10:00:00'},
  {id:'d4',comments:0,category:'support',category_name:'辅助',grade:'8',grade_name:'8',weapon:'T8_MAIN_ARCANESTAFF_UNDEAD',weapon_name:'虚无轨迹',weapon_family:'arcane',name:'示例成员D',url:'https://www.bilibili.com/video/BV1xx411c7mD/',note:'辅助净化时机',comment:'净化给得很准，能多关注一下后排。',tags:['净化'],reviewed:'2026-12-17T10:00:00'},
  {id:'d5',comments:1,category:'dps',category_name:'DPS',grade:'9',grade_name:'9',weapon:'T8_2H_CROSSBOWLARGE_MORGANA',weapon_name:'灭世弩',weapon_family:'crossbow',name:'示例成员E',url:'https://www.bilibili.com/video/BV1xx411c7mD/',note:'远程输出站位',comment:'输出位置一直在安全距离，技能交得干净。',tags:['站位','输出'],reviewed:'2026-12-16T10:00:00'}]};
const RVG=new Proxy({},{get:(_,g)=>({teach:'g-teach',good:'g-good',pass:'g-ok',improve:'g-imp'})[g]||(+g>=9?'g-teach':+g>=8?'g-good':+g>=6?'g-ok':+g?'g-imp':'')}),rvG=v=>/^\d+$/.test(v.grade||'')?`${v.grade}<small>/10</small>`:E(v.grade_name),RVC=['dps','support','healer','tank'];
let RVD=null,rvLoading=false;
const rvBV=u=>(/bilibili\.com\/video\/(BV[0-9A-Za-z]{10})/.exec(u||'')||[])[1]||'',rvHost=u=>{try{return new URL(u).hostname.replace(/^www\./,'')}catch(e){return''}},rvD=t=>{if(!t)return'';const d=new Date(typeof t==='number'?t*1e3:String(t).replace(" ","T"));return isNaN(d)?String(t).slice(5,16):`${p2(d.getMonth()+1)}-${p2(d.getDate())} ${p2(d.getHours())}:${p2(d.getMinutes())}`};
function rvData(){if(!LIVE)return RVP;if(RVD)return RVD;if(!rvLoading){rvLoading=true;(async()=>{const d=await API('regear-videos'),L=(d.library&&d.library.rows)||[],n=(d.library&&d.library.total)||0;for(let p=2;L.length<n&&p<=12;p++){const x=await API('regear-videos?page='+p),r=(x.library&&x.library.rows)||[];if(!r.length)break;L.push(...r)}return{...d,library:L}})().then(d=>{RVD=d}).catch(e=>{RVD={error:e.message}}).then(()=>{rvLoading=false;if(focus==='review')pgRender(1)})}return null}
function pgReview(){const d=rvData();if(!d)return pgEmpty('正在读取复盘视频…');if(d.error)return pgEmpty(d.error);
 const R=pgS.rv=pgS.rv||{cat:'',url:'',note:'',fc:'',fw:'',fg:'',q:''};
 const why={video:'视频解锁至 ',pending:'审核中，临时开放至 ',newbie:'新人开放至 ',launch:'全员开放至 '};
 const pos=d.positions.map(p=>`<li class="${p.required?(p.open?(p.expiring?'open soon':'open'):'lock'):'free'}"><b>${E(p.name)}</b><small>${!p.required?'不需要视频':p.open?(why[p.source]||'已解锁，到 ')+rvD(p.until)+(p.expiring?' · 即将到期':''):'需要视频'}</small></li>`).join('');
 const cats=d.positions.map(p=>`<button data-rvcat="${p.id}" class="${R.cat===p.id?'on':''}">${E(p.name)}${p.required?'<i>●</i>':''}</button>`).join('');
 const card=v=>{const bv=rvBV(v.url);return`<li class="rvm"><div class="rvm-top">${v.grade?`<b class="rvg ${RVG[v.grade]||''}">${rvG(v)}</b>`:''}<span class="rvpos">${E(v.category_name)}</span>${v.weapon?`<span class="rvwp">${wIcon(v.weapon)}${E(v.weapon_name||'')}</span>`:''}<em class="rvst s-${v.status}">${{pending:'待审核',approved:'已通过',rejected:'已驳回'}[v.status]||''}</em></div>
${v.note?`<b class="rvm-t">${E(v.note)}</b>`:''}${v.comment?`<p class="rvm-cm">${v.status==='rejected'?'驳回原因：':''}${E(v.comment)}</p>`:''}
<div class="rvm-act"><a href="${E(v.url)}" target="_blank" rel="noopener noreferrer nofollow">看视频 ↗ <small>${E(rvHost(v.url))}</small></a><small>${rvD(v.created)}</small>${v.status==='pending'?'<button class="pgbtn ghost" data-rvwd>撤回</button>':''}</div></li>`};
 let L=d.library||[];const cnt={};L.forEach(v=>{const c=v.category==='t10'?'dps':v.category;cnt[c]=(cnt[c]||0)+1});
 const q=R.q.trim().toLowerCase();let rows=L.filter(v=>(!R.fc||(v.category==='t10'?'dps':v.category)===R.fc)&&(!R.fw||v.weapon===R.fw)&&(!R.fg||+v.grade>=+R.fg)&&(!q||[v.name,v.note,v.comment,(v.tags||[]).join(' ')].join(' ').toLowerCase().includes(q)));
 const wm=new Map();L.filter(v=>v.weapon&&(!R.fc||(v.category==='t10'?'dps':v.category)===R.fc)).forEach(v=>wm.set(v.weapon,v.weapon_name));
 const lib=v=>{const bv=rvBV(v.url),play=R.play===v.url+'|'+v.name;return`<li class="rlc c-${v.category}" data-vid="${E(v.id)}"><div class="rlc-m">${play&&bv?`<iframe src="https://player.bilibili.com/player.html?bvid=${bv}&autoplay=1&high_quality=1&danmaku=0" allowfullscreen allow="autoplay; fullscreen"></iframe>`:`<button class="rlc-th" data-rvplay="${E(v.url+'|'+v.name)}" ${bv?'':`data-rvext="${E(v.url)}"`}><span>▶</span>${v.note?`<em>${E(v.note)}</em>`:''}</button>`}${v.grade&&!play?`<b class="rvg ${RVG[v.grade]||''}">${rvG(v)}</b>`:''}${play?'':`<span class="rlc-cat">${E(v.category==='t10'?'DPS':v.category_name)}</span>`}</div>
<div class="rlc-b"><div class="rlc-wp">${v.weapon?`${wIcon(v.weapon)}<b>${E(v.weapon_name||'')}</b>`:'<b class="nowp">未标武器</b>'}</div><div class="rlc-who">${nameTag(v.name)}<small>${rvD(v.reviewed||v.created)}</small></div>
${v.comment?`<p class="rlc-cm" data-rvcm>${E(v.comment)}</p>`:''}${(v.tags||[]).length?`<div class="rlc-tags">${v.tags.slice(0,3).map(t=>`<button data-rvtag="${E(t)}">#${E(t)}</button>`).join('')}</div>`:''}<div class="rlc-act"><a class="rlc-go" href="${E(v.url)}" target="_blank" rel="noopener noreferrer nofollow">▶ 打开视频 ↗</a><button data-rvcm title="成员评论">💬 <b>${v.comments||0}</b></button></div></div></li>`};
 const groups=R.fc?`<ul class="rlgrid">${rows.map(lib).join('')}</ul>`:RVC.map(c=>{const r=rows.filter(v=>(v.category==='t10'?'dps':v.category)===c);return r.length?`<section class="rlsec c-${c}"><h6><i></i>${c==='dps'?'DPS':E(r[0].category_name)} <small>${r.length}</small></h6><ul class="rlgrid">${r.map(lib).join('')}</ul></section>`:''}).join('');
 const t=d.temp_days??3,g=d.grace_hours,n=d.days,nb=d.newbie_days??7;
 return`<div class="rvpg"><section class="rvcard rvmine"><h5>我的复盘视频</h5><p class="hint">标了 ● 的位置要先交对局视频才能申请这个位置的补装：${t?`提交后先临时开放 ${t} 天`:`提交后还没审核也能先申请提交前 ${g} 小时内的死亡`}，管理员审核通过后覆盖提交前 ${g} 小时到提交后 ${n} 天内的死亡${d.low_score?`（DPS 低于 ${d.low_score} 分为 ${d.low_days} 天）`:''}。新人从第一次参加 MASS 起开放 ${nb} 天。到期前⟦bot⟧会私信提醒。</p>
<ul class="rvstate">${pos}</ul><h6>提交新视频</h6><div class="chips sm rvcats">${cats}</div>
<input id="rvu" maxlength="400" placeholder="粘贴视频链接或 B站分享文本（B站 / A站 / YouTube 等）" value="${E(R.url)}" autocomplete="off"><input id="rvn" maxlength="200" placeholder="标题/说明（公开，可选）：哪场、用的什么武器" value="${E(R.note)}" autocomplete="off">
<button class="pgbtn big wide" data-rvsub ${R.cat&&R.url.trim()?'':'disabled'}>${!R.cat?'先选位置':!R.url.trim()?'先粘贴视频链接':'提交视频'}</button>
<ul class="rvlist">${(d.mine||[]).length?d.mine.map(card).join(''):'<li class="rvempty">还没有提交过视频</li>'}</ul></section>
<section class="rvcard rvlib"><h5>复盘大厅 <u>${L.length}</u></h5><div class="rlcats"><button data-rvcf="" class="${!R.fc?'on':''}"><b>全部</b><small>${L.length}</small></button>${RVC.map(c=>{const p=d.positions.find(x=>x.id===c);return p?`<button data-rvcf="${c}" class="c-${c}${R.fc===c?' on':''}"><b>${E(p.name)}</b><small>${cnt[c]||0}</small></button>`:''}).join('')}</div>
<div class="rlfl"><select id="rvg"><option value="">全部评分</option>${['9','8','6'].map(x=>`<option value="${x}" ${R.fg===x?'selected':''}>≥ ${x} / 10</option>`).join('')}</select><input id="rvq" maxlength="30" placeholder="搜成员、标题、标签、点评" value="${E(R.q)}" autocomplete="off"></div>
${wm.size?`<div class="rlw">${[...wm].map(([id,nm])=>`<button data-rvwf="${E(id)}" class="${R.fw===id?'on':''}" title="${E(nm)}">${wIcon(id)}<span>${E(nm)}</span></button>`).join('')}</div>`:''}
<div class="rlbody">${rows.length?groups:'<p class="rvempty">还没有符合条件的视频</p>'}</div></section></div>`}
const PG={review:['复盘',pgReview],me:['我的账目',pgMe],battles:['战报',pgBattles],regear:['补装',pgRegear],reward:['风球奖励',pgReward],cards:['战卡',pgCards],auction:['拍卖',pgAuction],focus:['捐精',pgFocus]};
function pgRender(keep){if(LIVE)return;const s=byId[focus],pg=s&&PG[s.id];if(!pg)return;const body=document.getElementById('pbody'),sc=keep?body.querySelector('.pgbody')?.scrollTop:0,act=document.activeElement?.id;
 body.innerHTML=`<header class="pgh"><i><svg><use href="#i-${s.id}"/></svg></i><div>${s.n!==pg[0]?`<small>${E(s.n)}</small>`:''}<h3>${pg[0]}</h3></div></header><div class="pgbody">${pg[1]()}<p class="pgfoot">${LIVE?'测试入口 · 正式数据只读，提交请到成员站':'预览数据 · 任何提交都不会写入服务器'}</p></div>`;
 const nb=body.querySelector('.pgbody');if(sc)nb.scrollTop=sc;if(act){const e=document.getElementById(act);if(e){e.focus();e.setSelectionRange?.(e.value.length,e.value.length)}}
 document.getElementById('pgbig').className=pgS.big!=null&&s.id==='cards'?'on':'';if(s.id==='cards')pgCardsAfter()}
/* 点评和成员评论的小窗：贴着卡片弹出，卡片不变高（同正式版） */
const RVCM={};let rvOff=null;
const rvCmLi=rows=>rows.length?rows.map((r,i)=>`<li><div>${nameTag(r.name)}<small>${rvD(typeof r.created==='number'?new Date(r.created*1e3).toISOString():r.created)}</small>${r.mine&&!LIVE?`<button data-rvcd="${i}">删除</button>`:''}</div><p>${E(r.text)}</p></li>`).join(''):'<li class="none">还没有评论，来说第一句</li>';
function rvPop(el){document.getElementById('rvpop')?.remove();if(rvOff)removeEventListener('pointerdown',rvOff,true);const card=el.closest('.rlc'),v=(rvData()?.library||[]).find(x=>String(x.id)===card.dataset.vid);if(!v)return;
 const r=card.getBoundingClientRect(),d=document.createElement('div');d.id='rvpop';d.innerHTML=`<button data-rvpx aria-label="关闭">✕</button><div class="rvph">${v.weapon?wIcon(v.weapon):''}<b>${E(v.weapon_name||'未标武器')}</b>${v.grade?`<b class="rvg ${RVG[v.grade]||''}">${rvG(v)}</b>`:''}</div><small>${E(v.name)} · ${E(v.category_name)} · ${rvD(v.reviewed||v.created)}</small>${v.comment?`<h6>管理员点评</h6><p>${E(v.comment)}</p>`:''}<a class="rlc-go" href="${E(v.url)}" target="_blank" rel="noopener noreferrer nofollow">▶ 打开视频 ↗</a><h6>成员评论 <i></i></h6><ul></ul><form><textarea maxlength="300" rows="2" placeholder="说点什么…（公开，最多 300 字）"></textarea><div><small>0 / 300</small><button class="pgbtn" disabled>发表</button></div></form>`;document.body.append(d);
 const w=Math.min(420,innerWidth-32),left=r.right+12+w<innerWidth?r.right+12:Math.max(16,r.left-12-w),put=()=>d.style.cssText=`left:${left}px;top:${Math.min(innerHeight-d.offsetHeight-16,Math.max(16,r.top-20))}px;width:${w}px`;
 const ul=d.querySelector('ul'),n=d.querySelector('h6 i'),f=d.querySelector('form'),ta=f.querySelector('textarea'),bt=f.querySelector('button'),paint=rows=>{ul.innerHTML=rvCmLi(rows);n.textContent=rows.length;const c=document.querySelector(`.rlc[data-vid="${CSS.escape(String(v.id))}"] [data-rvcm] b`);if(c)c.textContent=rows.length;v.comments=rows.length;put()};
 if(LIVE){ul.innerHTML='<li class="none">正在读取评论…</li>';put();API('regear-video-comments?id='+encodeURIComponent(v.id)).then(x=>{if(d.isConnected)paint(x.rows||[])}).catch(e=>{ul.innerHTML=`<li class="none">${E(e.message)}</li>`})}
 else paint(RVCM[v.id]=RVCM[v.id]||[['示例成员F','第 3 分钟那波跟得真快，学到了。'],['示例成员G','请问披风带的是哪件？']].slice(0,v.comments||0).map(([name,text],i)=>({name,text,created:`2026-12-20T2${i}:15:00`})));
 ta.oninput=()=>{f.querySelector('small').textContent=ta.value.length+' / 300';bt.disabled=!ta.value.trim()};
 f.onsubmit=e=>{e.preventDefault();RVCM[v.id].push({name:ME_NAME,text:ta.value.trim(),created:new Date().toISOString(),mine:true});ta.value='';ta.oninput();paint(RVCM[v.id]);ul.scrollTop=1e5};
 ul.onclick=e=>{const b=e.target.closest('[data-rvcd]');if(b){RVCM[v.id].splice(+b.dataset.rvcd,1);paint(RVCM[v.id])}};
 rvOff=e=>{if(!d.contains(e.target)||e.target.closest('[data-rvpx]')){d.remove();removeEventListener('pointerdown',rvOff,true)}};const off=rvOff;setTimeout(()=>{if(off===rvOff)addEventListener('pointerdown',off,true)})}
document.getElementById('panel').addEventListener('click',e=>{const q=x=>e.target.closest(x);let el;
 if(el=q('[data-pgtab]')){pgS.tab[focus]=el.dataset.pgtab;return pgRender()}
 if(el=q('[data-pgsort]')){pgS.sort=el.dataset.pgsort;return pgRender(1)}
 if(el=q('[data-rgsel]')){pgS.rg.sel=el.dataset.rgsel;pgS.rg.bag=false;return pgRender(1)}
 if(q('[data-rgbag]')){pgS.rg.bag=!pgS.rg.bag;return pgRender(1)}
 if(el=q('[data-rgpos]')){pgS.rg.pos[pgS.rg.sel]=el.dataset.rgpos;return pgRender(1)}
 if(el=q('[data-rgsub]')){pgS.rg.st[el.dataset.rgsub]='pending';pgToast('补装申请已提交，等待管理员核验');return pgRender(1)}
 if(el=q('[data-rgback]')){pgS.rg.st[el.dataset.rgback]='none';pgToast('已撤回，这条死亡可以重新申请');return pgRender(1)}
 if(q('[data-rgref]')){if(LIVE){RGD=[];LV.rgDone=0;LV.rgErr='';LV.loadRg();LV.rgGo();return pgRender(1)}return pgToast('预览版没有连官方死亡接口',1)}
 if(el=q('[data-rwk]')){pgS.rw.kind=+el.dataset.rwk;return pgRender(1)}
 if(el=q('[data-rwq]')){pgS.rw.qty=cl(pgS.rw.qty+ +el.dataset.rwq,1,PV.reward.max_quantity);return pgRender(1)}
 if(q('[data-rwshot]')){const s=pgS.rw;if(s.shots>=PV.reward.max_images)return pgToast('最多 '+PV.reward.max_images+' 张',1);s.shots++;return pgRender(1)}
 if(el=q('[data-rwadd]')){pgS.rw.who.push(el.dataset.rwadd);pgS.rw.q='';return pgRender(1)}
 if(el=q('[data-rwdel]')){pgS.rw.who=pgS.rw.who.filter(n=>n!==el.dataset.rwdel);return pgRender(1)}
 if(q('[data-rwsub]')){const s=pgS.rw,k=PV.reward.kinds[s.kind],n=1+s.who.length;pgS.rwHist.unshift({kind:k.kind,qty:s.qty,n,each:Math.floor(k.price*s.qty/n),at:Date.now()/1e3});pgS.rw={kind:-1,qty:1,who:[],q:'',shots:0};pgToast('已提交，申请号 A'+(1000+pgS.rwHist.length)+'，等待管理员审核。');return pgRender(1)}
 if(el=q('[data-rwback]')){pgS.rwHist.splice(+el.dataset.rwback,1);pgToast('已撤回奖励申请');return pgRender(1)}
 if(el=q('[data-draw]')){return pgToast(el.dataset.draw==='t'?'预览版不会真的用券':'预览版不会真的扣⟦coin⟧',1)}
 if(el=q('[data-card]')){pgS.big=+el.dataset.card;const b=document.getElementById('pgbig'),x=PVA.cards.cards[pgS.big];b.innerHTML=`<div class="fhb"></div><p><b>${E(x.title)}</b><small>${E(x.rarity_text||'')} · ${E(x.kind_text||'')}${x.data?.serial?` · #${x.data.serial}/${x.data.total}`:''}</small></p><button data-bigx>关闭</button>`;b.className='on';return pgCardsAfter()}
 if(el=q('[data-rvcat]')){(pgS.rv=pgS.rv||{}).cat=el.dataset.rvcat;return pgRender(1)}
 if(el=q('[data-rvcf]')){pgS.rv.fc=el.dataset.rvcf;pgS.rv.fw='';return pgRender(1)}
 if(el=q('[data-rvwf]')){pgS.rv.fw=pgS.rv.fw===el.dataset.rvwf?'':el.dataset.rvwf;return pgRender(1)}
 if(el=q('[data-rvtag]')){pgS.rv.q=el.dataset.rvtag;return pgRender(1)}
 if(el=q('[data-rvplay]')){if(el.dataset.rvext){open(el.dataset.rvext,'_blank','noopener');return}pgS.rv.play=el.dataset.rvplay;return pgRender(1)}
 if(el=q('[data-rvcm]')){rvPop(el);return}
 if(el=q('[data-rvsub]')){pgToast(LIVE?'测试入口只读，请到成员站提交':'预览版不会真的提交');pgS.rv.url='';pgS.rv.note='';return pgRender(1)}
 if(el=q('[data-rvwd]')){pgToast(LIVE?'测试入口只读，请到成员站撤回':'预览版不会真的撤回');return}
 if(el=q('[data-style]')){pgS.style=el.dataset.style;pgToast('已换上'+(pgS.style?snm(pgS.style):'默认样式'));return pgRender(1)}
 if(el=q('[data-bidadj]')){const x=AU;pgS.bid=Math.max(x.least,(pgS.bid??x.least)+ +el.dataset.bidadj*x.step);return pgRender(1)}
 if(q('[data-bid]')){const x=AU,v=pgS.bid??x.least,av=PV.auction.available;if(v>av)return pgToast('可用⟦coin⟧ 不够（可用 '+M$(av)+'）',1);x.history.unshift({who:ME_NAME,amount:v,at:Date.now()/1e3,me:true});x.top_bid=v;x.least=v+x.step;x.bids++;x.mine=true;x.top_name=ME_NAME;pgS.bid=null;pgToast('出价成功，已冻结 '+M$(v));return pgRender(1)}
 if(el=q('[data-lot]')){pgS.open=pgS.open===+el.dataset.lot?null:+el.dataset.lot;return pgRender(1)}
 if(el=q('[data-fopick]')){pgS.foId=el.dataset.fopick;pgS.foName=el.dataset.foname;pgS.foE='';return pgRender(1)}
 if(q('[data-founlock]')){pgS.foId='';pgS.foName='';return pgRender(1)}
 if(el=q('[data-folv]')){pgS.foLv=+el.dataset.folv;return pgRender(1)}
 if(el=q('[data-fon]')){pgS.foN=cl(pgS.foN+ +el.dataset.fon,1,999);return pgRender(1)}
 if(q('[data-foshot]')){if(pgS.foShots>=PV.focus.max_images)return pgToast('最多 '+PV.focus.max_images+' 张',1);pgS.foShots++;return pgRender(1)}
 if(q('[data-fosub]')){const f=parseInt(pgS.foF,10);if(!pgS.foId||!pgS.foShots||!(f>0))return;pgS.fo.unshift({focus:f,qty:pgS.foN,id:pgS.foId,name:pgS.foName,lv:pgS.foLv,at:Date.now()/1e3});pgToast('已登记 T'+pgS.foLv+' '+pgS.foName+' × '+pgS.foN+' · '+N$(f)+' 专注');Object.assign(pgS,{foF:'',foN:1,foShots:0});return pgRender(1)}
 if(el=q('[data-fodel]')){pgS.fo.splice(+el.dataset.fodel,1);pgToast('已删除');return pgRender(1)}});
document.getElementById('panel').addEventListener('change',e=>{if(e.target.id==='rvg'){pgS.rv.fg=e.target.value;pgRender(1)}});
document.getElementById('panel').addEventListener('input',e=>{const t=e.target;if(t.id==='rvu'){pgS.rv.url=t.value;const m=/(https?:\/\/[^\s<>"'【】]+)/.exec(t.value),ti=/【([^】]{1,60})】/.exec(t.value);if(m&&ti&&!pgS.rv.note){pgS.rv.url=m[1];pgS.rv.note=ti[1]}pgRender(1);return}if(t.id==='rvn'){pgS.rv.note=t.value;return}if(t.id==='rvq'){pgS.rv.q=t.value;pgRender(1);return}if(t.id==='rwq'){pgS.rw.q=t.value;pgRender(1)}else if(t.id==='foF'){pgS.foF=t.value.replace(/\D/g,'');const b=document.querySelector('[data-fosub]'),ok=pgS.foId&&pgS.foShots&&parseInt(pgS.foF,10)>0;if(b&&pgS.foId&&pgS.foShots){b.disabled=!ok;b.textContent=ok?'登记':'填专注点数'}}else if(t.id==='foE'){pgS.foE=t.value;pgRender(1)}else if(t.id==='foQ')pgS.foQ=t.value.replace(/\D/g,'')});
document.getElementById('panel').addEventListener('keydown',e=>{if(e.target.tagName==='INPUT')e.stopPropagation()});
document.getElementById('pgbig').addEventListener('click',e=>{if(e.target.closest('[data-bigx]')||e.target.id==='pgbig'){pgS.big=null;document.getElementById('pgbig').className=''}});
setInterval(()=>{if(focus==='auction'&&(pgS.tab.auction||'live')==='live'&&document.activeElement?.tagName!=='INPUT')pgRender(1)},30000);
/* ---------- 和岛连接：main.js 飞到某处时发 isle:go，这里打开对应面板 ---------- */
const panel=$('panel'),sky=$('sky');panel.classList.add('pg');
// 报名表按 2100 宽排版，整体缩放到放得下，字不会挤
// 天空 HUD：各队是一块块玻璃屏，按弧形朝向观众排开；先摆正量出实际占地，再缩放到放得下
let hudK=1,hudKey='';const hudT=(y=0,p=0)=>{board.style.transform=`translate(-50%,-50%) scale(${(hudK*(1-Math.abs(y)*.34)).toFixed(4)}) rotateX(${(p*20).toFixed(2)}deg) rotateY(${(-y*20).toFixed(2)}deg)`};
function arc(){const ss=[...board.querySelectorAll('.ov2 section')],W=board.offsetWidth;for(const e of ss){const c=ss.length<2?0:Math.max(-1,Math.min(1,(e.offsetLeft+e.offsetWidth/2-W/2)/(W/2)));e.style.transform=`translateZ(${(c*c*70).toFixed(0)}px) rotateY(${(-c*7).toFixed(1)}deg)`}}
const box=()=>{const a=[...board.querySelectorAll('header,.ov2 section')].map(e=>e.getBoundingClientRect()),cx=innerWidth/2;return{w:2*Math.max(cx-Math.min(...a.map(r=>r.left)),Math.max(...a.map(r=>r.right))-cx),h:Math.max(...a.map(r=>r.bottom))-Math.min(...a.map(r=>r.top))}};
// 先按宽度定缩放，再用剩下的高度把每行撑高；最上面 14px，最下面让出底栏
function fit(){if(focus!=='mass'||!board.querySelector('header'))return;board.classList.toggle('sm',innerWidth<1600);arc();hudK=1;const all=curT==='all',H=innerHeight-14-100,n=all?20:10,set=v=>board.style.setProperty('--rh',v+'px');board.style.transform='translate(-50%,-50%)';board.style.top=14+H/2+'px';set(all?28:46);
 let b=box(),k=Math.min((innerWidth-44)/b.w,1.25);board.style.setProperty('--hm',Math.round(182/k)+'px');const d=(H/k-b.h)/n;set(Math.max(all?25:40,Math.min(all?38:60,(all?28:46)+d)).toFixed(1));b=box();hudK=Math.min((innerWidth-44)/b.w,H/b.h,1.25);board.style.setProperty('--hm',Math.round(182/hudK)+'px');hudT();hudKey=''}
globalThis.__hud=(y,p)=>{if(focus!=='mass')return;const k=y.toFixed(3)+p.toFixed(3);if(k!==hudKey){hudKey=k;hudT(y,p)}};
new ResizeObserver(fit).observe(board);addEventListener('resize',fit);
const start=i=>{const a=SES[i];if(!a)return 0;let t=Date.parse(String(a.start).slice(0,16)+':00+08:00');if(!LIVE){const day=864e5;while(t<Date.now())t+=day}return t};
const cdTxt=()=>{const T0=SES.map((_,i)=>start(i)),d=T0.find(t=>t>Date.now())??0,s=Math.floor((d-Date.now())/1e3);return !T0.length?'--':d?`${p2(Math.floor(s/3600))}:${p2(Math.floor(s/60)%60)}:${p2(s%60)}`:'已开组'};
const cds=()=>{const t=cdTxt();document.querySelectorAll('[data-cd]').forEach(e=>{if(e.textContent!==t)e.textContent=t})};setInterval(cds,1000);
new MutationObserver(()=>{cds();if(focus==='mass')fit()}).observe(board,{childList:true});
const cdOf=i=>{const d=start(i)-Date.now(),q=Math.floor(d/1e3);return d<=0?'已开组':q>=86400?`${Math.floor(q/86400)} 天后`:`${p2(Math.floor(q/3600))}:${p2(Math.floor(q/60)%60)}:${p2(q%60)}`};
let tdK='';const tdTick=()=>document.querySelectorAll('#tdS [data-ci]').forEach(e=>{const t=cdOf(+e.dataset.ci);if(e.textContent!==t)e.textContent=t});setInterval(tdTick,1000);
const massLine=()=>{const a=SES[0];return a?`${LIVE?String(a.start).slice(5,10):'今晚'} ${[...new Set(SES.map(x=>hhmm(x.start)))].join(' / ')} · 已报 ${a.rows.filter(r=>r.member).length}/${a.rows.length}`:''};
globalThis.__today=()=>{const ic='<svg><use href="#i-mass"/></svg>',h=SES.length?SES.map((x,i)=>{const me=!!myRow(i),c=f=>{const a=x.rows.filter(r=>!!r.bomb===f);return[a.filter(r=>r.member).length,a.length]},[m,M]=c(false),[b,B]=c(true);return `<button class="tk${me?' ok':''}" data-go="mass" data-si="${i}">${ic}<span><b>${hhmm(x.start)} MASS ${me?'已报名':'未报名'}</b><small>${LIVE&&String(x.start).slice(0,10)!==new Date(Date.now()+288e5).toISOString().slice(0,10)?String(x.start).slice(5,10)+' · ':''}主团 ${m}/${M}${B?` · BS ${b}/${B}`:''}</small></span><em data-ci="${i}">${cdOf(i)}</em></button>`}).join(''):`<button class="tk off" data-go="mass">${ic}<span><b>${LIVE&&LV.massErr?'MASS 暂时读不到':'暂无开放的 MASS'}</b><small>${LIVE&&LV.massErr?'正在自动重试':'开放后会显示在这里'}</small></span><em></em></button>`,g=(LV.draws||[]).filter(d=>!d.joined&&d.ends*1000>Date.now()).slice(0,1).map(()=>`<button class="tk" data-dw="1"><svg><use href="#i-reward"/></svg><span><b>有抽奖可以参加</b><small>免费参加，到点自动开奖</small></span><em></em></button>`).join(''),H=h+g;if(H.replace(/<em.*?<\/em>/g,'')!==tdK){tdK=H.replace(/<em.*?<\/em>/g,'');$('tdS').innerHTML=H}cds()};
$('tdS').addEventListener('click',e=>{if(e.target.closest('[data-dw]')&&LIVE){__isle.go('auction');ORG.last.auction='draw';let k=0;const t=setInterval(()=>{ORG.to('draw');ORG.bar();if(++k>40||ORG.cur!=='auction'||(ORG.f?.classList.contains('ok')&&ORG.f.contentWindow.location.hash==='#draw'))clearInterval(t)},250);return}const b=e.target.closest('[data-si]');if(b&&SES[+b.dataset.si]){curS=+b.dataset.si;pending=null;if(!busy)renderBoard()}});
{let c=PV?.cards,a=PV?.account;const B=PV?.battles?.battles?.[0];const hdr=()=>{$('hdCoin').textContent=a?M$(a.coin):c?M$(c.coin):'--';$('hdName').textContent=ME_NAME;if(c){$('tdCard').textContent=c.tickets?`${c.tickets} 张抽卡券可用`:'没有抽卡券';$('tdCardS').textContent=c.tickets?'点这里去拆卡':'看看卡册'}};hdr();
 // 从功能页回来：余额、抽卡券、补装跟着更新
 LV.fresh=id=>{Promise.all([API('summary').catch(()=>null),API('cards').catch(()=>null)]).then(([x,y])=>{if(x)a={...a,coin:x.coin};if(y)c=y;hdr();lab()});if(id==='regear'){LV.loadRg();LV.rgErr='';LV.rgGo()}};
 const set=(id,t)=>{const e=document.querySelector(`.lb[data-go="${id}"] small`);if(e&&t&&T(t)!==e.textContent)e.textContent=t};const lab=()=>{if(LIVE){set('me','账目与名牌');set('mass','暂无开放的 MASS');set('battles','公会战报');set('regear',$('tdRg').textContent);set('review','提交视频、看点评');set('cards','拆卡与卡册');set('auction','公会拍卖');set('focus','登记专注、看排行');set('reward','风球奖励')}set('me',a&&'⟦coin⟧ '+M$(a.coin));set('cards',c&&c.tickets+' 张抽卡券');set('mass',massLine());set('battles',B&&`最近一场 击杀 ${B.kills} · 死亡 ${B.deaths}`)};
 const rg=()=>{const n=RGD.filter(x=>(pgS.rg.st[x.id]||x.st)==='pending').length;const w=LIVE&&!LV.rgDone;$('tdRg').textContent=w?'正在读取补装…':LIVE&&LV.rgErr?'补装暂时读不到':n?`${n} 件补装等待审核`:'没有等待审核的补装'};__today();rg();lab();setInterval(()=>{rg();lab()},3000)}
/* 正式模式下除报名表外，每个页面直接用原版成员站自己的页面（同源内嵌），只去掉它的侧栏和顶栏；提交由原版页面自己发 */
const ORG={
 R:{me:[['profile','我的'],['home','首页'],['accounts','账目'],['history','MASS记录']],battles:[['battles','战报']],regear:[['regear','补装']],review:[['review','复盘']],cards:[['cards','战卡'],['raffle','抽奖']],auction:[['auction','拍卖'],['draw','抽奖']],focus:[['focus','捐精']],reward:[['award','奖励']]},
 f:null,cur:null,last:{},
 CSS:'#pcSb,#pcSlab,#pcSweep,#pcRet,html[data-pc] body>#nav#nav,html:not([data-pc]) body>#nav#nav,html[data-pc] body>header,body>header,body>.demo-banner,body>.site-sync-status,body>footer,#guildkit-splash{display:none!important}html[data-pc]{--pc-sb:0px!important}html[data-pc] body{padding:0!important}html[data-pc] #view{border-radius:0!important}',
 site(h){h=(h||'').replace(/^#/,'').split(/[?/]/)[0]||'home';if(h==='mass')return'mass';if(h==='battle')return'battles';if(h==='honors'||h==='badges')return'me';return Object.keys(this.R).find(k=>this.R[k].some(x=>x[0]===h))},
 load(){if(this.f)return;try{sessionStorage.setItem('guildkit-splash','1')}catch{}const f=this.f=document.createElement('iframe');f.title='成员站页面';f.src='/#'+(this.cur?this.last[this.cur]:'profile');$('obF').appendChild(f);
  // 每次载入（包括页面自己刷新）都重新去掉侧栏、接上按键和路由
  const hook=()=>{let w;try{w=f.contentWindow;if(!w||w.location.pathname!=='/'||w.__isle)return false;w.__isle=1}catch{return false}
   f.classList.remove('ok');$('obW').textContent='正在打开…';
   // 页面没点开时让它以为在后台：不再每几秒取一次数据，点开时立刻更新
   for(const[k,v]of[['hidden',()=>document.hidden||(!this.cur&&f.classList.contains('ok'))],['visibilityState',()=>w.document.hidden?'hidden':'visible']])Object.defineProperty(w.document,k,{get:v,configurable:true});
   const F=w.fetch.bind(w);w.fetch=(u,o)=>F(u,o).then(r=>{if(r.status===401&&!/\/api\/(login|activate)/.test(String(u&&u.url||u)))LV.expired();return r});
   w.addEventListener('hashchange',()=>this.sync());w.addEventListener('keydown',e=>{if(e.key==='Escape'&&!e.defaultPrevented&&!w.document.querySelector('dialog[open],[role=dialog]')){window.focus();__isle.go(null)}});
   const dress=()=>{const d=w.document;if(!d.head||d.getElementById('isleCss'))return;const s=d.createElement('style');s.id='isleCss';s.textContent=this.CSS;d.head.appendChild(s)};dress();
   const go=()=>{dress();const fix=L=>{for(const r of L){if(r.cssRules&&r.cssRules.length)fix(r.cssRules);if(!r.style)continue;for(const p of['height','min-height','max-height']){const v=r.style.getPropertyValue(p),n=/100vh - (\d+)px|-(\d+)px \+ 100vh/.exec(v),k=n&&+(n[1]||n[2]);if(k>=80)r.style.setProperty(p,v.replace(n[0],`100vh - ${k-80}px`),r.style.getPropertyPriority(p))}}};for(const s of w.document.styleSheets)try{fix(s.cssRules)}catch{}
    let k=0;const rdy=setInterval(()=>{const a=w.document.body.dataset.auth;if(a==='in'&&!w.document.documentElement.hasAttribute('data-boot')){clearInterval(rdy);f.classList.add('ok');this.sync()}else if(++k>160){clearInterval(rdy);$('obW').textContent='页面没有打开，请返回岛上再试一次';if(a==='out')API('session').then(x=>{if(!x.logged)LV.expired()}).catch(()=>{})}},100)};
   w.document.readyState==='complete'?go():w.addEventListener('load',go);return true};
  let t0=Date.now();const tick=setInterval(()=>{if(hook()||Date.now()-t0>30000)clearInterval(tick)},4);f.addEventListener('load',hook)},
 to(h){const w=this.f&&this.f.contentWindow;if(w&&w.__isle&&w.location.hash!=='#'+h)w.location.replace('/#'+h)},
 bar(){const t=this.R[this.cur],w=this.f&&this.f.contentWindow;if(!t)return;let nav=null;try{nav=w.document.getElementById('nav')}catch{}const L=t.filter(x=>x[0]!=='raffle'||(nav&&nav.querySelector('a[href="#raffle"]')));$('obT').textContent=t[0][1];$('obTabs').innerHTML=L.length>1?L.map(x=>`<button data-ob="${x[0]}"${x[0]===this.last[this.cur]?' class="on"':''}>${x[1]}</button>`).join(''):''},
 // 在原版页面里点链接跳到别的板块时，岛也跟着换
 sync(){const w=this.f.contentWindow,h=w.location.hash.slice(1),s=this.site(h);if(!this.cur)return;if(s==='mass'){this.to(this.last[this.cur]);__isle.go('mass');return}if(!s)return;const b=h.split(/[?/]/)[0]||'home';this.last[s]=this.R[s].some(x=>x[0]===b)?b:this.R[s][0][0];if(s!==this.cur)__isle.go(s);else this.bar()},
 open(id){const o=$('orig'),was=this.cur;this.cur=id;o.classList.toggle('on',!!id);document.body.classList.toggle('orig',!!id);if(!id)return;this.last[id]=(this.f&&this.site(this.f.contentWindow.location.hash)===id&&this.last[id])||this.R[id][0][0];this.bar();this.load();if(!was)try{const d=this.f.contentWindow.document;d.dispatchEvent(new d.defaultView.Event('visibilitychange'))}catch{}if(this.site(this.f.contentWindow.location.hash)!==id)this.to(this.last[id])}};
if(LIVE){$('obTabs').addEventListener('click',e=>{const b=e.target.closest('[data-ob]');if(b){ORG.last[ORG.cur]=b.dataset.ob;ORG.to(b.dataset.ob);ORG.bar()}});
 if(LV.unread)document.querySelector('#nav [data-go=me]').insertAdjacentHTML('beforeend',`<em class="nb" title="新徽章">${LV.unread>99?'99+':LV.unread}</em>`);
 setTimeout(()=>ORG.load(),3500)} // 进岛后空闲时先把页面备好，点开就不用等
function show(id){document.getElementById('rvpop')?.remove();$('fwp')?.remove();$('pgbig').className='';focus=id;const m=id==='mass';sky.classList.toggle('on',m);$('rally').classList.toggle('on',m);
 if(m){curT='all';flt='';pending=pendLv=null;renderBoard();fit();board.classList.remove('rise');void board.offsetWidth;board.classList.add('rise');setTimeout(()=>board.classList.remove('rise'),1500)}
 if(LIVE){const was=ORG.cur;ORG.open(m?null:id);if(was&&!id)LV.fresh(was);if(m)sync()}else if(id&&!m){pgS.big=null;pgS.open=null;pgRender();panel.classList.remove('on');void panel.offsetWidth;panel.classList.add('on')}else panel.classList.remove('on')}
addEventListener('isle:go',e=>{if(e.detail!==focus)show(e.detail)});
// Esc 先关最上面的小窗，再关面板；在输入框里按数字不会跳走
addEventListener('keydown',e=>{const typing=/INPUT|TEXTAREA|SELECT/.test(e.target.tagName);if(e.key==='Escape'){const pop=$('fwp')||$('rvpop');if(pop){pop.remove();e.stopImmediatePropagation()}else if($('pgbig').className){pgS.big=null;$('pgbig').className='';e.stopImmediatePropagation()}else if(typing){e.target.blur();e.stopImmediatePropagation()}}else if(typing)e.stopImmediatePropagation()},true);
if(Q.get('pg')){const[a,b]=Q.get('pg').split('.');if(b)pgS.tab[a]=b}
function itName(id){const N=window.ITEM_NAMES||{},b=String(id).split('@')[0].replace(/^T\d+_/,'');return (N[b]?.[0]||b.replace(/_/g,' ').toLowerCase())+' '+(/^T\d+/.exec(id)?.[0]||'')}
loadItems().then(()=>{if(focus==='regear')pgRender(1)});
/* 右上角：语言和换回经典版 */
{const sl=$('hdLang');if(sl){sl.innerHTML=Object.entries(LANGS).map(([k,n])=>`<option value="${k}">${n}</option>`).join('');sl.value=lang();sl.disabled=false;
 sl.onchange=()=>{const c=sl.value,w=ORG.f&&ORG.f.contentWindow;setLang(c);let e=null;try{e=w&&w.__isle&&w.document.body.dataset.auth==='in'&&w.document.getElementById('language')}catch{}
  if(e){e.value=c;e.dispatchEvent(new w.Event('change'))}else if(LIVE)API('language',{lang:c}).catch(()=>pgToast('语言没有保存成功，请重试',1))};
 sl.onkeydown=ev=>ev.stopPropagation();
 addEventListener('isle:lang',()=>{sl.value=lang();if(focus==='mass'){renderBoard();fit()}})}
 const v=$('hdVer');if(v)v.onclick=()=>{try{localStorage.setItem('guildkit-ver','classic')}catch{}location.href='/'}}
globalThis.__pg={S:pgS,render:pgRender,show,get focus(){return focus},my:()=>SES.map((x,i)=>myRow(i)?.key||null)};
if(globalThis.__isle?.cur)show(__isle.cur);document.body.classList.add('data');
