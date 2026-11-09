import { useEffect, useState } from 'react';
import { Alert, Card, Space, Spin, Tag, Tooltip, Typography } from 'antd';
import { authFetch } from '../../domain/services/auth';

const { Text, Title } = Typography;

// Los mismos colores que el informe del profesor: azul lo de antes, naranja lo
// de ahora. Las dos pantallas tienen que hablar el mismo idioma visual, que
// alguna vez se verán juntas.
const AZUL = '#2F5C8A';
const NARANJA = '#C06A26';
const VERDE = '#3F7D54';
const ROJO = '#B03030';
const GRIS = '#6E6E6E';

type Clase = {
    clase: string; nombre: string;
    primeras_n: number; primeras_tasa: number | null;
    ultimas_n: number; ultimas_tasa: number | null;
};

type Progreso = {
    alumno: { nombre: string; id: number };
    curso: { id: number; nombre: string } | null;
    n_redacciones: number;
    n_con_desglose: number;
    antes: number | null;
    ahora: number | null;
    bajada_pct: number | null;
    clases: Clase[];
    mejora_disponible: boolean;
    mejora_motivo: string | null;
    racha: { semanas: { inicio: string; trabajo: boolean }[]; actual: number; mejor: number; activas: number; total: number };
    clase: { disponible: boolean; bajadas: number[]; n: number; min_companeros: number; motivo?: string };
};

/** Una cifra grande dentro de su recuadro. */
const Cifra: React.FC<{ valor: number; rotulo: string; color: string }> = ({ valor, rotulo, color }) => (
    <div style={{ flex: '1 1 150px', minWidth: 150, background: '#F6F8FA',
                  border: '1px solid #DCE3EA', borderRadius: 8, padding: '14px 10px',
                  textAlign: 'center' }}>
        <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 2 }}>{rotulo}</div>
        <div style={{ fontSize: 38, fontWeight: 700, color, lineHeight: 1.1 }}>
            {valor.toFixed(1)}
        </div>
        <div style={{ fontSize: 11, color: GRIS, lineHeight: 1.35 }}>
            errores por cada<br />100 palabras
        </div>
    </div>
);

/** Una fila del gráfico de barras: el antes y el ahora de un tipo de error. */
const Fila: React.FC<{ c: Clase; tope: number }> = ({ c, tope }) => {
    const p = c.primeras_tasa ?? 0;
    const u = c.ultimas_tasa ?? 0;
    const igual = Math.abs(p - u) < 0.1;
    const barra = (v: number, color: string) => (
        // Una barra de cero deja un trocito visible: el hueco tiene que leerse
        // como «ninguno» y no como «falta el dato».
        <div style={{ height: 11, borderRadius: 2, background: color,
                      width: `${Math.max(v / tope * 100, v === 0 ? 0.8 : 2)}%`,
                      minWidth: v === 0 ? 3 : undefined }} />
    );
    return (
        <div style={{ marginBottom: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                <span>{c.nombre}</span>
                <span style={{ fontWeight: 600, color: igual ? GRIS : (u < p ? VERDE : ROJO) }}>
                    {igual ? 'igual' : (u < p ? 'mejor' : 'peor')}
                </span>
            </div>
            <div style={{ display: 'grid', gap: 3, marginTop: 3 }}>
                {barra(p, AZUL)}
                {barra(u, NARANJA)}
            </div>
        </div>
    );
};

const MiProgreso: React.FC = () => {
    const [d, setD] = useState<Progreso | null>(null);
    const [cargando, setCargando] = useState(true);
    const [fallo, setFallo] = useState(false);

    useEffect(() => {
        let vigente = true;
        authFetch('/api/me/progress')
            .then((r: Response) => r.json())
            .then((j: any) => {
                if (!vigente) return;
                if (j.status === 'success') setD(j.progress); else setFallo(true);
            })
            .catch(() => { if (vigente) setFallo(true); })
            .finally(() => { if (vigente) setCargando(false); });
        return () => { vigente = false; };
    }, []);

    if (cargando) return <div style={{ padding: 24, textAlign: 'center' }}><Spin /></div>;
    if (fallo || !d) return null;   // Sin progreso que enseñar no se estorba.

    // Con una sola redacción no hay nada que comparar. Se dice lo que falta
    // para tenerlo, que es más útil que un hueco.
    if (!d.mejora_disponible) {
        return (
            <Card style={{ marginBottom: 24 }}>
                <Title level={4} style={{ marginTop: 0 }}>Tu progreso</Title>
                <Alert type="info" showIcon
                       message={d.n_redacciones === 0
                           ? 'Escribe tu primera redacción y aquí verás cómo vas mejorando.'
                           : 'Con una redacción todavía no se puede comparar. Escribe otra y aquí verás en qué has mejorado.'} />
            </Card>
        );
    }

    const tope = Math.max(...d.clases.flatMap(c => [c.primeras_tasa ?? 0, c.ultimas_tasa ?? 0]), 0.1);
    const bajada = d.bajada_pct ?? 0;
    const mejora = bajada > 0;

    // Para colocar los puntos de la clase en la misma escala que el propio.
    const valores = [...d.clase.bajadas, bajada];
    const min = Math.min(...valores, 0);
    const max = Math.max(...valores, 0);
    const pos = (v: number) => ((v - min) / (max - min || 1)) * 100;

    return (
        <Card style={{ marginBottom: 24 }}>
            <Title level={4} style={{ marginTop: 0, marginBottom: 2 }}>Tu progreso</Title>
            <Text type="secondary" style={{ fontSize: 12 }}>
                {d.n_redacciones} {d.n_redacciones === 1 ? 'redacción escrita' : 'redacciones escritas'}
            </Text>

            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center',
                          marginTop: 14 }}>
                <Cifra valor={d.antes as number} rotulo="Cuando empezaste" color={AZUL} />
                <Cifra valor={d.ahora as number} rotulo="Ahora" color={NARANJA} />
                <div style={{ flex: '1 1 130px', minWidth: 130, textAlign: 'center' }}>
                    <div style={{ fontSize: 30, fontWeight: 700, color: mejora ? VERDE : ROJO }}>
                        {mejora ? '−' : '+'}{Math.abs(bajada).toFixed(0)} %
                    </div>
                    <div style={{ fontSize: 11, color: GRIS, lineHeight: 1.35 }}>
                        {mejora ? 'menos errores' : 'más errores'}<br />que al empezar
                    </div>
                </div>
            </div>

            <Title level={5} style={{ marginTop: 22, marginBottom: 2 }}>
                En qué has mejorado y en qué no
            </Title>
            <Text type="secondary" style={{ fontSize: 11 }}>
                de cada tipo de error, arriba cómo empezaste y abajo cómo vas ahora.
                Barra más corta, menos errores.
            </Text>
            <div style={{ marginTop: 10 }}>
                {d.clases.map(c => <Fila key={c.clase} c={c} tope={tope} />)}
            </div>

            <Title level={5} style={{ marginTop: 22, marginBottom: 2 }}>Tu constancia</Title>
            <Text type="secondary" style={{ fontSize: 11 }}>
                has trabajado {d.racha.activas} de las últimas {d.racha.total}{' '}
                {d.racha.total === 1 ? 'semana' : 'semanas'}
                {d.racha.mejor > 1 && `  ·  tu mejor racha: ${d.racha.mejor} semanas seguidas`}
            </Text>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 8 }}>
                {d.racha.semanas.map(s => (
                    <Tooltip key={s.inicio} title={`semana del ${s.inicio}`}>
                        <div style={{ width: 22, height: 22, borderRadius: '50%',
                                      border: `2px solid ${s.trabajo ? VERDE : '#C8CDD2'}`,
                                      background: s.trabajo ? VERDE : 'white',
                                      color: 'white', fontSize: 12, lineHeight: '18px',
                                      textAlign: 'center' }}>
                            {s.trabajo ? '✓' : ''}
                        </div>
                    </Tooltip>
                ))}
            </div>
            {d.racha.actual > 0 && (
                <Tag color="green" style={{ marginTop: 8 }}>
                    llevas {d.racha.actual} {d.racha.actual === 1 ? 'semana' : 'semanas'} seguidas
                </Tag>
            )}

            {d.clase.disponible ? (
                <>
                    <Title level={5} style={{ marginTop: 22, marginBottom: 2 }}>
                        Cuánto has mejorado, comparado con tu clase
                    </Title>
                    <Text type="secondary" style={{ fontSize: 11 }}>
                        cada punto gris es un compañero, sin nombre y sin orden. No es una
                        clasificación: no mide quién escribe mejor, sino quién ha mejorado más.
                    </Text>
                    <div style={{ position: 'relative', height: 52, marginTop: 14,
                                  borderBottom: '1px solid #D9D9D9' }}>
                        {d.clase.bajadas.map((v, i) => (
                            <div key={i} style={{ position: 'absolute', left: `${pos(v)}%`,
                                                  top: 14 + (i % 3) * 9, width: 11, height: 11,
                                                  borderRadius: '50%', background: '#B8C2CC',
                                                  border: '1.5px solid white',
                                                  transform: 'translateX(-50%)' }} />
                        ))}
                        <Tooltip title="tú">
                            <div style={{ position: 'absolute', left: `${pos(bajada)}%`, top: 16,
                                          width: 18, height: 18, borderRadius: '50%',
                                          background: NARANJA, border: '2px solid white',
                                          transform: 'translateX(-50%)', zIndex: 2 }} />
                        </Tooltip>
                        <div style={{ position: 'absolute', left: `${pos(bajada)}%`, top: -4,
                                      transform: 'translateX(-50%)', fontSize: 11,
                                      fontWeight: 700, color: NARANJA }}>tú</div>
                    </div>
                    <Space style={{ width: '100%', justifyContent: 'space-between' }}>
                        <Text type="secondary" style={{ fontSize: 10 }}>menos mejora</Text>
                        <Text type="secondary" style={{ fontSize: 10 }}>más mejora</Text>
                    </Space>
                </>
            ) : d.clase.motivo ? (
                <Text type="secondary" style={{ fontSize: 11, display: 'block', marginTop: 18 }}>
                    {d.clase.motivo}: cuando seáis más, aquí podrás ver cuánto habéis mejorado
                    todos.
                </Text>
            ) : null}
        </Card>
    );
};

export default MiProgreso;
