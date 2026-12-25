'use strict';
// 登录：公会成员ID + 6位数字密码；首次登录自己设置密码，并在进入前选择语言。
const lgCopy={
 title:['登录⟦guild⟧','登入⟦guild⟧','Sign in to ⟦guild_en⟧','เข้าสู่ระบบ ⟦guild_en⟧','⟦guild_en⟧ 로그인','Đăng nhập ⟦guild_en⟧'],
 sub:['用公会成员ID和6位数字密码登录','使用公會成員ID與6位數字密碼登入','Use your guild member ID and a 6-digit password','ใช้ ID สมาชิกกิลด์และรหัสผ่าน 6 หลัก','길드원 ID와 6자리 비밀번호로 로그인','Dùng ID thành viên guild và mật khẩu 6 số'],
 id:['公会成员ID','公會成員ID','Guild member ID','ID สมาชิกกิลด์','길드원 ID','ID thành viên guild'],
 idHint:['就是游戏里的角色名','即遊戲內的角色名稱','Your in-game character name','ชื่อตัวละครในเกม','게임 속 캐릭터 이름','Tên nhân vật trong game của bạn'],
 pwd:['6位数字密码','6位數字密碼','6-digit password','รหัสผ่าน 6 หลัก','6자리 비밀번호','Mật khẩu 6 số'],
 login:['登录','登入','Sign in','เข้าสู่ระบบ','로그인','Đăng nhập'],
 first:['第一次登录？输入ID和想用的密码，下一步确认即可。','第一次登入？輸入ID與想用的密碼，下一步確認即可。','First time? Enter your ID and the password you want; you will confirm it next.','ครั้งแรก? ใส่ ID และรหัสผ่านที่ต้องการ แล้วยืนยันในขั้นถัดไป','처음이신가요? ID와 원하는 비밀번호를 입력하고 다음 단계에서 확인하세요.','Lần đầu? Nhập ID và mật khẩu bạn muốn; bạn sẽ xác nhận ở bước tiếp theo.'],
 setupTitle:['首次登录 · 设置密码','首次登入 · 設定密碼','First sign-in · set a password','เข้าสู่ระบบครั้งแรก · ตั้งรหัสผ่าน','첫 로그인 · 비밀번호 설정','Đăng nhập lần đầu · đặt mật khẩu'],
 setupNote:['这个ID还没有密码。请确认你要用的6位数字密码，设置后请记住它。','這個ID還沒有密碼。請確認要使用的6位數字密碼，設定後請記住。','This ID has no password yet. Confirm the 6-digit password you want, and remember it.','ID นี้ยังไม่มีรหัสผ่าน ยืนยันรหัสผ่าน 6 หลักที่ต้องการ และจำไว้','이 ID에는 아직 비밀번호가 없습니다. 사용할 6자리 비밀번호를 확인하고 기억하세요.','ID này chưa có mật khẩu. Xác nhận mật khẩu 6 số bạn muốn và ghi nhớ nó.'],
 confirm:['再输入一次密码','再輸入一次密碼','Enter the password again','ใส่รหัสผ่านอีกครั้ง','비밀번호 다시 입력','Nhập lại mật khẩu'],
 setupBtn:['设置密码并登录','設定密碼並登入','Set password and sign in','ตั้งรหัสผ่านและเข้าสู่ระบบ','비밀번호 설정 후 로그인','Đặt mật khẩu và đăng nhập'],
 back:['返回','返回','Back','กลับ','뒤로','Quay lại'],
 chooseTitle:['选择语言','選擇語言','Choose your language','เลือกภาษา','언어 선택','Chọn ngôn ngữ'],
 chooseNote:['以后可以在页面右上角随时更改。','之後可隨時在頁面右上角更改。','You can change it any time from the top-right menu.','เปลี่ยนได้ตลอดจากมุมขวาบน','나중에 오른쪽 위에서 언제든 바꿀 수 있습니다.','Bạn có thể đổi bất cứ lúc nào từ menu góc trên bên phải.'],
 checking:['正在确认登录状态…','正在確認登入狀態…','Checking your session…','กำลังตรวจสอบ…','로그인 상태 확인 중…','Đang kiểm tra phiên đăng nhập…'],
 needId:['请输入公会成员ID。','請輸入公會成員ID。','Enter your guild member ID.','กรุณาใส่ ID สมาชิกกิลด์','길드원 ID를 입력하세요.','Nhập ID thành viên guild của bạn.'],
 digits:['密码是6位数字。','密碼是6位數字。','The password is 6 digits.','รหัสผ่านคือตัวเลข 6 หลัก','비밀번호는 숫자 6자리입니다.','Mật khẩu gồm 6 chữ số.'],
 mismatch:['两次输入的密码不一致。','兩次輸入的密碼不一致。','The two passwords do not match.','รหัสผ่านสองครั้งไม่ตรงกัน','두 비밀번호가 일치하지 않습니다.','Hai mật khẩu không khớp.'],
 wrong:['ID或密码不正确。','ID或密碼不正確。','Wrong ID or password.','ID หรือรหัสผ่านไม่ถูกต้อง','ID 또는 비밀번호가 올바르지 않습니다.','Sai ID hoặc mật khẩu.'],
 locked:['尝试次数过多，请10分钟后再试。','嘗試次數過多，請10分鐘後再試。','Too many attempts. Try again in 10 minutes.','ลองหลายครั้งเกินไป โปรดลองใหม่ใน 10 นาที','시도 횟수가 너무 많습니다. 10분 후 다시 시도하세요.','Thử quá nhiều lần. Hãy thử lại sau 10 phút.'],
 noMember:['名册里没有这个在会成员，请确认ID。','名冊裡沒有這個在會成員，請確認ID。','No active guild member with this ID. Check the spelling.','ไม่พบสมาชิกที่ใช้ ID นี้ ตรวจตัวสะกด','이 ID의 길드원을 찾을 수 없습니다. 철자를 확인하세요.','Không có thành viên guild nào với ID này. Kiểm tra lại chính tả.'],
 hasPwd:['这个ID已经设置过密码，请直接登录。','這個ID已經設定過密碼，請直接登入。','This ID already has a password. Sign in instead.','ID นี้ตั้งรหัสผ่านแล้ว กรุณาเข้าสู่ระบบ','이 ID는 이미 비밀번호가 있습니다. 로그인하세요.','ID này đã có mật khẩu. Hãy đăng nhập.'],
 weak:['请换一个6位数字密码，不要用相同数字或123456等连续数字。','密碼太容易猜，請換一個。','That password is too easy to guess.','รหัสผ่านเดาง่ายเกินไป','추측하기 쉬운 비밀번호입니다.','Mật khẩu này quá dễ đoán.'],
 offline:['连接失败，请检查网络后重试。','連線失敗，請檢查網路後重試。','Connection failed. Check your network and retry.','เชื่อมต่อไม่สำเร็จ ลองใหม่','연결 실패. 네트워크를 확인하세요.','Kết nối thất bại. Kiểm tra mạng và thử lại.']
};
const lgNames=['简体中文','繁體中文','English','ไทย','한국어','Tiếng Việt'];
lgCopy.cloudFirst=['首次使用：在 KOOK 或 Discord 发送 /网站，点击“打开成员网站”即可设置密码。','首次使用：在 KOOK 或 Discord 發送 /網站，點擊「打開成員網站」即可設定密碼。','First time? Send /网站 in KOOK or Discord and tap “Open member site” to set your password.','ครั้งแรก: ส่ง /网站 ใน KOOK หรือ Discord แล้วกดเปิดเว็บไซต์สมาชิกเพื่อตั้งรหัสผ่าน','처음 사용: KOOK 또는 Discord에서 /网站 명령 후 회원 사이트 열기를 눌러 비밀번호를 설정하세요.','Lần đầu? Gửi /网站 trong KOOK hoặc Discord và chạm “Mở trang thành viên” để đặt mật khẩu.'];
lgCopy.activationTitle=['设置登录密码','設定登入密碼','Set your password','ตั้งรหัสผ่าน','로그인 비밀번호 설정','Đặt mật khẩu của bạn'];
lgCopy.activationNote=['只需设置一次，以后用游戏ID和密码登录。','只需設定一次，之後用遊戲ID與密碼登入。','Set it once. Next time, use your game ID and password.','ตั้งครั้งเดียว ครั้งต่อไปใช้ ID เกมและรหัสผ่าน','한 번만 설정하세요. 다음부터 게임 ID와 비밀번호로 로그인하세요.','Đặt một lần. Lần sau dùng ID game và mật khẩu.'];
lgCopy.activationExpired=['链接已失效，请回 KOOK 或 Discord 重新发送 /网站，再点“打开成员网站”。','連結已失效，請回 KOOK 或 Discord 重新發送 /網站，再點「打開成員網站」。','This link expired. Send /网站 in KOOK or Discord again and tap “Open member site”.','ลิงก์หมดอายุ ส่ง /网站 ใน KOOK หรือ Discord อีกครั้งแล้วกดเปิดเว็บไซต์สมาชิก','링크가 만료되었습니다. KOOK 또는 Discord에서 /网站 명령을 다시 보내고 회원 사이트 열기를 누르세요.','Liên kết đã hết hạn. Gửi lại /网站 trong KOOK hoặc Discord và nhấn “Mở trang thành viên”.'];
const lgt=k=>lgCopy[k]?.[languages.indexOf(lang)]||lgCopy[k]?.[2]||k;
const auth={checked:false,logged:false,viewer:null,step:'form',busy:false,error:'',intro:true,draft:{name:'',password:'',confirm:''}};
function activationFromAddress(){
  if(!window.GUILDKIT_CLOUD_MODE||!location.hash.startsWith('#activate='))return '';
  try{return new URLSearchParams(location.hash.slice(1)).get('activate')||''}catch{return ''}
}
auth.activation=activationFromAddress();
function syncActivationAddress(){
  const token=activationFromAddress();
  if(token===auth.activation)return false;
  auth.activation=token;auth.error='';auth.step='form';auth.draft={name:'',password:'',confirm:''};
  if(token){auth.logged=false;auth.viewer=null;window.__viewer=null;}
  return true;
}
// KOOK may reuse its webview and navigate only the fragment; deferred scripts do not rerun.
window.addEventListener('hashchange',()=>{if(syncActivationAddress())render()});
window.addEventListener('pageshow',()=>{if(syncActivationAddress())render()});
// 未登录时不请求数据接口（避免定时器刷出一堆 401）；会话中途过期则回到登录页。
const authPaths=['session','login','setup','activate','logout','language'];
const siteApiBeforeLogin=siteApi;
siteApi=async(path,data)=>{
  if(!auth.logged&&!authPaths.includes(path))throw Object.assign(Error('offline'),{status:401});
  try{return await siteApiBeforeLogin(path,data)}
  catch(error){if(error.status===401&&auth.logged&&!authPaths.includes(path)){auth.logged=false;auth.viewer=null;window.__viewer=null;auth.step='form';auth.error='';render()}throw error}
};
// 没存过语言时，登录页先按浏览器语言显示；选定之后才保存。
try{if(!localStorage.getItem('guildkit-demo-language')){const n=(navigator.language||'').toLowerCase();lang=/^zh-(tw|hk|mo)|hant/.test(n)?'zh-TW':n.startsWith('zh')?'zh-CN':n.startsWith('th')?'th':n.startsWith('ko')?'ko':n.startsWith('vi')?'vi':n.startsWith('en')?'en':'zh-CN'}}catch{}
function lgError(error){const m=String(error?.message||'');if(error?.status===429||m.includes('尝试次数'))return lgt('locked');if(m.includes('激活入口已失效'))return lgt('activationExpired');if(m.includes('不正确'))return lgt('wrong');if(m.includes('名册里'))return lgt('noMember');if(m.includes('已经设置'))return lgt('hasPwd');if(m.includes('容易猜'))return lgt('weak');if(m.includes('6 位数字')||m.includes('6位数字'))return lgt('digits');return lgt('offline')}
// 片头只在登录页（看到登录表单时）播一次；已登录之后的应用内不播任何片头。
// New opening owns the entrance. Keep the login card static after the reveal.
function consumeIntro(){auth.intro=false;return false}
let firstFrameScheduled=false;
let firstDocumentReady=document.readyState==='complete';
function revealFirstFrame(){
  if(!auth.checked||!firstDocumentReady||firstFrameScheduled||!document.documentElement.hasAttribute('data-boot'))return;
  firstFrameScheduled=true;
  requestAnimationFrame(()=>{auth.intro=false;document.documentElement.removeAttribute('data-boot');startBootSplash()});
}
document.addEventListener('DOMContentLoaded',()=>{firstDocumentReady=true;revealFirstFrame()},{once:true});
// 已登录成员每次从网址/KOOK链接/书签打开网站：先全屏播一次开屏动画（和登录页同一段），再淡出到首页。
// 同一个浏览器标签页里刷新不再播；点一下或按任意键跳过；系统设了“减少动态效果”的不播。站内切换页面不播。
// Same-tab refresh and in-app navigation keep the existing no-repeat policy.
function prepareBootSplash(viewer){
 if(!document.documentElement.hasAttribute('data-boot')||!window.GuildSplash)return;
 try{if(sessionStorage.getItem('guildkit-splash'))return}catch{}
 window.GuildSplash.prepare({lang:viewer?.lang||lang});
}
function startBootSplash(){
 if(!document.getElementById('guildkit-splash'))return;
 if(window.GuildSplash?.start()){try{sessionStorage.setItem('guildkit-splash','1')}catch{}}
}
function lgCard(inner,intro=false){return `<section class="login-stage ${intro?'intro':''}"><div class="intro-flash" aria-hidden="true">${Array.from({length:9},(_,i)=>`<span style="--i:${i}">⟦guild_en⟧ ⟦guild_en⟧ ⟦guild_en⟧ ⟦guild_en⟧ ⟦guild_en⟧ ⟦guild_en⟧</span>`).join('')}</div><div class="login-logo" aria-label="⟦guild_en⟧"><b>⟦guild_en⟧</b></div><div class="login-body">${inner}</div></section>`}
function loginForm(){const d=auth.draft;return lgCard(`<form id="loginForm" autocomplete="on"><input id="loginName" name="username" aria-label="${esc(lgt('id'))}" autocomplete="username" autocapitalize="off" spellcheck="false" maxlength="100" value="${esc(d.name)}" placeholder="${esc(lgt('id'))}" required><input id="loginPassword" name="password" aria-label="${esc(lgt('pwd'))}" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="6" autocomplete="current-password" value="${esc(d.password)}" placeholder="••••••" required>${auth.error?`<p class="login-error" role="alert">${esc(auth.error)}</p>`:''}<button class="login-submit" ${auth.busy?'disabled':''}>${lgt('login')}</button>${window.GUILDKIT_CLOUD_MODE?`<p class="login-note">${esc(lgt('cloudFirst'))}</p>`:''}</form>`,consumeIntro())}
function activationForm(){const d=auth.draft;return lgCard(`<form id="activateForm"><h1 class="login-heading">${esc(lgt('activationTitle'))}</h1><label class="login-field">${esc(lgt('pwd'))}<input id="loginPassword" name="new-password" aria-label="${esc(lgt('pwd'))}" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="6" autocomplete="new-password" value="${esc(d.password)}" required></label><label class="login-field">${esc(lgt('confirm'))}<input id="setupConfirm" name="confirm-password" aria-label="${esc(lgt('confirm'))}" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="6" autocomplete="new-password" value="${esc(d.confirm)}" required></label>${auth.error?`<p class="login-error" role="alert">${esc(auth.error)}</p>`:''}<button class="login-submit" ${auth.busy?'disabled':''}>${esc(lgt('setupBtn'))}</button><p class="login-note">${esc(lgt('activationNote'))}</p></form>`,consumeIntro())}
function setupForm(){const d=auth.draft;return lgCard(`<form id="setupForm"><input value="${esc(d.name)}" aria-label="${esc(lgt('id'))}" readonly><input id="setupConfirm" aria-label="${esc(lgt('confirm'))}" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="6" autocomplete="new-password" value="${esc(d.confirm)}" placeholder="${esc(lgt('confirm'))}" required>${auth.error?`<p class="login-error" role="alert">${esc(auth.error)}</p>`:''}<button class="login-submit" ${auth.busy?'disabled':''}>${lgt('setupBtn')}</button><button type="button" class="login-back" id="setupBack">${lgt('back')}</button></form>`)}
function languagePick(){return lgCard(`<div class="lang-grid">${languages.map((code,i)=>`<button class="lang-choice" data-pick-lang="${code}" ${auth.busy?'disabled':''}>${lgNames[i]}</button>`).join('')}</div>${auth.error?`<p class="login-error" role="alert">${esc(auth.error)}</p>`:''}`)}
login=()=>{if(!auth.checked)return lgCard('');if(auth.logged&&!auth.viewer?.lang)return languagePick();if(auth.activation)return activationForm();return auth.step==='setup'?setupForm():loginForm()};
const renderBeforeLogin=render;
render=()=>{s.logged=auth.logged&&!!auth.viewer?.lang;document.body.dataset.auth=s.logged?'in':'out';if(!s.logged){const dialog=$('#dialog');if(dialog?.open)dialog.close()}renderBeforeLogin();revealFirstFrame()};
function startMemberData(){try{startShared();refreshRealProfile()}catch{}}
function afterAuth(viewer){
  window.GUILDKIT_MEMBERSHIP=null;
  let last='';try{last=localStorage.getItem('guildkit-last-viewer')||''}catch{}
  if(last&&last!==viewer.id){try{s=seed();localStorage.removeItem('guildkit-shared-outbox');localStorage.removeItem('guildkit-before-shared-sync')}catch{}realProfile=null}
  try{localStorage.setItem('guildkit-last-viewer',viewer.id)}catch{}
  auth.logged=true;auth.viewer=viewer;window.__viewer=viewer;auth.step='form';auth.error='';auth.activation='';auth.draft={name:'',password:'',confirm:''};
  if(viewer.lang){lang=viewer.lang;try{localStorage.setItem('guildkit-demo-language',lang)}catch{}}
  if(!location.hash||location.hash==='#'||window.GUILDKIT_CLOUD_MODE&&location.hash.startsWith('#activate='))location.hash='home';
  startMemberData();render();
}
async function submitLogin(){
  if(syncActivationAddress())return render();
  const d=auth.draft;d.name=d.name.trim();
  if(!d.name&&!auth.activation){auth.error=lgt('needId');return render()}
  if(!/^\d{6}$/.test(d.password)){auth.error=lgt('digits');return render()}
  if(auth.activation&&(new Set(d.password).size===1||['123456','654321','012345'].includes(d.password))){auth.error=lgt('weak');return render()}
  if(auth.activation&&d.password!==d.confirm){auth.error=lgt('mismatch');return render()}
  const token=auth.activation;
  auth.busy=true;auth.error='';render();
  try{const r=await siteApi(token?'activate':'login',token?{token,password:d.password}:{name:d.name,password:d.password});if(token!==activationFromAddress()){syncActivationAddress();return}if(r.state==='setup'){auth.step='setup';d.confirm=''}else afterAuth(r.viewer)}
  catch(error){if(token!==activationFromAddress()){syncActivationAddress();return}auth.error=lgError(error);d.password='';d.confirm=''}
  finally{auth.busy=false;render()}
}
async function submitSetup(){
  const d=auth.draft;
  if(!/^\d{6}$/.test(d.confirm)){auth.error=lgt('digits');return render()}
  if(d.confirm!==d.password){auth.error=lgt('mismatch');return render()}
  auth.busy=true;auth.error='';render();
  try{const r=await siteApi('setup',{name:d.name,password:d.password});afterAuth(r.viewer)}
  catch(error){auth.error=lgError(error);if(String(error.message).includes('已经设置')){auth.step='form';d.password='';d.confirm=''}}
  finally{auth.busy=false;render()}
}
async function pickLanguage(code){
  if(auth.busy)return;auth.busy=true;auth.error='';render();
  try{await siteApi('language',{lang:code});lang=code;auth.viewer.lang=code;try{localStorage.setItem('guildkit-demo-language',code)}catch{}}
  catch(error){auth.error=lgError(error)}
  finally{auth.busy=false;render()}
}
window.memberLogout=async()=>{try{await siteApi('logout',{})}catch{}auth.logged=false;auth.viewer=null;window.__viewer=null;auth.step='form';auth.error='';auth.draft={name:'',password:'',confirm:''};if(location.hash!=='#home')location.hash='home';render()};
const bindBeforeLogin=bind;
bind=()=>{
  bindBeforeLogin();
  const d=auth.draft;
  $('#loginName')?.addEventListener('input',e=>{d.name=e.target.value});
  $('#loginPassword')?.addEventListener('input',e=>{e.target.value=e.target.value.replace(/\D/g,'').slice(0,6);d.password=e.target.value});
  $('#setupConfirm')?.addEventListener('input',e=>{e.target.value=e.target.value.replace(/\D/g,'').slice(0,6);d.confirm=e.target.value});
  $('#loginForm')?.addEventListener('submit',e=>{e.preventDefault();submitLogin()});
  $('#activateForm')?.addEventListener('submit',e=>{e.preventDefault();submitLogin()});
  $('#setupForm')?.addEventListener('submit',e=>{e.preventDefault();submitSetup()});
  $('#setupBack')?.addEventListener('click',()=>{auth.step='form';auth.error='';d.password='';d.confirm='';render()});
  document.querySelectorAll('[data-pick-lang]').forEach(b=>b.onclick=()=>pickLanguage(b.dataset.pickLang));
};
// 右上角换语言时，同步保存到账号，下次登录沿用。
$('#language')?.addEventListener('change',e=>{if(auth.logged)siteApi('language',{lang:e.target.value}).then(()=>{if(auth.viewer)auth.viewer.lang=e.target.value}).catch(()=>{})});
// 排查用：地址后加 ?debug=1 会在左下角显示“页面加载次数 / 渲染次数 / 启动后秒数”。切底部栏时加载次数若增加，就说明页面真的重新加载了。
if(new URLSearchParams(location.search).get('debug')==='1'){
  let loads=0;try{loads=Number(sessionStorage.getItem('guildkit-debug-loads')||0)+1;sessionStorage.setItem('guildkit-debug-loads',String(loads))}catch{}
  let renders=0;const renderBeforeDebug=render;render=function(){renders++;return renderBeforeDebug.apply(this,arguments)};
  const box=document.createElement('div');box.style.cssText='position:fixed;left:6px;bottom:78px;z-index:99999;background:rgba(0,0,0,.75);color:#fff;font:11px/1.4 monospace;padding:4px 7px;border-radius:6px;pointer-events:none';
  document.body.appendChild(box);const born=performance.now();
  setInterval(()=>{box.textContent='loads '+loads+' · renders '+renders+' · '+Math.round((performance.now()-born)/1000)+'s'},500);
}
(async function checkSession(){
  try{const r=await siteApi('session');auth.checked=true;prepareBootSplash(r.viewer);if(r.logged&&!auth.activation){afterAuth(r.viewer)}else render()}
  catch{auth.checked=true;auth.error=lgt('offline');render()}
})();
render();
