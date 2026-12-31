'use strict';

(() => {
  const byId = (id) => document.getElementById(id);
  const els = {
    quitTop: byId('quit-btn'),
    quitBottom: byId('quit-btn-bottom'),
    form: byId('download-form'),
    urlInput: byId('url-input'),
    urlShell: byId('url-shell'),
    urlError: byId('url-error'),
    urlHint: byId('url-hint'),
    urlMessage: byId('url-message'),
    pasteBtn: byId('paste-btn'),
    outputInput: byId('output-input'),
    pickFolderBtn: byId('pick-folder-btn'),
    allParts: byId('all-parts'),
    advancedToggle: byId('advanced-toggle'),
    advancedPanel: byId('advanced-panel'),
    cookieInput: byId('cookie-input'),
    pickCookieBtn: byId('pick-cookie-btn'),
    clearCookieBtn: byId('clear-cookie-btn'),
    downloadBtn: byId('download-btn'),
    downloadBtnLabel: byId('download-btn-label'),
    openFolderBtn: byId('open-folder-btn'),
    previewStatus: byId('preview-status'),
    previewIdle: byId('preview-idle'),
    previewIdleText: byId('preview-idle-text'),
    previewLoading: byId('preview-loading'),
    previewResult: byId('preview-result'),
    previewCover: byId('preview-cover'),
    previewCoverImg: byId('preview-cover-img'),
    previewTitle: byId('preview-video-title'),
    previewUploader: byId('preview-uploader'),
    previewTags: byId('preview-tags'),
    dock: byId('dock'),
    dockStateLabel: byId('dock-state-label'),
    progressStatus: byId('progress-status'),
    progressPercent: byId('progress-percent'),
    progressTrack: byId('progress-track'),
    progressFill: byId('progress-fill'),
    progressStats: byId('progress-stats'),
    statSpeed: byId('stat-speed'),
    statEta: byId('stat-eta'),
    statSize: byId('stat-size'),
    dockIdle: byId('dock-idle'),
    dockRunning: byId('dock-running'),
    dockDone: byId('dock-done'),
    dockError: byId('dock-error'),
    doneOpenFolder: byId('done-open-folder'),
    retryBtn: byId('retry-btn'),
    cancelBtn: byId('cancel-btn'),
    dockSideTitle: byId('dock-side-title'),
    dockSideText: byId('dock-side-text'),
    logPanel: byId('log-panel'),
    logHint: byId('log-hint'),
    logTerminal: byId('log-terminal'),
    toast: byId('toast'),
  };

  const state = {
    config: null,
    busy: false,
    quitting: false,
    jobId: null,
    pollTimer: null,
    pollErrors: 0,
    inspectTimer: null,
    inspectSeq: 0,
    lastInspectUrl: '',
    previewState: 'idle',
    coverSrc: '',
    logsKey: '',
    lastSnapshot: null,
    toastTimer: null,
  };

  const IDLE_PREVIEW_TEXT = '把链接放进来，这里会出现封面和标题。';

  // ------------------------------------------------------------------ helpers
  async function api(path, options = {}) {
    const init = { method: options.method || 'GET', headers: {} };
    if (options.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    let response;
    try {
      response = await fetch(path, init);
    } catch (err) {
      throw new Error('无法连接本地服务，请重新双击启动器。');
    }
    let data;
    try {
      data = await response.json();
    } catch (err) {
      throw new Error('本地服务返回了无法识别的内容。');
    }
    if (!response.ok || !data || data.ok === false) {
      throw new Error((data && data.error) || `请求失败（${response.status}）`);
    }
    return data;
  }

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function showToast(message, kind = 'info', duration = 3600) {
    window.clearTimeout(state.toastTimer);
    els.toast.textContent = message;
    els.toast.dataset.kind = kind;
    els.toast.hidden = false;
    requestAnimationFrame(() => els.toast.classList.add('is-visible'));
    state.toastTimer = window.setTimeout(() => {
      els.toast.classList.remove('is-visible');
      state.toastTimer = window.setTimeout(() => { els.toast.hidden = true; }, 200);
    }, duration);
  }

  function formatBytes(bytes) {
    const value = Number(bytes);
    if (!Number.isFinite(value) || value <= 0) return '—';
    if (value >= 1024 * 1024 * 1024) return `${(value / 1024 / 1024 / 1024).toFixed(2)} GB`;
    if (value >= 1024 * 1024) return `${(value / 1024 / 1024).toFixed(1)} MB`;
    return `${Math.max(1, Math.round(value / 1024))} KB`;
  }

  function formatSpeed(speed) {
    const value = Number(speed);
    if (!Number.isFinite(value) || value <= 0) return '—';
    if (value >= 1024 * 1024) return `${(value / 1024 / 1024).toFixed(2)} MB/s`;
    return `${Math.round(value / 1024)} KB/s`;
  }

  function formatEta(seconds) {
    const total = Math.max(0, Math.round(Number(seconds)));
    if (!Number.isFinite(total)) return '—';
    const hours = Math.floor(total / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    const secs = total % 60;
    if (hours > 0) return `${hours}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    return `${minutes}:${String(secs).padStart(2, '0')}`;
  }

  function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  // ------------------------------------------------------------- URL handling
  function looksLikeBiliUrl(raw) {
    const text = String(raw || '').trim();
    if (!text) return false;
    if (/^[Bb][Vv][0-9A-Za-z]{10}$/.test(text) || /^[Aa][Vv]\d+$/.test(text)) return true;
    const match = text.match(/https?:\/\/[^\s<>"']+/);
    const candidate = match ? match[0] : text;
    try {
      const url = new URL(candidate);
      if (url.protocol !== 'http:' && url.protocol !== 'https:') return false;
      const host = url.hostname.toLowerCase();
      const allowed = host === 'bilibili.com' || host.endsWith('.bilibili.com')
        || host === 'b23.tv' || host === 'bili2233.cn' || host.endsWith('.bili2233.cn');
      if (!allowed) return false;
      if (['bilibili.com', 'www.bilibili.com', 'm.bilibili.com'].includes(host)
        && (url.pathname === '/' || url.pathname === '')) return false;
      return true;
    } catch (err) {
      return false;
    }
  }

  function showUrlError(message) {
    els.urlError.textContent = message;
    els.urlError.hidden = false;
    els.urlShell.classList.add('is-invalid');
    els.urlInput.setAttribute('aria-invalid', 'true');
  }

  function clearUrlError() {
    els.urlError.textContent = '';
    els.urlError.hidden = true;
    els.urlShell.classList.remove('is-invalid');
    els.urlInput.setAttribute('aria-invalid', 'false');
  }

  // ---------------------------------------------------------------- inspection
  function cancelInspect() {
    window.clearTimeout(state.inspectTimer);
    state.inspectTimer = null;
    state.inspectSeq += 1;
    state.previewState = 'idle';
    state.lastInspectUrl = '';
  }

  function setPreviewStatus(text, dataState) {
    els.previewStatus.textContent = text;
    els.previewStatus.dataset.state = dataState;
  }

  function resetPreviewIdle(text = IDLE_PREVIEW_TEXT) {
    setPreviewStatus('等待链接', 'idle');
    els.previewLoading.hidden = true;
    els.previewResult.hidden = true;
    els.previewIdle.hidden = false;
    els.previewIdleText.textContent = text;
    state.previewState = 'idle';
  }

  function showPreviewLoading() {
    setPreviewStatus('解析中', 'loading');
    els.previewIdle.hidden = true;
    els.previewResult.hidden = true;
    els.previewLoading.hidden = false;
    state.previewState = 'loading';
  }

  function makeTag(text, variant) {
    const span = document.createElement('span');
    span.className = 'preview-tag' + (variant ? ` preview-tag--${variant}` : '');
    span.textContent = text;
    return span;
  }

  function renderPreview(data) {
    els.previewLoading.hidden = true;
    els.previewIdle.hidden = true;
    els.previewResult.hidden = false;
    setPreviewStatus('已识别', 'ready');
    els.previewTitle.textContent = data.title || '未命名视频';
    els.previewUploader.textContent = data.uploader ? `UP · ${data.uploader}` : '';

    const tags = [];
    if (data.duration) tags.push(makeTag(data.duration, 'mint'));
    if (data.is_multi) tags.push(makeTag(`合集 · ${data.parts_count} P`, 'pink'));
    else tags.push(makeTag('单个视频', ''));
    tags.push(makeTag('MP4', ''));
    els.previewTags.replaceChildren(...tags);

    const cover = els.previewCover;
    const img = els.previewCoverImg;
    const newSrc = data.cover_url || '';
    img.alt = newSrc ? `《${data.title || '视频'}》封面` : '';
    if (newSrc !== state.coverSrc) {
      state.coverSrc = newSrc;
      cover.classList.add('is-fallback');
      if (newSrc) {
        img.onload = () => cover.classList.remove('is-fallback');
        img.onerror = () => {
          cover.classList.add('is-fallback');
          img.removeAttribute('src');
        };
        img.src = newSrc;
      } else {
        img.removeAttribute('src');
      }
    } else if (newSrc && img.complete && img.naturalWidth > 0) {
      cover.classList.remove('is-fallback');
    }
    state.previewState = 'ready';
  }

  function renderPreviewNote() {
    setPreviewStatus('未读到封面', 'note');
    els.previewLoading.hidden = true;
    els.previewResult.hidden = true;
    els.previewIdle.hidden = false;
    els.previewIdleText.textContent = '暂时没读到封面和标题，仍可以直接下载这条视频。';
    state.previewState = 'note';
  }

  function scheduleInspect(immediate = false) {
    window.clearTimeout(state.inspectTimer);
    const raw = els.urlInput.value.trim();
    if (!looksLikeBiliUrl(raw)) return;
    if (!immediate && raw === state.lastInspectUrl && state.previewState === 'ready') return;
    state.inspectTimer = window.setTimeout(() => { inspectUrl(raw); }, immediate ? 0 : 450);
  }

  async function inspectUrl(raw) {
    const seq = ++state.inspectSeq;
    showPreviewLoading();
    try {
      const response = await api('/api/inspect', { method: 'POST', body: { url: raw } });
      if (seq !== state.inspectSeq) return;
      state.lastInspectUrl = raw;
      renderPreview(response.data);
    } catch (err) {
      if (seq !== state.inspectSeq) return;
      renderPreviewNote();
    }
  }

  function handleUrlChanged(immediate = false) {
    clearUrlError();
    const raw = els.urlInput.value.trim();
    if (!raw) {
      cancelInspect();
      resetPreviewIdle();
      return;
    }
    if (looksLikeBiliUrl(raw)) {
      scheduleInspect(immediate);
    } else {
      cancelInspect();
      resetPreviewIdle();
    }
  }

  // --------------------------------------------------------------- dock / job
  function updateDock(snapshot) {
    const dockState = ['running', 'done', 'error', 'cancelled'].includes(snapshot.state) ? snapshot.state : 'idle';
    els.dock.dataset.state = dockState;
    const labels = { idle: '准备就绪', running: '下载中', done: '已完成', error: '下载失败', cancelled: '已取消' };
    els.dockStateLabel.textContent = labels[dockState];
    els.dockStateLabel.dataset.state = dockState;

    let percent = null;
    if (dockState === 'done') percent = 100;
    else if (typeof snapshot.percent === 'number' && Number.isFinite(snapshot.percent)) {
      percent = clamp(snapshot.percent, 0, 100);
    }
    if (dockState === 'idle') percent = 0;

    const rounded = percent === null ? 0 : Math.round(percent);
    els.progressPercent.textContent = percent === null ? '—' : `${rounded}%`;
    if (dockState === 'running' && percent === null) {
      els.progressTrack.classList.add('is-indeterminate');
      els.progressTrack.removeAttribute('aria-valuenow');
      els.progressTrack.setAttribute('aria-valuetext', '正在下载');
    } else {
      els.progressTrack.classList.remove('is-indeterminate');
      els.progressTrack.setAttribute('aria-valuenow', String(rounded));
      els.progressTrack.removeAttribute('aria-valuetext');
      els.progressFill.style.width = `${rounded}%`;
    }

    let statusText = snapshot.status || '';
    if (dockState === 'idle') statusText = '粘贴一条链接，下载进度会在这里出现。';
    if (dockState === 'done') statusText = snapshot.status || '已保存到本地';
    if (dockState === 'error') {
      statusText = snapshot.error ? `下载失败：${snapshot.error}` : (snapshot.status || '下载失败，请查看下方日志。');
    }
    if (dockState === 'cancelled') statusText = snapshot.status || '下载已取消。';
    els.progressStatus.textContent = statusText;

    const showStats = dockState === 'running'
      && (snapshot.speed || snapshot.eta || (typeof snapshot.downloaded === 'number' && snapshot.downloaded > 0));
    els.progressStats.hidden = !showStats;
    if (showStats) {
      els.statSpeed.textContent = snapshot.speed ? `速度 ${formatSpeed(snapshot.speed)}` : '速度 —';
      els.statEta.textContent = (typeof snapshot.eta === 'number' && snapshot.eta > 0)
        ? `剩余 ${formatEta(snapshot.eta)}` : '剩余 —';
      els.statSize.textContent = snapshot.downloaded ? `已接收 ${formatBytes(snapshot.downloaded)}` : '已接收 —';
    }

    els.dockIdle.hidden = dockState !== 'idle';
    els.dockRunning.hidden = dockState !== 'running';
    els.dockDone.hidden = dockState !== 'done';
    els.dockError.hidden = dockState !== 'error' && dockState !== 'cancelled';
    if (dockState === 'cancelled') {
      els.dockSideTitle.textContent = '下载已取消。';
      els.dockSideText.textContent = '当前视频没有下载完，可以重试继续。';
    } else if (dockState === 'error') {
      els.dockSideTitle.textContent = '这条没下成。';
      els.dockSideText.textContent = '检查一下日志，或换个链接再试。';
    }

    const logs = Array.isArray(snapshot.logs) ? snapshot.logs : [];
    const key = `${logs.length}|${logs[logs.length - 1] || ''}`;
    if (key !== state.logsKey) {
      state.logsKey = key;
      const terminal = els.logTerminal;
      const atBottom = terminal.scrollHeight - terminal.scrollTop - terminal.clientHeight < 30;
      terminal.textContent = logs.length ? logs.join('\n') : '等待 yt-dlp 输出…';
      if (logs.length) {
        if (atBottom || dockState === 'error') terminal.scrollTop = terminal.scrollHeight;
        els.logHint.textContent = dockState === 'running' ? `已接收 ${logs.length} 行` : `共 ${logs.length} 行`;
      } else {
        els.logHint.textContent = '展开查看 yt-dlp 输出';
      }
    }
  }

  function bringDockIntoView() {
    const rect = els.dock.getBoundingClientRect();
    const viewportHeight = window.innerHeight || document.documentElement.clientHeight;
    if (rect.top > viewportHeight - 150 || rect.bottom < 80) {
      els.dock.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'nearest' });
    }
  }

  function setBusy(busy) {
    state.busy = busy;
    els.downloadBtn.disabled = busy;
    els.downloadBtn.classList.toggle('is-loading', busy);
    els.downloadBtn.setAttribute('aria-busy', String(busy));
    els.downloadBtnLabel.textContent = busy ? '正在下载…' : '开始下载';
    const controls = [
      els.urlInput, els.outputInput, els.allParts, els.cookieInput,
      els.pasteBtn, els.pickFolderBtn, els.pickCookieBtn, els.clearCookieBtn, els.advancedToggle,
    ];
    for (const control of controls) control.disabled = busy;
    els.retryBtn.disabled = busy;
    els.cancelBtn.disabled = !busy;
    if (busy) els.cancelBtn.textContent = '取消下载';
  }

  function schedulePoll(delay) {
    window.clearTimeout(state.pollTimer);
    state.pollTimer = window.setTimeout(pollJob, delay);
  }

  async function pollJob() {
    const jobId = state.jobId;
    if (!jobId) return;
    try {
      const snapshot = await api(`/api/job/${encodeURIComponent(jobId)}`);
      if (state.jobId !== jobId) return;
      state.pollErrors = 0;
      state.lastSnapshot = snapshot;
      updateDock(snapshot);
      if (snapshot.state === 'running') {
        schedulePoll(280);
        return;
      }
      setBusy(false);
      if (snapshot.state === 'done') {
        showToast('下载完成，视频已经收好啦。');
      } else if (snapshot.state === 'cancelled') {
        showToast('已取消下载。');
      } else {
        els.logPanel.open = true;
        showToast(snapshot.error ? `下载失败：${snapshot.error}` : '下载失败，日志已展开。', 'error', 4800);
      }
    } catch (err) {
      if (state.jobId !== jobId) return;
      state.pollErrors += 1;
      if (state.pollErrors <= 5) {
        schedulePoll(900);
        return;
      }
      setBusy(false);
      const message = err.message || '进度查询中断。';
      const errorSnapshot = {
        state: 'error', percent: 0, status: message, error: message,
        logs: [`[错误] ${message}`], output_dir: state.lastSnapshot && state.lastSnapshot.output_dir,
      };
      state.lastSnapshot = errorSnapshot;
      updateDock(errorSnapshot);
      showToast(message, 'error', 4800);
    }
  }

  async function startDownload() {
    if (state.busy || state.quitting) return;
    clearUrlError();
    const raw = els.urlInput.value.trim();
    if (!raw) {
      showUrlError('请先粘贴一条 B 站视频链接。');
      els.urlInput.focus();
      return;
    }
    if (!looksLikeBiliUrl(raw)) {
      showUrlError('这看起来不是 B 站链接。只支持 bilibili.com、b23.tv、bili2233.cn、BV 号或 av 号。');
      els.urlInput.focus();
      return;
    }

    const payload = {
      url: raw,
      output_dir: els.outputInput.value.trim(),
      all_parts: els.allParts.checked,
      cookies: els.cookieInput.value.trim(),
    };

    window.clearTimeout(state.toastTimer);
    els.toast.classList.remove('is-visible');
    els.toast.hidden = true;
    clearUrlError();
    state.logsKey = '';
    state.lastSnapshot = null;
    setBusy(true);
    updateDock({ state: 'running', percent: 0, status: '正在启动下载任务…', logs: [] });
    bringDockIntoView();

    try {
      const response = await api('/api/download', { method: 'POST', body: payload });
      state.jobId = response.job_id;
      state.pollErrors = 0;
      schedulePoll(60);
    } catch (err) {
      const message = err.message || '无法开始下载。';
      setBusy(false);
      if (/链接|B 站|BV|av 号|首页/.test(message)) {
        showUrlError(message);
        els.urlInput.focus();
      }
      state.lastSnapshot = { state: 'error', percent: 0, status: message, error: message, logs: [message] };
      state.logsKey = '';
      updateDock(state.lastSnapshot);
      showToast(message, 'error', 4800);
      bringDockIntoView();
    }
  }

  async function cancelDownload() {
    const jobId = state.jobId;
    if (!jobId || els.cancelBtn.disabled) return;
    els.cancelBtn.disabled = true;
    els.cancelBtn.textContent = '正在取消…';
    try {
      await api('/api/cancel', { method: 'POST', body: { job_id: jobId } });
    } catch (err) {
      els.cancelBtn.disabled = false;
      els.cancelBtn.textContent = '取消下载';
      showToast(err.message || '无法取消下载。', 'error');
    }
  }

  async function openFolder(path) {
    try {
      await api('/api/open-folder', {
        method: 'POST',
        body: { path: path || els.outputInput.value.trim() || (state.config && state.config.default_output) || '' },
      });
      showToast('已打开保存文件夹。');
    } catch (err) {
      showToast(err.message || '无法打开文件夹。', 'error');
    }
  }

  // --------------------------------------------------------- folders & cookies
  function setMiniBusy(button, busy) {
    if (busy) {
      button.dataset.idleLabel = button.textContent;
      button.textContent = '选择中…';
      button.disabled = true;
    } else {
      if (button.dataset.idleLabel) {
        button.textContent = button.dataset.idleLabel;
        delete button.dataset.idleLabel;
      }
      button.disabled = state.busy;
    }
  }

  async function pickFolder() {
    if (state.busy) return;
    setMiniBusy(els.pickFolderBtn, true);
    try {
      const response = await api('/api/pick-folder', {
        method: 'POST', body: { initial: els.outputInput.value.trim() },
      });
      if (response.path) {
        els.outputInput.value = response.path;
        showToast('保存文件夹已更新。');
      }
    } catch (err) {
      showToast(err.message || '无法打开文件夹选择窗口。', 'error');
    } finally {
      setMiniBusy(els.pickFolderBtn, false);
    }
  }

  async function pickCookies() {
    if (state.busy) return;
    setMiniBusy(els.pickCookieBtn, true);
    try {
      const response = await api('/api/pick-cookies', { method: 'POST', body: {} });
      if (response.path) {
        els.cookieInput.value = response.path;
        showToast('Cookie 文件已选好。');
      }
    } catch (err) {
      showToast(err.message || '无法打开文件选择窗口。', 'error');
    } finally {
      setMiniBusy(els.pickCookieBtn, false);
    }
  }

  async function pasteFromClipboard() {
    try {
      if (!navigator.clipboard || !navigator.clipboard.readText) throw new Error('clipboard unavailable');
      const text = (await navigator.clipboard.readText()).trim();
      if (!text) {
        showToast('剪贴板里没有文本。', 'error');
        return;
      }
      els.urlInput.value = text.replace(/\s+/g, ' ');
      els.urlInput.focus();
      handleUrlChanged(true);
      showToast('已粘贴链接。');
    } catch (err) {
      els.urlInput.focus();
      showToast('无法读取剪贴板，请直接按 Ctrl+V 粘贴。', 'error');
    }
  }

  // -------------------------------------------------------------------- quit
  function showQuitOverlay() {
    const overlay = document.createElement('div');
    overlay.className = 'quit-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-labelledby', 'quit-title');
    overlay.innerHTML = [
      '<div class="quit-card">',
      '  <span class="round-badge" aria-hidden="true"><svg class="icon icon--md" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7"/></svg></span>',
      '  <h2 id="quit-title">BiliDrop 已退出</h2>',
      '  <p>后台服务已经结束，现在可以关闭这个窗口了。下次双击启动器就能继续使用。</p>',
      '  <button type="button" class="btn-primary" id="close-window-btn">关闭窗口</button>',
      '</div>',
    ].join('');
    document.body.appendChild(overlay);
    const closeBtn = overlay.querySelector('#close-window-btn');
    closeBtn.focus();
    closeBtn.addEventListener('click', () => {
      window.close();
      window.setTimeout(() => {
        if (!window.closed) showToast('请点窗口右上角的关闭按钮，或按 Alt+F4。');
      }, 300);
    });
  }

  function quitApp() {
    if (state.quitting) return;
    if (state.busy && !window.confirm('下载还在进行，退出程序会中断下载，确定退出吗？')) return;
    state.quitting = true;
    window.clearTimeout(state.pollTimer);
    window.clearTimeout(state.inspectTimer);
    fetch('/api/shutdown', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }).catch(() => {});
    showQuitOverlay();
  }

  // ------------------------------------------------------------------- events
  function bindEvents() {
    els.form.addEventListener('submit', (event) => {
      event.preventDefault();
      startDownload();
    });

    els.urlInput.addEventListener('input', () => {
      handleUrlChanged(false);
    });
    els.urlInput.addEventListener('blur', () => {
      const raw = els.urlInput.value.trim();
      if (raw && !looksLikeBiliUrl(raw)) {
        showUrlError('这看起来不是 B 站链接。只支持 bilibili.com、b23.tv、bili2233.cn、BV 号或 av 号。');
      }
    });
    els.urlInput.addEventListener('paste', () => {
      // Let the native paste land, then flush the browser's input debouncing.
      window.setTimeout(() => handleUrlChanged(true), 0);
    });

    els.pasteBtn.addEventListener('click', pasteFromClipboard);
    els.pickFolderBtn.addEventListener('click', pickFolder);
    els.pickCookieBtn.addEventListener('click', pickCookies);
    els.clearCookieBtn.addEventListener('click', () => {
      els.cookieInput.value = '';
      els.cookieInput.focus();
    });

    els.advancedToggle.addEventListener('click', () => {
      const expanded = els.advancedToggle.getAttribute('aria-expanded') === 'true';
      els.advancedToggle.setAttribute('aria-expanded', String(!expanded));
      els.advancedPanel.hidden = expanded;
    });

    els.openFolderBtn.addEventListener('click', () => openFolder(''));
    els.doneOpenFolder.addEventListener('click', () => {
      const path = (state.lastSnapshot && state.lastSnapshot.output_dir) || '';
      openFolder(path);
    });
    els.retryBtn.addEventListener('click', () => startDownload());
    els.cancelBtn.addEventListener('click', cancelDownload);
    els.quitTop.addEventListener('click', quitApp);
    els.quitBottom.addEventListener('click', quitApp);

    document.addEventListener('visibilitychange', () => {
      if (!document.hidden && state.busy && state.jobId) schedulePoll(50);
    });
  }

  async function loadConfig() {
    try {
      const config = await api('/api/config');
      state.config = config;
      if (!els.outputInput.value.trim()) els.outputInput.value = config.default_output || '';
      if (config.ffmpeg_ready === false) {
        els.urlMessage.textContent = '未检测到 ffmpeg：将自动下载单文件格式；安装 ffmpeg 后可合成更高画质。';
      }
    } catch (err) {
      showToast(err.message || '本地服务没有响应，请重新双击启动器。', 'error', 5200);
    }
  }

  function init() {
    bindEvents();
    updateDock({ state: 'idle', percent: 0, logs: [] });
    loadConfig();
    window.setInterval(() => {
      if (!document.hidden && !state.quitting) fetch('/api/ping', { cache: 'no-store' }).catch(() => {});
    }, 60000);
  }

  init();
})();
