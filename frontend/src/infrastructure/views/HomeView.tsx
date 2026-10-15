import React from 'react';
import '../../pages/css/home.css';
import { Layout, theme, Skeleton, List, Alert, Button, Space } from 'antd';
import InputRedaction from "../controllers/InputRedactionController"
import Exercices from "../controllers/ExercisesController";
import Correction from '../controllers/CorrectionController'
import * as constants from '../../domain/util/constants';
import Evaluation from '../controllers/EvaluationController';
import HighlightedText from '../components/correction/HighlightedText';
import type { HomeViewModel } from '../models/HomeModel';

const { Content } = Layout;
interface HomeViewProps { model: HomeViewModel }

const HomeView: React.FC<HomeViewProps> = ({ model }) => {
    const {
        token: { colorBgContainer, borderRadiusLG },
    } = theme.useToken();
    return (

        <>
            <Layout style={{ padding: '24px 0', background: colorBgContainer, borderRadius: borderRadiusLG }} >
         <Content style={{ padding: '0 24px', minHeight: 280 }}>
                     {/* Mostrar introducción solo si está activada y NO hay texto original (nueva sesión) */}
                     {model.showIntroduction && !model.originalText && (
                         <Skeleton active loading={!model.showIntroduction}>
                             <List size="large" dataSource={model.introduction} renderItem={(item: string) => <List.Item>{item}</List.Item>} />
                         </Skeleton>
                     )}
                     
                     {/* Progreso entre versiones de la redacción */}
                     {model.attemptHistory.length > 0 && (
                         <div style={{ marginBottom: '16px', padding: '12px 15px', background: '#f0f5ff', border: '1px solid #adc6ff', borderRadius: '8px' }}>
                             <b>Tu progreso: </b>
                             {model.attemptHistory.map((a, i) => (
                                 <span key={i}>
                                     Versión {i + 1}: {a.score ?? '–'}/10{a.level ? ` (${a.level})` : ''}{' → '}
                                 </span>
                             ))}
                             <span>Versión {model.attempt}: {model.correction?.score ?? '…'}/10{model.correction?.level ? ` (${model.correction.level})` : ''}</span>
                         </div>
                     )}

                     {/* Mostrar texto original después de enviar */}
                     {model.showCorrection && model.originalText && (
                         <div style={{ 
                             marginBottom: '20px', 
                             padding: '15px', 
                             backgroundColor: '#f6ffed', 
                             border: '1px solid #b7eb8f',
                             borderRadius: '8px'
                         }}>
                             <h4 style={{ marginTop: 0, marginBottom: '10px', color: '#389e0d' }}>
                                 {model.attempt > 1 ? `Tu texto (versión ${model.attempt}):` : 'Tu texto original:'}
                             </h4>
                             <p style={{ margin: 0, lineHeight: 1.8 }}>
                                 <HighlightedText text={model.originalText} errors={model.correction?.errors} />
                             </p>
                             {(model.correction?.errors?.length ?? 0) > 0 && (
                                 <div style={{ marginTop: '8px', fontSize: '12px', color: '#8c8c8c' }}>
                                     Pasa el ratón por las palabras subrayadas para ver la corrección.
                                 </div>
                             )}
                         </div>
                     )}
                     
                     <InputRedaction key={`input-${model.inputKey}`} type={constants.input_types.input_redaction} showInputRedaction={model.showIntroduction} showCorrection={model.showCorrection} evaluateText={model.evaluateText} />
                     {(model.showCorrection) && <>
                        <Skeleton active loading={!model.isCorrectionLoading}>
                            <Correction key={`correction-${model.attempt}`} showCorrection={model.showCorrection} correction={model.correction} />
                        </Skeleton>
                        {model.practiceStatus === 'no_errors' && (
                            <Alert
                                style={{ marginTop: 20 }}
                                type="success"
                                showIcon
                                message="¡Enhorabuena! No hemos encontrado errores en tu texto."
                                description={
                                    <>
                                        <div style={{ marginBottom: 12 }}>No hay ejercicios que practicar con esta redacción. Puedes escribir otro texto o terminar por hoy.</div>
                                        <Space wrap>
                                            <Button type="primary" onClick={model.startNewText}>Escribir otro texto</Button>
                                            <Button onClick={model.goToDashboard}>Terminar por hoy</Button>
                                        </Space>
                                    </>
                                }
                            />
                        )}
                        {model.practiceStatus === 'exercises_failed' && (
                            <Alert
                                style={{ marginTop: 20 }}
                                type="warning"
                                showIcon
                                message="No se han podido generar ejercicios para este texto."
                                description={
                                    <Space wrap style={{ marginTop: 8 }}>
                                        <Button type="primary" onClick={model.retryExercises}>Reintentar</Button>
                                        <Button onClick={model.startNewText}>Escribir otro texto</Button>
                                        <Button onClick={model.goToDashboard}>Terminar por hoy</Button>
                                    </Space>
                                }
                            />
                        )}
                        {(model.showExercises) && <>
                            <Skeleton active loading={!model.isExercisesLoading}>
                                <Exercices key={`exercises-${model.attempt}`} items={model.items} setItems={model.setItems} originalText={model.originalText} correctedText={model.correctedText} errorsCount={model.errorsCount} setFinalEvaluation={model.setFinalEvaluation} onRewrite={model.startRewrite} initialState={model.initialPractice} onProgress={model.saveProgress} />
                            </Skeleton>
                        </>}
                    </>}
                    {(model.showFinalEvaluation) && <>
                        <div>{model.exercisesCorrection?.feedback_summary}</div>
                        <InputRedaction type={constants.input_types.input_final_redaction} showInputRedaction={model.showFinalEvaluation} showCorrection={model.showFinalCorrection} evaluateText={model.evaluateText} defaultContent={model.originalText} />
                        {(model.showEvaluation) && <>
                            <Skeleton active loading={!model.isEvaluationLoading}>
                                <Evaluation showEvaluation={model.showEvaluation} evaluation={model.evaluation}></Evaluation>
                            </Skeleton>
                        </>}
                    </>}
                </Content>
            </Layout>
        </>
    )
}

export default HomeView