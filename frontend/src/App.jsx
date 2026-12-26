import { lazy, Suspense, useLayoutEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider } from './context/AuthProvider';
import { useAuth } from './context/AuthContext';
import { AlertProvider } from './context/AlertContext';

// Pages
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
const Dashboard = lazy(() => import('./pages/Dashboard'));
const ResumePage = lazy(() => import('./pages/ResumePage'));
const InterviewHistory = lazy(() => import('./pages/InterviewHistory'));
const InterviewSetup = lazy(() => import('./components/InterviewSetup'));
const InterviewRoom = lazy(() => import('./pages/InterviewRoom'));
// A long interview can outlive the build that supplied its route manifest.
const reportRetry = 'report-module-retry';
const ReportPage = lazy(async () => {
  const module = await import('./pages/ReportPage').catch(() => null);
  if (module) {
    try { sessionStorage.removeItem(reportRetry); } catch { /* Storage is optional. */ }
    return module;
  }
  return { default: ReportRecovery };
});

function ReportRecovery() {
  useLayoutEffect(() => {
    if (!navigator.onLine) return;
    try {
      const path = window.location.pathname;
      if (sessionStorage.getItem(reportRetry) === path) return;
      sessionStorage.setItem(reportRetry, path);
      window.location.reload();
    } catch { /* Offer manual recovery when storage is unavailable. */ }
  }, []);

  return <main className="min-h-screen grid place-content-center gap-4 text-center bg-cream p-6">
    <h1 className="text-xl font-semibold" role="alert">Couldn’t open the report page</h1>
    <p>Check your connection and reload this report.</p>
    <button className="action action-blue" onClick={() => window.location.reload()}>Reload report</button>
    <a href="/history" className="underline">Interview history</a>
  </main>;
}
const QuestionBank = lazy(() => import('./pages/QuestionBank'));
const AttachmentDemo = lazy(() => import('./components/AttachmentDemo'));

function PageLoading() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-cream" role="status">
      <span className="sr-only">Loading page</span>
      <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin" />
    </div>
  );
}

function ScrollToTop() {
  const { pathname } = useLocation();
  useLayoutEffect(() => {
    if (!window.location.hash) window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

// Private Route Wrapper
const PrivateRoute = ({ children }) => {
  const { pathname, search, hash, state } = useLocation();
  const { user, loading, expired } = useAuth();
  
  if (loading) return <PageLoading />;
  
  const redirect = { returnTo: pathname + search + hash, setup: state };
  return user ? children : <Navigate to={expired ? '/login?expired=true' : '/login'} state={redirect} replace />;
};

// Public Only Route Wrapper (prevents logged in users from seeing login/register pages)
const PublicRoute = ({ children }) => {
  const { state } = useLocation();
  const { user, loading } = useAuth();

  if (loading) return <PageLoading />;

  if (!user) return children;
  if (state?.questionId) return <Navigate to="/question-bank" state={state} replace />;
  if (typeof state?.returnTo === 'string' && /^\/(?:dashboard|history|resume|interview\/[\w-]+|reports\/[\w-]+)(?:[?#]|$)/.test(state.returnTo)) {
    return <Navigate to={state.returnTo} state={state.setup} replace />;
  }
  return <Navigate to="/dashboard" replace />;
};

function App() {
  return (
    <Router>
      <AuthProvider>
        <AlertProvider>
          <Suspense fallback={<PageLoading />}>
            <ScrollToTop />
            <Routes>
              {/* Public Landing Marketing Page */}
              <Route path="/" element={<LandingPage />} />

              {/* Public Auth Routes */}
              <Route path="/login" element={<PublicRoute><LoginPage /></PublicRoute>} />
              <Route path="/register" element={<PublicRoute><RegisterPage /></PublicRoute>} />

              {/* Protected Candidate Dashboard & Operations */}
              <Route path="/dashboard" element={<PrivateRoute><Dashboard /></PrivateRoute>} />
              <Route path="/question-bank" element={<QuestionBank />} />
              <Route path="/questions" element={<Navigate to="/question-bank" replace />} />
              <Route path="/attachment" element={<AttachmentDemo />} />
              <Route path="/attachment-demo" element={<AttachmentDemo />} />
              <Route path="/resume" element={<PrivateRoute><ResumePage /></PrivateRoute>} />
              <Route path="/history" element={<PrivateRoute><InterviewHistory /></PrivateRoute>} />
              <Route path="/interview/new" element={<PrivateRoute><InterviewSetup /></PrivateRoute>} />
              <Route path="/interview/:id" element={<PrivateRoute><InterviewRoom /></PrivateRoute>} />
              <Route path="/reports/:id" element={<PrivateRoute><ReportPage /></PrivateRoute>} />

              {/* Fallback to marketing home */}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </AlertProvider>
      </AuthProvider>
    </Router>
  );
}

export default App;
