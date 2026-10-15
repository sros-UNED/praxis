import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router';
import { Form, Input, Button, Radio, Card, Typography, message, Alert, Select } from 'antd';
import { UserOutlined, LockOutlined, MailOutlined, TeamOutlined, BankOutlined } from '@ant-design/icons';
import { loginAPI, registerAPI, getCoursesAPI, type Course } from '../../domain/services/auth';
import { useAuth } from '../../domain/services/AuthContext';

const { Title, Text } = Typography;

function Login() {
    const navigate = useNavigate();
    const { login } = useAuth();
    const [isRegisterMode, setIsRegisterMode] = useState(false);
    const [loading, setLoading] = useState(false);
    const [errorMsg, setErrorMsg] = useState<string | null>(null);
    const [courses, setCourses] = useState<Course[]>([]);
    const [coursesLoading, setCoursesLoading] = useState(false);

    useEffect(() => {
        if (isRegisterMode && courses.length === 0) {
            loadCourses();
        }
    }, [isRegisterMode]);

    const loadCourses = async () => {
        setCoursesLoading(true);
        try {
            const response = await getCoursesAPI();
            if (response.status === 'success' && response.courses) {
                setCourses(response.courses);
            }
        } catch (error) {
            console.error('Error loading courses:', error);
        } finally {
            setCoursesLoading(false);
        }
    };

    const onFinishLogin = async (values: { email: string; password: string }) => {
        setLoading(true);
        setErrorMsg(null); // Limpiar error anterior
        
        try {
            const response = await loginAPI(values.email, values.password);
            console.log('Login response received:', response);
            
            if (response.status === 'success' && response.user) {
                login(response.user);
                message.success('¡Inicio de sesión exitoso!');
                // Redirect based on role
                if (response.user.role === 'teacher') {
                    navigate('/teacher');
                } else {
                    navigate('/student');
                }
            } else {
                // Mostrar mensaje de error específico en la UI
                const errorMsg = response.message || 'Error al iniciar sesión';
                console.log('Showing error message:', errorMsg);
                setErrorMsg(errorMsg);
            }
        } catch (error) {
            console.error('Login exception:', error);
            setErrorMsg('Error de conexión. Verifica que el servidor esté funcionando.');
        } finally {
            setLoading(false);
        }
    };

    const onFinishRegister = async (values: { username: string; email: string; password: string; role: string; course?: number }) => {
        setLoading(true);
        setErrorMsg(null); // Limpiar error anterior
        
        try {
            const response = await registerAPI(values.username, values.email, values.password, values.role, values.course);
            
            if (response.status === 'success') {
                message.success('¡Registro exitoso! Por favor, inicia sesión.');
                setIsRegisterMode(false);
            } else {
                // Mostrar mensaje de error específico del servidor en la UI
                const errorMsg = response.message || 'Error en el registro';
                setErrorMsg(errorMsg);
            }
        } catch (error) {
            console.error('Register exception:', error);
            setErrorMsg('Error de conexión. Verifica que el servidor esté funcionando.');
        } finally {
            setLoading(false);
        }
    };

    const cardStyle: React.CSSProperties = {
        maxWidth: 420,
        margin: '80px auto',
        borderRadius: 12,
        boxShadow: '0 4px 12px rgba(0,0,0,0.1)'
    };

    if (isRegisterMode) {
        return (
            <div style={{ 
                minHeight: '100vh', 
                background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
                padding: '40px 20px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
            }}>
                <Card style={cardStyle}>
                    <div style={{ textAlign: 'center', marginBottom: 24 }}>
                        <BankOutlined style={{ fontSize: 48, color: '#667eea' }} />
                        <Title level={3} style={{ marginTop: 16, marginBottom: 4 }}>Crear Cuenta</Title>
                        <Text type="secondary">Únete a Teacher AI</Text>
                    </div>
                    <Form
                        name="register"
                        onFinish={onFinishRegister}
                        layout="vertical"
                        size="large"
                    >
                        <Form.Item
                            name="username"
                            rules={[{ required: true, message: 'Por favor ingresa tu nombre de usuario' }]}
                        >
                            <Input 
                                prefix={<UserOutlined />} 
                                placeholder="Nombre de usuario" 
                            />
                        </Form.Item>
                        <Form.Item
                            name="email"
                            rules={[
                                { required: true, message: 'Por favor ingresa tu email' },
                                { type: 'email', message: 'Por favor ingresa un email válido' }
                            ]}
                        >
                            <Input 
                                prefix={<MailOutlined />} 
                                placeholder="Email" 
                            />
                        </Form.Item>
                        <Form.Item
                            name="password"
                            rules={[
                                { required: true, message: 'Por favor ingresa una contraseña' },
                                { min: 8, message: 'La contraseña debe tener al menos 8 caracteres' }
                            ]}
                        >
                            <Input.Password
                                prefix={<LockOutlined />}
                                placeholder="Contraseña (mín. 8 caracteres)"
                            />
                        </Form.Item>
                        <Form.Item
                            name="role"
                            initialValue="student"
                            rules={[{ required: true }]}
                        >
                            <Radio.Group buttonStyle="solid" style={{ width: '100%' }}>
                                <Radio.Button value="teacher" style={{ width: '50%', textAlign: 'center' }}>
                                    <TeamOutlined /> Profesor
                                </Radio.Button>
                                <Radio.Button value="student" style={{ width: '50%', textAlign: 'center' }}>
                                    <UserOutlined /> Alumno
                                </Radio.Button>
                            </Radio.Group>
                        </Form.Item>
                        
                        <Form.Item
                            noStyle
                            shouldUpdate={(prev, curr) => prev.role !== curr.role}
                        >
                            {({ getFieldValue }) => {
                                return getFieldValue('role') === 'student' ? (
                                    <Form.Item
                                        name="course"
                                        label="Curso que estás cursando"
                                        rules={[{ required: true, message: 'Por favor selecciona un curso' }]}
                                    >
                                        <Select
                                            placeholder="Selecciona un curso"
                                            loading={coursesLoading}
                                            showSearch
                                            optionFilterProp="label"
                                        >
                                            {courses.map(course => (
                                                <Select.Option key={course.id} value={course.id} label={course.name}>
                                                    {course.name}
                                                </Select.Option>
                                            ))}
                                        </Select>
                                    </Form.Item>
                                ) : null;
                            }}
                        </Form.Item>
                        
                        {errorMsg && (
                            <Alert
                                message={errorMsg}
                                type="error"
                                showIcon
                                style={{ marginBottom: 16 }}
                                closable
                                onClose={() => setErrorMsg(null)}
                            />
                        )}
                        
                        <Form.Item>
                            <Button type="primary" htmlType="submit" loading={loading} block style={{ height: 44 }}>
                                Crear Cuenta
                            </Button>
                        </Form.Item>
                    </Form>
                    <div style={{ textAlign: 'center' }}>
                        <Text type="secondary">¿Ya tienes cuenta? </Text>
                        <a onClick={() => setIsRegisterMode(false)} style={{ fontWeight: 500 }}>
                            Iniciar sesión
                        </a>
                    </div>
                </Card>
            </div>
        );
    }

    return (
        <div style={{ 
            minHeight: '100vh', 
            background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            padding: '40px 20px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
        }}>
            <Card style={cardStyle}>
                <div style={{ textAlign: 'center', marginBottom: 24 }}>
                    <BankOutlined style={{ fontSize: 48, color: '#667eea' }} />
                    <Title level={3} style={{ marginTop: 16, marginBottom: 4 }}>Teacher AI</Title>
                    <Text type="secondary">Aprende inglés con inteligencia artificial</Text>
                </div>
                <Form
                    name="normal_login"
                    initialValues={{ remember: true }}
                    onFinish={onFinishLogin}
                    layout="vertical"
                    size="large"
                >
                    <Form.Item
                        name="email"
                        rules={[
                            { required: true, message: 'Por favor ingresa tu email' },
                            { type: 'email', message: 'Por favor ingresa un email válido' }
                        ]}
                    >
                        <Input 
                            prefix={<MailOutlined />} 
                            placeholder="Email" 
                        />
                    </Form.Item>
                    <Form.Item
                        name="password"
                        rules={[{ required: true, message: 'Por favor ingresa tu contraseña' }]}
                    >
                        <Input.Password
                            prefix={<LockOutlined />}
                            placeholder="Contraseña"
                        />
                    </Form.Item>
                    
                    <Form.Item>
                        <Button type="primary" htmlType="submit" loading={loading} block style={{ height: 44 }}>
                            Iniciar Sesión
                        </Button>
                    </Form.Item>
                </Form>
                
                {errorMsg && (
                    <div>
                        <Alert
                            message={errorMsg}
                            type="error"
                            showIcon
                            style={{ marginTop: 16 }}
                            closable
                            onClose={() => setErrorMsg(null)}
                        />
                    </div>
                )}
                
                <div style={{ textAlign: 'center' }}>
                    <Text type="secondary">¿No tienes cuenta? </Text>
                    <a onClick={() => setIsRegisterMode(true)} style={{ fontWeight: 500 }}>
                        Regístrate
                    </a>
                </div>
            </Card>
        </div>
    );
}

export default Login;