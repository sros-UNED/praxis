import { mapper as exerciseMapper, type ExerciseType } from '../../domain/models/exercise';
import { type CorrectionResponseType } from "../../domain/models/correction_response";
import { type ExercisesResponseType } from "../../domain/models/exercises_response";
import { type IntroductionResponseType } from "../../domain/models/introduction_response";
import { type EvaluationResponseType } from '../../domain/models/evaluation_response';
import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { message } from 'antd';
import { fetchData } from '../../domain/services/connection';
import * as constants from '../../domain/util/constants';
import type { ExerciseCorrectionResponseType } from '../../domain/models/exercise_correction';
import { getToken } from '../../domain/services/auth';
import HomeView from '../views/HomeView';
import type { HomeViewModel, PracticeStatus } from '../models/HomeModel';
import type { PracticeState } from '../models/ExercisesModel';
import { setLeaveGuard, LEAVE_WARNING } from '../../domain/services/leaveGuard';

/**
 * Convierte los ejercicios al formato de la tabla session_exercises.
 * order_index = grupo * 100 + pregunta: un ejercicio puede tener más de 3 preguntas
 * (antes se usaba grupo * 3 y las preguntas de ejercicios distintos se pisaban).
 * La corrección de cada pregunta sale de `corrections`, que va en el mismo orden.
 */
const toSessionExercises = (exercisesList: any[], corrections: any[] = []) => {
    let flatIndex = 0;
    return exercisesList.flatMap((ex: any, index: number) => {
        const groupIndex = ex.key !== undefined ? ex.key : index;
        return (ex.exercises || []).map((q: any, qIdx: number) => {
            const c = corrections[flatIndex++];
            return {
                question: q.exercise || '',
                student_answer: q.answer || '',
                correct_answer: q.solution || '',
                is_correct: c ? c.definitive_correction === 'correct' : null,
                score: ex.score || 0,
                order_index: groupIndex * 100 + qIdx,
                exercise_type: ex.type || 'text',
                correction: c?.correction || q.correction || '',
                feedback: c?.feedback || q.feedback || ''
            };
        });
    });
};

/** Crea (sin sessionId) o actualiza la sesión. Devuelve el id de la sesión o null si falla. */
const saveSession = async (sessionId: number | null, score: number, responses: any, exercisesData: any[],
    meta: { essay_id?: string | null; attempt?: number } = {}): Promise<number | null> => {
    const token = getToken();
    if (!token) return null;
    try {
        const response = await fetch(sessionId ? `/api/exercises/session/${sessionId}` : '/api/exercises/session', {
            method: sessionId ? 'PUT' : 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                course_id: null,
                topic: 'Practice Session',
                score,
                exercise_type: 'practice',
                responses,
                exercises: exercisesData,
                essay_id: meta.essay_id ?? responses?.essay_id ?? null,
                attempt: meta.attempt ?? responses?.attempt ?? null
            })
        });
        if (response.ok) {
            const data = await response.json();
            return data.session?.id ?? sessionId;
        }
    } catch (error) {
        console.error('Error saving session:', error);
    }
    return null;
};

/** true si la corrección no ha encontrado ningún error en el texto */
const hasNoErrors = (c?: CorrectionResponseType): boolean => {
    if (!c) return false;
    if (typeof c.error_count === 'number') return c.error_count === 0;
    return !c.errors || c.errors.length === 0;
};

const Home = () => {
    const navigate = useNavigate();
    // Check for session ID in URL params to restore session
    const urlParams = new URLSearchParams(window.location.search);
    const sessionIdParam = urlParams.get('session_id');
    
    const [showIntroduction, setShowIntroduction] = useState(false);
    const [showCorrection, setShowCorrection] = useState(false);
    const [showFinalCorrection] = useState(false);
    const [showExercises, setShowExercises] = useState(false);
    const [isCorrectionLoading, setIsCorrectionLoading] = useState(false);
    const [isExercisesLoading, setIsExercisesLoading] = useState(false);
    const [isEvaluationLoading] = useState(false);
    const [showFinalEvaluation, setShowFinalEvaluation] = useState(false);
    const [showEvaluation, setShowEvaluation] = useState(false);

    const [introduction, setIntroduction] = useState<string[]>([]);
    const [correction, setCorrection] = useState<CorrectionResponseType>();
    const [evaluation] = useState<EvaluationResponseType>();
    const [exercisesCorrection, setExercisesCorrection] = useState<ExerciseCorrectionResponseType>();

    const [originalText, setOriginalText] = useState("");
    const [correctedText, setCorrectedText] = useState("");
    const [errorsCount, setErrorsCount] = useState<{ grammatical: number; orthographic: number; connectors: number } | undefined>();
    const [, setPreviousEvaluation] = useState<string | undefined>("");
    const [, setExerciseEvaluation] = useState<string | undefined>("");

    const [items, setItems] = useState<ExerciseType[]>([]);
    // Sesión guardada en la BD. Solo se crea al terminar la 1.ª ronda de ejercicios.
    const sessionIdRef = useRef<number | null>(null);
    const savingRef = useRef<Promise<number | null> | null>(null);
    const [persisted, setPersisted] = useState(false);
    const [initialPractice, setInitialPractice] = useState<PracticeState | undefined>();
    const practicePhaseRef = useRef<string>('answering');
    // Datos para el análisis de progreso: la redacción (original + reescrituras) comparte essay_id
    const essayIdRef = useRef<string | null>(null);
    const textStartedAtRef = useRef<string | null>(null);
    const writingPromptRef = useRef<string | null>(null);   // consigna de la redacción
    const newEssayId = () =>
        (typeof crypto !== 'undefined' && 'randomUUID' in crypto)
            ? crypto.randomUUID()
            : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    const [currentLevel, setCurrentLevel] = useState<string | undefined>(undefined);
    // Cada reescritura de la redacción es un nuevo intento: se corrige y se practican nuevos ejercicios
    const [attempt, setAttempt] = useState(1);
    const [attemptHistory, setAttemptHistory] = useState<{ score?: number; level?: string }[]>([]);
    // Qué hacer cuando no hay ejercicios (texto sin errores o fallo al generarlos)
    const [practiceStatus, setPracticeStatus] = useState<PracticeStatus>('none');
    // Cambiar la key vuelve a montar la caja de texto vacía
    const [inputKey, setInputKey] = useState(0);
    const [lastCorrection, setLastCorrection] = useState<{ data: CorrectionResponseType; text: string } | null>(null);
    
    // Load session if session_id parameter exists
    useEffect(() => {
        const loadSession = async () => {
            if (sessionIdParam) {
                const sessionId = parseInt(sessionIdParam);
                if (!isNaN(sessionId)) {
                    const token = getToken();
                    if (token) {
                        try {
                            const response = await fetch(`/api/exercises/session/${sessionId}`, {
                                headers: {
                                    'Authorization': `Bearer ${token}`
                                }
                            });
                            if (response.ok) {
                                const data = await response.json();
                                const session = data.session;
                                if (session) {
                                    sessionIdRef.current = sessionId;
                                    setPersisted(true);
                                    const saved = session.responses;
                                    essayIdRef.current = session.essay_id || saved?.essay_id || null;
                                    textStartedAtRef.current = saved?.started_at || null;
                                    writingPromptRef.current = saved?.writing_prompt || null;
                                    if (saved?.practice && Array.isArray(saved.exercises) && saved.exercises.length > 0) {
                                        // Sesión con estado guardado: se retoma exactamente donde se dejó
                                        const restoredCorrection = saved.correction || {
                                            original_text: saved.original_text || '',
                                            corrected_text: saved.corrected_text || '',
                                            answer: saved.answer || '',
                                            evaluation: '',
                                            errors: [],
                                            level: saved.level,
                                            level_explanation: saved.level_explanation,
                                            errors_count: saved.errors_count
                                        };
                                        setOriginalText(saved.original_text || '');
                                        setCorrectedText(saved.corrected_text || '');
                                        setErrorsCount(saved.errors_count);
                                        setCurrentLevel(saved.level);
                                        setCorrection(restoredCorrection);
                                        setLastCorrection({ data: restoredCorrection, text: saved.original_text || '' });
                                        setAttempt(saved.attempt || 1);
                                        setAttemptHistory(saved.attemptHistory || []);
                                        setInitialPractice(saved.practice);
                                        practicePhaseRef.current = saved.practice.phase;
                                        setItems(saved.exercises);
                                        setIsCorrectionLoading(true);
                                        setShowCorrection(true);
                                        setIsExercisesLoading(true);
                                        setShowExercises(true);
                                        setShowEvaluation(false);
                                        if (saved.practice.phase === 'rewrite') setShowFinalEvaluation(true);
                                        setShowIntroduction(false);
                                        return;
                                    }
                                    
                                    // Load exercises from new session_exercises table
                                    const sessionExercises = session.exercises || [];
                                    console.log('sessionExercises from API:', JSON.stringify(sessionExercises, null, 2));
                                    
                                    // Restore the data from the session
                                    const responses = session.responses;
                                    if (responses) {
                                        if (responses.original_text) {
                                            setOriginalText(responses.original_text);
                                        }
                                        if (responses.corrected_text) {
                                            setCorrectedText(responses.corrected_text);
                                        }
                                        if (responses.errors_count) {
                                            setErrorsCount(responses.errors_count);
                                        }
                                        if (responses.level) {
                                            setCurrentLevel(responses.level);
                                        }
                                        // Create correction object from session data for display
                                        if (responses.corrected_text) {
                                            const restoredCorrection = {
                                                original_text: responses.original_text || '',
                                                corrected_text: responses.corrected_text,
                                                answer: responses.answer || '', // Use saved answer if available, empty otherwise
                                                evaluation: '',
                                                errors: [],
                                                level: responses.level || responses.level_explanation ? responses.level : undefined,
                                                level_explanation: responses.level_explanation,
                                                errors_count: responses.errors_count
                                            };
                                            setCorrection(restoredCorrection);
                                            setIsCorrectionLoading(true);
                                        }
                                        if (responses.step === 'no_errors') {
                                            setPracticeStatus('no_errors');
                                            setShowCorrection(true);
                                        }
                                        // PRIORITY: Use session.exercises from database table - it has the saved answers!
                                        if (sessionExercises.length > 0) {
                                            // Group exercises by their order_index to recreate exercise groups
                                            const exercisesByGroup: { [key: number]: any[] } = {};
                                            sessionExercises.forEach((ex: any) => {
                                                const stride = sessionExercises.some((e: any) => e.order_index >= 100) ? 100 : 3;
                                                const groupIndex = Math.floor(ex.order_index / stride);
                                                if (!exercisesByGroup[groupIndex]) {
                                                    exercisesByGroup[groupIndex] = [];
                                                }
                                                exercisesByGroup[groupIndex].push(ex);
                                            });
                                            
                                            // Convert to the format expected by UI
                                            const restoredFromTable = Object.values(exercisesByGroup).map((groupExercises: any, groupIdx: number) => {
                                                const firstEx = groupExercises[0];
                                                const allSolved = groupExercises.every((ex: any) => ex.student_answer && ex.student_answer.length > 0);
                                                
                                                // Determine exercise type from first exercise in group
                                                const exerciseType = firstEx.exercise_type || 'text';
                                                
                                                // Build options array for multiple choice, or empty for others
                                                // Include both correct_answer and student's answer as options
                                                const allAnswers = groupExercises.map((ex: any) => ex.correct_answer).filter((v: any) => v && v.trim());
                                                const studentAnswers = groupExercises.map((ex: any) => ex.student_answer).filter((v: any) => v && v.trim());
                                                const uniqueOptions = [...new Set([...allAnswers, ...studentAnswers])];
                                                const options = exerciseType === 'multiple' ? uniqueOptions : [];
                                                
                                                return {
                                                    key: groupIdx,
                                                    type: exerciseType,
                                                    title: `Exercise ${groupIdx + 1}`,
                                                    instructions: '',
                                                    skill: '',
                                                    correct_answer: firstEx.correct_answer || '',
                                                    is_correct: firstEx.is_correct,
                                                    score: firstEx.score || 0,
                                                    solved: allSolved,
                                                    readonly: allSolved,
                                                    correction: firstEx.correction || firstEx.feedback || '',
                                                    exercises: groupExercises.map((ex: any, exIdx: number) => ({
                                                        key: exIdx,
                                                        exercise: ex.question,
                                                        solution: ex.correct_answer,
                                                        hint: '',
                                                        answer: ex.student_answer || '',
                                                        is_correct: ex.is_correct,
                                                        correction: ex.correction || ex.feedback || '',
                                                        feedback: ex.feedback || ex.correction || '',
                                                        options: exerciseType === 'multiple' ? options : []
                                                    }))
                                                };
                                            });
                                            
                                            console.log('Restored exercises:', JSON.stringify(restoredFromTable, null, 2));
                                            setItems(restoredFromTable);
                                            setIsExercisesLoading(true);
                                            setShowExercises(true);
                                            setShowCorrection(true);
                                            
                                            // Don't show evaluation box when restoring - let ExercisesController handle the flow
                                            setShowEvaluation(false);
                                        } else if (responses.exercises) {
                                            // Fallback: Use responses.exercises if no database exercises
                                            const restoredExercises = responses.exercises.map((ex: any) => ({
                                                ...ex,
                                                solved: ex.exercises?.some((q: any) => q.answer) || false,
                                                readonly: ex.exercises?.some((q: any) => q.answer) || false,
                                                exercises: ex.exercises?.map((q: any) => ({
                                                    ...q,
                                                    answer: q.answer || ''
                                                })) || []
                                            }));
                                            setItems(restoredExercises);
                                            setIsExercisesLoading(true);
                                            setShowExercises(true);
                                            setShowCorrection(true);
                                        }
                                    }
                                }
                                // Hide introduction when restoring session
                                setShowIntroduction(false);
                            }
                        } catch (error) {
                            console.error('Error loading session:', error);
                        }
                    }
                }
            }
        };
        loadSession();
    }, [sessionIdParam]);
    const setExercises = (data: CorrectionResponseType, originalUserText: string) => {
        setOriginalText(data?.original_text || originalUserText);
        setCorrectedText(data?.corrected_text);
        setErrorsCount(data?.errors_count);
        
        // Save the level from the correction response
        if (data?.level) {
            setCurrentLevel(data.level);
        }
        
        // Don't save session here - we'll save after exercises are loaded
        
        const requestBody = {
            original_text: data?.original_text,
            corrected_text: data?.corrected_text,
            errors_count: data?.errors_count,
            errors: data?.errors
        };
        setPracticeStatus('none');
        fetchData(constants.urlExercises, JSON.stringify(requestBody)).then((response) => {
            const exercises_response: ExercisesResponseType = response.data;
            if (response.status !== constants.connection_status.OK || !exercises_response?.tasks?.length) {
                // Sin esto la pantalla se quedaba cargando para siempre
                setShowExercises(false);
                setPracticeStatus('exercises_failed');
                return;
            }
            const exercises: ExerciseType[] = exerciseMapper(exercises_response.tasks);
            setItems(exercises);
            setIsExercisesLoading(true);
            // La sesión NO se guarda todavía: se guarda al terminar la 1.ª ronda (ver saveProgress)
        })
    }
    //Evalua el texto de la redacci�n. Se distingue entre texto inicial y final.
    const evaluateText = (content: string, finalVersion: boolean = false) => {
        if (finalVersion) {
            // Reescritura: se guarda el resultado del intento anterior y empieza un ciclo nuevo
            setAttemptHistory([...attemptHistory, { score: correction?.score, level: correction?.level }]);
            setAttempt(attempt + 1);
            setShowFinalEvaluation(false);
            setCorrection(undefined);
            setItems([]);
            setIsCorrectionLoading(false);
            setIsExercisesLoading(false);
            setShowExercises(false);
            resetSession();
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }
        if (!finalVersion || !essayIdRef.current) essayIdRef.current = newEssayId();
        textStartedAtRef.current = new Date().toISOString();
        if (introduction?.[1]) writingPromptRef.current = introduction[1];
        const versionNumber = finalVersion ? attempt + 1 : attempt;
        setPracticeStatus('none');
        setShowCorrection(true);
        fetchData(constants.urlCorrection, content).then((response) => {
            const correctionResponse: CorrectionResponseType = response.data;
            if (response.status !== constants.connection_status.OK || !correctionResponse?.corrected_text) {
                // Fallo de la corrección: se vuelve a mostrar la caja con el texto para reenviarlo
                message.error('No se ha podido corregir el texto. Inténtalo de nuevo.');
                setShowCorrection(false);
                setIsCorrectionLoading(false);
                return;
            }
            setCorrection(correctionResponse);
            // Resumen de la corrección, para la evaluación posterior
            setPreviousEvaluation(correctionResponse?.evaluation);
            setIsCorrectionLoading(true);
            setLastCorrection({ data: correctionResponse, text: content });

            if (hasNoErrors(correctionResponse)) {
                // Texto sin errores: no hay nada que practicar, se ofrece salir o escribir otro texto
                setOriginalText(correctionResponse.original_text || content);
                setCorrectedText(correctionResponse.corrected_text);
                setErrorsCount(correctionResponse.errors_count);
                if (correctionResponse.level) setCurrentLevel(correctionResponse.level);
                setShowExercises(false);
                setPracticeStatus('no_errors');
                resetSession();
                saveSession(
                    null,
                    100,
                    {
                        original_text: content,
                        corrected_text: correctionResponse.corrected_text,
                        answer: correctionResponse.answer,
                        errors_count: correctionResponse.errors_count,
                        level: correctionResponse.level,
                        level_explanation: correctionResponse.level_explanation,
                        correction: correctionResponse,
                        essay_id: essayIdRef.current,
                        attempt: versionNumber,
                        writing_prompt: writingPromptRef.current,
                        started_at: textStartedAtRef.current,
                        exercises: [],
                        step: 'no_errors'
                    },
                    [],
                    { essay_id: essayIdRef.current, attempt: versionNumber }
                ).then((newSessionId) => {
                    if (newSessionId) { sessionIdRef.current = newSessionId; setPersisted(true); }
                });
                return;
            }

            setShowExercises(true);
            setExercises(correctionResponse, content);
        });
    }
    const setFinalEvaluation = (exercises_correction: ExerciseCorrectionResponseType | undefined) => {
        // El guardado se hace en saveProgress con el estado completo de la práctica
        setExercisesCorrection(exercises_correction);
        setExerciseEvaluation(exercises_correction?.evaluation);
    }

    const resetSession = () => {
        sessionIdRef.current = null;
        savingRef.current = null;
        setPersisted(false);
        setInitialPractice(undefined);
        practicePhaseRef.current = 'answering';
    };

    /**
     * Guarda el estado de la práctica para poder retomarla donde se dejó.
     * Hasta que no se corrige la 1.ª ronda de 3 ejercicios no se guarda nada.
     */
    const saveProgress = (state: PracticeState, currentItems: ExerciseType[]) => {
        practicePhaseRef.current = state.phase;
        if (state.allCorrections.length === 0) return;

        const correct = state.allCorrections.filter(c => c.definitive_correction === 'correct').length;
        const score = Math.round((correct / state.allCorrections.length) * 100);
        const responses = {
            version: 2,
            original_text: originalText,
            corrected_text: correctedText,
            answer: correction?.answer,
            errors_count: errorsCount,
            level: currentLevel,
            level_explanation: correction?.level_explanation,
            correction,
            attempt,
            attemptHistory,
            essay_id: essayIdRef.current,
            writing_prompt: writingPromptRef.current,
            started_at: textStartedAtRef.current,
            exercises: currentItems,
            practice: state,
            step: state.phase === 'finished' ? 'finished' : 'exercises'
        };
        const exercisesData = toSessionExercises(currentItems, state.allCorrections);

        // Encadena los guardados para no crear dos sesiones si se solapan
        const previous = savingRef.current ?? Promise.resolve(sessionIdRef.current);
        savingRef.current = previous.then(async (id) => {
            const savedId = await saveSession(id ?? sessionIdRef.current, score, responses, exercisesData,
                { essay_id: essayIdRef.current, attempt });
            if (savedId) {
                sessionIdRef.current = savedId;
                setPersisted(true);
            }
            return savedId ?? id;
        });
    };

    // Aviso al salir si hay ejercicios empezados de la 1.ª ronda sin guardar
    const hasUnsavedWork = () =>
        showExercises && items.length > 0 && !persisted && practicePhaseRef.current !== 'finished';
    useEffect(() => {
        setLeaveGuard(hasUnsavedWork);
        const onBeforeUnload = (e: BeforeUnloadEvent) => {
            if (hasUnsavedWork()) {
                e.preventDefault();
                e.returnValue = LEAVE_WARNING;
            }
        };
        window.addEventListener('beforeunload', onBeforeUnload);
        return () => {
            window.removeEventListener('beforeunload', onBeforeUnload);
            setLeaveGuard(null);
        };
    });

    // Empieza una redacción nueva desde cero (no es una reescritura)
    const startNewText = () => {
        setCorrection(undefined);
        setOriginalText('');
        setCorrectedText('');
        setErrorsCount(undefined);
        setCurrentLevel(undefined);
        setItems([]);
        setShowCorrection(false);
        setShowExercises(false);
        setIsCorrectionLoading(false);
        setIsExercisesLoading(false);
        setShowFinalEvaluation(false);
        setShowEvaluation(false);
        resetSession();
        essayIdRef.current = null;
        setAttempt(1);
        setAttemptHistory([]);
        setPracticeStatus('none');
        setLastCorrection(null);
        setInputKey(k => k + 1);
        setShowIntroduction(true);
        if (sessionIdParam) navigate('/', { replace: true });
        window.scrollTo({ top: 0, behavior: 'smooth' });
    };

    const retryExercises = () => {
        if (!lastCorrection) return;
        setShowExercises(true);
        setIsExercisesLoading(false);
        setExercises(lastCorrection.data, lastCorrection.text);
    };

    // Only load introduction if there's no session to restore
    if (introduction != undefined && introduction.length === 0 && !sessionIdParam) {
        fetchData(constants.urlIntroduction, '').then((response) => {
            if (response.status === constants.connection_status.OK) {
                const introductionResponse: IntroductionResponseType = response.data;
                setIntroduction([introductionResponse.introduction, introductionResponse.redaction_request]);
                setShowIntroduction(true);
            }
        })
    }
    const model: HomeViewModel = {
        showIntroduction,
        showCorrection,
        showFinalCorrection,
        showExercises,
        isCorrectionLoading,
        isExercisesLoading,
        isEvaluationLoading,
        showFinalEvaluation,
        showEvaluation,
        introduction,
        correction,
        evaluation,
        exercisesCorrection,
        items,
        correctedText,
        originalText,
        errorsCount,
        setItems,
        evaluateText,
        setFinalEvaluation,
        startRewrite: () => setShowFinalEvaluation(true),
        attempt,
        attemptHistory,
        practiceStatus,
        inputKey,
        startNewText,
        retryExercises,
        goToDashboard: () => navigate('/student'),
        saveProgress,
        initialPractice
    }
    return <HomeView model={model} />
}

export default Home;