/* Offline/install UI is deliberately independent of workout and account state. */
(() => {
  'use strict';
  if (window.StridePWA) return;

  const scriptURL = document.currentScript?.src || new URL('pwa.js', location.href).href;
  const base = new URL('.', scriptURL);
  const sourceVersion = window.STRIDE_APP_VERSION;
  // This value comes from this page's versioned shell, never a network lookup.
  const runningVersion = typeof sourceVersion === 'string' && /^[0-9a-f]{40}$/.test(sourceVersion)
    ? sourceVersion : 'Development build (version unavailable)';
  const runningVersionLabel = /^[0-9a-f]{40}$/.test(runningVersion) ? runningVersion.slice(0, 8) : runningVersion;
  const waitingText = 'An update is ready. Finish and save your workout, close every Stride & Summit window or tab, then reopen the app.';
  const state = {
    registration: null, setup: 'starting', update: 'idle', cache: 'unknown',
    cacheVersion: '', online: navigator.onLine !== false, install: 'idle',
  };
  const seenRegistrations = new WeakSet();
  const seenWorkers = new WeakSet();
  let installPrompt = null, probePromise = null, probeSequence = 0, lastProbe = 0, updateInFlight = false, latestInstaller = null;
  const standaloneMedia = window.matchMedia?.('(display-mode: standalone)');
  const minimalMedia = window.matchMedia?.('(display-mode: minimal-ui)');
  const isStandalone = () => navigator.standalone === true || !!standaloneMedia?.matches || !!minimalMedia?.matches;
  const isAppleMobile = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const hasWaiting = () => !!state.registration?.waiting && state.registration.waiting.state !== 'redundant';

  function view() {
    let updateState = hasWaiting() ? 'waiting' : state.setup !== 'registered' ? state.setup : state.update;
    const messages = {
      starting: 'Preparing offline support…',
      unsupported: 'This browser does not support offline app storage. Use a supported browser while online.',
      insecure: 'Offline app support needs a secure connection. Open the HTTPS website.',
      'out-of-scope': 'Offline app support is unavailable at this address. Open the app from its home page.',
      failed: 'Offline setup failed. Finish and save any workout, then reopen while online to retry.',
      waiting: waitingText,
      checking: 'Checking for updates…',
      repairing: 'Repairing offline files for this version… Keep the app open.',
      'repair-error': 'Offline files could not be repaired for this version. Stay online and try again. If an update is ready, save your workout before closing and reopening the app.',
      installing: state.registration?.active ? 'Downloading an update. Keep the app open until it is ready.' : 'Saving the app for offline use. Keep this page open.',
      checked: 'Update check finished. No update is waiting.',
      offline: 'You are offline. Reconnect to check for updates.',
      error: 'Update check failed. Reconnect and try again.',
      idle: 'Updates are applied after all app windows and tabs close. Your current workout stays on this version.',
    };
    const offlineMessages = {
      ready: 'Offline files are saved and verified in this browser.',
      checking: 'Checking saved offline files…',
      pending: 'Offline files are not ready yet. Keep this page open while online.',
      activating: 'Offline files are saved. Waiting for offline support to activate for this page.',
      incomplete: 'Offline files are incomplete. Stay online and use Check for updates to repair this version or download an update.',
      unknown: 'Offline readiness could not be verified. Stay online until the offline check succeeds.',
      unavailable: 'Offline use is unavailable in this browser or at this address.',
    };
    let installText = isStandalone() ? 'Opened as an installed app.' : 'Opened in a browser tab. You can add the app to your home screen or app launcher.';
    if (!isStandalone()) {
      if (state.install === 'prompting') installText = 'Choose whether to install in the browser prompt.';
      if (state.install === 'accepted') installText = 'Install request accepted. Follow your browser’s instructions, then open the app from your home screen or app launcher.';
      if (state.install === 'installed') installText = 'Installation completed. Open the app from your home screen or app launcher.';
      if (state.install === 'dismissed') installText = 'Install prompt dismissed. You can use your browser menu to install later.';
      if (state.install === 'error') installText = 'The browser could not open installation. Use the instructions below.';
    }
    return {
      updateState, status: messages[updateState] || messages.idle,
      offline: offlineMessages[state.cache] || offlineMessages.unknown,
      ready: state.cache === 'ready' ? 'true' : ['pending','activating','incomplete','unavailable'].includes(state.cache) ? 'false' : 'unknown',
      network: state.online ? 'Browser connection: online. This does not guarantee server availability.' : 'Browser connection: offline. Cloud sync and update checks need a connection.',
      canCheck: !!state.registration && !updateInFlight,
      canInstall: !!installPrompt && !isStandalone() && state.install !== 'prompting',
      installText,
    };
  }

  function render() {
    const v = view();
    const appleHelp = '<p>On iPhone or iPad, open the browser’s Share menu, choose Add to Home Screen, turn on Open as Web App if shown, then tap Add. If that option is missing, open this page in Safari.</p>';
    const androidHelp = '<p>On Android, open the browser menu and choose Install app or Add to Home screen. The wording depends on your browser.</p>';
    return '<section class="card pwa-panel" id="pwa-panel" aria-labelledby="pwa-heading">'
      + '<div class="eyebrow">ON THIS DEVICE</div><h2 id="pwa-heading">Install &amp; offline access</h2>'
      + '<p class="small">Running version: <code data-pwa-version data-pwa-version-full="' + esc(runningVersion) + '" title="' + esc(runningVersion) + '">' + esc(runningVersionLabel) + '</code></p>'
      + '<p data-pwa-network class="small">' + esc(v.network) + '</p>'
      + '<p data-pwa-offline data-pwa-ready="' + v.ready + '" role="status" aria-live="polite">' + esc(v.offline) + '</p>'
      + '<p data-pwa-status data-pwa-update-state="' + v.updateState + '" role="status" aria-live="polite">' + esc(v.status) + '</p>'
      + '<div class="pwa-actions"><button type="button" class="secondary" data-pwa-action="check-update"' + (v.canCheck ? '' : ' disabled') + '>Check for updates</button> '
      + '<button type="button" class="btn" data-pwa-action="install"' + (v.canInstall ? '' : ' hidden') + '>Install app</button></div>'
      + '<p data-pwa-install-state class="small" role="status" aria-live="polite">' + esc(v.installText) + '</p>'
      + '<details data-pwa-install-help><summary>How to install on your device</summary>' + (isAppleMobile ? appleHelp + androidHelp : androidHelp + appleHelp)
      + '<p>On a computer, use the browser’s install icon or app menu when available.</p></details>'
      + '<p class="small">Keep an encrypted backup before changing devices or clearing browser storage.</p></section>';
  }

  function setText(node, text) { if (node && node.textContent !== text) node.textContent = text; }
  function paint() {
    const v = view(), panel = document.getElementById('pwa-panel');
    if (panel) {
      const version = panel.querySelector('[data-pwa-version]');
      setText(version, runningVersionLabel);
      version?.setAttribute('data-pwa-version-full', runningVersion);
      version?.setAttribute('title', runningVersion);
      setText(panel.querySelector('[data-pwa-network]'), v.network);
      const offline = panel.querySelector('[data-pwa-offline]');
      setText(offline, v.offline);
      offline?.setAttribute('data-pwa-ready', v.ready);
      const status = panel.querySelector('[data-pwa-status]');
      setText(status, v.status);
      status?.setAttribute('data-pwa-update-state', v.updateState);
      const check = panel.querySelector('[data-pwa-action="check-update"]');
      if (check) check.disabled = !v.canCheck;
      const install = panel.querySelector('[data-pwa-action="install"]');
      if (install) install.hidden = !v.canInstall;
      setText(panel.querySelector('[data-pwa-install-state]'), v.installText);
    }
    const notice = document.getElementById('pwa-update-notice');
    if (notice) {
      notice.setAttribute('role', 'status');
      notice.setAttribute('aria-live', 'polite');
      notice.hidden = !hasWaiting();
      setText(notice, hasWaiting() ? waitingText : '');
    }
  }

  function askShell(worker, type = 'STRIDE_SHELL_STATUS') {
    return new Promise(resolve => {
      if (typeof MessageChannel !== 'function') { resolve(null); return; }
      let channel;
      try { channel = new MessageChannel(); }
      catch { resolve(null); return; }
      let finished = false;
      const finish = result => {
        if (finished) return;
        finished = true;
        clearTimeout(timer);
        channel.port1.close();
        channel.port2.close();
        resolve(result);
      };
      const timer = setTimeout(() => finish(null), type === 'STRIDE_REPAIR_SHELL' ? 25000 : 4000);
      channel.port1.onmessage = event => {
        const data = event.data;
        const expected = type === 'STRIDE_REPAIR_SHELL' ? 'STRIDE_SHELL_REPAIR' : 'STRIDE_SHELL_STATUS';
        if (data?.type !== expected || typeof data.cache_exists !== 'boolean' || typeof data.ready !== 'boolean' || !/^[0-9a-f]{16}$/.test(data.cache_version)) return;
        finish(data);
      };
      channel.port1.onmessageerror = () => finish(null);
      try { worker.postMessage({type}, [channel.port2]); }
      catch { finish(null); }
    });
  }

  function probeShell(force = false) {
    if (!state.registration || updateInFlight || (probePromise && !force) || (!force && Date.now() - lastProbe < 2000)) return;
    const active = state.registration.active;
    if (!active) { state.cache = state.setup === 'failed' ? 'unavailable' : 'pending'; paint(); return; }
    const sequence = ++probeSequence;
    state.cache = 'checking';
    lastProbe = Date.now();
    paint();
    probePromise = askShell(active).then(result => {
      if (sequence !== probeSequence) return;
      state.cacheVersion = result?.cache_version || '';
      state.cache = !result || result.error ? 'unknown'
        : !result.cache_exists || !result.ready ? 'incomplete'
        : navigator.serviceWorker.controller === active && active.state === 'activated' ? 'ready' : 'activating';
      paint();
    }).finally(() => { if (sequence === probeSequence) probePromise = null; });
  }

  function watchWorker(worker) {
    if (!worker) return;
    if (worker === state.registration?.installing || (!state.registration?.installing && worker === state.registration?.waiting)) latestInstaller = worker;
    if (seenWorkers.has(worker)) return;
    seenWorkers.add(worker);
    const changed = () => {
      // A failed older attempt can dispatch its terminal event after a newer
      // installer has been observed. Retain the latest installer's identity when
      // the browser removes a failed installer but keeps an older active worker.
      if (latestInstaller && worker !== latestInstaller) return;
      if (worker.state === 'installing') { state.setup = 'registered'; state.update = 'installing'; }
      if (worker.state === 'installed') state.update = hasWaiting() ? 'waiting' : 'installing';
      if (worker.state === 'activated') { state.update = 'idle'; probeShell(true); }
      if (worker.state === 'redundant' && !hasWaiting()) {
        state.update = 'error';
        if (!state.registration?.active) { state.setup = 'failed'; state.cache = 'unavailable'; }
      }
      paint();
    };
    worker.addEventListener('statechange', changed);
    changed();
  }

  function watchRegistration(registration) {
    state.registration = registration;
    state.setup = 'registered';
    if (!seenRegistrations.has(registration)) {
      seenRegistrations.add(registration);
      registration.addEventListener('updatefound', () => {
        watchWorker(registration.installing);
        paint();
      });
    }
    watchWorker(registration.installing);
    watchWorker(registration.waiting);
    paint();
    probeShell(true);
  }

  async function checkForUpdates() {
    if (!state.registration || updateInFlight) return;
    state.online = navigator.onLine !== false;
    if (!state.online) { state.update = 'offline'; paint(); probeShell(true); return; }
    // A reply from an earlier health probe must not replace the explicit
    // check's newer observation while a repair is still in progress.
    updateInFlight = true;
    probeSequence++;
    probePromise = null;
    state.update = 'checking';
    paint();
    try {
      await state.registration.update();
      state.update = hasWaiting() ? 'waiting' : state.registration.installing ? 'installing' : 'checked';
      watchWorker(state.registration.installing);
      const active = state.registration.active;
      if (!hasWaiting() && !state.registration.installing && active && navigator.serviceWorker.controller === active) {
        const before = await askShell(active);
        if (before && !before.error && (!before.cache_exists || !before.ready)) {
          state.update = 'repairing';
          state.cache = 'checking';
          paint();
          const repaired = await askShell(active, 'STRIDE_REPAIR_SHELL');
          if (navigator.serviceWorker.controller !== active || state.registration.active !== active) {
            state.update = hasWaiting() ? 'waiting' : 'idle';
            state.cache = 'unknown';
          } else if (repaired?.ready && repaired.cache_exists && !repaired.error) {
            state.update = 'checked';
            state.cache = 'ready';
          } else {
            state.update = 'repair-error';
            state.cache = repaired?.cache_exists ? 'incomplete' : 'unknown';
          }
        }
      }
    } catch { state.update = navigator.onLine === false ? 'offline' : 'error'; }
    finally { updateInFlight = false; }
    paint();
    probeShell(true);
  }

  async function installApp() {
    if (!installPrompt || isStandalone()) return;
    const prompt = installPrompt;
    installPrompt = null;
    state.install = 'prompting';
    paint();
    try {
      // Invoke directly from the click handler, before awaiting, for user activation.
      await prompt.prompt();
      const choice = await prompt.userChoice;
      if (state.install !== 'installed') state.install = choice?.outcome === 'accepted' ? 'accepted' : 'dismissed';
    } catch { state.install = 'error'; }
    paint();
  }

  function refresh() { paint(); probeShell(); }
  window.StridePWA = Object.freeze({render, refresh});
  document.addEventListener('click', event => {
    const button = event.target instanceof Element ? event.target.closest('button[data-pwa-action]') : null;
    if (!button || button.disabled || !button.closest('#pwa-panel')) return;
    if (button.dataset.pwaAction === 'check-update') { event.preventDefault(); void checkForUpdates(); }
    if (button.dataset.pwaAction === 'install') { event.preventDefault(); void installApp(); }
  });
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault();
    installPrompt = event;
    state.install = 'idle';
    paint();
  });
  window.addEventListener('appinstalled', () => { installPrompt = null; state.install = 'installed'; paint(); });
  for (const media of [standaloneMedia, minimalMedia]) {
    if (media?.addEventListener) media.addEventListener('change', paint);
    else media?.addListener?.(paint);
  }
  for (const name of ['online', 'offline']) window.addEventListener(name, () => {
    state.online = navigator.onLine !== false;
    if (state.online && state.update === 'offline') state.update = 'idle';
    paint(); probeShell(true);
  });
  window.addEventListener('pageshow', refresh);
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') refresh(); });

  async function start() {
    if (!window.isSecureContext) { state.setup = 'insecure'; state.cache = 'unavailable'; paint(); return; }
    if (!('serviceWorker' in navigator)) { state.setup = 'unsupported'; state.cache = 'unavailable'; paint(); return; }
    if (base.origin !== location.origin || !location.pathname.startsWith(base.pathname)) {
      state.setup = 'out-of-scope'; state.cache = 'unavailable'; paint(); return;
    }
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      state.cache = 'unknown';
      if (!hasWaiting()) state.update = 'idle';
      paint(); probeShell(true);
    });
    // Reuse existing offline support if an online registration check cannot run.
    try {
      const existing = await navigator.serviceWorker.getRegistration(base.href);
      if (existing?.scope === base.href) watchRegistration(existing);
    } catch { /* register below still provides a visible success or failure */ }
    try {
      const registration = await navigator.serviceWorker.register(new URL('sw.js', base).href, {scope:base.pathname, updateViaCache:'none'});
      watchRegistration(registration);
    } catch {
      if (state.registration) state.update = navigator.onLine === false ? 'offline' : 'error';
      else { state.setup = 'failed'; state.cache = 'unavailable'; }
      paint(); probeShell(true);
    }
  }
  void start().catch(() => { state.setup = 'failed'; state.cache = 'unavailable'; paint(); });
})();
