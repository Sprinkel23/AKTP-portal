import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import HomePage from "./pages/HomePage";
import PortalHomePage from "./pages/PortalHomePage";
import AdminPortal from "./pages/AdminPortal";
import TeacherPortal from "./pages/TeacherPortal";
import StaffPortal from "./pages/StaffPortal";
import PartnerPortal from "./pages/PartnerPortal";
import StudentPortal from "./pages/StudentPortal";
import ParentPortal from "./pages/ParentPortal";
import VerifyMarksPage from "./pages/VerifyMarksPage";
import ResultPortalPage from "./pages/ResultPortalPage";
import QuizAttendPage from "./pages/QuizAttendPage";
import OverallMarksheetPage from "./pages/OverallMarksheetPage";
import EnquiryChatbotPage from "./pages/EnquiryChatbotPage";
import AIChatWidget from "./components/AIChatWidget";

function ProtectedRoute({ allowedRole, children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-100 text-navy-900 font-semibold">
        Loading AKTP PORTAL...
      </div>
    );
  }
  if (!user) {
    return <Navigate to={`/login/${allowedRole}`} replace />;
  }
  if (user.role !== allowedRole) {
    return <Navigate to={`/${user.role}`} replace />;
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<PortalHomePage />} />
          <Route path="/website" element={<HomePage />} />
          <Route path="/verify" element={<VerifyMarksPage />} />
          <Route path="/results" element={<ResultPortalPage />} />
          <Route path="/overall-marksheet" element={<OverallMarksheetPage />} />
          <Route path="/quiz/:shareCode" element={<QuizAttendPage />} />
          <Route path="/enquiry" element={<EnquiryChatbotPage />} />
          <Route path="/login" element={<PortalHomePage />} />
          <Route path="/login/:role" element={<PortalHomePage />} />
          <Route
            path="/admin/*"
            element={
              <ProtectedRoute allowedRole="admin">
                <AdminPortal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/staff/*"
            element={
              <ProtectedRoute allowedRole="staff">
                <StaffPortal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/partner/*"
            element={
              <ProtectedRoute allowedRole="partner">
                <PartnerPortal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/teacher/*"
            element={
              <ProtectedRoute allowedRole="teacher">
                <TeacherPortal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/student/*"
            element={
              <ProtectedRoute allowedRole="student">
                <StudentPortal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/parent/*"
            element={
              <ProtectedRoute allowedRole="parent">
                <ParentPortal />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <AIChatWidget />
      </BrowserRouter>
    </AuthProvider>
  );
}
