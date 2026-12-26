import { useRef } from 'react';
import { NavLink, Link } from 'react-router-dom';
import {
  LayoutDashboard, FileText, History, LogOut, Video, Menu, X,
  BookOpen, Paperclip, ArrowRight,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useAlert } from '../context/AlertContext';
import Brand from './Brand';
import './Sidebar.css';

const links = [
  ['Dashboard', '/dashboard', LayoutDashboard],
  ['Question bank', '/question-bank', BookOpen],
  ['Start interview', '/interview/new', Video],
  ['Resume', '/resume', FileText],
  ['Interview history', '/history', History],
  ['Attachments UI', '/attachment', Paperclip],
];

export default function Sidebar() {
  const { user, logout } = useAuth();
  const { confirm, toast } = useAlert();
  const drawer = useRef(null);

  const close = () => drawer.current.close();
  const handleLogout = async () => {
    close();
    const ok = await confirm({
      icon: 'exit', title: 'Sign out?',
      message: 'You can sign back in to continue your saved interviews.',
      confirmText: 'Sign out',
      cancelText: 'Cancel',
      type: 'warning'
    });
    if (!ok) return;
    logout();
    toast.info('You have signed out successfully.', 'Session Closed');
  };

  const contents = (
    <div className="workspace-nav">
      <div className="workspace-brand">
        <Brand />
        <button aria-label="Close navigation" onClick={close}><X size={22}/></button>
      </div>
      <nav aria-label="Workspace">
        {links.map(([label, path, Icon]) => (
          <NavLink key={path} to={path} onClick={close}><Icon size={18} /> {label}</NavLink>
        ))}
      </nav>
      {user ? (
        <div className="workspace-profile">
          <span>{user.first_name?.[0]?.toUpperCase()}</span>
          <div>
            <strong>{user.first_name} {user.last_name}</strong>
            <small>{user.email}</small>
          </div>
          <button onClick={handleLogout}><LogOut size={17}/> Sign out</button>
        </div>
      ) : (
        <Link to="/login" className="action action-blue" onClick={close}>Log in <ArrowRight size={16}/></Link>
      )}
    </div>
  );

  return (
    <>
      <aside className="workspace-sidebar">{contents}</aside>
      <div className="workspace-mobile">
        <Brand />
        <button onClick={() => drawer.current.showModal()} aria-label="Open navigation"><Menu/></button>
      </div>
      <dialog ref={drawer} className="workspace-drawer" aria-label="Workspace menu"
        onClick={e => { if (e.target === drawer.current) close(); }}>
        {contents}
      </dialog>
    </>
  );
}
