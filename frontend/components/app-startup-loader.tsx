'use client';

import { useEffect, useState } from 'react';

export function AppStartupLoader() {
  const [visible, setVisible] = useState(true);
  useEffect(() => {
    const hide = () => window.setTimeout(() => setVisible(false), 350);
    if (document.readyState === 'complete') { hide(); return; }
    window.addEventListener('load', hide, { once: true });
    const fallback = window.setTimeout(() => setVisible(false), 1800);
    return () => { window.removeEventListener('load', hide); window.clearTimeout(fallback); };
  }, []);
  if (!visible) return null;
  return <div className="app-loading app-startup-loader" aria-label="در حال بارگذاری"><div className="app-loading-orbit" aria-hidden="true" /><div className="app-loading-logo-wrap"><img className="app-loading-logo" src="/pepitos-icon.png" alt="پپیتوس" /></div></div>;
}
