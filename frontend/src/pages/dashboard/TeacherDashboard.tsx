import { useState, useEffect } from 'react';
import { Card, Table, Button, Modal, Form, Input, message, Tag, Space, Popconfirm, Statistic, Row, Col, Select, Tooltip, Alert, Typography } from 'antd';
import { PlusOutlined, DeleteOutlined, UserAddOutlined, BarChartOutlined, FileTextOutlined, LineChartOutlined, DownloadOutlined } from '@ant-design/icons';
import { useAuth } from '../../domain/services/AuthContext';
import { authFetch, getToken } from '../../domain/services/auth';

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
    avg_score: number;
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
const ERROR_TYPE_LABEL: Record<string, string> = { grammatical: 'Gramática', orthographic: 'Ortografía', connectors: 'Conectores' };
const PROGRESS_RULE =
  'Veredicto: se comparan los errores por cada 100 palabras de los 2 primeros y los 2 últimos textos originales ' +
  '(sin contar reescrituras). Bajada ≥ 20 %: Progresa; subida ≥ 20 %: Retrocede; si no, Estable. ' +
  'Con menos de 3 textos: Datos insuficientes. El informe PDF explica la metodología completa.';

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
  const [studentProgress, setStudentProgress] = useState<StudentProgress | null>(null);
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
        setStudentReport(data.report);
        setIsStudentReportModalVisible(true);
        setStudentProgress(null);
        authFetch(`/api/students/${studentId}/progress`)
          .then((r: Response) => r.json())
          .then((d: any) => { if (d.status === 'success') setStudentProgress(d.progress); })
          .catch(() => undefined);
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
        width={800}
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
              <Tooltip title="Igual, pero sin redacciones, errores ni respuestas en texto libre (pueden contener datos personales).">
                <Button
                  type="link"
                  onClick={() => downloadFile(`/api/courses/${selectedCourse?.id}/dataset/export?texts=0`,
                    `teacherai_datos_${selectedCourse?.name}_sin_textos.zip`)}
                >
                  sin textos
                </Button>
              </Tooltip>
            </div>
            <Typography.Paragraph type="secondary" style={{ fontSize: 12 }}>{PROGRESS_RULE}</Typography.Paragraph>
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
                {
                  title: 'Rank',
                  key: 'rank',
                  render: (_: any, __: any, index: number) => index + 1,
                },
                { title: 'Name', dataIndex: 'name', key: 'name' },
                { title: 'Email', dataIndex: 'email', key: 'email' },
                { title: 'Sessions', dataIndex: 'total_sessions', key: 'total_sessions' },
                {
                  title: 'Progreso',
                  key: 'progress',
                  render: (_: any, record: any) => <VerdictTag progress={courseProgress[String(record.id)]} />,
                },
                { 
                  title: 'Avg Score', 
                  dataIndex: 'avg_score', 
                  key: 'avg_score',
                  render: (score: number) => (
                    <Tag color={score >= 7 ? 'green' : score >= 5 ? 'orange' : 'red'}>
                      {score.toFixed(1)}
                    </Tag>
                  )
                },
                {
                  title: 'Actions',
                  key: 'actions',
                  render: (_: any, record: any) => (
                    <Button type="link" onClick={() => handleViewStudentReport(record.id)}>
                      View Report
                    </Button>
                  ),
                },
              ]}
              rowKey="id"
              pagination={false}
            />
          </div>
        )}
      </Modal>

      {/* Student Report Modal */}
      <Modal
        title={studentReport ? `Report - ${studentReport.student.name}` : 'Student Report'}
        open={isStudentReportModalVisible}
        onCancel={() => {
          setIsStudentReportModalVisible(false);
          setStudentReport(null);
          setSelectedStudentId(null);
        }}
        footer={null}
        width={800}
      >
        {studentReport && (
          <div>
            <div style={{ marginBottom: 16, textAlign: 'right' }}>
              <Button 
                type="primary" 
                icon={<FileTextOutlined />}
                onClick={async () => {
                  const token = getToken();
                  const response = await fetch(`/api/students/${studentReport.student.id}/report/export`, {
                    headers: { 'Authorization': `Bearer ${token}` }
                  });
                  const blob = await response.blob();
                  const url = window.URL.createObjectURL(blob);
                  const a = document.createElement('a');
                  a.href = url;
                  a.download = `student_report_${studentReport.student.name}.pdf`;
                  a.click();
                  window.URL.revokeObjectURL(url);
                }}
              >
                Download PDF
              </Button>
              <Button
                style={{ marginLeft: 8 }}
                icon={<LineChartOutlined />}
                onClick={() => downloadFile(`/api/students/${studentReport.student.id}/progress/export`,
                  `progreso_${studentReport.student.name}.pdf`)}
              >
                Informe de progreso (PDF)
              </Button>
            </div>
            {studentProgress && (
              <Alert
                style={{ marginBottom: 16 }}
                type={studentProgress.verdict === 'progress' ? 'success' : studentProgress.verdict === 'regress' ? 'error'
                  : studentProgress.verdict === 'stable' ? 'warning' : 'info'}
                showIcon
                message={<span><b>{studentProgress.verdict_label}</b> · {studentProgress.n_texts_original} texto(s) original(es)
                  {studentProgress.first_level ? ` · Nivel ${studentProgress.first_level} → ${studentProgress.last_level}` : ''}</span>}
                description={<>
                  <div>{studentProgress.verdict_explanation}</div>
                  {studentProgress.persistent_error_types && (
                    <div>Errores persistentes: {studentProgress.persistent_error_types.split(';')
                      .map(t => ERROR_TYPE_LABEL[t] || t).join(', ')}</div>
                  )}
                </>}
              />
            )}
            <Row gutter={16} style={{ marginBottom: 24 }}>
              <Col span={8}>
                <Card>
                  <Statistic title="Total Courses" value={studentReport.total_courses} />
                </Card>
              </Col>
              <Col span={8}>
                <Card>
                  <Statistic title="Total Sessions" value={studentReport.total_sessions} />
                </Card>
              </Col>
              <Col span={8}>
                <Card>
                  <Statistic title="Overall Average" value={studentReport.avg_score} precision={1} suffix="/ 10" />
                </Card>
              </Col>
            </Row>
            <h3>Email: {studentReport.student.email}</h3>
            {studentReport.courses.map((courseData: any) => (
              <Card key={courseData.course_id} title={courseData.course_name} style={{ marginBottom: 16 }}>
                <p><strong>Sessions:</strong> {courseData.total_sessions} | <strong>Average:</strong> {courseData.avg_score}</p>
                <Table
                  dataSource={courseData.sessions}
                  columns={[
                    { title: 'Topic', dataIndex: 'topic', key: 'topic' },
                    { 
                      title: 'Score', 
                      dataIndex: 'score', 
                      key: 'score',
                      render: (score: number) => score ? `${score}/10` : '-',
                    },
                    { 
                      title: 'Date', 
                      dataIndex: 'created_at', 
                      key: 'created_at',
                      render: (date: string) => date ? new Date(date).toLocaleDateString() : '-',
                    },
                  ]}
                  rowKey="id"
                  pagination={false}
                  size="small"
                />
              </Card>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
};

export default TeacherDashboard;