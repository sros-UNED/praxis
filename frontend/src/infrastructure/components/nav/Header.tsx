import { Header as AntHeader } from 'antd/es/layout/layout';
import { Flex, Image, Button, Space, Typography } from 'antd';
import { useNavigate } from 'react-router';
import { LogoutOutlined, HomeOutlined, DashboardOutlined } from '@ant-design/icons';
import { useAuth } from '../../../domain/services/AuthContext';
import { logoUNED } from '../../../assets/images'
import { confirmLeave } from '../../../domain/services/leaveGuard';

const { Text } = Typography;

const NavHeader = () => {
    const { user, logout } = useAuth();
    const navigate = useNavigate();

    const handleLogout = async () => {
        if (!(await confirmLeave())) return;
        logout();
        navigate('/login');
    };

    const handleHomeClick = async () => {
        if (!(await confirmLeave())) return;
        console.log('Home button clicked, current path:', window.location.pathname);
        // Try different paths
        window.location.href = '/';
    };

    return (
        <AntHeader style={{ display: 'flex', color: '#FFF', height: '64px', lineHeight: '64px', fontSize: '32pt', padding: '0 24px' }} >
            <Flex justify="space-between" align="center" style={{width: '100%'}}>
                <Space>
                    <span>teacher.ai</span>
                    <Image src={logoUNED} alt="Logo" style={{ marginLeft: '16px', height: '40px' }} preview={false} />
                </Space>
                <Space>
                    {user && (
                        <>
                            {/* El panel del profesor va primero: es donde trabaja.
                                Antes lo primero era «Inicio», que para él no es
                                ningún inicio sino la pantalla del alumno. */}
                            {user.role === 'teacher' && (
                                <Button 
                                    type="link" 
                                    icon={<DashboardOutlined />} 
                                    onClick={async () => { if (await confirmLeave()) navigate('/teacher'); }}
                                    style={{ color: '#fff' }}
                                >
                                    Panel de Profesor
                                </Button>
                            )}
                            {/* La misma pantalla, nombrada según quién la abre.
                                El profesor conserva el acceso a propósito: quien
                                va a poner esto delante de una clase tiene que
                                haberlo usado antes. */}
                            <Button 
                                type="link" 
                                icon={<HomeOutlined />} 
                                onClick={handleHomeClick}
                                style={{ color: '#fff' }}
                            >
                                {user.role === 'teacher' ? 'Vista del alumno' : 'Inicio'}
                            </Button>
                            {user.role === 'student' && (
                                <Button 
                                    type="link" 
                                    icon={<DashboardOutlined />} 
                                    onClick={async () => { if (await confirmLeave()) navigate('/student'); }}
                                    style={{ color: '#fff' }}
                                >
                                    Panel de Estudiante
                                </Button>
                            )}
                            <Text style={{ color: '#fff', marginLeft: '16px' }}>
                                {user.username}
                            </Text>
                            <Button 
                                type="text" 
                                icon={<LogoutOutlined />} 
                                onClick={handleLogout}
                                style={{ color: '#fff' }}
                            >
                                Cerrar sesión
                            </Button>
                        </>
                    )}
                </Space>
            </Flex>
        </AntHeader>
    )
}

export default NavHeader;