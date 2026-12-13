"use client";

import { useEffect, useRef } from 'react';

export function RichAnswerEditor({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { if (ref.current && ref.current.innerHTML !== value) ref.current.innerHTML = value; }, [value]);
  const command = (name: string) => { ref.current?.focus(); document.execCommand(name); onChange(ref.current?.innerHTML || ''); };
  return <div className="rich-answer-editor"><div className="rich-answer-toolbar"><button type="button" onClick={() => command('bold')}><b>پررنگ</b></button><button type="button" onClick={() => command('italic')}><i>کج</i></button><button type="button" onClick={() => command('insertUnorderedList')}>فهرست</button><button type="button" onClick={() => command('removeFormat')}>پاک‌سازی قالب</button></div><div ref={ref} className="rich-answer-content" contentEditable suppressContentEditableWarning onInput={(event) => onChange(event.currentTarget.innerHTML)} role="textbox" aria-label="پاسخ اورژانس" /> </div>;
}
