import { useState, useEffect } from 'react';
import { Card, Table, Button, Modal, Form, Input, message, Tag, Space, Popconfirm, Statistic, Row, Col, Select, Tooltip, Alert, Typography } from 'antd';
import { PlusOutlined, DeleteOutlined, UserAddOutlined, BarChartOutlined, FileTextOutlined, LineChartOutlined, DownloadOutlined } from '@ant-design/icons';
import { useAuth } from '../../domain/services/AuthContext';
import { authFetch, getToken } from '../../domain/services/auth';
import StudentDashboardPanel from './StudentDashboardPanel';

interface Course {
  id: number;
  name: string;
  description: string;
  teacher_id: number;
  created_at: string;
}

interface Student {
  id: number;
  username: string;
  email: string;
}

interface AvailableStudent {
  id: number;
  name: string;
  email: string;
}

interface TeacherStats {
  total_courses: number;
  total_students: number;
  total_sessions: number;
  avg_score: number;
}

interface CourseStats {
  course: Course;
  total_students: number;
  avg_score: number;
  students: {
    id: number;
    name: string;
    email: string;
    enrolled_at: string;
    total_sessions: number;
    /** Nulo cuando ninguna de sus sesiones tiene nota. No es un cero. */
    avg_score: number | null;
    /** Sobre cuántas sesiones corregidas está calculado el promedio. */
    scored_sessions?: number;
    last_activity: string;
  }[];
}

/** Progreso de un alumno según la regla del informe (calculado en el backend) */
interface StudentProgress {
  verdict: 'progress' | 'stable' | 'regress' | 'insufficient';
  verdict_label: string;
  verdict_explanation: string;
  n_texts_original: number;
  baseline_e100: number | null;
  final_e100: number | null;
  rel_change_pct: number | null;
  first_level: string | null;
  last_level: string | null;
  persistent_error_types: string;
}

const VERDICT_TAG: Record<string, string> = { progress: 'green', stable: 'gold', regress: 'red', insufficient: 'default' };
/**
 * Qué significa cada etiqueta de la columna «Progreso».
 *
 * Va en filas, una por etiqueta, y no en un párrafo corrido: es una leyenda,
 * y una leyenda se consulta buscando el color que uno tiene delante.
 */
const PROGRESS_LEGEND: { verdict: string; label: string; meaning: string }[] = [
  { verdict: 'progress', label: 'Progresa',
    meaning: 'comete al menos un 20 % menos de errores que al empezar' },
  { verdict: 'stable', label: 'Estable',
    meaning: 'comete más o menos los mismos errores que al empezar' },
  { verdict: 'regress', label: 'Retrocede',
    meaning: 'comete al menos un 20 % más de errores que al empezar' },
  { verdict: 'insufficient', label: 'Datos insuficientes',
    meaning: 'ha entregado menos de tres redacciones, o no constan sus errores' },
];

const PROGRESS_RULE =
  'Se cuentan los errores por cada 100 palabras —no los errores a secas, porque los textos cambian ' +
  'de longitud— y se compara el promedio de sus dos primeras redacciones con el de las dos últimas. ' +
  'Las reescrituras no entran: mejorar copiando las correcciones no es mejorar. Con solo tres ' +
  'redacciones, la del medio cuenta en los dos promedios.';

/** Descarga un fichero de la API con el token del profesor */
const downloadFile = async (url: string, filename: string) => {
  try {
    const response = await fetch(url, { headers: { 'Authorization': `Bearer ${getToken()}` } });
    if (!response.ok) {
      message.error('No se ha podido generar el fichero');
      return;
    }
    const blob = await response.blob();
    const href = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = href;
    a.download = filename;
    a.click();
    window.URL.revokeObjectURL(href);
  } catch {
    message.error('No se ha podido generar el fichero');
  }
};

const VerdictTag: React.FC<{ progress?: StudentProgress }> = ({ progress }) =>
  progress ? (
    <Tooltip title={progress.verdict_explanation}>
      <Tag color={VERDICT_TAG[progress.verdict]}>{progress.verdict_label}</Tag>
    </Tooltip>
  ) : <span>–</span>;

const TeacherDashboard: React.FC = () => {
  const { user, logout } = useAuth();
  const [courses, setCourses] = useState<Course[]>([]);
  const [stats, setStats] = useState<TeacherStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [isEnrollModalVisible, setIsEnrollModalVisible] = useState(false);
  const [isStatsModalVisible, setIsStatsModalVisible] = useState(false);
  const [isStudentReportModalVisible, setIsStudentReportModalVisible] = useState(false);
  const [courseProgress, setCourseProgress] = useState<Record<string, StudentProgress>>({});
  const [selectedCourse, setSelectedCourse] = useState<Course | null>(null);
  const [courseStudents, setCourseStudents] = useState<Student[]>([]);
  const [availableStudents, setAvailableStudents] = useState<AvailableStudent[]>([]);
  const [courseStats, setCourseStats] = useState<CourseStats | null>(null);
  const [studentReport, setStudentReport] = useState<any>(null);
  const [selectedStudentId, setSelectedStudentId] = useState<number | null>(null);
  const [form] = Form.useForm();

  const fetchCourses = async () => {
    setLoading(true);
    try {
      const response = await authFetch('/api/courses');
      const data = await response.json();
      if (data.status === 'success') {
        setCourses(data.courses);
      }
    } catch (error) {
      message.error('Failed to fetch courses');
    } finally {
      setLoading(false);
    }
  };

  const fetchStats = async () => {
    try {
      const response = await authFetch('/api/teacher/stats');
      const data = await response.json();
      if (data.status === 'success') {
        setStats(data.stats);
      }
    } catch (error) {
      console.error('Failed to fetch stats:', error);
    }
  };

  useEffect(() => {
    fetchCourses();
    fetchStats();
  }, []);

  const handleViewCourseStats = async (course: Course) => {
    setSelectedCourse(course);
    try {
      const response = await authFetch(`/api/courses/${course.id}/stats`);
      const data = await response.json();
      if (data.status === 'success') {
        setCourseStats(data.stats);
        setIsStatsModalVisible(true);
        // El veredicto de progreso se carga aparte: si falla, el resto de estadísticas se ve igual
        setCourseProgress({});
        authFetch(`/api/courses/${course.id}/progress`)
          .then((r: Response) => r.json())
          .then((d: any) => { if (d.status === 'success') setCourseProgress(d.progress || {}); })
          .catch(() => undefined);
      } else {
        message.error(data.message || 'Failed to fetch course stats');
      }
    } catch (error) {
      message.error('Failed to fetch course stats');
    }
  };

  const handleViewStudentReport = async (studentId: number) => {
    setSelectedStudentId(studentId);
    try {
      const response = await authFetch(`/api/students/${studentId}/report`);
      const data = await response.json();
      if (data.status === 'success') {
        // El informe lo monta StudentDashboardPanel, que pide lo que necesita.
        // Aqui solo hace falta el nombre para el titulo del modal.
        setStudentReport(data.report);
        setIsStudentReportModalVisible(true);
      } else {
        message.error(data.message || 'Failed to fetch student report');
      }
    } catch (error) {
      message.error('Failed to fetch student report');
    }
  };

  const handleCreateCourse = async (values: { name: string; description: string }) => {
    try {
      const response = await authFetch('/api/courses', {
        method: 'POST',
        body: JSON.stringify(values),
      });
      const data = await response.json();
      if (data.status === 'success') {
        message.success('Course created successfully!');
        setIsModalVisible(false);
        form.resetFields();
        fetchCourses();
      } else {
        message.error(data.message || 'Failed to create course');
      }
    } catch (error) {
      message.error('Failed to create course');
    }
  };

  const handleDeleteCourse = async (courseId: number) => {
    try {
      const response = await authFetch(`/api/courses/${courseId}`, {
        method: 'DELETE',
      });
      const data = await response.json();
      if (data.status === 'success') {
        message.success('Course deleted successfully!');
        fetchCourses();
      } else {
        message.error(data.message || 'Failed to delete course');
      }
    } catch (error) {
      message.error('Failed to delete course');
    }
  };

  const handleViewStudents = async (course: Course) => {
    setSelectedCourse(course);
    try {
      const response = await authFetch(`/api/courses/${course.id}/students`);
      const data = await response.json();
      if (data.status === 'success') {
        setCourseStudents(data.students);
      }
    } catch (error) {
      message.error('Failed to fetch students');
    }

    try {
      const response = await authFetch(`/api/courses/${course.id}/available-students`);
      const data = await response.json();
      if (data.status === 'success') {
        setAvailableStudents(data.students);
      }
    } catch (error) {
      console.error('Failed to fetch available students');
    }
    
    setIsEnrollModalVisible(true);
  };

  const handleEnrollStudent = async (values: { student_id: number }) => {
    if (!selectedCourse || !values.student_id) return;
    
    try {
      const response = await authFetch(`/api/courses/${selectedCourse.id}/enroll`, {
        method: 'POST',
        body: JSON.stringify({ student_id: values.student_id }),
      });
      const data = await response.json();
      if (data.status === 'success') {
        message.success('Student enrolled successfully!');
        handleViewStudents(selectedCourse);
      } else {
        message.error(data.message || 'Failed to enroll student');
      }
    } catch (error) {
      message.error('Failed to enroll student');
    }
  };

  const handleUnenrollStudent = async (studentId: number) => {
    if (!selectedCourse) return;
    
    try {
      const response = await authFetch(`/api/courses/${selectedCourse.id}/enroll/${studentId}`, {
        method: 'DELETE',
      });
      const data = await response.json();
      if (data.status === 'success') {
        message.success('Student unenrolled successfully!');
        handleViewStudents(selectedCourse);
      } else {
        message.error(data.message || 'Failed to unenroll student');
      }
    } catch (error) {
      message.error('Failed to unenroll student');
    }
  };

  const columns = [
    {
      title: 'Course Name',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: 'Description',
      dataIndex: 'description',
      key: 'description',
    },
    {
      title: 'Created',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date: string) => new Date(date).toLocaleDateString(),
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_: any, record: Course) => (
        <Space>
          <Button type="link" onClick={() => handleViewCourseStats(record)}>
            <BarChartOutlined /> Stats
          </Button>
          <Button type="link" onClick={() => handleViewStudents(record)}>
            <UserAddOutlined /> Students
          </Button>
          <Popconfirm
            title="Are you sure you want to delete this course?"
            onConfirm={() => handleDeleteCourse(record.id)}
          >
            <Button type="link" danger>
              <DeleteOutlined />
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div style={{ padding: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <h1>Teacher Dashboard - Welcome, {user?.username}!</h1>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setIsModalVisible(true)}>
          Create Course
        </Button>
      </div>

      {stats && (
        <Row gutter={16} style={{ marginBottom: 24 }}>
          <Col span={6}>
            <Card>
              <Statistic title="Total Courses" value={stats.total_courses} prefix={<FileTextOutlined />} />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic title="Total Students" value={stats.total_students} prefix={<UserAddOutlined />} />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic title="Total Sessions" value={stats.total_sessions} />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic title="Average Score" value={stats.avg_score} precision={1} suffix="/ 100" />
            </Card>
          </Col>
        </Row>
      )}

      <Card title="My Courses">
        <Table 
          dataSource={courses} 
          columns={columns} 
          rowKey="id" 
          loading={loading}
        />
      </Card>

      {/* Create Course Modal */}
      <Modal
        title="Create New Course"
        open={isModalVisible}
        onCancel={() => setIsModalVisible(false)}
        footer={null}
      >
        <Form form={form} onFinish={handleCreateCourse} layout="vertical">
          <Form.Item name="name" label="Course Name" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="Description">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">Create</Button>
          </Form.Item>
        </Form>
      </Modal>

      {/* Students List Modal */}
      <Modal
        title={selectedCourse ? `Students in ${selectedCourse.name}` : 'Students'}
        open={isEnrollModalVisible}
        onCancel={() => {
          setIsEnrollModalVisible(false);
          setSelectedCourse(null);
          setAvailableStudents([]);
        }}
        footer={null}
        width={600}
      >
        <Form onFinish={handleEnrollStudent} layout="inline" style={{ marginBottom: 16 }}>
          <Form.Item name="student_id" rules={[{ required: true, message: 'Select a student' }]}>
            <Select
              placeholder="Select a student"
              style={{ width: 250 }}
              showSearch
              optionFilterProp="label"
            >
              {availableStudents.map(student => (
                <Select.Option key={student.id} value={student.id} label={student.name}>
                  {student.name} ({student.email})
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Button type="primary" htmlType="submit">Enroll</Button>
        </Form>
        <Table
          dataSource={courseStudents}
          columns={[
            { title: 'Name', dataIndex: 'name', key: 'name' },
            { title: 'Email', dataIndex: 'email', key: 'email' },
            {
              title: 'Action',
              key: 'action',
              render: (_: any, record: Student) => (
                <Popconfirm
                  title="Unenroll this student?"
                  onConfirm={() => handleUnenrollStudent(record.id)}
                >
                  <Button type="link" danger>Remove</Button>
                </Popconfirm>
              ),
            },
          ]}
          rowKey="id"
          pagination={false}
        />
      </Modal>

      {/* Course Stats Modal */}
      <Modal
        title={selectedCourse ? `Statistics - ${selectedCourse.name}` : 'Course Statistics'}
        open={isStatsModalVisible}
        onCancel={() => {
          setIsStatsModalVisible(false);
          setSelectedCourse(null);
          setCourseStats(null);
        }}
        footer={null}
        width={1000}
      >
        {courseStats && (
          <div>
            <div style={{ marginBottom: 16, textAlign: 'right' }}>
              <Button 
                type="primary" 
                icon={<FileTextOutlined />}
                onClick={async () => {
                  const token = getToken();
                  const response = await fetch(`/api/courses/${selectedCourse?.id}/report/export`, {
                    headers: { 'Authorization': `Bearer ${token}` }
                  });
                  const blob = await response.blob();
                  const url = window.URL.createObjectURL(blob);
                  const a = document.createElement('a');
                  a.href = url;
                  a.download = `course_report_${selectedCourse?.name}.pdf`;
                  a.click();
                  window.URL.revokeObjectURL(url);
                }}
              >
                Download PDF
              </Button>
              <Button
                style={{ marginLeft: 8 }}
                icon={<LineChartOutlined />}
                onClick={() => downloadFile(`/api/courses/${selectedCourse?.id}/progress/export`,
                  `progreso_curso_${selectedCourse?.name}.pdf`)}
              >
                Informe de progreso (PDF)
              </Button>
              <Tooltip title="ZIP con CSV seudonimizados (sin nombres ni emails) y libro de códigos con todas las variables y la metodología, listo para análisis estadístico.">
                <Button
                  style={{ marginLeft: 8 }}
                  icon={<DownloadOutlined />}
                  onClick={() => downloadFile(`/api/courses/${selectedCourse?.id}/dataset/export`,
                    `teacherai_datos_${selectedCourse?.name}.zip`)}
                >
                  Datos para investigación
                </Button>
              </Tooltip>
              <Tooltip title="El mismo ZIP, solo con las cifras: sin redacciones, sin los errores uno a uno y sin las respuestas escritas por el alumno.">
                <Button
                  style={{ marginLeft: 8 }}
                  icon={<DownloadOutlined />}
                  onClick={() => downloadFile(`/api/courses/${selectedCourse?.id}/dataset/export?texts=0`,
                    `teacherai_datos_${selectedCourse?.name}_sin_textos.zip`)}
                >
                  Datos sin textos
                </Button>
              </Tooltip>
            </div>
            <div style={{ marginBottom: 12 }}>
              <Typography.Text strong style={{ fontSize: 12 }}>
                Columna «Progreso»: compara los errores de sus primeras redacciones con los de las últimas.
              </Typography.Text>
              {PROGRESS_LEGEND.map((f) => (
                <div key={f.verdict} style={{ marginTop: 4 }}>
                  <Tag color={VERDICT_TAG[f.verdict]} style={{ minWidth: 118, textAlign: 'center' }}>
                    {f.label}
                  </Tag>
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>{f.meaning}</Typography.Text>
                </div>
              ))}
              <Typography.Paragraph type="secondary"
                                    style={{ fontSize: 11, marginTop: 8, marginBottom: 0 }}>
                {PROGRESS_RULE}
              </Typography.Paragraph>
            </div>
            <Row gutter={16} style={{ marginBottom: 24 }}>
              <Col span={12}>
                <Card>
                  <Statistic title="Total Students" value={courseStats.total_students} />
                </Card>
              </Col>
              <Col span={12}>
                <Card>
                  <Statistic title="Course Average Score" value={courseStats.avg_score} precision={1} suffix="/ 100" />
                </Card>
              </Col>
            </Row>
            <h3>Student Rankings</h3>
            <Table
              dataSource={courseStats.students}
              columns={[
                // Seis columnas con ancho fijo que suman 780. Caben en el
                // modal de 1000 incluso con la ventana estrecha, que es cuando
                // el modal se encoge y la ultima columna se salia del marco.
                {
                  title: 'Rank',
                  key: 'rank',
                  width: 60,
                  render: (_: any, __: any, index: number) => index + 1,
                },
                // El correo tenia columna propia y se llevaba 190 px, los
                // mismos que hacian que «Actions» se saliera del marco. Es el
                // dato que menos aporta de la fila -- el nombre ya identifica
                // al alumno -- asi que pasa al raton y deja de ocupar sitio.
                {
                  title: 'Name',
                  dataIndex: 'name',
                  key: 'name',
                  width: 230,
                  ellipsis: true,
                  render: (nombre: string, record: any) => (
                    <Tooltip title={record.email}>{nombre}</Tooltip>
                  ),
                },
                { title: 'Sessions', dataIndex: 'total_sessions', key: 'total_sessions', width: 85 },
                {
                  title: 'Progreso',
                  key: 'progress',
                  width: 150,
                  render: (_: any, record: any) => <VerdictTag progress={courseProgress[String(record.id)]} />,
                },
                { 
                  title: 'Avg Score',
                  dataIndex: 'avg_score',
                  key: 'avg_score',
                  width: 130,
                  // Nulo no es cero: cuando no hay ninguna sesion con nota se
                  // dice que no consta, en vez de pintar un 0.0 en rojo que
                  // haria pasar por pesimo a quien no ha sido evaluado.
                  render: (score: number | null, record: any) => {
                    if (score === null || score === undefined) {
                      return <Tag>sin nota</Tag>;
                    }
                    const n = record.scored_sessions;
                    const tag = (
                      <Tag color={score >= 70 ? 'green' : score >= 50 ? 'orange' : 'red'}>
                        {score.toFixed(1)}
                      </Tag>
                    );
                    return n === undefined ? tag : (
                      <Tooltip title={`Promedio de ${n} ${n === 1 ? 'sesión corregida' : 'sesiones corregidas'}`}>
                        {tag}
                      </Tooltip>
                    );
                  }
                },
                {
                  title: 'Actions',
                  key: 'actions',
                  width: 125,
                  render: (_: any, record: any) => (
                    <Button type="link" onClick={() => handleViewStudentReport(record.id)}>
                      View Report
                    </Button>
                  ),
                },
              ]}
              rowKey="id"
              pagination={false}
              size="small"
            />
          </div>
        )}
      </Modal>

      {/* Informe del alumno: el dashboard y sus redacciones */}
      <Modal
        title={studentReport ? `Informe de ${studentReport.student.name}` : 'Informe del alumno'}
        open={isStudentReportModalVisible}
        onCancel={() => {
          setIsStudentReportModalVisible(false);
          setStudentReport(null);
          setSelectedStudentId(null);
        }}
        footer={null}
        width={1000}
        styles={{ body: { maxHeight: '78vh', overflowY: 'auto' } }}
        destroyOnClose
      >
        {selectedStudentId && (
          <StudentDashboardPanel
            studentId={selectedStudentId}
            studentName={studentReport?.student?.name}
          />
        )}
      </Modal>
    </div>
  );
};

export default TeacherDashboard;