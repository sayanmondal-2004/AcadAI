/* Obtain a fresh, single-use token for each protected request. */
window.AcadaiTurnstile = (() => {
    let scriptPromise;
    function load() {
        if (window.turnstile) return Promise.resolve();
        if (!scriptPromise) scriptPromise = new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
            script.async = true;
            const timer = setTimeout(() => { script.remove(); reject(new Error('Security verification could not load.')); }, 15000);
            script.onload = () => { clearTimeout(timer); resolve(); };
            script.onerror = () => { clearTimeout(timer); script.remove(); reject(new Error('Security verification could not load.')); };
            document.head.append(script);
        }).catch(error => { scriptPromise = null; throw error; });
        return scriptPromise;
    }
    async function token(api, formId, action) {
        const response = await fetch(`${api}/auth/turnstile-config`, {cache: 'no-store', signal: AbortSignal.timeout(15000)});
        if (!response.ok) throw new Error('Security verification unavailable. Please try again.');
        const config = await response.json();
        if (config.enabled === false) return null;
        if (config.enabled !== true || !config.site_key) throw new Error('Security verification unavailable.');
        await load();
        const form = document.getElementById(formId);
        const host = document.createElement('div');
        host.style.cssText = 'display:flex;justify-content:center;max-width:100%;margin:12px 0';
        form.append(host);
        let widget, timer;
        try {
            return await new Promise((resolve, reject) => {
                const fail = () => reject(new Error('Security verification failed or expired. Please try again.'));
                timer = setTimeout(fail, 120000);
                widget = window.turnstile.render(host, {
                    sitekey: config.site_key, action, size: 'flexible',
                    theme: document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light',
                    callback: resolve, 'error-callback': fail, 'expired-callback': fail,
                    'timeout-callback': fail, retry: 'never'
                });
            });
        } finally {
            clearTimeout(timer);
            if (widget !== undefined) window.turnstile.remove(widget);
            host.remove();
        }
    }
    return {token};
})();
