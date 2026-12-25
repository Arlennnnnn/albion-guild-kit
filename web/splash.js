/* 开屏动画的占位：直接进入页面。想做自己的开屏，实现同样三个方法，结束后派发 'guildkit:done' 即可。 */
window.GuildSplash = {
  prepare() {},
  start() { this.skip(); return true; },
  skip() { document.documentElement.removeAttribute('data-boot'); setTimeout(() => document.dispatchEvent(new CustomEvent('guildkit:done')), 0); },
};
