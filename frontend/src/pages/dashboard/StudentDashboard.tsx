import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { Alert, Card, Typography, List, Tag, Button, message, Empty, Modal, Input } from 'antd';
import { useAuth } from '../../domain/services/AuthContext';
import { getToken } from '../../domain/services/auth';
import MiProgreso from './MiProgreso';

const { Title, Text } = Typography;

interface Session {
    id: number;
    course_id: number;
    course_name: string;
    topic: string;
    score: number;
    total_exercises: number;
    completed_exercises: number;
    last_activity: string;
    status: string;
}

interface Course {
    id: number;
    name: string;
    description: string;
    teacher_id: number;
    created_at: string;
}

const StudentDashboard: React.FC = () => {
    const navigate = useNavigate();
    const { user } = useAuth();
    // Un profesor puede llegar aquí: al terminar una prueba, la aplicación
    // lleva a todo el mundo a /student.
    const esProfesor = user?.role === 'teacher';
    const [sessions, setSessions] = useState<Session[]>([]);
    const [availableCourses, setAvailableCourses] = useState<Course[]>([]);
    const [myCourses, setMyCourses] = useState<Course[]>([]);
    const [loading, setLoading] = useState(true);
    const [enrollModalVisible, setEnrollModalVisible] = useState(false);
    const [enrollLoading, setEnrollLoading] = useState(false);

    useEffect(() => {
        loadSessions();
        loadMyCourses();
    }, []);

    const loadSessions = async () => {
        const token = getToken();
        if (!token) return;
        
        try {
            const response = await fetch('/api/sessions', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                setSessions(data.sessions || []);
            }
        } catch (error) {
            console.error('Error loading sessions:', error);
        } finally {
            setLoading(false);
        }
    };

    const loadMyCourses = async () => {
        const token = getToken();
        if (!token) return;

        try {
            const response = await fetch('/api/courses', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });

            if (response.ok) {
                const data = await response.json();
                setMyCourses(data.courses || []);
            }
        } catch (error) {
            console.error('Error loading my courses:', error);
        }
    };

    const loadAvailableCourses = async () => {
        const token = getToken();
        if (!token) return;
        
        try {
            const response = await fetch('/api/courses/available', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                setAvailableCourses(data.courses || []);
            }
        } catch (error) {
            console.error('Error loading courses:', error);
        }
    };

    const handleEnroll = async (courseId: number) => {
        const token = getToken();
        if (!token) return;
        
        setEnrollLoading(true);
        try {
            const response = await fetch('/api/courses/enroll', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ course_id: courseId })
            });
            
            if (response.ok) {
                message.success('¡Te has matriculado correctamente!');
                setEnrollModalVisible(false);
                loadSessions();
                loadMyCourses();
            } else {
                const data = await response.json();
                message.error(data.message || 'Error al matricularse');
            }
        } catch (error) {
            message.error('Error al matricularse');
        } finally {
            setEnrollLoading(false);
        }
    };

    const handleContinueSession = (sessionId: number) => {
        // Navigate to home with session ID to continue exercises
        navigate(`/?session_id=${sessionId}`);
    };

    return (
        <div style={{ padding: '24px', maxWidth: '1200px', margin: '0 auto' }}>
            {/* La misma pantalla la abren dos personas distintas. Para un
                alumno es su panel; para un profesor que ha estado probando la
                herramienta son sus propias pruebas, y conviene decírselo: si
                no, parece que está viendo el trabajo de alguien. */}
            {esProfesor ? (
                <>
                    <Title level={2}>Mis pruebas</Title>
                    <Alert
                        type="info"
                        showIcon
                        style={{ marginTop: 8 }}
                        message="Estas son las redacciones que has escrito tú al probar la herramienta."
                        description={
                            <>
                                No son las de tus alumnos y no cuentan en las cifras de ningún
                                curso, ni siquiera de los cursos en los que estés matriculado.
                                El trabajo de tus alumnos está en el{' '}
                                <a onClick={() => navigate('/teacher')}>Panel de Profesor</a>.
                            </>
                        }
                    />
                </>
            ) : (
                <>
                    <Title level={2}>Mi Panel de Estudiante</Title>
                    <Text type="secondary">Bienvenido, {user?.username}</Text>
                </>
            )}

            {/* Lo primero que ve el alumno es cuánto ha mejorado, no la lista
                de lo que ha hecho. Para el profesor no se pinta: en esta
                pantalla él solo tiene pruebas sueltas, y «tu progreso» sobre
                cuatro textos de prueba no significa nada. */}
            {!esProfesor && <div style={{ marginTop: 20 }}><MiProgreso /></div>}

            {/* Un profesor no se matricula desde aquí. Matricularse en su
                propio curso es lo que hacía que sus pruebas se mezclaran con
                el trabajo de la clase, y aunque eso ya está resuelto en las
                cifras, la puerta no tiene por qué seguir abierta.
                Si ya está matriculado sí se le enseña dónde, para que lo sepa;
                si no lo está, la tarjeta entera sobra en esta pantalla. */}
            {(!esProfesor || myCourses.length > 0) && (
            <Card
                title={esProfesor ? "Cursos en los que estás matriculado" : "Mis Cursos"}
                style={{ marginTop: '24px' }}
                extra={esProfesor ? undefined : (
                    <Button type="primary" onClick={() => { loadAvailableCourses(); setEnrollModalVisible(true); }}>
                        Unirse a un curso
                    </Button>
                )}
            >
                {esProfesor && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                        Estás matriculado como si fueras un alumno. Lo que escribas aquí no
                        cuenta en las cifras del curso, pero si no era tu intención, pide que
                        te den de baja.
                    </Text>
                )}
                {myCourses.length > 0 ? (
                    <List
                        dataSource={myCourses}
                        renderItem={(course) => (
                            <List.Item>
                                <List.Item.Meta
                                    title={course.name}
                                    description={course.description || 'Sin descripción'}
                                />
                            </List.Item>
                        )}
                    />
                ) : (
                    <Empty description="Todavía no estás matriculado en ningún curso" />
                )}
            </Card>
            )}

            <Card 
                title="Mis Sesiones Activas" 
                style={{ marginTop: '24px' }}
            >
                {sessions.length > 0 ? (
                    <div style={{ display: 'flex', flexDirection: 'row', gap: '16px', flexWrap: 'wrap' }}>
                        {sessions.map((session) => (
                            <Card 
                                key={session.id}
                                style={{ width: 280, marginBottom: 16 }}
                                actions={[
                                    <Button 
                                        type="primary" 
                                        onClick={() => handleContinueSession(session.id)}
                                    >
                                        {session.status === 'completed' ? 'Revisar' : 'Continuar'}
                                    </Button>
                                ]}
                            >
                                <Card.Meta
                                    title={session.course_name || session.topic || 'Sesión de práctica'}
                                    description={
                                        <div>
                                            <Text>Última actividad: {session.last_activity ? new Date(session.last_activity).toLocaleDateString() : 'N/A'}</Text>
                                            <br />
                                            <Text type="secondary">
                                                Ejercicios: {session.completed_exercises || 0}/{session.total_exercises || 0}
                                            </Text>
                                        </div>
                                    }
                                />
                                <Tag color={session.status === 'completed' ? 'green' : 'blue'} style={{ marginTop: 8 }}>
                                    {session.score || 0}%
                                </Tag>
                            </Card>
                        ))}
                    </div>
                ) : (
                    <Empty description="No tienes sesiones activas" />
                )}
            </Card>

            <Modal
                title="Cursos Disponibles"
                open={enrollModalVisible}
                onCancel={() => setEnrollModalVisible(false)}
                footer={null}
            >
                {availableCourses.length > 0 ? (
                    <List
                        dataSource={availableCourses}
                        renderItem={(course) => (
                            <List.Item
                                actions={[
                                    <Button 
                                        type="primary" 
                                        onClick={() => handleEnroll(course.id)}
                                        loading={enrollLoading}
                                    >
                                        Matricularse
                                    </Button>
                                ]}
                            >
                                <List.Item.Meta
                                    title={course.name}
                                    description={course.description || 'Sin descripción'}
                                />
                            </List.Item>
                        )}
                    />
                ) : (
                    <Empty description="No hay cursos disponibles" />
                )}
            </Modal>
        </div>
    );
};

export default StudentDashboard;