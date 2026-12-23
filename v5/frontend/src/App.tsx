import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import ProtectedRoute from './components/ProtectedRoute'
import Login from './pages/Login'
import Register from './pages/Register'
import PatientDashboard from './pages/PatientDashboard'
import DoctorDashboard from './pages/DoctorDashboard'
import StaffDashboard from './pages/StaffDashboard'
import PatientAssistant from './pages/PatientAssistant'
import BookingAssistant from './pages/BookingAssistant'
import EvalDashboard from './pages/EvalDashboard'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route
            path="/patient"
            element={<ProtectedRoute role="patient"><PatientDashboard /></ProtectedRoute>}
          />
          <Route
            path="/doctor"
            element={<ProtectedRoute role="doctor"><DoctorDashboard /></ProtectedRoute>}
          />
          <Route
            path="/staff"
            element={<ProtectedRoute role="staff"><StaffDashboard /></ProtectedRoute>}
          />
          <Route
            path="/assistant"
            element={<ProtectedRoute role="doctor"><PatientAssistant /></ProtectedRoute>}
          />
          <Route
            path="/staff-assistant"
            element={<ProtectedRoute role="staff"><PatientAssistant /></ProtectedRoute>}
          />
          <Route
            path="/booking-assistant"
            element={<ProtectedRoute role="staff"><BookingAssistant /></ProtectedRoute>}
          />
          <Route
            path="/eval-dashboard"
            element={<ProtectedRoute role="staff"><EvalDashboard /></ProtectedRoute>}
          />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
