import { Navigate, Outlet, Route, Routes } from "react-router-dom";

import { getSession } from "./auth/session.js";
import Layout from "./components/Layout.jsx";
import RequireRole from "./components/RequireRole.jsx";
import { HOME, NAV, ROLE_PREFIX, homePathFor } from "./navigation.js";
import AdminAccountsPage from "./pages/AdminAccountsPage.jsx";
import AdminChangeRequestsPage from "./pages/AdminChangeRequestsPage.jsx";
import AdminInterestsPage from "./pages/AdminInterestsPage.jsx";
import AdminMatchingPage from "./pages/AdminMatchingPage.jsx";
import AdvisorAdviseesPage from "./pages/AdvisorAdviseesPage.jsx";
import AdvisorProfilePage from "./pages/AdvisorProfilePage.jsx";
import AdvisorRequestsPage from "./pages/AdvisorRequestsPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import PlaceholderPage from "./pages/PlaceholderPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import StudentAdvisorChangePage from "./pages/StudentAdvisorChangePage.jsx";
import StudentAdvisorPage from "./pages/StudentAdvisorPage.jsx";
import StudentAppointmentsPage from "./pages/StudentAppointmentsPage.jsx";
import StudentProfilePage from "./pages/StudentProfilePage.jsx";
import VerifyEmailPage from "./pages/VerifyEmailPage.jsx";

const PAGES = {
  student: {
    profile: StudentProfilePage,
    advisor: StudentAdvisorPage,
    appointments: StudentAppointmentsPage,
    "advisor-change": StudentAdvisorChangePage,
  },
  advisor: {
    profile: AdvisorProfilePage,
    requests: AdvisorRequestsPage,
    advisees: AdvisorAdviseesPage,
  },
  administrator: {
    matching: AdminMatchingPage,
    interests: AdminInterestsPage,
    "change-requests": AdminChangeRequestsPage,
    advisors: AdminAccountsPage,
  },
};

function PublicShell() {
  return (
    <main className="public">
      <Outlet />
    </main>
  );
}

function RootRedirect() {
  const session = getSession();
  return <Navigate to={session ? homePathFor(session.role) : "/login"} replace />;
}

function GuestOnly({ children }) {
  const session = getSession();
  return session ? <Navigate to={homePathFor(session.role)} replace /> : children;
}

function elementForRoute(role, item) {
  const Page = PAGES[role]?.[item.path];
  return Page ? <Page /> : <PlaceholderPage title={item.label} note={item.note} />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<RootRedirect />} />

      <Route element={<PublicShell />}>
        <Route path="/login" element={<GuestOnly><LoginPage /></GuestOnly>} />
        <Route path="/register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="*" element={<PlaceholderPage title="Page not found" note="This address does not exist." />} />
      </Route>

      {Object.keys(NAV).map((role) => (
        <Route key={role} path={ROLE_PREFIX[role]} element={<RequireRole role={role} />}>
          <Route element={<Layout role={role} />}>
            <Route index element={<Navigate to={HOME[role]} replace />} />
            {NAV[role].map((item) => (
              <Route key={item.path} path={item.path} element={elementForRoute(role, item)} />
            ))}
          </Route>
        </Route>
      ))}
    </Routes>
  );
}
