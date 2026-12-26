import { createContext, useContext, useState, useCallback, useRef, useEffect } from 'react';
import { CheckCircle2, AlertCircle, AlertTriangle, Info, X, Trash2, LogOut, ClipboardCheck } from 'lucide-react';
import './Alerts.css';

const AlertContext = createContext(null);
const icons = { success: CheckCircle2, error: AlertCircle, warning: AlertTriangle, info: Info, danger: Trash2, exit: LogOut, finish: ClipboardCheck };

function SymbolBadge({ type }) {
  const Icon = icons[type] || Info;
  return <span className="notice-symbol"><Icon size={22} aria-hidden="true"/></span>;
}

function SoundWave() {
  return <span className="notice-wave" aria-hidden="true">
    {[5, 10, 6, 16, 26, 14, 8, 20, 34, 22, 10, 16].map((height, i) =>
      <i key={i} style={{ height }} />)}
  </span>;
}

function Confirmation({ data, close }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog ref={ref} className="notice-dialog" data-kind={data.type}
      aria-labelledby="notice-title" aria-describedby="notice-description"
      onCancel={event => { event.preventDefault(); close(false); }}
      onClick={event => { if (event.target === ref.current) close(false); }}>
      <div className="notice-body">
        <header>
          <SoundWave/>
          <SymbolBadge type={data.icon || data.type}/>
          <SoundWave/>
          <button className="notice-x" aria-label="Close dialog" onClick={() => close(false)}><X size={18}/></button>
        </header>
        <h2 id="notice-title">{data.title}</h2>
        <p id="notice-description">{data.message}</p>
        <footer>
          <button onClick={() => close(false)}>{data.cancelText}</button>
          <button className="notice-confirm" onClick={() => close(true)}>{data.confirmText}</button>
        </footer>
      </div>
    </dialog>
  );
}

export const AlertProvider = ({ children }) => {
  const [toasts, setToasts] = useState([]);
  const [confirmDialog, setConfirmDialog] = useState(null);
  const confirmResolveRef = useRef(null);

  // ── Toast System ──────────────────────────────────────────────
  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback((options) => {
    const id = Date.now() + Math.random();
    const type = options.type || 'info';
    const duration = options.duration !== undefined ? options.duration : 4500;
    const title = options.title || (
      type === 'success' ? 'Success' :
      type === 'error' ? 'Something went wrong' :
      type === 'warning' ? 'Attention' : 'Update'
    );
    const message = typeof options === 'string' ? options : options.message;

    const newToast = {
      id,
      type,
      title,
      message,
      duration,
    };

    setToasts((prev) => [...prev.filter(t => t.type !== type || t.title !== title || t.message !== message).slice(-4), newToast]); // Keep at most 5 toasts stacked

    return id;
  }, []);

  const toast = {
    success: (message, title) => showToast({ type: 'success', message, title }),
    error: (message, title) => showToast({ type: 'error', message, title }),
    warning: (message, title) => showToast({ type: 'warning', message, title }),
    info: (message, title) => showToast({ type: 'info', message, title }),
  };

  // ── Confirm System ────────────────────────────────────────────
  const confirm = useCallback(({
    title = 'Confirm Action',
    message = 'Are you sure you want to proceed?',
    confirmText = 'Confirm',
    cancelText = 'Cancel',
    icon, type = 'danger'
  }) => {
    return new Promise((resolve) => {
      if (confirmResolveRef.current) return resolve(false);
      confirmResolveRef.current = resolve;
      setConfirmDialog({
        title,
        message,
        confirmText,
        cancelText, icon,
        type,
      });
    });
  }, []);

  const handleConfirmClose = (result) => {
    if (confirmResolveRef.current) {
      confirmResolveRef.current(result);
      confirmResolveRef.current = null;
    }
    setConfirmDialog(null);
  };

  return (
    <AlertContext.Provider value={{ showToast, toast, confirm }}>
      {children}

      <div className="notice-stack">
        {toasts.map(item => (
          <div key={item.id} className="notice-toast" data-kind={item.type}>
            <SymbolBadge type={item.type}/>
            <div role={item.type === 'error' ? 'alert' : 'status'}>
              <strong>{item.title}</strong>
              <p>{item.message}</p>
            </div>
            <button className="notice-x" aria-label="Dismiss notification" onClick={() => removeToast(item.id)}><X size={16}/></button>
            {item.duration > 0 && <span className="notice-time" style={{ animationDuration: item.duration + 'ms' }}
              onAnimationEnd={() => removeToast(item.id)} />}
          </div>
        ))}
      </div>
      {confirmDialog && <Confirmation data={confirmDialog} close={handleConfirmClose}/>}
    </AlertContext.Provider>
  );
};

export const useAlert = () => {
  const ctx = useContext(AlertContext);
  if (!ctx) {
    throw new Error('useAlert must be used within an AlertProvider');
  }
  return ctx;
};

export default AlertContext;
