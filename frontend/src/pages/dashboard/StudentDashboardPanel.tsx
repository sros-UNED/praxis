import { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Collapse, InputNumber, Space, Spin, Tag, Tooltip, Typography, message } from 'antd';
import { DownloadOutlined } from '@ant-design/icons';
import { authFetch } from '../../domain/services/auth';
import HighlightedText from '../../infrastructure/components/correction/HighlightedText';
import type { ErrorResponseType } from '../../domain/models/error_response';

const { Text, Title } = Typography;

type Redaccion = {
    id: number;
    attempt?: number;
    created_at?: string | null;
    writing_prompt?: string | null;
    level?: string | null;
    word_count?: number | null;
    /** Nulo significa que no se guardaron los errores, que NO es cero. */
    error_count?: number | null;
    original_text: string;
    corrected_text?: string | null;
    errors: ErrorResponseType[];
};

type Props = { studentId: number; studentName?: string };

/**
 * El informe de un alumno: el dashboard y sus redacciones.
 *
 * El dibujo se genera en el servidor y llega como PNG. Se pide con fetch y no
 * con <img src>, porque la ruta exige el token en la cabecera y una etiqueta
 * img no manda cabeceras; meter el token en la URL lo dejaría escrito en los
 * registros del servidor.
 */
const StudentDashboardPanel: React.FC<Props> = ({ studentId, studentName }) => {
    const [minAlumnos, setMinAlumnos] = useState<number>(10);
    const [imagen, setImagen] = useState<string | null>(null);
    const [cargandoImagen, setCargandoImagen] = useState(true);
    const [errorImagen, setErrorImagen] = useState<string | null>(null);
    const [redacciones, setRedacciones] = useState<Redaccion[] | null>(null);
    const [descargando, setDescargando] = useState(false);

    const cargarImagen = useCallback(async (minimo: number) => {
        setCargandoImagen(true);
        setErrorImagen(null);
        try {
            const r = await authFetch(
                `/api/students/${studentId}/dashboard.png?min_alumnos=${minimo}`);
            if (!r.ok) {
                const cuerpo = await r.json().catch(() => ({}));
                setErrorImagen(r.status === 503
                    ? 'El servidor no puede generar gráficos ahora mismo. Las redacciones siguen disponibles.'
                    : (cuerpo.message || 'No se ha podido generar el informe.'));
                return null;
            }
            return URL.createObjectURL(await r.blob());
        } catch {
            setErrorImagen('No se ha podido contactar con el servidor.');
            return null;
        } finally {
            setCargandoImagen(false);
        }
    }, [studentId]);

    useEffect(() => {
        let vigente = true;
        let url: string | null = null;
        cargarImagen(minAlumnos).then((nueva) => {
            if (!vigente) {
                // La petición llegó tarde: el objeto se libera igualmente, que
                // si no el navegador lo retiene hasta recargar la página.
                if (nueva) URL.revokeObjectURL(nueva);
                return;
            }
            url = nueva;
            setImagen((anterior) => {
                if (anterior) URL.revokeObjectURL(anterior);
                return nueva;
            });
        });
        return () => {
            vigente = false;
            if (url) URL.revokeObjectURL(url);
        };
    }, [cargarImagen, minAlumnos]);

    useEffect(() => {
        let vigente = true;
        authFetch(`/api/students/${studentId}/essays`)
            .then((r: Response) => r.json())
            .then((d: any) => {
                if (vigente && d.status === 'success') setRedacciones(d.essays || []);
            })
            .catch(() => { if (vigente) setRedacciones([]); });
        return () => { vigente = false; };
    }, [studentId]);

    const descargarPdf = async () => {
        setDescargando(true);
        try {
            const r = await authFetch(
                `/api/students/${studentId}/report.pdf?min_alumnos=${minAlumnos}`);
            if (!r.ok) { message.error('No se ha podido generar el PDF.'); return; }
            const url = URL.createObjectURL(await r.blob());
            const a = document.createElement('a');
            a.href = url;
            a.download = `informe_${studentName || studentId}.pdf`;
            a.click();
            URL.revokeObjectURL(url);
        } catch {
            message.error('No se ha podido descargar el PDF.');
        } finally {
            setDescargando(false);
        }
    };

    return (
        <div>
            <Space style={{ marginBottom: 12, width: '100%', justifyContent: 'space-between' }}>
                <Space size="small">
                    <Tooltip title="Los dos últimos paneles comparan a este alumno con su clase.
                        Por debajo de este número de compañeros no se dibujan: con pocos alumnos
                        la mediana no significa gran cosa.">
                        <Text type="secondary">Comparar con la clase a partir de</Text>
                    </Tooltip>
                    <InputNumber min={2} max={200} value={minAlumnos} size="small"
                        style={{ width: 70 }}
                        onChange={(v) => setMinAlumnos(Number(v) || 10)} />
                    <Text type="secondary">alumnos</Text>
                </Space>
                <Button icon={<DownloadOutlined />} onClick={descargarPdf} loading={descargando}>
                    Descargar en PDF
                </Button>
            </Space>

            {errorImagen && <Alert type="warning" showIcon message={errorImagen}
                                   style={{ marginBottom: 12 }} />}
            {cargandoImagen && <div style={{ textAlign: 'center', padding: 40 }}><Spin /></div>}
            {imagen && !cargandoImagen && (
                <img src={imagen} alt="Informe del alumno"
                     style={{ width: '100%', border: '1px solid #f0f0f0', borderRadius: 6 }} />
            )}

            <Title level={5} style={{ marginTop: 20 }}>Sus redacciones</Title>
            <Text type="secondary" style={{ fontSize: 12 }}>
                El texto es el que escribió el alumno; lo subrayado es lo que marcó la corrección
                automática. Conviene leerlo: el sistema detecta nueve de cada diez faltas de
                ortografía pero menos de la mitad de los errores de gramática.
            </Text>

            {redacciones === null && <div style={{ padding: 16 }}><Spin size="small" /></div>}
            {redacciones?.length === 0 && (
                <Alert type="info" showIcon style={{ marginTop: 10 }}
                       message="Este alumno todavía no ha entregado ninguna redacción." />
            )}
            {!!redacciones?.length && (
                <Collapse
                    style={{ marginTop: 10 }}
                    items={redacciones.map((r, i) => ({
                        key: String(r.id),
                        label: (
                            <Space size="small" wrap>
                                <b>Redacción {i + 1}</b>
                                {r.created_at && <Text type="secondary">{r.created_at.slice(0, 10)}</Text>}
                                {(r.attempt || 1) > 1 && <Tag>versión {r.attempt}</Tag>}
                                {r.word_count ? <Text type="secondary">{r.word_count} palabras</Text> : null}
                                {/* Nulo no es cero: se dice que no constan. */}
                                <Tag color={r.error_count === null || r.error_count === undefined
                                    ? 'default' : 'error'}>
                                    {r.error_count === null || r.error_count === undefined
                                        ? 'errores no registrados'
                                        : `${r.error_count} errores`}
                                </Tag>
                                {r.level && <Tag color="blue">{r.level}</Tag>}
                            </Space>
                        ),
                        children: (
                            <div>
                                {r.writing_prompt && (
                                    <Text italic type="secondary" style={{ fontSize: 12 }}>
                                        Consigna: {r.writing_prompt}
                                    </Text>
                                )}
                                <div style={{ marginTop: 8, padding: 12, lineHeight: 1.9,
                                              background: '#f6ffed', border: '1px solid #b7eb8f',
                                              borderRadius: 6 }}>
                                    <HighlightedText text={r.original_text} errors={r.errors} />
                                </div>
                                <Text type="secondary" style={{ fontSize: 11 }}>
                                    Pasa el ratón por las palabras subrayadas para ver la corrección.
                                </Text>
                            </div>
                        ),
                    }))}
                />
            )}
        </div>
    );
};

export default StudentDashboardPanel;
