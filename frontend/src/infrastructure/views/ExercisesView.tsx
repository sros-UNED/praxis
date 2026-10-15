import "../../pages/css/exercises.css";
import React from "react";
import Exercise from "../controllers/ExerciseController"
import { Alert, Button, Flex, Popconfirm, Progress, Skeleton, Space, Typography } from "antd";
import ExerciseCorrection from "../controllers/ExerciseCorrectionController";
import type { ExercisesModel } from "../models/ExercisesModel";

const { Text } = Typography;

interface ExercisesViewProps {
    model: ExercisesModel;
}

/** Panel que aparece tras corregir cada ronda: resultado + qué hacer ahora. */
const DecisionPanel: React.FC<{ model: ExercisesModel }> = ({ model }) => {
    const score = model.roundScore ?? 0;
    const lastRound = !model.canPracticeMore;

    let title: string;
    let description: string;
    let type: 'success' | 'warning' | 'info';
    if (model.passed) {
        type = 'success';
        title = `¡Muy bien! Has acertado el ${score}% de esta ronda.`;
        description = 'Ya puedes reescribir tu redacción corrigiendo los errores. Si quieres, también puedes seguir practicando.';
    } else if (!lastRound) {
        type = 'warning';
        title = `Has acertado el ${score}% de esta ronda.`;
        description = `Te recomendamos hacer otra ronda de 3 ejercicios (objetivo: ${model.passThreshold}%). También puedes pasar ya a reescribir tu redacción o terminar por hoy.`;
    } else {
        type = 'info';
        title = `Has acertado el ${score}% de esta ronda.`;
        description = 'Has completado todas las rondas de práctica. Ahora puedes reescribir tu redacción o terminar por hoy.';
    }

    return (
        <Alert
            style={{ marginTop: 20 }}
            type={type}
            showIcon
            message={<Text strong>{title}</Text>}
            description={
                <>
                    <div style={{ marginBottom: 12 }}>{description}</div>
                    <Space wrap>
                        {!model.passed && model.canPracticeMore && (
                            <Button type="primary" onClick={model.practiceMore}>Hacer 3 ejercicios más</Button>
                        )}
                        <Button type={model.passed || lastRound ? 'primary' : 'default'} onClick={model.rewrite}>
                            Reescribir mi redacción
                        </Button>
                        {model.passed && model.canPracticeMore && (
                            <Button onClick={model.practiceMore}>Seguir practicando</Button>
                        )}
                        <Button danger size="small" onClick={model.finish}>Terminar por hoy</Button>
                    </Space>
                </>
            }
        />
    );
};

const ExercisesView: React.FC<ExercisesViewProps> = ({ model }) => {
    const answering = model.phase === 'answering';

    return (
        <>
            <Flex justify="space-between" align="center" wrap="wrap" gap={8}>
                <div style={{ fontWeight: 'bold' }}>Ejercicios</div>
                {(answering || model.phase === 'correcting') && model.exercisesInRound > 0 && (
                    <Text type="secondary">
                        Ronda {model.round} de {model.maxRounds} · Ejercicio {model.currentExerciseNumber} de {model.exercisesInRound}
                    </Text>
                )}
            </Flex>
            {answering && model.exercisesInRound > 0 && (
                <Progress
                    percent={Math.round(((model.currentExerciseNumber - 1) / model.exercisesInRound) * 100)}
                    showInfo={false}
                    size="small"
                />
            )}

            {model.visibleItems.map((g) => (
                <Exercise key={g.key} data={g} exerciseKey={g.key.toString()} onSolved={model.setSolved} readOnly={model.isReadOnly(g)} />
            ))}

            <Skeleton active loading={model.phase === 'loading' || model.phase === 'correcting'} />

            {answering && (
                <Flex justify="space-between" align="center" style={{ marginTop: 12 }}>
                    <Popconfirm
                        title={model.firstRoundPending ? '¿Salir sin guardar?' : '¿Terminar por hoy?'}
                        description={<div style={{ maxWidth: 320 }}>{model.firstRoundPending
                            ? model.leaveWarning
                            : 'Tu progreso queda guardado y podrás continuar desde tu panel. Las respuestas de esta ronda se corregirán cuando la termines.'}</div>}
                        okText={model.firstRoundPending ? 'Salir sin guardar' : 'Sí, terminar'}
                        okButtonProps={{ danger: model.firstRoundPending }}
                        cancelText="Seguir"
                        onConfirm={model.finish}
                    >
                        <Button danger size="small">Terminar por hoy</Button>
                    </Popconfirm>
                    <Button type="primary" disabled={!model.canContinue()} onClick={model.next}>
                        {model.isLastInRound ? 'Corregir ejercicios' : 'Siguiente ejercicio'}
                    </Button>
                </Flex>
            )}
            {answering && !model.canContinue() && (
                <div style={{ textAlign: 'right', marginTop: 4 }}>
                    <Text type="secondary" style={{ fontSize: 12 }}>Responde todas las preguntas para continuar.</Text>
                </div>
            )}

            {/* Resultado de la ronda */}
            {(model.phase === 'decision' || model.phase === 'rewrite') && model.roundCorrections.length > 0 && (
                <ExerciseCorrection showExerciseCorrection={true} corrections={model.roundCorrections} solution={""} score={model.roundScore} />
            )}
            {model.phase === 'decision' && <DecisionPanel model={model} />}
            {model.phase === 'rewrite' && (
                <Alert style={{ marginTop: 20 }} type="info" showIcon
                    message="Reescribe tu redacción más abajo, corrigiendo los errores que has practicado." />
            )}

            {/* Fin de la sesión */}
            {model.phase === 'finished' && (
                <>
                    <div style={{ padding: '20px', backgroundColor: '#d9f7be', borderRadius: '8px', textAlign: 'center', marginTop: '20px' }}>
                        <h3>¡Sesión terminada!</h3>
                        <p>Tu progreso se ha guardado. Puedes revisar tus correcciones abajo.</p>
                    </div>
                    {model.allCorrections.length > 0 && (
                        <div style={{ marginTop: '20px' }}>
                            <h4 style={{ marginBottom: '16px' }}>Correcciones de tus ejercicios:</h4>
                            <ExerciseCorrection showExerciseCorrection={true} corrections={model.allCorrections} solution={""} score={model.roundScore} />
                        </div>
                    )}
                    <div style={{ marginTop: '20px', textAlign: 'center' }}>
                        <Button type="primary" onClick={model.goToDashboard}>Volver a mi panel</Button>
                    </div>
                </>
            )}
        </>
    )
}
export default ExercisesView
