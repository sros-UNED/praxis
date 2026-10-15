import { createRoot } from 'react-dom/client'
import { RouterProvider, createBrowserRouter } from 'react-router'
import { ConfigProvider, message } from 'antd'
import './pages/css/index.css'
import App from './App.tsx'
import Login from './pages/auth/Login.tsx'
import Base from './Base.tsx'
import { AuthProvider } from './domain/services/AuthContext'
import TeacherDashboard from './pages/dashboard/TeacherDashboard.tsx'
import StudentDashboard from './pages/dashboard/StudentDashboard.tsx'
import ProtectedRoute from './components/ProtectedRoute.tsx'
import AboutPage from './pages/AboutPage.tsx'

// Configure antd message to not share among users
message.config({
    maxCount: 3,
    duration: 3
})

const router = createBrowserRouter([
    {
        path: '/login',
        element: <Login />
    },
    {
        path: '/',
        element: <Base />,
        children: [
            {
                path: '/introduction',
                element: (
                    <ProtectedRoute>
                        <App />
                    </ProtectedRoute>
                )
            },
            {
                path: '/',
                element: (
                    <ProtectedRoute>
                        <App />
                    </ProtectedRoute>
                )
            },
            {
                path: '/teacher',
                element: (
                    <ProtectedRoute>
                        <TeacherDashboard />
                    </ProtectedRoute>
                )
            },
            {
                path: '/acerca-de',
                element: <AboutPage />
            },
            {
                path: '/student',
                element: (
                    <ProtectedRoute>
                        <StudentDashboard />
                    </ProtectedRoute>
                )
            }
        ]
    }])

createRoot(document.getElementById('root')!).render(
    <AuthProvider>
        <RouterProvider router={router}/>
    </AuthProvider>
)
