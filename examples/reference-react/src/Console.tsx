// Loaded when it is opened (React.lazy in App.tsx): the first screen does not pay for pages nobody has looked at.
import { useState } from 'react';
import type { Words } from './words';
export default function Console({ t, immersive, setImmersive }: { t: Words; immersive: boolean; setImmersive: (on: boolean) => void }) {
  const [text, setText] = useState('');
  return <div className="hn-page">
    <header className="hn-page-head"><div><h1 className="hn-h1">{t.console}</h1></div><button id="full" type="button" className="hn-btn" onClick={() => setImmersive(!immersive)}>{immersive ? t.leave : t.full}</button></header>
    <textarea className="hn-input" rows={8} cols={40} data-hn-keys="own" aria-label={t.memo} value={text} onChange={e => setText(e.target.value)} />
  </div>;
}
