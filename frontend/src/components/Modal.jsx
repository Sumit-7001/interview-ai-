import { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';

export default function Modal({ title, onClose, children, busy = false }) {
  const ref = useRef(null);
  const heading = useId();

  useEffect(() => {
    const el = ref.current;
    el.showModal();
    el.querySelector('[data-search]')?.focus();
    return () => el.close();
  }, []);

  return (
    <dialog ref={ref} className="dashboard-dialog" aria-labelledby={heading}
      onCancel={e => { e.preventDefault(); if (!busy) onClose(); }}
      onClick={e => { if (!busy && e.target === ref.current) onClose(); }}>
      <div>
        <header>
          <h2 id={heading}>{title}</h2>
          <button type="button" aria-label="Close" disabled={busy} onClick={onClose}><X size={20}/></button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
