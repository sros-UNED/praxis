import { Card, Layout, Typography } from 'antd';

const { Title, Paragraph, Text } = Typography;

/** Página pública de créditos, cita del trabajo original y aviso de uso. */
const AboutPage = () => (
    <Layout.Content style={{ padding: '24px', maxWidth: 860, margin: '0 auto', width: '100%' }}>
        <Card>
            <Title level={2}>Acerca de teacher.ai</Title>
            <Paragraph>
                teacher.ai es un tutor inteligente para la práctica de la escritura en inglés: corrige los
                textos del alumno, explica los errores y propone ejercicios personalizados a partir de ellos.
                Se basa en el siguiente Trabajo Fin de Grado de la UNED:
            </Paragraph>

            <Title level={4}>Trabajo original</Title>
            <Paragraph>
                <Text strong>Título:</Text> Aprendizaje personalizado con IA generativa: tutor inteligente y evaluación continua
                <br />
                <Text strong>Autor:</Text> Angel Oterino Godoy
                <br />
                <Text strong>Director:</Text> Salvador Ros Muñoz
                <br />
                <Text strong>Técnico de laboratorio:</Text> Javier Huertas
                <br />
                <Text strong>Titulación:</Text> Proyecto de Fin de Grado en Ingeniería Informática, Escuela Técnica
                Superior de Ingeniería Informática, Universidad Nacional de Educación a Distancia (UNED).
                Curso 2024/2025.
            </Paragraph>

            <Title level={4}>Cómo citar</Title>
            <Paragraph copyable style={{ background: '#fafafa', padding: '12px', borderRadius: 6 }}>
                Oterino Godoy, A. (2025). Aprendizaje personalizado con IA generativa: tutor inteligente y
                evaluación continua [Trabajo Fin de Grado, Grado en Ingeniería Informática]. Universidad
                Nacional de Educación a Distancia (UNED). Director: S. Ros Muñoz.
            </Paragraph>

            <Title level={4}>Aviso</Title>
            <Paragraph>
                Esta aplicación es un prototipo de investigación y docencia. Las correcciones, ejercicios y
                evaluaciones se generan automáticamente con un modelo de lenguaje y pueden contener errores:
                no sustituyen la valoración de un profesor. Los textos que escribes se envían al proveedor del
                modelo de lenguaje para ser procesados.
            </Paragraph>
        </Card>
    </Layout.Content>
);

export default AboutPage;
