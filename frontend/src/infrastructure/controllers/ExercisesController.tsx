import React, { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { message } from "antd";
import { fetchData } from "../../domain/services/connection";
import * as constants from "../../domain/util/constants";
import { mapper as exerciseMapper, type ExerciseType } from "../../domain/models/exercise";
import type { QuestionGroupType } from "../../domain/models/question_group";
import type { ExerciseCorrectionResponseType, ExerciseCorrectionRequestType } from "../../domain/models/exercise_correction";
import type { CorrectionExerciseResponseType } from "../../domain/models/correction_exercise";
import type { ExercisesResponseType } from "../../domain/models/exercises_response";
import ExercisesView from "../views/ExercisesView";
import type { ExercisesModel, PracticePhase, PracticeState } from "../models/ExercisesModel";
import { LEAVE_WARNING } from "../../domain/services/leaveGuard";

interface ExercisesProps {
    items: ExerciseType[];
    originalText: string;
    correctedText: string;
    errorsCount?: { grammatical: number; orthographic: number; connectors: number };
    setItems: (items: ExerciseType[]) => void;
    setFinalEvaluation: (content: ExerciseCorrectionResponseType | undefined) => void;
    onRewrite?: () => void;
    /** Estado guardado de una sesión que se retoma */
    initialState?: PracticeState;
    /** Se llama cuando cambia el estado de la práctica, para guardarlo */
    onProgress?: (state: PracticeState, items: ExerciseType[]) => void;
}

/** Las fases transitorias no se pueden retomar tal cual */
const resumablePhase = (phase: PracticePhase): PracticePhase =>
    phase === 'correcting' ? 'answering' : phase === 'loading' ? 'decision' : phase;

/**
 * Práctica por rondas: cada ronda son 3 ejercicios que se muestran uno a uno.
 * Al terminar la ronda se corrige y el alumno elige: practicar más, reescribir
 * su redacción o terminar por hoy. Nunca se queda bloqueado.
 */
const Exercises: React.FC<ExercisesProps> = ({ items, originalText, correctedText, errorsCount, setItems, setFinalEvaluation, onRewrite, initialState, onProgress }) => {
    const navigate = useNavigate();

    const [phase, setPhase] = useState<PracticePhase>(initialState ? resumablePhase(initialState.phase) : 'answering');
    const [roundStart, setRoundStart] = useState(initialState?.roundStart ?? 0);      // índice en items donde empieza la ronda actual
    const [visibleCount, setVisibleCount] = useState(initialState?.visibleCount ?? 0);  // ejercicios visibles (anteriores + actual)
    const [round, setRound] = useState(initialState?.round ?? 1);
    const [roundScore, setRoundScore] = useState<number | undefined>(initialState?.roundScore);
    const [roundCorrections, setRoundCorrections] = useState<CorrectionExerciseResponseType[]>(initialState?.roundCorrections ?? []);
    const [allCorrections, setAllCorrections] = useState<CorrectionExerciseResponseType[]>(initialState?.allCorrections ?? []);
    const [, setAnswersChanged] = useState(0);            // fuerza re-render al escribir respuestas
    const resumed = useRef(!!initialState);

    // Guarda el estado cada vez que el alumno avanza (siguiente ejercicio, corrección, decisión...)
    useEffect(() => {
        if (!onProgress || items.length === 0) return;
        if (phase === 'correcting' || phase === 'loading') return;
        onProgress({ phase, round, roundStart, visibleCount, roundScore, roundCorrections, allCorrections }, items);
    }, [phase, round, roundStart, visibleCount, allCorrections]);

    useEffect(() => {
        if (!items || items.length === 0) return;
        // Sesión retomada con su estado guardado: ya está todo colocado
        if (resumed.current) return;

        // Sesión restaurada: todo resuelto -> se muestra todo en modo lectura
        if (items.every(item => item.solved)) {
            setVisibleCount(items.length);
            setRoundStart(items.length);
            const stored: CorrectionExerciseResponseType[] = [];
            items.forEach(item => item.exercises?.forEach((ex: any) => {
                if (ex.correction || ex.feedback) {
                    const isCorrect = ex.is_correct !== undefined && ex.is_correct !== null
                        ? !!ex.is_correct
                        : (ex.answer || '').trim().toLowerCase() === (ex.solution || '').trim().toLowerCase() && !!ex.answer;
                    stored.push({
                        definitive_correction: isCorrect ? 'correct' : 'incorrect',
                        correction: ex.correction || ex.feedback || '',
                        feedback: ex.feedback || ex.correction || ''
                    });
                }
            }));
            setAllCorrections(stored);
            if (stored.length > 0) {
                const ok = stored.filter(c => c.definitive_correction === 'correct').length;
                setRoundScore(Math.round((ok / stored.length) * 100));
            }
            setPhase('finished');
            return;
        }

        // Primera carga: empieza por el primer ejercicio
        if (visibleCount === 0) {
            setVisibleCount(1);
            setRoundStart(0);
            setPhase('answering');
        }
    }, [items]);

    const exercisesInRound = Math.max(items.length - roundStart, 0);
    const currentIndex = visibleCount - 1;
    const isLastInRound = visibleCount >= items.length;

    const setSolved = (answers: QuestionGroupType) => {
        const item = items.find(f => f.key === answers.key);
        if (item) item.solved = true;
        setAnswersChanged(n => n + 1);
    };

    const canContinue = (): boolean => {
        const current = items[currentIndex];
        return !!current && current.exercises.every(q => q.answer && q.answer.trim() !== "");
    };

    const next = () => {
        const current = items[currentIndex];
        if (current) current.solved = true;
        if (!isLastInRound) {
            setVisibleCount(visibleCount + 1);   // siguiente ejercicio de la ronda
        } else {
            correctRound();
        }
    };

    const correctRound = () => {
        setPhase('correcting');
        const request: ExerciseCorrectionRequestType[] = items.slice(roundStart).flatMap(item =>
            item.exercises.map(e => ({
                original_statment: e.exercise,
                student_answer: e.answer || "",
                correct_answer: e.solution || ""
            }))
        );
        fetchData(constants.urlExerciseCorrection, JSON.stringify(request)).then((response) => {
            if (response.status !== constants.connection_status.OK || !response.data?.corrections) {
                message.error("No se han podido corregir los ejercicios. Pulsa de nuevo «Corregir».");
                setPhase('answering');
                return;
            }
            const result: ExerciseCorrectionResponseType = response.data;
            const accumulated = [...allCorrections, ...result.corrections];
            setRoundCorrections(result.corrections);
            setAllCorrections(accumulated);
            setRoundScore(result.correct_answers);
            // Guarda la sesión con todas las correcciones hasta ahora
            setFinalEvaluation({ ...result, corrections: accumulated });
            setPhase('decision');
        });
    };

    const practiceMore = () => {
        setPhase('loading');
        const requestBody = {
            original_text: originalText,
            corrected_text: correctedText,
            errors_count: errorsCount
        };
        fetchData(constants.urlExercises, JSON.stringify(requestBody)).then((response) => {
            const data: ExercisesResponseType = response.data;
            if (response.status !== constants.connection_status.OK || !data?.tasks?.length) {
                message.error("No se han podido generar ejercicios nuevos. Inténtalo otra vez.");
                setPhase('decision');
                return;
            }
            const newExercises = exerciseMapper(data.tasks, items.length);
            const start = items.length;
            setItems([...items, ...newExercises]);
            setRoundStart(start);
            setVisibleCount(start + 1);           // solo el primero de la nueva ronda
            setRound(round + 1);
            setRoundCorrections([]);
            setPhase('answering');
        });
    };

    const rewrite = () => {
        setPhase('rewrite');
        onRewrite?.();
    };

    const passed = (roundScore ?? 0) >= constants.pass_threshold;

    const model: ExercisesModel = {
        visibleItems: items.slice(0, visibleCount),
        isReadOnly: (item) => phase !== 'answering' || item.key < roundStart,
        phase,
        currentExerciseNumber: visibleCount - roundStart,
        exercisesInRound,
        round,
        maxRounds: constants.max_rounds,
        isLastInRound,
        canContinue,
        setSolved,
        next,
        roundScore,
        passed,
        passThreshold: constants.pass_threshold,
        canPracticeMore: round < constants.max_rounds,
        roundCorrections,
        allCorrections,
        practiceMore,
        rewrite,
        // Si aún no ha terminado la 1.ª ronda no hay nada guardado: sale directamente al panel
        finish: () => (allCorrections.length === 0 ? navigate("/student") : setPhase('finished')),
        goToDashboard: () => navigate("/student"),
        firstRoundPending: allCorrections.length === 0,
        leaveWarning: LEAVE_WARNING,
    };
    return <ExercisesView model={model} />;
}
export default Exercises;
